"""《钓一条就走》EP001 续拍。单机串行，不签审片结论，不覆盖已有拍次。
py -3 drafts/takes/produce.py --plan
py -3 drafts/takes/produce.py --run              # 只生成未拍镜，S50 只验证
py -3 drafts/takes/produce.py --post S01 S02     # 只补已有拍次的审片包与试映
"""
import argparse
import contextlib
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime

WORK = Path(__file__).resolve().parents[2]
REPO = WORK.parents[2]
sys.path.insert(0, str(REPO))
from tools import tv_anime as tv, tv_anime_director as director, tv_anime_scan as scan
from tools.novel_tasks import edit_lock

HERE = Path(__file__).resolve().parent
PLAN = HERE / "queue.json"
TRACK = WORK / "revisions" / "takes"
AUDIO = WORK / "inputs/audio/v001/preview.wav"
BASE = dict(mode="FL2VA", sampler="standard", steps=20)
PILOT = "S50"
IDS = [f"S{i:02}" for i in range(1, 83) if i != 50]


def stamp(*parts):
    print(datetime.now().astimezone().isoformat(timespec="seconds"), *parts, flush=True)


def context():
    b = tv.READ(WORK / "drafts/board.json")
    shots = tv.check(b)
    tv.require(list(shots) == sorted(IDS + [PILOT]) and b["pilot"] == PILOT, "检查片名和镜序")
    tv.require(b["fps"] == 24 and b["canvas"] == [1344, 768] and
               b["delivery"]["crop_xywh"] == [0, 100, 1344, 567] and
               b["delivery"]["canvas"] == [1920, 810], "核对制作规格")
    return b, shots


def check_pilot(b, shots):
    chosen = tv.selected(WORK, b, shots[PILOT])
    tv.require(chosen["version"] == "v003" and
               chosen["sha256"] == "bb3b109954530a8c878f8f0b8c494b38a505b0c30221f75fb1a67e653fe11ba9",
               "试拍选片发生变化")
    return chosen


def build():
    b, shots = context()
    plan = dict(task=WORK.name, pilot=check_pilot(b, shots), audio=tv.digest(AUDIO), shots={})
    for sid in IDS:
        s = shots[sid]
        tv.require(tv.shot_profile(s, WORK) == BASE and "correction" not in s, sid)
        a, z = s["use"]
        start, stop = s["edit_span"]
        tv.require(z-a == stop-start, f"{sid} 长度不符")
        plan["shots"][sid] = dict(frames=s["frames"], use=s["use"], edit_span=s["edit_span"],
                                  first=s["first"], guides=s.get("guides", []),
                                  signature=tv.signature(tv.prepare(WORK, b, s)))
    if PLAN.exists():
        tv.require(tv.READ(PLAN) == plan, "旧表未覆盖，请检查变更")
    else:
        tv.WRITE(PLAN, plan)
    stamp(len(IDS), "镜已逐一 prepare，源格合计", sum(row["frames"] for row in plan["shots"].values()))


def screen(sid, take, s, media, audio_sha):
    folder = WORK / "results" / sid / "preview" / take.name
    folder.mkdir(parents=True, exist_ok=True)
    meta = folder / "preview.json"
    out = folder / f"{sid}.mp4"
    a, z = s["use"]
    x, y = s["edit_span"]
    tv.require(z-a == y-x and tv.digest(AUDIO) == audio_sha, "混音或时长变动")
    data = dict(id=sid, version=take.name, fps=24, frames=z-a, use=[a, z], timeline=[x, y],
                source_crop=[0, 100, 1344, 567], preview_audio_samples=[x*2000, y*2000],
                raw_sha256=media["sha256"], audio_sha256=audio_sha)
    if meta.exists():
        tv.require(tv.READ(meta) == dict(**data, sha256=tv.digest(out)), f"{sid} 试映文件已变")
        return
    tv.require(not out.exists(), f"{out} 缺清单，先核查文件")
    tmp = folder / f".screen-{os.getpid()}.mp4"
    filters = (f"[0:v]trim=start_frame={a}:end_frame={z},setpts=PTS-STARTPTS,format=yuv444p,"
               "crop=1344:567:0:100:exact=1,scale=1920:810:flags=lanczos,setsar=1,format=yuv420p[v];"
               f"[1:a]atrim=start_sample={x*2000}:end_sample={y*2000},asetpts=PTS-STARTPTS[a]")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-i", take/"take.mp4",
                    "-i", AUDIO, "-filter_complex", filters, "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-c:a", "aac", "-b:a", "224k",
                    "-movflags", "+faststart", tmp], check=True)
    made = tv.probe(tmp, [1920, 810], z-a)
    tv.require((made["audio_hz"], made["channels"]) == (48000, 2), "混音不符")
    tmp.rename(out)
    tv.WRITE(meta, dict(**data, sha256=made["sha256"]))


def post(sid, take, plan):
    movie, media, record, review, use = director.source(WORK, sid, take.name)
    s = record["shot"]
    render = tv.READ(take / "render.json")
    if render["mode"] == "FL2VA":
        graph = render["graph"]
        n = graph["7"]["inputs"]
        tv.require([n["width"], n["height"], n["length"]] == [1344, 768, s["frames"]] and
                   graph["11"]["inputs"]["steps"] == 20 and graph["11"]["inputs"]["scheduler"] == "simple"
                   and graph["13"]["inputs"]["sampler_name"] == "res_multistep"
                   and render["sampler"] == "standard", "实拍规格不符")
    packet = WORK / "revisions" / "inspect" / sid / take.name
    if not list(packet.glob("v*/director.json")):
        director.pack(WORK, sid, take.name)
    report = TRACK / sid / take.name / "scan.json"
    if not report.exists():
        scan.scan(movie, report, None)
    tv.require(tv.READ(report)["sha256"] == media["sha256"] and use == s["use"], "扫描或区间不符")
    screen(sid, take, s, media, plan["audio"])
    gallery = HERE / "gallery.py"
    if gallery.is_file():
        subprocess.run([sys.executable, "-X", "utf8", gallery], cwd=REPO, check=True)
    stamp(sid, take.name, "原片、定位、宽幅试映已核对", review["verdict"])


