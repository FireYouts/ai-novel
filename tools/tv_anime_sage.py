"""Read Codex director rules, register decisions, or explicitly run legacy local SAGE."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

if __package__:
    from . import novel_tasks, tv_anime_sage_runtime as rt
else:
    import novel_tasks
    import tv_anime_sage_runtime as rt

WORKING = "drafts/剧集/EP001/剧本.md"
VENDOR = rt.ROOT / "tools/vendor/tv_storyboard"
STAGING = {
    "directing-reaction-over-action", "shot-still-vs-motion-decision",
    "shot-design-sightline-cut", "dialogue-closeup-timing", "msv3-body-performance",
    "shot-design-continuity-composition", "shot-design-axis-of-action",
    "shot-design-dialogue-staging", "shot-design-angle-context", "dialogue-delayed-reveal",
    "directing-contrast-emphasis", "sound-design-less-is-more", "sound-design-sync-illusion",
    "directing-activity-vs-action", "dialogue-gaze-mapping", "cinematography-master-scene",
}
RUBRIC = """以参考分镜为依据，按 SAGE 的五个维度逐项评估。每项 0–20 分，总分为五项之和。
分镜节奏看叙事节拍与信息先后，画面描述看动作、反应和台词，景别看主体与细节，
拍摄角度看视点与方位，运镜看动机与落点。引用具体的候选镜号和对应参考证据。
明显损害叙事为低分，部分达到为中分，近似实现相同意图为高分。镜数相同本身不加分。
"""


def read(path):
    return path.read_text(encoding="utf-8-sig")


def write(path, text):
    path.write_text(text, encoding="utf-8")


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load(path):
    return json.loads(read(path))


def save(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def local(root, name):
    relative = Path(name)
    if relative.anchor or not relative.name or ".." in relative.parts:
        raise ValueError("文件须在同一任务内")
    return novel_tasks.local_path(root, root / relative)


def next_run(root):
    base = local(root, "drafts/sage")
    base.mkdir(parents=True, exist_ok=True)
    for number in range(1, 10000):
        path = base / f"v{number:03d}"
        try:
            path.mkdir()
            return path
        except FileExistsError:
            continue
    raise ValueError("版本数量超限")


def vocabulary():
    anime = read(VENDOR / "anime/SKILL.md")
    camera = read(VENDOR / "camera/cheat-sheets.md")
    tips = anime.split("### Cutting rhythm and shot types\n", 1)[1].split("### Motion direction", 1)[0]
    rows = [line for line in camera.splitlines() if line.startswith((
        "| Calm,", "| Interview,", "| Two-person dialogue", "| Establishing place", "| Product or object"))]
    return """日式 TV 动画。用中文，完整保留本组剧情、画外音、视线、方位及动作顺序。
