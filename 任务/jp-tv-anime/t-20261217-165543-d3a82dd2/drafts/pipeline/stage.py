"""Run the registered project's native tools. No automatic reviews or approvals."""
from pathlib import Path
import argparse
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parents[2]))

from tools import tv_anime as tv, tv_anime_acting as acting
from tools import tv_anime_animatic as animatic, tv_anime_director as director
import plan
import split

BOARD = ROOT / "drafts/board.json"
ACTING = ROOT / "drafts/acting.json"
REPORT = ROOT / "results/acting.json"


def build():
    timing = tv.asset(ROOT, plan.TIMING)
    board, perf = plan.create(tv.STYLE, tv.READ(timing) if timing.is_file() else None)
    tv.check(board)
    with tv.tasks.edit_lock(ROOT):
        if BOARD.exists() or ACTING.exists():
            old = tv.READ(BOARD)
            original, draft = plan.create(tv.STYLE)
            if old == board and tv.READ(ACTING) == perf:
                return dict(timing=board["timing"], reused=True)
            tv.require(old == original and tv.READ(ACTING) == draft and timing.is_file(),
                       "发现已经修订的板，请保留原版并手动核对变更")
            retained = tv.version(ROOT, "revisions/blocking")
            tv.WRITE(retained/"board.json", old)
            tv.WRITE(retained/"acting.json", draft)
        tv.WRITE(BOARD, board)
        tv.WRITE(ACTING, perf)
    return dict(timing=board["timing"], shots=len(board["shots"]), frames=plan.N, pilot=plan.PILOT)


def audit(board):
    perf = tv.READ(ACTING)
    timed, script = plan.create(tv.STYLE, tv.READ(tv.asset(ROOT, plan.TIMING)))
    tv.require(board["dub"] == timed["dub"] and board["timing"] == timed["timing"]
               and perf["speech"] == script["speech"], "录音和板中对白不符，需复查时间表")
    report = acting.audit(ROOT, board, perf)
    tv.WRITE(REPORT, report)
    return dict(samples=report["dialogue"]["samples"], **{k:len(report[k]) for k in acting.TRACKS})


def binding(board, shots):
    """Do not treat a stale segment receipt as a new mix or new animation."""
    split.split(ROOT, True)  # Verified reuse when this stage has already run.
    for sid, _, _ in plan.ranges():
        tv.require(shots[sid]["source"] == f"inputs/sync/{sid}.mov", f"独立源文件变动 {sid}")
    tv.require(board["mix"]["file"] == plan.MIX and board["mix"]["mode"] == "replace",
               "成片需使用整段配好的声音")


def ids(shots, group):
    if group == "rest":
        return [sid for sid in shots if sid != plan.PILOT]
    if group == "all":
        return list(shots)
    tv.require(group in shots, f"镜号无效 {group}")
    return [group]


def pack(target, v):
    packet = director.pack(ROOT, target, v)
    print(target, v, str(Path(packet["images"]).parent.relative_to(ROOT)), flush=True)


def run(args):
    tv.require(ROOT == tv.project(ROOT.name), "请从当前任务运行")
    op = args.action
    if op == "plan":
        return build()
    board = tv.READ(BOARD)
    shots = tv.check(board)
    if op == "check":
        return dict(frames=board["edit_frames"], pilot=board["pilot"],
                    shots={k:s["frames"] for k,s in shots.items()})
    if op == "audit":
        return audit(board)
    if op == "preview":
        split.split(ROOT, False)
        return animatic.render(ROOT, board)
    if op == "sync":
        return split.split(ROOT, True)
    if op in ("prepare", "shoot", "select"):
        binding(board, shots)
        chosen = ids(shots, args.group)
        if op == "prepare":
            return {sid:tv.prepare(ROOT, board, shots[sid])["source_media"] for sid in chosen}
        if op == "shoot":
            tv.require(args.group != "all", "先独立试拍并实审 S08")
            for sid in chosen:
                result = tv.shoot(ROOT, board, shots[sid])
                pack(sid, Path(result["take"]).name)
            return dict(takes=chosen)
        # selection() verifies the media, the chosen range and a director-signed review.
        picks = [tv.selection(ROOT, board, shots[sid], args.version) for sid in chosen]
        for pick in picks:
            tv.WRITE(tv.asset(ROOT, f"results/{pick['id']}/selected.json"), pick)
        return dict(selected=chosen, version=args.version)
    if op in ("cut", "verify"):
        binding(board, shots)
        tv.require(acting.status_for_board(ROOT, board)["status"] == "current",
                   "板或干声有变，请先运行 audit 并复核")
        if op == "cut":
            result = tv.cut(ROOT, board)
            pack("film", Path(result["candidate"]).parent.name)
            return result
        result = tv.verify(ROOT, board, args.version)
        return dict(film=result["film"], media=result["media"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("plan", "check", "audit", "preview", "sync", "prepare", "shoot", "select", "cut", "verify"):
        sub = commands.add_parser(name)
        if name in ("prepare", "shoot", "select"):
            sub.add_argument("group", help="S08 / rest / 单一镜号，prepare 和 select 也可给 all")
        if name in ("select", "verify"):
            sub.add_argument("version", help="已实审并记录的实际版本号，如 v001")
    print(json.dumps(run(parser.parse_args()), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, LookupError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"坐好，薇斯纳！ {exc}")
