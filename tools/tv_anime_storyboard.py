"""Adapt the pinned Drama Skills Markdown directly to the TV department's 24 fps edit.

Codex writes and reviews the shots. This module only reads, checks and projects
their decisions. No LLM/network calls, fabricated art, or automatic approvals.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path
import re

if __package__:
    from . import tv_anime as tv
    from . import tv_anime_staging as staging
    from . import tv_anime_directing as directing
    from .vendor.tv_storyboard.drama_skills import creator_markdown_check as drama
else:
    import tv_anime as tv
    import tv_anime_staging as staging
    import tv_anime_directing as directing
    from vendor.tv_storyboard.drama_skills import creator_markdown_check as drama

EPISODE = "drafts/剧集/EP001"
DOCS = ("剧本.md", "视觉设定.md", "分镜.md")
SAGE_SELECTION = "drafts/sage/selected.json"
SAGE_ADVICE = "导演建议.md"
FIELDS = "来源 时长 目的 景别/机位 运镜 起点 动作 终点 声音 出场设定 输入参考图"
KINDS = {"人物": "character", "地点": "scene", "道具": "prop", "造型": "style"}
RUBRIC = ("Format Compliance", "Shot Division Rationality", "Content Completeness", "Narrative Coherence")
PROMPT = Path(__file__).parent / "vendor/tv_storyboard/script_agent/SCRIPT_EVALUATION_PROMPT.txt"
GUIDE = ".agents/skills/jp-tv-anime/references/ai-storyboard.md"
ACTION = f"按 {GUIDE} 读原稿，用原版 Drama Skills 拆镜、复核并登记分镜，不向作者索要镜头表。"


def _read(root, name):
    path = tv.asset(root, name)
    tv.require(path.is_file(), f"缺少 {name}")
    text = path.read_text(encoding="utf-8-sig")
    tv.require(text.strip(), f"{name} 为空")
    return text


def _sage(root, script, report):
    """Attach only an explicitly selected recommendation. Keep it separate from the approved cuts."""
    config = tv.READ(tv.asset(root, "workflow.snapshot.json"))["natural_direction"]["directing"]
    if not config.get("sage"):
        return
    path = tv.asset(root, SAGE_SELECTION)
    if not path.exists():
        return
    tv.require(path.is_file(), f"{SAGE_SELECTION} 需要文件")
    selected = tv.READ(path)
    tv.require(selected.get("schema") == "sage-selection/1", "不支持的 SAGE 选用版本")
    tv.described(selected, "folder script_sha256 sha256", SAGE_SELECTION)
    folder = selected["folder"]
    tv.require(re.fullmatch(r'drafts/sage/[^/\\:*?"<>|\x00-\x1f]+', folder) and not folder.endswith((".", " ")),
               "SAGE 建议只能选用 drafts/sage 下的单一版本目录")
    tv.require(selected["script_sha256"] == sha256(script.encode("utf-8")).hexdigest(),
               "SAGE 建议与本版工作剧本不符，请核对后重新选用")
    name = f"{folder}/{SAGE_ADVICE}"
    advice = _read(root, name)
    tv.require(selected["sha256"] == sha256(advice.encode("utf-8")).hexdigest(),
               "SAGE 导演建议已变，请核对后重新选用")
    report["sage"] = dict(selected, advice=advice)
    report["sources"]["sage_selection"] = dict(file=SAGE_SELECTION, signature=tv.signature(selected))
    report["sources"]["sage"] = dict(file=name, signature=tv.signature(advice))


def _dialogue(script):
    cast, paragraphs = drama.screenplay_paragraphs(script)
    speakers = drama.screenplay_speakers(cast, paragraphs)
    for paragraph in paragraphs:
        tv.require(not any(drama._starts_another_block(line.strip()) for line in paragraph.splitlines()[1:]),
                   "请在工作剧本的台词、动作和声音段落之间留空行，避免漏读对白")
        spoken = drama.spoken_line(paragraph, speakers)
        if spoken:
            tag, match = spoken
            yield dict(speaker=match["speaker"].strip(), text=match["text"].strip(), tag=tag)


def _speech(root, data, script, shots, warnings):
    """Bind original dialogue to the shot where it starts. Allow subsequent OS/dub carry."""
    lines = list(_dialogue(script))
    original = tv.asset(root, data["script_source"])
    raw = None
    if original.suffix.lower() in (".md", ".txt"):
        try:
            raw = original.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            raw = None  # Non-UTF-8 originals require manual comparison, like PDF or DOCX.
    if raw is None:
        warnings.append("请人工对照原件核准转录、说话人、画内外和台词顺序。")
    elif drama.FULL_SCENE_HEADING_RE.search(raw):
        tv.require(list(_dialogue(raw)) == lines, "工作剧本的说话人、台词、画内外或顺序与原稿不一致")
    else:
        # Non-native manuscripts have no guaranteed grammar. Check unambiguous
        # standalone voice tags and quoted text, flag remaining cases for review.
        tagged = []
        for row in raw.splitlines():
            spoken = drama.spoken_line(row, ())
            if spoken:
                tag, match = spoken
                tagged.append(dict(speaker=match["speaker"].strip(), text=match["text"].strip(), tag=tag))
        if tagged:
            tv.require(tagged == [line for line in lines if line["tag"]], "原稿的 OS/VO 台词、说话人或顺序不一致")
        cursor = 0
        for line in lines:
            pos = raw.find(line["text"], cursor)
            tv.require(pos >= 0, f"原稿未按序找到台词：{line['text']}")
            cursor = pos + len(line["text"])
        warnings.append("非原生场次格式，已查可识别的画外标记和台词原词，逐段复核转录完整性。")
    cues = [(f"[{s['tag']}] " if s["tag"] else "") + f"{s['speaker']}：{s['text']}" for s in lines]
    if cues:
        pattern = re.compile("|".join(re.escape(c) for c in sorted(set(cues), key=len, reverse=True)))
        found = [(m[0], s["id"]) for s in shots for m in pattern.finditer(s["sound"])]
        tv.require([cue for cue, _ in found] == cues, "分镜声音的原台词、画外标记、说话人、次序或次数不符")
        for line, (_, sid) in zip(lines, found):
            line["shot"] = sid
    return lines


def _settings(text):
    matches = list(drama.VISUAL_SETTING_HEADING_RE.finditer(text))
    for index, match in enumerate(matches):
        stop = matches[index+1].start() if index+1 < len(matches) else len(text)
        category, name = match.groups()
        yield f"{category}·{name.strip()}", (KINDS[category], text[match.start():stop].strip())


def _shots(text, settings):
    errors, shots, used = [], [], {}
    elapsed = Decimal(0)
    start = 0
    for uid, section in drama._sections(text, "SHOT").items():
        f = drama._fields(section, owner=uid, errors=errors)
        tv.described(f, FIELDS, uid)
        seconds = drama._declared_seconds(f["时长"])
        tv.require(seconds and 0 < seconds < float("inf"), f"{uid} 转接前请确定镜长（秒）")
        elapsed += Decimal(str(seconds))
        end = int((elapsed * tv.FPS).to_integral_value(rounding=ROUND_HALF_UP))
        tv.require(end > start, f"{uid} 不足一格")
        # Never renumber other shots on an insert. Keep the upstream ID on the board too.
        number = uid.rsplit("-", 1)[-1]
        tv.require(number.isdigit(), f"{uid} 请以数字结尾以便映射到电视工程镜号")
        sid = f"S{int(number):02d}"
        ids = []
        visible = drama._plain(f["出场设定"]).partition(drama.OFFSCREEN_PREFIX)[0]
        for category, name, control in drama.VISUAL_BASIS_ENTRY_RE.findall(visible):
            key = f"{category}·{name.strip()}"
            tv.require(key in settings, f"{uid} 未找到设定 {key}")
            if key not in ids:
                ids.append(key)
            used.setdefault(key, []).append(f"{sid} {control}")
        shots.append(dict(id=sid, storyboard_id=uid, source=f["来源"], start=start, end=end,
                          purpose=f["目的"], layout=f["景别/机位"], camera=f["运镜"],
                          entry=f["起点"], action=f["动作"], exit=f["终点"], sound=f["声音"],
                          overlay=f.get("画面文字", ""), assets=ids, references=f["输入参考图"],
                          first_prompt=drama._copyable_prompt(section, "首帧提示词"),
                          last_prompt=drama._copyable_prompt(section, "尾帧提示词")))
        start = end
    tv.require(not errors, "\n".join(errors))
    tv.require(shots and len({s["id"] for s in shots}) == len(shots), "没有镜头或工程镜号重复")
    assets = [dict(id=k, kind=settings[k][0], design=settings[k][1], usage="、".join(uses))
              for k, uses in used.items()]
    return shots, assets


def inspect(root, data, originals):
    texts = {name: _read(root, f"{EPISODE}/{name}") for name in DOCS}
    # Include optional upstream prompt documents only when present, never as prerequisites.
    for name in drama.REQUIRED_DOCUMENTS:
        if name not in texts and tv.asset(root, f"{EPISODE}/{name}").is_file():
            texts[name] = _read(root, f"{EPISODE}/{name}")
    result = drama.validate_documents_with_warnings(texts, root, partial=True,
                                                    episode_dir=tv.asset(root, EPISODE))
    tv.require(not result.errors, "\n".join(result.errors))
    tv.require(drama.FULL_SCENE_HEADING_RE.search(texts["剧本.md"]), "工作剧本缺少 EP001-SC001 等场次标题")
    settings = dict(_settings(texts["视觉设定.md"]))
    shots, assets = _shots(texts["分镜.md"], settings)
    # A literal excerpt attached to a scene must still occur in that scene.
    script = texts["剧本.md"]
    headings = list(drama.FULL_SCENE_HEADING_RE.finditer(script))
    scenes = {h["scene"]: script[h.end():headings[i+1].start() if i+1 < len(headings) else None]
              for i, h in enumerate(headings)}
    for shot in shots:
        ids = drama.leading_source_scenes(shot["source"])
        for quote in drama.QUOTE_RE.findall(shot["source"]):
            tv.require(any(quote[1:-1] in scenes.get(i, "") for i in ids),
                       f"{shot['id']} 来源引文与剧本场次不符：{quote}")
    frames = shots[-1]["end"]
    tv.require(data.get("frames", frames) == frames, f"累计 {frames} 格与成片约定不符")
    speech = _speech(root, data, texts["剧本.md"], shots, result.warnings)
    sources = dict(originals)
    for name, content in texts.items():
        key = "board" if name == "分镜.md" else name
        sources[key] = dict(file=f"{EPISODE}/{name}", signature=tv.signature(content))
    report = dict(through="storyboard", entry="script", fps=tv.FPS, frames=frames, shots=shots,
                  assets=assets, speech=speech, sources=sources, warnings=result.warnings)
    if directing.enabled(root):
        report["directing"] = directing.read(root, shots)
        sources["directing"] = dict(file=directing.FILE, signature=tv.signature(report["directing"]))
        _sage(root, script, report)
    return report


def _critic(texts, report):
    profiles, scenes, staging, dialogue = [], [], [], []
    for _, (kind, content) in _settings(texts["视觉设定.md"]):
        (profiles if kind in ("character", "style") else scenes).append(content)
    staging.append(drama._storyboard_head(texts["分镜.md"]))
    if "directing" in report:
        staging.append(directing.notes(report["directing"]))
    for s in report["shots"]:
        dialogue.append(f"[{s['start']/tv.FPS:g}s-{s['end']/tv.FPS:g}s] {s['storyboard_id']} "
                        f"{s['source']} {s['layout']} {s['camera']} {s['action']} {s['sound']} {s['overlay']}".rstrip())
        staging.append(f"{s['storyboard_id']} {s['entry']} → {s['exit']}")
    script = "\n".join(["【DIALOGUE】", *dialogue, "【CHARACTER PROFILES】", *profiles,
                        "【SCENE DESCRIPTION】", *scenes, "【BLOCKING】", *staging])
    prompt = PROMPT.read_text(encoding="utf-8").format(source_dialogue=texts["剧本.md"], generated_script=script)
    return "\n".join(line.rstrip() for line in prompt.splitlines()) + "\n"


def draft(report, *, natural=False):
    """A partial camera board. The director supplies actual shot language, look and cue times."""
    rows = []
    for s in report["shots"]:
        frames = s["end"] - s["start"]
        row = {k: s[k] for k in ("id", "storyboard_id", "purpose", "layout", "camera", "action", "assets")}
        row.update(start=s["entry"], end=s["exit"], use=[0, frames], lines=[], keys_ok=False,
                   soundscape=s["sound"], refs={"layout": {"use": s["layout"]}, "action": {"use": s["action"]}})
        if natural:
            # Keep the cut. Source duration and input slots depend on the chosen route.
            row["direction"] = staging.pending()
        elif frames <= 362:
            row.update(frames=next(n for n in range(56, 363, 17) if n >= frames),
                       engine=dict(mode="FL2VA", sampler="standard", steps=20),
                       first=f"inputs/{s['id']}/00.png")
        if rows and rows[-1]["end"] != row["start"]:
            # A cut can change what is visible. Don't manufacture an identical physical state.
            rows[-1]["end"] = row["start"] = f"{rows[-1]['end']} → 切至 {row['start']}"
        rows.append(row)
    return dict(schema="tv-cel/2", style=tv.STYLE, canvas=[1344, 768], edit_frames=report["frames"],
                shots=rows)


def export(root, report):
    texts = {name: _read(root, f"{EPISODE}/{name}") for name in DOCS}
    prompt = _critic(texts, report)
    folder = tv.version(root, "revisions/plan")
    for name, text in texts.items():
        (folder / name).write_text(text, encoding="utf-8")
    if "directing" in report:
        (folder / "导演分镜.md").write_text(directing.notes(report["directing"]), encoding="utf-8")
    if "sage" in report:
        (folder / SAGE_ADVICE).write_text(report["sage"]["advice"], encoding="utf-8")
    (folder / "评审提示.txt").write_text(prompt, encoding="utf-8")
    tv.WRITE(folder / "board.draft.json", draft(report, natural=tv.natural(root)))
    tv.WRITE(folder / "plan.json", report)
    return dict(plan=(folder / "plan.json").relative_to(root).as_posix(),
                page=(folder / "分镜.md").relative_to(root).as_posix(), warnings=report["warnings"],
                action="按评审提示保存 critic.json，用原版 short-drama-review 核对并写审查.md，再登记本版 plan.json。")


def registered(root, step, report):
    tv.require(step.get("status") == "completed" and step.get("output"), "请先审查并登记文字分镜")
    name = step["output"]
    tv.require(re.fullmatch(r"revisions/plan/v[0-9]+/plan\.json", name), "请登记本版分镜 plan.json")
    path = tv.asset(root, name)
    tv.require(tv.READ(path) == report, "原稿、设定或分镜已变，请重新导出、复核并登记")
    folder = Path(name).parent
    if "directing" in report:
        tv.require(_read(root, folder/"导演分镜.md") == directing.notes(report["directing"]),
                   "本版导演分镜与演出表不符，请重新导出")
    if "sage" in report:
        tv.require(_read(root, folder/SAGE_ADVICE) == report["sage"]["advice"],
                   "本版 SAGE 导演建议与选用版本不符，请重新导出")
    copies = {doc: _read(root, folder/doc) for doc in DOCS}
    for doc, text in copies.items():
        key = "board" if doc == "分镜.md" else doc
        tv.require(tv.signature(text) == report["sources"][key]["signature"], f"导出版本不一致：{doc}")
    tv.require(_read(root, folder/"评审提示.txt") == _critic(copies, report)
               and tv.READ(tv.asset(root, folder/"board.draft.json")) == draft(report, natural=tv.natural(root)),
               "本版评审提示或工作板草案已变，请用新版本复核")
    review = _read(root, folder/"审查.md")
    decisions = re.findall(r"(?m)^- 结论：[ \t]*(.*)$", review)
    tv.require(len(decisions) == 1 and decisions[0].strip() in ("APPROVE", "APPROVE_WITH_NOTES")
               and re.search(r"(?m)^- 复核方式：[ \t]*(独立审稿|自检)[ \t]*$", review),
               "请按 short-drama-review 完成本版分镜审查，待修稿不进入制图")
    critic = tv.READ(tv.asset(root, folder/"critic.json"))
    tv.require(isinstance(critic.get("Reasoning"), dict), "缺少四维评审依据")
    for key in RUBRIC:
        score = critic.get(key)
        tv.require(type(score) in (int, float) and 0 <= score <= 5, f"缺少四维评审分数 {key}")
        reason = critic["Reasoning"].get(key)
        tv.require(isinstance(reason, str) and reason.strip(), f"缺少评审依据 {key}")


def check_assets(data, report):
    selected = {a["id"]: a["kind"] for a in data.get("assets", [])}
    for item in report["assets"]:
        tv.require(selected.get(item["id"]) == item["kind"], f"缺少分镜素材或类别不符：{item['id']}")


def check_board(board, timing, report):
    tv.require(len(board["shots"]) == len(report["shots"]), "技术板镜数与文字分镜不符")
    for raw, cut, s in zip(board["shots"], timing["shots"], report["shots"], strict=True):
        tv.require(raw.get("storyboard_id") == s["storyboard_id"] and cut["id"] == s["id"],
                   f"镜号或镜序与 {s['storyboard_id']} 不符")
        tv.require((cut["start"], cut["end"]) == (s["start"], s["end"]), f"{s['id']} 切点已变，请复核分镜")
        tv.require(all(raw[k] == s[k] for k in ("purpose", "layout", "camera", "action")),
                   f"{s['id']} 机位、动作或目的与审定分镜不符")
        tv.require(set(s["assets"]) <= set(cut["assets"]), f"{s['id']} 遗漏入画素材")
    tv.require(len(report["speech"]) == len(timing["speech"]), "对白漏句或重复")
    spans = {s["id"]: (s["start"], s["end"]) for s in report["shots"]}
    for expected, cue in zip(report["speech"], timing["speech"]):
        a, b = spans[expected["shot"]]
        tv.require((expected["speaker"], expected["text"]) == (cue["speaker"], cue["text"])
                   and a <= cue["start"] < b, f"{expected['shot']} 台词原词、说话人、顺序或起音镜号不一致")