画面内容写明谁在动、什么保持不动。动作用最少的必要作画，优先固定镜头，
需要传递新信息才切换或移动。保持人物重心和接触关系。按原段落先后安排动作，
禁止把后段道具、动作或音效提前或重复。标有 [OS] 的发声者在画外，镜头留给听者，
发声者按剧本后续动作才入画。物件交接写清接触前、同时持有、松开后的状态与持有者。
以下英文仅为备选做法。
""" + tips + "\n" + "\n".join(rows) + """
每一组都要画，shots 至少一镜，无声片段照样拆镜。无台词用空字符串。
有对白时 character 只填原剧本说话人（包括画外人），dialogue 和 dialogue_zh 逐字填写原台词。
只在 adopted_rules 中填写适用的规则 id 和原因。未采纳规则也必须给出完整镜头。
"""


def dialogue(script):
    if __package__:
        from .tv_anime_storyboard import _dialogue
    else:
        from tv_anime_storyboard import _dialogue
    return list(_dialogue(script))


def script_vocabulary(script):
    cues = dialogue(script)
    if not cues:
        return vocabulary()
    return vocabulary() + "\n本组出现以下原话时按剧本登记，该组没有的台词不可添加。\n" + "\n".join(
        json.dumps(dict(character=c["speaker"], dialogue_zh=c["text"], tag=c["tag"]), ensure_ascii=False)
        for c in cues) + "\n"


def director_skills(full=False):
    """Expose the existing scene triggers, execution steps and exclusions as SAGE inputs."""
    import yaml
    base = rt.RT / "directorskills"
    packages, index = [], []
    for i, file in enumerate(sorted((base / "output/books").glob("*/*/SKILL.md")), 1):
        text = read(file)
        head = yaml.safe_load(text.split("---", 2)[1])
        if not full and head["name"] not in STAGING:
            continue
        title = re.search(r"^# (.+)", text, re.M)
        label = title[1].strip() if title else head["name"]
        description = head["description"].strip()
        def section(key):
            return re.search(r"(?ms)^## " + key + r" [^\n]*\n(.+?)(?=^## |\Z)", text)[1].strip()
        rule = dict(id=f"D{i:03d}", condition=section("A2").split("### 语言信号")[0].strip(),
                    practice=section("E"), boundary=section("B").split("### 作者")[0].strip())
        sid = len(packages) + 1
        packages.append(dict(scenario_id=sid, label=label, description=description, rules=[rule]))
        index.append(dict(scenario_id=sid, label=label, rule=rule["id"], name=head["name"],
                          path=file.relative_to(base).as_posix(), sha256=digest(text)))
    if not packages:
        raise ValueError("导演条目为空")
    return packages, index


def consult(ids):
    repo = "geegl/directorskills"
    rt.checkout(repo, rt.PINS[repo])
    files = sorted((rt.RT / "directorskills/output/books").glob("*/*/SKILL.md"))
    for code in ids:
        if not re.fullmatch(r"D\d{3}", code) or not 1 <= int(code[1:]) <= len(files):
            raise ValueError(f"未知导演条目 {code}")
        path = files[int(code[1:]) - 1]
        text = read(path)
        print(code, path)
        for section in ("A2", "E", "B"):
            print(re.search(r"(?ms)^## " + section + r" [^\n]*\n(.+?)(?=^## |\Z)", text)[0].strip())


def infer(dest, paths, meta, top_k, full, script):
    from sage_pipeline.inference import run_inference
    with tempfile.TemporaryDirectory(dir=rt.RT) as tmp:
        if len(paths) == 1:
            folder = Path(tmp)
            packages, index = director_skills(full)
            save(folder / "scenarios.json", packages)
            meta["library"] = "geegl/directorskills"
        else:
            folder = paths[1].parent
            packages = load(paths[1])
            index = [dict(scenario_id=p["scenario_id"], label=p["label"],
                          rules=[r["id"] for r in p["rules"]]) for p in packages]
            meta["library"] = "SAGE"
        save(dest / "index.json", index)
        if top_k < 1 or not packages:
            raise ValueError("需要非空情景包且 top-k 至少为 1")
        with rt.config() as cfg:
            run_inference(cfg, paths[0], dest / "vocabulary.md", folder, dest / "native",
                          top_k=min(top_k, len(packages)))
    advice, problems = report(dest / "native", script, index)
    meta.update(sha256=digest(advice), problems=problems)
    write(dest / "导演建议.md", advice)
    if problems:
        print("需复核，禁止选用", problems)


def report(native, script, index):
    groups = load(native / "groups.json")
    routing = load(native / "routing.json")["routing"]
    outputs = load(native / "attribution.json")
    names = {i["scenario_id"]: " ".join(filter(None, [i.get("rule"), i["label"]])) for i in index}
    problems, lines, actual, speakers = [], [], [], []
    def normalize(text):
        return re.sub(r"[\s*#]", "", re.sub(r"(?m)^#+ .*$", "", text))
    if normalize(script) != normalize("\n".join(g["script_content"] for g in groups)):
        problems.append("分组正文与原剧本不一致，核对漏段、增写或次序")
    for group, result in zip(groups, outputs, strict=True):
        gid = group["group_id"]
        if gid != result["group_id"] or not result["shots"]:
            problems.append(f"第 {gid} 组镜头为空或错位")
        labels = "、".join(f"{sid} {names[sid]}" for sid in routing[str(gid)])
        lines.extend([f"## 第 {gid} 组 · {group['summary']}", "", "检索到" + labels, "",
                      "原文分组", "", *(("> " + s).rstrip() for s in group["script_content"].splitlines()), ""])
        for shot in result["shots"]:
            spoken = str(shot.get("dialogue_zh") or shot.get("dialogue") or "").strip()
            if spoken and spoken not in {"无", "无台词", "—", "N/A"}:
                actual.append(re.sub(r"^(?:\[(?:OS|VO)\]\s*)?[^：:\n]{1,20}[：:]\s*", "", spoken))
                speakers.append(str(shot["character"]).strip())
            if not all(shot.get(k) for k in ("shot_size", "camera_angle", "visual", "camera_movement")):
                problems.append(f"第 {shot['shot_id']} 镜缺少画面或机位信息")
            lines.extend([f"**{shot['shot_id']}　{shot['shot_size']} · {shot['camera_angle']} · "
                          f"{shot['camera_movement']}**　{shot['visual']}", ""])
            if spoken:
                lines.extend([f"声音　{shot['character']}　{spoken}", ""])
        lines.extend(["模型自报采纳的规则", ""])
        for rule in result["adopted_rules"]:
            lines.append(f"- {rule['rule_id']}　{rule.get('reason', '')}")
        if not result["adopted_rules"]:
            lines.append("- 未采纳")
        lines.append("")
    cues = dialogue(script)
    if [cue["text"] for cue in cues] != actual:
        problems.append("可识别的台词原词、顺序或次数不一致")
    elif [cue["speaker"] for cue in cues] != speakers:
        problems.append("台词对应的说话人不一致")
    note = "，".join(problems) if problems else "已核对分组正文和可识别的台词文本。"
    title = ["# SAGE 导演建议 · 待审", "", note, "",
             "逐组对照原剧本，复核动作、画内外、说话人、视线、停顿与接触。选用仅作为参考。", "",
             "原版本目录保留 `native/storyboard.csv`、`index.json` 和 `native/attribution.json`。", ""]
    return "\n".join(title + lines), problems


def selection(root, selected=None):
    target = local(root, "drafts/sage/selected.json")
    if target.is_file():
        previous = target.read_bytes()
        archive = local(root, f"drafts/sage/选择记录/{hashlib.sha256(previous).hexdigest()}.json")
        archive.parent.mkdir(exist_ok=True)
        if not archive.exists():
            archive.write_bytes(previous)
    if selected is None:
        target.unlink(missing_ok=True)
        return
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        replacement = Path(tmp) / "selected.json"
        save(replacement, selected)
        os.replace(replacement, target)


def select_run(root, name):
    if not re.fullmatch(r"v\d{3,4}", name):
        raise ValueError("需要形如 v001 的版本")
    folder = "drafts/sage/" + name
    meta = load(local(root, folder + "/source.json"))
    if meta.get("mode") != "infer" or not meta.get("complete") or meta.get("problems") != []:
        raise ValueError("仅能引用已完成且通过正文检查的推理结果")
    if (digest(read(local(root, WORKING))) != meta["script_sha256"]
            or digest(read(local(root, folder + "/导演建议.md"))) != meta["sha256"]):
        raise ValueError("剧本或建议已变化，需重新推理")
    if meta.get("author") == "Codex":
        saved = local(root, folder + "/decisions.json")
        if digest(read(saved)) != meta.get("decisions_sha256") or digest(read(CATALOG)) != meta.get("catalog_sha256"):
            raise ValueError("规则库或取舍记录已变，请重新核对并登记")
        if codex_advice(read(local(root, WORKING)), load(saved), catalog()) != read(local(root, folder + "/导演建议.md")):
            raise ValueError("导演建议与取舍记录不一致")
    selected = dict(schema="sage-selection/1", folder=folder,
                    script_sha256=meta["script_sha256"], sha256=meta["sha256"])
    selection(root, selected)
    print("仅登记导演参考，不会改写分镜或批准生产。")



def run(root, args):
    inputs = [*args.rules] if args.mode == "cluster" else [args.script]
    if args.mode == "evolve":
        inputs.append(args.reference)
    if args.mode == "infer" and args.scenarios:
        inputs.append(args.scenarios + "/scenarios.json")
    paths = [local(root, name) for name in inputs]
    if args.mode == "infer" and args.beats:
        annotated = local(root, args.beats)
        if re.sub(r"(?m)^### 节拍 [^\n]+\n\n", "", read(annotated)) != read(paths[0]):
            raise ValueError("分段稿只能在剧本段落前加“### 节拍 名称”和一个空行，保留原文")
        paths.insert(1, annotated)
    hashes = {f.relative_to(root).as_posix(): digest(read(f)) for f in paths}
    if not paths or any(not read(p).strip() for p in paths):
        raise ValueError("输入不能为空")
    dest = next_run(root)
    print("SAGE", args.mode, dest.relative_to(root), flush=True)
    meta = dict(mode=args.mode, inputs=hashes, pins=rt.PINS, model=rt.CHAT.name)
    if args.mode != "cluster":
        meta["script_sha256"] = digest(read(paths[0]))
        write(dest / "vocabulary.md", script_vocabulary(read(paths[0])) if args.mode == "infer" else vocabulary())
    save(dest / "source.json", meta)
    out = dest / "native"
    try:
        if args.mode == "evolve":
            from sage_pipeline.evolution import run_episode_evolution
            write(dest / "rubric.md", RUBRIC)
            with rt.config() as cfg:
                run_episode_evolution(cfg, args.episode, paths[0], paths[1], dest / "vocabulary.md",
                                      dest / "rubric.md", out, rounds=args.rounds)
        elif args.mode == "cluster":
            from sage_pipeline.clustering import cluster_rule_corpus
            with rt.config(clustering=True, small=args.small) as cfg:
                cluster_rule_corpus(cfg, paths, out)
        else:
            infer(dest, paths[1:] if args.beats else paths, meta, args.top_k, args.full, read(paths[0]))
        if any(digest(read(f)) != hashes[f.relative_to(root).as_posix()] for f in paths):
            raise ValueError("运行期间输入变化，请重新推理")
        meta["complete"] = True
        save(dest / "source.json", meta)
        print("已保存", dest)
    except Exception as exc:
        write(dest / "失败.txt", f"{type(exc).__name__}: {exc}\n")
        raise


# The reference records are immutable inputs. No language model is started by
# the Codex path. An episode without independent rehearsal remains a candidate.
CATALOG = rt.ROOT / "任务/jp-tv-anime/t-20261219-144437-f2c3a52b/results/library/rules.json"


def catalog(query=None, path=None, *, iterated=False):
    entries = load(path or CATALOG)
    index = {r["id"]: r for r in entries}
    if not entries or len(index) != len(entries):
        raise ValueError("规则目录为空或有重复 ID")
    if query is not None:
        for rule in entries:
            if iterated and not rule["cycles"]:
                continue
            fields = ("id", "condition", "practice", "dimension_name", "exclude", "evidence")
            searchable = " ".join(rule[k] for k in fields).casefold()
            if not query or any(token.casefold() in searchable for token in query):
                stage = "三集试拆" if rule["cycles"] else "初提复核，待试拆"
                print(f"{rule['id']}　{stage}　{rule['condition']}　{rule['practice']}　边界　{rule['exclude']}")
                print(f"  剧本 {rule['script']}　导演镜 {rule['director']}　{rule['evidence']}")
    return index


def codex_advice(text, decision, rules):
    """Verify ordered coverage and display the director's own choices with evidence."""
    script = text.splitlines()
    if not text.strip() or not isinstance(decision, dict) or decision.get("script_sha256") != digest(text):
        raise ValueError("工作剧本为空或与复核记录不符")
    groups = decision.get("groups")
    if not isinstance(groups, list) or not groups:
        raise ValueError("需要逐组复核")
    out = ["# Codex 导演取舍", "", "只作分镜参考。原文位置按工作剧本行号，首尾都计入。", ""]
    cursor = 1
    for pos, group in enumerate(groups, 1):
        if not isinstance(group, dict):
            raise ValueError("每组须提供原文范围与取舍")
        span = group.get("lines")
        if (not isinstance(span, list) or len(span) != 2 or any(type(x) is not int for x in span)
                or span[0] != cursor or span[1] < cursor or span[1] > len(script)
                or not any(line.strip() for line in script[cursor-1:span[1]])):
            raise ValueError(f"第 {pos} 组行号缺漏、重复或为空")
        cursor = span[1] + 1
        out.extend([f"## {pos} · 原稿第 {span[0]}–{span[1]} 行", ""])
        for key, name in (("event", "原事"), ("staging", "演出"), ("check", "复查")):
            value = group.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"第 {pos} 组缺少{name}")
            out.extend([f"**{name}**　{value.strip()}", ""])
        seen = set()
        for key, name in (("use", "借用"), ("reject", "舍弃")):
            choices = group.get(key, {})
            if not isinstance(choices, dict):
                raise ValueError(f"第 {pos} 组 {key} 需用规则 ID 对应理由")
            for rid, reason in choices.items():
                if rid not in rules or rid in seen or not isinstance(reason, str) or not reason.strip():
                    raise ValueError(f"第 {pos} 组的 {rid} 不存在、互相矛盾或未解释理由")
                seen.add(rid)
                r = rules[rid]
                stage = "首提待验" if not r["cycles"] else "三集迭代库"
                out.extend([f"- {name} {rid}（{stage}）　{reason.strip()}",
                            f"  - 适用　{r['condition']}。{r['practice']}",
                            f"  - 边界　{r['exclude']}",
                            f"  - 依据　{r['episode']} 原行 {r['script']}，导演镜 {r['director']}。{r['evidence']}"])
        if not seen:
            out.append("本组直接依剧本排镜，未引用规则。")
        out.append("")
    if cursor != len(script) + 1:
        raise ValueError("原文末尾没有复核")
    return "\n".join(out).rstrip() + "\n"


