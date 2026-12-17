"""《坐好，薇斯纳！》前两幕 V3.8。整段母版装配，复核先行片段，不签署任何审片意见。

init → check → sync → shoot S03 → 实审 → select S03 v001 → shoot rest →
逐镜实审 → select rest v001 → cut → 成片实审 → verify v001。版本按实际替换。
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "t-20261217-182355-2b80df5b"
sys.path.insert(0, str(ROOT.parents[2]))
from tools import tv_anime as tv, tv_anime_acting as acting
from tools import tv_anime_animatic as animatic, tv_anime_director as director

BOARD = "drafts/board.json"
OLD = BASE / "exports/v001"
PLAN = ROOT / "drafts/assembly38.json"
VIDEO, MIX = "inputs/animated.mp4", "inputs/mix.wav"
PILOT = "S03"
FRESH_KEYS = ("S03", "S06")
CANVAS, N, FPS, SPF = [2048, 1152], 768, 24, 2000
FF = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-xerror", "-threads", "4"]


def init():
    # V3.7 只读。导入整片配音和预演，保留其原审注的出处。样片、选片与成片审片表一律新建。
    receipt = tv.READ(OLD / "delivery.json")
    board = tv.READ(BASE / BOARD)
    tv.require(tv.signature(board) == receipt["edit"]["board_hash"] and
               tv.digest(OLD / "film.mp4") == receipt["media"]["sha256"] and
               tv.digest(BASE / MIX) == receipt["edit"]["mix"]["sha256"], "V3.7 基准已变化")
    names = [MIX, "drafts/acting.json", "drafts/cuts.json", "drafts/film/timings.json"]
    for folder in ("inputs/dialogue", "inputs/previs", "revisions/animatic/v001"):
        names.extend(p.relative_to(BASE).as_posix() for p in sorted((BASE / folder).iterdir())
                     if p.is_file() and p.name != "split.json")
    for name in names:
        source, dest = tv.asset(BASE, name), tv.asset(ROOT, name)
        dest.parent.mkdir(exist_ok=True, parents=True)
        if not dest.exists():
            shutil.copyfile(source, dest)
        tv.require(tv.digest(source) == tv.digest(dest), f"已存在不同的文件 {name}")
    board["pilot"] = PILOT
    for shot in board["shots"]:
        if shot["id"] in FRESH_KEYS:
            shot.update(keys_ok=False, key_review="")
    if not (ROOT / BOARD).exists():
        tv.WRITE(ROOT / BOARD, board)
    plan = dict(baseline=BASE.name, film_sha256=receipt["media"]["sha256"],
                board_sha256=receipt["edit"]["board_hash"], mix_sha256=receipt["edit"]["mix"]["sha256"],
                inherited=names, pilot=PILOT, key_review_required=list(FRESH_KEYS),
                scope="沿用 V3.7 分镜、预演及其历史复看、对白、混音与表演时码。旧 timings 仅用于定位原镜。",
                source="正式画面全部取自本任务 inputs/animated.mp4。S02、S03、S06 为本轮重点复查镜头，"
                       "其余沿用原演出。预演与原来的关键姿势记录不代表新版样片或成片已通过。")
    if not PLAN.exists():
        tv.WRITE(PLAN, plan)
    tv.require(tv.READ(PLAN) == plan, "装配基准已有变更")


def check():
    plan, board = tv.READ(PLAN), tv.READ(ROOT / BOARD)
    shots = tv.check(board)
    expected = tv.READ(BASE / BOARD)
    tv.require(tv.signature(expected) == plan["board_sha256"], "原始分镜已变化")
    expected["pilot"] = PILOT
    for s in expected["shots"]:
        if s["id"] in FRESH_KEYS:
            current = shots[s["id"]]
            s.update(keys_ok=current["keys_ok"], key_review=current["key_review"])
    tv.require(board == expected and (board["canvas"], board["edit_frames"]) == (CANVAS, N)
               and board["mix"]["file"] == MIX and board["mix"]["mode"] == "replace"
               and tv.digest(ROOT / MIX) == plan["mix_sha256"], "原分镜、时码或配音发生变化")
    tv.require(animatic.status_for_board(ROOT, board)["state"] == "matched", "预演不再对应当前时码")
    result = acting.audit(ROOT, board, tv.READ(ROOT / "drafts/acting.json"))
    original = tv.READ(BASE / "results/acting.json")
    tv.require(all(result[k] == original[k] for k in ("acting_hash", "dialogue", *acting.TRACKS)),
               "对白、干声或表演计划发生变化")
    path = ROOT / "results/acting.json"
    if not path.is_file() or tv.READ(path) != result:
        tv.WRITE(path, result)
    return board, shots


def probe(media, *args):
    return json.loads(subprocess.check_output(["ffprobe", "-v", "error", *args, "-of", "json", media]))


def pictures(media):
    data = subprocess.check_output([*FF, "-i", media, "-map", "0:v:0", "-fps_mode", "passthrough",
                                    "-hash", "sha256", "-f", "framehash", "-"], text=True)
    return [s.rsplit(",", 1)[1].strip() for s in data.splitlines() if s and not s.startswith("#")]


def pcm(media):
    return subprocess.check_output([*FF, "-i", media, "-map", "0:a:0", "-f", "s16le", "-"])


def signature(shots):
    spans, cursor = [], 0
    for sid, shot in shots.items():
        end = cursor + shot["frames"]
        tv.require(shot["source"] == f"inputs/sync/{sid}.mov" and shot["use"] == [0, end-cursor],
                   f"{sid} 源路径或选段不符")
        spans.append([sid, cursor, end])
        cursor = end
    return dict(video=VIDEO, video_sha256=tv.digest(ROOT / VIDEO), fps=FPS, spans=spans,
                mix=MIX, mix_sha256=tv.digest(ROOT / MIX))


def sync(shots, create=False):
    """沿用 V3.6 分段方式。每个 MOV 的像素和立体声样本须分别与本轮母带和原混音相等。"""
    info = signature(shots)
    folder = ROOT / "inputs/sync"
    if (folder / "split.json").exists() or not create:
        data = tv.READ(folder / "split.json")
        tv.require(data["inputs"] == info and len(data["outputs"]) == len(shots),
                   "源片或混音已变，请先将旧分段连同原记录留档")
        for row, (sid, a, b) in zip(data["outputs"], info["spans"]):
            tv.require(row["file"] == sid + ".mov" and row["edit"] == [a, b]
                       and tv.digest(tv.asset(folder, row["file"])) == row["sha256"], f"{sid} 分段失效")
        return dict(reused=True, clips=len(shots))
    movie = ROOT / VIDEO
    tv.external_source(movie, CANVAS, N)
    video, = probe(movie, "-select_streams", "v:0", "-show_streams")["streams"]
    frames = probe(movie, "-select_streams", "v:0", "-show_frames",
                   "-show_entries", "frame=key_frame,best_effort_timestamp_time")["frames"]
    tv.require(len(frames) == N and all(abs(float(f["best_effort_timestamp_time"])-i/FPS) < .00001
                                        for i, f in enumerate(frames)), "画面时码未按 24fps 从零连续排列")
    keys = {i for i, f in enumerate(frames) if f["key_frame"]} | {N}
    hashes, audio = pictures(movie), pcm(ROOT / MIX)
    tv.require(len(hashes) == N and len(audio) == N*SPF*4, "画面或混音长度不符")
    rows = []
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "sync"
        stage.mkdir()
        for sid, a, b in info["spans"]:
            dest = stage / (sid + ".mov")
            copy = video["codec_name"] == "h264" and a in keys and b in keys and not video["has_b_frames"]
            encode = ["-c:v", "copy"] if copy else [
                "-c:v", "libx264", "-preset", "veryfast", "-threads:v", "4", "-crf", "0",
                "-pix_fmt", video["pix_fmt"]]
            early = folder / dest.name
            if early.exists():
                shutil.copyfile(early, dest)
            else:
                subprocess.run([*FF, "-ss", f"{a/FPS:.9f}", "-i", movie, "-i", ROOT / MIX,
                            "-map", "0:v:0", "-map", "1:a:0", "-af",
                            f"atrim=start_sample={a*SPF}:end_sample={b*SPF},asetpts=N/SR/TB",
                            "-c:a", "pcm_s16le", *encode, "-t", f"{(b-a)/FPS:.9f}",
                            "-movflags", "+faststart", dest], check=True)
            tv.external_source(dest, CANVAS, b-a)
            sound = pcm(dest)
            tv.require(pictures(dest) == hashes[a:b] and sound == audio[a*SPF*4:b*SPF*4],
                       f"{sid} 画面或混音不一致")
            rows.append(dict(file=dest.name, edit=[a, b], video="copy" if copy else "lossless",
                             frames_checked=b-a, samples=[a*SPF, b*SPF],
                             pcm_sha256=hashlib.sha256(sound).hexdigest(), sha256=tv.digest(dest),
                             bytes=dest.stat().st_size))
            print(sid, rows[-1]["video"], rows[-1]["bytes"], flush=True)
        tv.require(signature(shots) == info, "拆分过程中源片变化")
        tv.WRITE(stage / "split.json", dict(inputs=info, outputs=rows))
        if folder.exists():
            for item in rows:
                dst = folder / item["file"]
                if not dst.exists():
                    shutil.copyfile(stage / dst.name, dst)
                tv.require(tv.digest(dst) == item["sha256"], f"{dst.name} 在合并中变化")
            (stage / "split.json").rename(folder / "split.json")
        else:
            stage.rename(folder)
        sync(shots)
    return dict(clips=len(rows), frames=N, samples=N*SPF)


def audio_check(movie):
    def packets(path):
        return probe(path, "-select_streams", "a:0", "-show_packets", "-show_data_hash", "sha256",
                     "-show_entries", "packet=pts,dts,duration,size,data_hash")["packets"]

    original = OLD / "film.mp4"
    tv.require(tv.digest(original) == tv.READ(PLAN)["film_sha256"], "原成片已变化")
    before, after = packets(original), packets(movie)
    tv.require(before and all("data_hash" in p for p in before) and before == after,
               "AAC 载荷或时间戳与 V3.7 不同，暂停核验")
    samples = pcm(movie)
    tv.require(samples == pcm(original), "成片解码声音与 V3.7 不符")
    report = dict(baseline=BASE.name, film_sha256=tv.digest(movie),
                  packet_count=len(after), packets_with_timestamps_sha256=tv.signature(after),
                  decoded_stereo_s16le_sha256=hashlib.sha256(samples).hexdigest(),
                  decoded_samples_per_channel=len(samples)//4, same_as_v37=True)
    path = movie.with_name("audio_match.json")
    if not path.exists():
        tv.WRITE(path, report)
    tv.require(tv.READ(path) == report, "声轨核对结果已变化")
    return report


def shoot(board, shot):
    sid = shot["id"]
    history = director.versions(ROOT, sid)
    if history:
        take = ROOT / "results" / sid / history[0]
        if (take / "review.json").is_file() and tv.READ(take / "input.json") == tv.prepare(ROOT, board, shot):
            director.source(ROOT, sid, take.name)
            if not list((ROOT / "revisions/inspect" / sid / take.name).glob("*/director.json")):
                director.pack(ROOT, sid, take.name)
            return take.name
    take = Path(tv.shoot(ROOT, board, shot)["take"])
    director.pack(ROOT, sid, take.name)
    return take.name


def run(args):
    tv.require(ROOT == tv.project(ROOT.name) and BASE != ROOT, "请从 V3.8 修订任务运行")
    op = args.action
    if op == "init":
        init()
    board, shots = check()
    if op in ("init", "check"):
        return dict(frames=board["edit_frames"], pilot=PILOT, shots=list(shots),
                    keys_pending=[k for k, s in shots.items() if not s["keys_ok"]])
    status = sync(shots, create=op == "sync")
    if op == "sync":
        return status
    if op in ("shoot", "select"):
        ids = {"all": list(shots), "rest": [k for k in shots if k != PILOT]}.get(args.group, [args.group])
        tv.require(all(k in shots for k in ids), "未知镜号")
        if op == "shoot":
            tv.require(args.group != "all", "必须先单独实审试镜")
            if PILOT not in ids:
                tv.selected(ROOT, board, shots[PILOT])
            for k in ids:
                tv.require(shots[k]["keys_ok"] is True, f"{k} 尚未审查关键姿势")
            takes = {}
            for k in ids:
                takes[k] = shoot(board, shots[k])
                print(f"results/{k}/{takes[k]}/review.json", flush=True)
            return dict(takes=takes)
        picks = [tv.selection(ROOT, board, shots[k], args.version) for k in ids]
        for row in picks:
            tv.WRITE(ROOT / "results" / row["id"] / "selected.json", row)
        return dict(selected=ids, version=args.version)
    tv.require(acting.status_for_board(ROOT, board)["status"] == "current", "表演核对失效")
    if op == "cut":
        result = tv.cut(ROOT, board)
        film = Path(result["candidate"])
        result["audio"] = audio_check(film)
        director.pack(ROOT, "film", film.parent.name)
        return result
    folder = tv.asset(ROOT, f"exports/{args.version}")
    audio = audio_check(folder / "film.mp4")
    delivery = tv.verify(ROOT, board, args.version)
    return dict(film=delivery["film"], media=delivery["media"], audio=audio)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for cmd in ("init", "check", "sync", "shoot", "select", "cut", "verify"):
        sub = commands.add_parser(cmd)
        if cmd in ("shoot", "select"):
            sub.add_argument("group", help="单镜号或 rest，select 也可给 all")
        if cmd in ("select", "verify"):
            sub.add_argument("version", help="已实审的实际版本，如 v001")
    try:
        print(json.dumps(run(parser.parse_args()), ensure_ascii=False))
    except (OSError, LookupError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"装配失败 {exc}")