def one(sid, plan, do_render):
    b, shots = context()
    s = shots[sid]
    folder = WORK / "results" / sid
    if (folder/"selected.json").is_file():
        v = tv.selected(WORK, b, s)["version"]
    elif versions := director.versions(WORK, sid):
        v = versions[0]
        tv.require((folder/v/"review.json").is_file(), f"{sid}/{v} 拍次未完整，需核查")
    else:
        tv.require(do_render, f"{sid} 没有原片")
        tv.require(tv.signature(tv.prepare(WORK, b, s)) == plan["shots"][sid]["signature"],
                   f"{sid} 拍前输入已变，未开拍")
        stamp(sid, "H3 开始", s["frames"], "源格")
        log = TRACK / sid / "h3.log"
        log.parent.mkdir(exist_ok=True, parents=True)
        with log.open("a", encoding="utf8") as stream, contextlib.redirect_stderr(stream):
            item = tv.shoot(WORK, b, s)
        v = Path(item["take"]).name
        stamp(sid, v, "已落盘")
    post(sid, folder/v, plan)


def followups(plan, attempted):
    """仅处理本轮有明确父版本、实审意见和手动改法的返拍。"""
    for path in sorted((HERE/"retakes").glob("S*-v*.json")):
        if path.name in attempted:
            continue
        item = tv.READ(path)
        sid, parent = item["sid"], item["parent"]
        tv.require(sid in IDS and path.stem == f"{sid}-{parent}", "返拍单镜号不匹配")
        attempted.add(path.name)
        folder = WORK / "results" / sid
        if (folder/"selected.json").is_file() or director.versions(WORK, sid)[:1] != [parent]:
            continue
        source = folder / parent
        review = tv.READ(source / "review.json")
        tv.require(review["verdict"] == "repair" and review["sha256"] == item["parent_sha256"]
                   and tv.digest(source/"take.mp4") == item["parent_sha256"], "原拍次或意见发生变化")
        if "shots" in item:
            tv.require([r["id"] for r in item["shots"]] == [sid], "引导原画须对应返拍镜")
            subprocess.run([sys.executable, "-X", "utf8", HERE.parent/"keys/bind.py",
                            path, "--apply"], check=True, cwd=REPO)
        b, shots = context()
        if "patch" in item:
            patch = item["patch"]
            tv.require(set(patch) <= {"description", "seed"}, "改动超出返拍范围")
            with edit_lock(WORK):
                tv.require(b == tv.READ(WORK/"drafts/board.json"), "工作板发生变化")
                shots[sid].update(patch)
                tv.prepare(WORK, b, shots[sid])
                tv.check(b)
                tv.WRITE(WORK/"drafts/board.json", b)
        stamp(sid, parent, "返拍", item["change"])
        with edit_lock(WORK):
            tv.require(b == tv.READ(WORK/"drafts/board.json"), "工作板发生变化")
            with (TRACK/sid/"retake.log").open("a", encoding="utf8") as log, contextlib.redirect_stderr(log):
                result = director.retake(WORK, b, sid, parent, item["change"], item["keep"], run=True)
        take = Path(result["take"])
        post(sid, take, plan)
        director.compare(WORK, sid, parent, take.name)
        stamp(sid, take.name, "完成返拍和同格对照，待复看")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--post", nargs="+", choices=IDS)
    parser.add_argument("--wait-first", action="store_true", help="已有独立运行的 S01 时等它落盘")
    args = parser.parse_args()
    if args.plan:
        build()
        return 0
    plan = tv.READ(PLAN)
    tv.require(plan["task"] == WORK.name and list(plan["shots"]) == IDS, "任务不匹配")
    tv.require(plan["pilot"] == check_pilot(*context()), "试拍依据不一致")
    TRACK.mkdir(parents=True, exist_ok=True)
    failures = []
    with edit_lock(TRACK):
        if os.name == "nt" and args.run:
            # 只在本进程存续时防止闲置自动休眠，保留屏幕和用户的电源设置。
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        if args.wait_first:
            first = WORK/"results/S01/v001"
            tv.require((first/"input.json").is_file(), "S01 并未启动")
            until = time.monotonic()+3600
            while not any((first/f).exists() for f in ("review.json","failure.json")):
                tv.require(time.monotonic() < until, "核查 S01 进程")
                time.sleep(10)
            time.sleep(6)
        attempted = set()
        for sid in args.post or IDS:
            if (HERE / "PAUSE").exists():
                stamp("已在镜间暂停", sid)
                return 2
            try:
                one(sid, plan, args.run)
            except Exception as error:
                stamp(sid, type(error).__name__, str(error)[-1800:])
                failures.append(sid)
                if len(failures) >= 3 and failures[-3:] == IDS[max(0, IDS.index(sid)-2):IDS.index(sid)+1]:
                    stamp("连续异常，需检查运行环境")
                    break
            if args.run and not (HERE / "PAUSE").exists():
                try:
                    followups(plan, attempted)
                except Exception as error:
                    stamp("返拍异常", type(error).__name__, str(error)[-1800:])
                    failures.append("retake")
        stamp("本轮结束，异常镜号", failures)
        return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