def record_codex(root, name):
    source = local(root, name)
    script = read(local(root, WORKING))
    decision = load(source)
    text = codex_advice(script, decision, catalog())
    dest = next_run(root)
    save(dest / "decisions.json", decision)
    write(dest / "导演建议.md", text)
    save(dest / "source.json", dict(mode="infer", author="Codex", complete=True, problems=[],
                                    script_sha256=digest(script), sha256=digest(text),
                                    decisions_sha256=digest(read(dest / "decisions.json")),
                                    catalog_sha256=digest(read(CATALOG))))
    print(dest.relative_to(root), "已保存，采用前仍需对照工作剧本。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("setup").add_argument("--embedding", action="store_true")
    modes.add_parser("doctor")
    library = modes.add_parser("library", help="列出 Codex 规则与出处，不启动模型")
    library.add_argument("terms", nargs="*")
    library.add_argument("--iterated", action="store_true", help="只查参加三集十轮试拆的规则")
    modes.add_parser("lines", help="列出工作剧本物理行和摘要").add_argument("task")
    codex = modes.add_parser("record", help="登记 Codex 逐组导演取舍，不启动模型")
    codex.add_argument("task")
    codex.add_argument("--file", default="drafts/sage/decisions.json")
    modes.add_parser("consult").add_argument("codes", nargs="+", help="直接读本地教学条目，如 D031")
    for mode in ("infer", "evolve", "cluster", "select", "withdraw"):
        sub = modes.add_parser(mode)
        sub.add_argument("task")
        if mode == "infer":
            sub.add_argument("--script", default=WORKING)
            sub.add_argument("--beats", help="可选，只添加节拍标题的剧本副本")
            sub.add_argument("--top-k", type=int, default=3)
            pool = sub.add_mutually_exclusive_group()
            pool.add_argument("--scenarios", help="任务内含 scenarios.json 的目录")
            pool.add_argument("--full", action="store_true", help="检索全部导演条目，含灯光等非分镜条目")
        if mode == "evolve":
            sub.add_argument("--script", required=True)
            sub.add_argument("--reference", required=True)
            sub.add_argument("--rounds", type=int, choices=range(1, 11), default=2)
            sub.add_argument("--episode", required=True)
        if mode == "cluster":
            sub.add_argument("--rules", nargs="+", required=True)
            sub.add_argument("--small", action="store_true")
        if mode == "select":
            sub.add_argument("--run", required=True)
    args = parser.parse_args()
    if args.mode == "library":
        catalog(args.terms, iterated=args.iterated)
        return
    if args.mode == "setup":
        return rt.setup(args.embedding)
    if args.mode == "doctor":
        return rt.prepare(args.mode)
    if args.mode == "consult":
        return consult(args.codes)
    if not re.fullmatch(r"t-\d{8}-\d{6}-[a-f0-9]{8}", args.task):
        raise ValueError("需要日式 TV 动画任务 ID")
    root = local(rt.ROOT / "任务/jp-tv-anime", args.task)
    task = load(local(root, "task.json"))
    if task.get("id") != args.task or task.get("scene_id") != "jp-tv-anime":
        raise ValueError("任务 ID 不一致")
    if args.mode == "lines":
        script = read(local(root, WORKING))
        print("script_sha256", digest(script))
        for i, line in enumerate(script.splitlines(), 1):
            print(i, line)
        return
    if args.mode == "record":
        return record_codex(root, args.file)
    if args.mode == "withdraw":
        return selection(root)
    if args.mode == "select":
        return select_run(root, args.run)
    rt.prepare(args.mode)
    run(root, args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        sys.exit(f"SAGE: {exc}")
