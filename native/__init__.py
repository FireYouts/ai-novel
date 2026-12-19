"""Adapt the pinned Drama Skills Markdown directly to the TV department's 24 fps edit.

Codex writes and reviews the shots. This module only reads, checks and projects
their decisions. No LLM/network calls, fabricated art, or automatic approvals.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re

from . import core as tv
from . import directing
from vendor.drama_skills import creator_markdown_check as drama

EPISODE = "drafts/剧集/EP001"
DOCS = ("剧本.md", "视觉设定.md", "分镜.md")
FIELDS = "来源 时长 目的 景别/机位 运镜 起点 动作 终点 声音 出场设定 输入参考图"
KINDS = {"人物": "character", "地点": "scene", "道具": "prop", "造型": "style"}
RUBRIC = ("Format Compliance", "Shot Division Rationality", "Content Completeness", "Narrative Coherence")
PROMPT = Path(__file__).resolve().parents[1] / "vendor/script_agent/SCRIPT_EVALUATION_PROMPT.txt"


def _read(root, name):
    path = tv.asset(root, name)
    tv.require(path.is_file(), f"缺少 {name}")
    text = path.read_text(encoding="utf-8-sig")
    tv.require(text.strip(), f"{name} 为空")
    return text


def _dialogue(script, *, speakers=None):
    cast, paragraphs = drama.screenplay_paragraphs(script)
    if speakers is None:
        speakers = drama.screenplay_speakers(cast, paragraphs)
    for paragraph in paragraphs:
        tv.require(not any(drama._starts_another_block(line.strip()) for line in paragraph.splitlines()[1:]),
                   "请在工作剧本的台词、动作和声音段落之间留空行，避免漏读对白")
        spoken = drama.spoken_line(paragraph, speakers)
        if not spoken:
            tv.require(not re.match(r"^\[(?:OS|VO)\]", paragraph),
                       f"请补齐画外台词的说话人与原话：{paragraph[:55]}")
            continue
        tag, match = spoken
        yield dict(speaker=match["speaker"].strip(), text=match["text"].strip(), tag=tag)


def _compare_original(original, lines, names, warnings):
    """Check tagged lines even when a non-native manuscript lacks scene grammar."""
    tv.require(original.is_file(), "原剧本不存在")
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
        recognized = []
        for row in raw.splitlines():
            spoken = drama.spoken_line(row, names)
            if spoken:
                tag, match = spoken
                # Earlier scripts write 老周（画外喊） rather than [OS] 老周.
                cue = match["cue_fw"] or match["cue_hw"] or ""
                if not tag:
                    if "旁白" in cue:
                        tag = "VO"
                    elif "画外" in cue:
                        tag = "OS"
                value = dict(speaker=match["speaker"].strip(), text=match["text"].strip(), tag=tag)
                recognized.append(value)
                if tag:
                    tagged.append(value)
        # A production note appended after dialogue is not part of the voice cue.
        def matches(old, new):
            spoken = re.sub(r"【[^【】]*钩子】$", "", old["text"]).rstrip()
            return (old["speaker"] == new["speaker"] and old["tag"] == new["tag"]
                    and new["text"] in (old["text"], spoken))

        if tagged:
            voiced = [line for line in lines if line["tag"]]
            tv.require(len(tagged) == len(voiced) and all(matches(a, b) for a, b in zip(tagged, voiced)),
                       "原稿的 OS/VO 台词、说话人或顺序不一致")
        remaining = iter(lines)
        for old in recognized:
            tv.require(any(matches(old, new) for new in remaining),
                       f"工作剧本的说话人或台词与原稿不符：{old['speaker']} {old['text']}")
        cursor = 0
        for line in lines:
            pos = raw.find(line["text"], cursor)
            tv.require(pos >= 0, f"原稿未按序找到台词：{line['text']}")
            cursor = pos + len(line["text"])
        warnings.append("非原生场次格式，已查可识别的画外标记和台词原词，逐段复核转录完整性。")


def _speech(root, data, script, shots, warnings, settings):
    """Bind original dialogue to the shot where it starts. Allow subsequent OS/dub carry."""
    lines = list(_dialogue(script))
    speakers = drama.screenplay_speakers(*drama.screenplay_paragraphs(script))
    characters = {k.split("·", 1)[1] for k in settings if k.startswith("人物·")}
    names = speakers | characters | {line["speaker"] for line in lines}
    _compare_original(tv.asset(root, data["script_source"]), lines, names, warnings)
    cues = [(f"[{s['tag']}] " if s["tag"] else "") + f"{s['speaker']}：{s['text']}" for s in lines]
    # Count explicit tags and known speakers. Searching only for expected full lines
    # misses an added [OS] line or a changed voice tag in front of ordinary text.
    starts = [r"\[(?:OS|VO)\]"]
    if names:
        actors = "|".join(re.escape(k) for k in sorted(names, key=len, reverse=True))
        starts.append(rf"(?:{actors})\s*(?:[（(][^（）()\n]*[）)])?\s*[：:]")
    pattern = re.compile("|".join(starts))
    found = []
    for shot in shots:
        text = shot["sound"]
        cursor = 0
        while match := pattern.search(text, cursor):
            n = len(found)
            tv.require(n < len(cues), f"{shot['id']} 有新增或重复对白：{text[match.start():]}")
            tv.require(text.startswith(cues[n], match.start()),
                       f"{shot['id']} 原台词、画外标记、说话人或次序不符，预期 {cues[n]}")
            # The full voice label is a word, not a suffix of another name.
            # Preserve the old board convention '踏铁声后达妮卡：…'.
            prefix = text[:match.start()]
            if not match[0].startswith("[") and re.search(r"\w$", prefix):
                tv.require(prefix.endswith("后"), f"{shot['id']} 请用标点或空格隔开说话人：{cues[n]}")
            found.append(shot)
            cursor = match.start() + len(cues[n])
    tv.require(len(found) == len(cues), f"分镜声音对白次数不符，应有 {len(cues)} 句，实有 {len(found)} 句")
    headings = list(drama.FULL_SCENE_HEADING_RE.finditer(script))
    scenes = []
    for i, h in enumerate(headings):
        end = headings[i+1].start() if i+1 < len(headings) else None
        for _ in _dialogue(script[h.start():end], speakers=speakers):
            scenes.append(h["scene"])
    for line, shot, scene in zip(lines, found, scenes, strict=True):
        tv.require(scene in drama.leading_source_scenes(shot["source"]),
                   f"{shot['id']} 台词起音所属场次应包含 {scene}，跨场声请在来源中并列标明")
        line["shot"] = shot["id"]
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


def outline(root):
    """Return an empty timing sheet after parsing the visual settings and shots."""
    root = Path(root)
    settings = dict(_settings(_read(root, f"{EPISODE}/视觉设定.md")))
    shots, _ = _shots(_read(root, f"{EPISODE}/分镜.md"), settings)
    return directing.outline(shots)


def check(root, *, script_source=None, frames=None):
    """Check one episode and return its 24 fps editorial report without any writes.

    If supplied, script_source is a task-relative script, never the novel prose.
    Without it the working script is the authority for dialogue.
    """
    root = Path(root).resolve()
    data = {"script_source": script_source or f"{EPISODE}/剧本.md"}
    if frames is not None:
        tv.require(type(frames) is int and frames > 0, "目标总格数必须是正整数")
        data["frames"] = frames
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
    speech = _speech(root, data, texts["剧本.md"], shots, result.warnings, settings)
    sources = {}
    for name, content in texts.items():
        key = "board" if name == "分镜.md" else name
        sources[key] = dict(file=f"{EPISODE}/{name}", signature=tv.signature(content))
    report = dict(through="storyboard", entry="script", fps=tv.FPS, frames=frames, shots=shots,
                  assets=assets, speech=speech, sources=sources, warnings=result.warnings)

    report["directing"] = directing.read(root, shots)
    sources["directing"] = dict(file=directing.FILE, signature=tv.signature(report["directing"]))
    return report


def notes(report):
    """Human-readable direction sheet."""
    return directing.notes(report["directing"])


def critic(report, root):
    """Prepare the pinned four-axis evaluation prompt for a human or Codex reviewer."""
    root = Path(root)
    texts = {name: _read(root, f"{EPISODE}/{name}") for name in DOCS}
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


def review(folder):
    """Check explicit review evidence. Scores do not imply an approval decision."""
    folder = Path(folder)
    review = _read(folder, "审查.md")
    decisions = re.findall(r"(?m)^- 结论：[ \t]*(.*)$", review)
    tv.require(len(decisions) == 1 and decisions[0].strip() in ("APPROVE", "APPROVE_WITH_NOTES")
               and re.search(r"(?m)^- 复核方式：[ \t]*(独立审稿|自检)[ \t]*$", review),
               "请按 short-drama-review 完成本版分镜审查，待修稿不进入制图")
    critic = tv.READ(tv.asset(folder, "critic.json"))
    tv.require(isinstance(critic.get("Reasoning"), dict), "缺少四维评审依据")
    for key in RUBRIC:
        score = critic.get(key)
        tv.require(type(score) in (int, float) and 0 <= score <= 5, f"缺少四维评审分数 {key}")
        reason = critic["Reasoning"].get(key)
        tv.require(isinstance(reason, str) and reason.strip(), f"缺少评审依据 {key}")
    return dict(decision=decisions[0].strip(), critic=critic)
