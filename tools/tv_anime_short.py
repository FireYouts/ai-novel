"""Use the project's short-fiction workflow inside one new animation task."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

if __package__:
    from . import tv_anime as tv, tv_anime_story as story
else:
    import tv_anime as tv
    import tv_anime_story as story

SKILL = "story-short-write"
PROJECT = Path(__file__).resolve().parents[1]
PACKAGE = PROJECT / ".agents/skills" / SKILL
FOLDER = "drafts/short"
CANON = "原作核对.json"
REVIEW = "人物复核.json"
DESIGN = "写前检查.json"
PREFLIGHT = "预审.json"
READING = "试读.json"
QUESTIONS = {
    "story": "你觉得这个故事讲了什么？",
    "character": "主角是个什么样的人？",
    "motive": "主角为什么要做这些事？",
    "confusion": "哪个地方让你觉得莫名其妙？",
    "dialogue": "哪句话不像这个人当时会说的话？",
    "forced": "哪里让你感觉作者刻意安排了笑点或感动？",
    "favorite": "读完最喜欢哪个瞬间？",
}
BODY = "正文.md"
PLAN = "drafts/production.json"
KINDS = ("original", "fanwork")


def needs_reader(root):
    config = tv.planning().production_options(root).get("short_write", {})
    # V3.11 snapshots have no such flag. Preserve their original signatures.
    if "reader_review" not in config:
        return False
    tv.require(config["reader_review"] is True, "请核对任务快照中的 reader_review")
    return True


def guidance(root, data):
    prefix = "按 story-short-write 执行。"
    kind = data.get("story_kind")
    if kind not in KINDS:
        return prefix + "先在 production.json 指定 story_kind 为 original 或 fanwork。"
    if kind == "fanwork" and not file(root, CANON).is_file():
        return prefix + "先查原作和相关剧情，按人物整理原作核对.json，运行 research。"
    independent = needs_reader(root)
    if independent and not file(root, PREFLIGHT).is_file():
        return prefix + "比较人物在场景里会做的选择，记录预审.json，再写设定和大纲。"
    if not file(root, DESIGN).is_file():
        return prefix + "确定情绪，写设定.md 和小节大纲.md，执行 design。"
    if independent:
        if not file(root, READING).is_file():
            return prefix + "写出正文并填好 story，执行 reader，只给独立读者正文与七问，精修复检后记录本稿试读.json。"
        try:
            _, _, novel, version = manuscript(root, data)
            check_reading(root, version, novel["text"])
        except (ValueError, TypeError, LookupError, OSError) as exc:
            return prefix + str(exc)
    if kind == "fanwork" and not file(root, REVIEW).is_file():
        return prefix + ("" if independent else "按大纲写作并精修，") + "执行 review 后逐人对照原作，填写人物复核.json。"
    return prefix + "核对正文和制作资料，执行 tv_anime_short.py finish 任务ID。"


def file(root, name):
    return tv.asset(root, f"{FOLDER}/{name}")


def read(root, name):
    path = file(root, name)
    tv.require(path.is_file(), f"缺少 {FOLDER}/{name}")
    if name.endswith(".json"):
        return tv.READ(path)
    text = path.read_text(encoding="utf-8-sig")
    tv.require(text.strip(), f"{name} 为空")
    return text


def check_sources(row, sources, label):
    refs = row.get("sources")
    tv.require(isinstance(refs, list) and refs and all(
        isinstance(key, str) and key in sources for key in refs), f"{label} 需要可回查的来源编号")
    tv.require(any(sources[key]["kind"] != "secondary" for key in refs),
               f"{label} 只有二手资料，请回查原作或作者提供的原始材料")


def research(root, data):
    """Check references and coverage. Deciding what a source supports is editorial work."""
    kind = data.get("story_kind")
    tv.require(kind in KINDS, "请按委托明确 story_kind（original 原创 / fanwork 二创）")
    if kind == "original":
        tv.require(not file(root, CANON).exists(), "已有原作核对资料，请核对原创或二创分类")
        return None
    canon = read(root, CANON)
    tv.described(canon, "work timeline plot invention", "原作核对")
    tv.require(canon.get("unresolved") == [], "仍有未核实的原作设定或剧情，请先查明或避开")
    sources = canon.get("sources")
    tv.require(isinstance(sources, dict) and sources, "二创缺少原作来源")
    for key, src in sources.items():
        tv.described(src, "kind title locator fact", f"来源 {key}")
        tv.require(key.strip() and src["kind"] in ("canon", "official", "author", "secondary"),
                   f"来源 {key} 需要编号和来源类型")
    check_sources({"sources": canon.get("plot_sources")}, sources, "剧情时间点")
    cast = canon.get("characters")
    tv.require(isinstance(cast, dict) and cast, "二创需要逐人核对原作")
    for name, profile in cast.items():
        tv.require(name.strip() and name == name.strip(), "请使用明确的角色名")
        tv.described(profile, "motivation voice relationship knowledge limits", name)
        check_sources(profile, sources, name)
    return canon


def run(script, *args):
    """Use fixed project executables. Never execute a command from a task file."""
    path = PACKAGE / "scripts" / (script + ".js")
    tv.require(path.is_file(), f"缺少 {path}")
    try:
        proc = subprocess.run(["node", str(path), *map(str, args)], capture_output=True,
                              encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"无法运行 {script}，请检查 Node.js 和本机技能：{exc}") from exc
    if proc.returncode:
        detail = proc.stderr or proc.stdout
        if "--json" in args and proc.stdout:
            report = json.loads(proc.stdout)
            detail = "；".join(row["evidence"] for row in report.get("failures", [])) or detail
        raise ValueError(f"{script} 未通过：{detail.strip()}")
    if "--json" not in args:
        return proc.stdout.strip()
    result = json.loads(proc.stdout)
    tv.require(result.get("ok") is True, f"{script} 没有返回有效的验收结果")
    return result


def preflight(root):
    plan = read(root, PREFLIGHT)
    tv.described(plan, "intent choice reason trigger action response consequence risk", "创意预审")
    tv.require(plan.get("unresolved") == [], "预审仍有疑点，请先核实动机与因果")
    if "fixed_by_author" in plan:
        tv.described(plan, "fixed_by_author", "作者指定情节")
    else:
        options = plan.get("options")
        tv.require(isinstance(options, list) and all(isinstance(x, str) and x.strip() for x in options)
                   and len({x.strip() for x in options}) >= 2 and plan["choice"] in options,
                   "预审须比较不同构思并从中选定一项，作者已定情节时记明 fixed_by_author")
    return plan


def design_key(root, data, canon):
    # Hash decoded text to keep the same revision after a Git LF/CRLF checkout.
    settings = read(root, "设定.md")
    if canon:
        for name in canon["characters"]:
            tv.require(name in settings, f"设定.md 缺少{name}的人物约束")
    source = None
    if "source" in data:
        path = tv.asset(root, data["source"])
        tv.require(path.is_file() and path.stat().st_size, "来源文件为空或不存在")
        digest = (tv.signature(path.read_text(encoding="utf-8-sig"))
                  if path.suffix.lower() in (".txt", ".md", ".json") else tv.digest(path))
        source = [data["source"], digest]
    inputs = [data["story_kind"], source, canon, settings, read(root, "小节大纲.md")]
    if needs_reader(root):
        inputs.append(preflight(root))
    return tv.signature(inputs)


def delivery(root, contract, *, before=False):
    return run("check-delivery-contract", "--json", "--min-chars", contract["min_chars"],
               "--max-chars", contract["max_chars"], "--sections", contract["sections"],
               *(["--check-contract"] if before else []), tv.asset(root, FOLDER))


def design(root, data):
    flow = tv.READ(PROJECT / "scenarios/short-write/workflow.json")
    tv.require(SKILL in flow["skills"] and (PACKAGE / "SKILL.md").is_file(),
               "请核对 short-write 工作流与项目内 story-short-write 技能")
    key = design_key(root, data, research(root, data))
    contract = run("check-phase2-contract", "--animation", "--json", tv.asset(root, FOLDER))["contract"]
    delivery(root, contract, before=True)
    result = dict(skill=SKILL, design=key, contract=contract)
    tv.WRITE(file(root, DESIGN), result)
    return result


def manuscript(root, data):
    canon = research(root, data)
    key = design_key(root, data, canon)
    before = read(root, DESIGN)
    tv.require(before.get("design") == key and before.get("skill") == SKILL,
               "构思或原作资料有变，请重新执行 design 并复核正文")
    body = read(root, BODY)
    fields = data.get("story", {})
    tv.require(isinstance(fields, dict), "请在 production.json 填写 story 的情绪与人物")
    novel = dict(fields, mode="novel", text=body)
    summary = story.check_story(novel)
    if canon:
        tv.require(set(summary["cast"]) == set(canon["characters"]),
                   "制作名单与原作核对名单不一致，请逐人核对")
    return canon, before, novel, tv.signature([before, novel])


def reader(root, data):
    tv.require(needs_reader(root), "此任务快照未启用独立试读")
    _, _, novel, version = manuscript(root, data)
    # The caller retains version. Do not pass production notes or intent to the reader.
    return dict(version=version, packet=dict(body=novel["text"], questions=QUESTIONS))


def check_reading(root, version, body):
    report = read(root, READING)
    tv.described(report, "version reader excerpt comparison causality voice revision", "试读复盘")
    tv.require(report["version"] == version, "试读未对应当前稿件，请执行 reader 并重新独立试读")
    tv.require(report["reader"] in ("independent_ai", "human"), "请记录独立 AI 或真人试读，自读不能代替")
    tv.described(report.get("answers"), " ".join(QUESTIONS), "七问反馈")
    tv.require(report["excerpt"] in body, "试读摘录与正文不符")
    tv.require(report.get("verdict") == "pass" and report.get("unresolved") == [],
               "试读仍有疑点，请对照正文处理，改稿后重新试读")
    return tv.signature(report)


def evidence(root, data):
    canon, before, novel, version = manuscript(root, data)
    proof = dict(**before, version=version, kind=data["story_kind"])
    if needs_reader(root):
        proof["reading"] = check_reading(root, version, novel["text"])
    if canon:
        review = read(root, REVIEW)
        tv.require(review.get("version") == version, "人物复核未对应当前稿件，请先执行 review 再重读")
        tv.described(review, "plot", "剧情衔接复核")
        tv.require(review.get("unresolved") == [], "仍有 OOC 或剧情疑点，需修订再复核")
        rows = review.get("characters")
        tv.require(isinstance(rows, dict) and set(rows) == set(canon["characters"]),
                   "人物复核需要覆盖本片每个角色")
        for name, row in rows.items():
            tv.described(row, "excerpt reason", f"{name}复核")
            tv.require(row.get("verdict") == "pass" and row["excerpt"] in novel["text"],
                       f"{name} 尚未通过或摘录与正文不符")
            check_sources(row, canon["sources"], name)
            assigned = canon["characters"][name]["sources"]
            tv.require(any(key in assigned and canon["sources"][key]["kind"] != "secondary"
                           for key in row["sources"]), f"{name} 的复核须引用该人物的一手依据")
        proof["review"] = tv.signature(review)
    return novel, proof


def finish(root, data):
    novel, proof = evidence(root, data)
    folder, body = tv.asset(root, FOLDER), file(root, BODY)
    contract = run("check-phase2-contract", "--animation", "--json", folder)["contract"]
    tv.require(contract == proof["contract"], "交付参数与写前检查不一致，请重查设计")
    notes = [
        run("check-ai-patterns", "--check", "--fail-on=blocking", body),
        run("check-outline-copy", "--outline", file(root, "小节大纲.md"), body),
        run("normalize-punctuation", "--check", body),
        run("check-degeneration", "--check", "--fail-on=blocking", body),
    ]
    delivery(root, contract)
    tv.require(evidence(root, data) == (novel, proof), "检查期间底稿有变，请重查")
    tv.WRITE(tv.asset(root, PLAN), dict(data, story=novel, short_write=proof))
    return dict(short_write=proof, notes=[note for note in notes if note],
                next="回读后执行 tv_anime_plan.py sheet 任务ID --through story，登记本版正文")


def validate(root, data):
    novel, proof = evidence(root, data)
    tv.require(data.get("story") == novel and data.get("short_write") == proof,
               "短篇原稿或复核资料与制作记录不一致，请复核并执行 finish")
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("research", "design", "reader", "review", "finish"))
    parser.add_argument("task")
    args = parser.parse_args()
    root = tv.project(args.task)
    with tv.tasks.edit_lock(root):
        data = tv.READ(tv.asset(root, PLAN))
        tv.require(data["entry"] == "idea" and tv.planning().uses_short_skill(root),
                   "仅供启用项目短篇技能的动画新作使用")
        if args.action == "research":
            canon = research(root, data)
            result = dict(kind=data["story_kind"], characters=list(canon["characters"]) if canon else [])
        elif args.action == "reader":
            result = reader(root, data)
        elif args.action == "review":
            canon, _, novel, version = manuscript(root, data)
            if needs_reader(root):
                check_reading(root, version, novel["text"])
            result = dict(version=version, review=REVIEW if canon else None,
                          note="只标识当前稿件。请回读并复核，不自动判定人物是否符合原作。")
        elif args.action == "design":
            result = design(root, data)
        else:
            result = finish(root, data)
    tv.tasks.emit(result)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError, LookupError, TypeError, OSError) as error:
        sys.exit(f"动画短篇：{error}")
