"""Verify the script split, 82-shot plan and 74-shot cut against the original task.

Default mode is read-only. --build creates the local inputs and baseline.json.
Requires Python 3.10+ and ffprobe. No generation, model loading or network calls.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import wave


TASK = Path(__file__).resolve().parents[1]
OLD = TASK.parent / "t-20261218-125013-dbf32f11"
DEST = TASK / "inputs/fishing"
PLAN = "revisions/plan/v004/plan.json"
SCRIPT = "revisions/plan/v004/剧本.md"
ORIGINAL = "inputs/钓一条就走_漫剧剧本.md"
BOARD = "revisions/cut/source/board.json"
FILM = "exports/v002/film.mp4"
ANIMATIC = "revisions/animatic/v003/animatic.mp4"
FPS = 24
# Hand-coded from v004 camera descriptions. A partial move counts as a move.
# A change of focus alone is kept distinct from camera movement.
LOCKED = {3, 6, 7, 9, 10, 12, 13, 16, 17, 18, 23, 26, 27, 28, 29, 30, 32,
          34, 36, 44, 46, 47, 57, 60, 62, 64, 67, 68, 73, 74, 77, 79, 82}
FOCUS = {11, 21, 33, 61, 63, 80}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def text(path):
    return path.read_text(encoding="utf-8-sig")


def load(name):
    return json.loads(text(OLD / name))


def digest(path):
    return hashlib.sha256(text(path).encode("utf8")).hexdigest()


def binary_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare(build):
    script = OLD / SCRIPT
    check(text(script) == text(OLD / "drafts/剧集/EP001/剧本.md"), "旧工作剧本与 v004 不一致")
    raw = script.read_bytes()
    # Keep the title and cast on the first page, the separator on the next.
    parts = re.split(rb"(?<=\n)(?=\r?\n## EP001-SC00[2-5] )", raw)
    check(len(parts) == 5 and b"".join(parts) == raw, "分场有误")
    copies = {Path(ORIGINAL).name: (OLD / ORIGINAL).read_bytes(), "剧本.md": raw}
    copies.update({f"SC{i:02d}.md": part for i, part in enumerate(parts, 1)})
    if build:
        DEST.mkdir(parents=True, exist_ok=True)
    for name, data in copies.items():
        path = DEST / name
        if build and not path.exists():
            path.write_bytes(data)
        check(text(path) == data.decode("utf-8-sig").replace("\r\n", "\n"), f"输入不符 {name}")
    check(b"".join((DEST / f"SC{i:02d}.md").read_bytes() for i in range(1, 6)) ==
          (DEST / "剧本.md").read_bytes(), "五场拼接与工作剧本不同")
    return {name: digest(DEST / name) for name in copies}


def probe(name, frames):
    cmd = ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(OLD / name)]
    streams = json.loads(subprocess.check_output(cmd))["streams"]
    v = next(row for row in streams if row["codec_type"] == "video")
    a = next(row for row in streams if row["codec_type"] == "audio")
    check(v["avg_frame_rate"] == "24/1" and int(v["nb_frames"]) == frames, name)
    check(float(v["duration"]) == float(a["duration"]) == frames / FPS, name)
    return dict(file=name, canvas=[v["width"], v["height"]], fps=FPS, frames=frames,
                seconds=frames / FPS, audio_hz=int(a["sample_rate"]), channels=a["channels"])


def audio(name, frames):
    with wave.open(str(OLD / name)) as wav:
        check(wav.getframerate() == 48000 and wav.getnframes() == frames * 2000, name)
        return dict(file=name, samples=wav.getnframes(), channels=wav.getnchannels(), rate=48000)


def stats(shots):
    lengths = [s["end"] - s["start"] for s in shots]
    return dict(shot_count=len(shots), frames=sum(lengths), seconds=sum(lengths) / FPS,
                mean_seconds=round(sum(lengths) / FPS / len(lengths), 4), median_frames=median(lengths),
                min_frames=min(lengths), max_frames=max(lengths), under_1s=sum(n < FPS for n in lengths),
                under_1_5s=sum(n < 36 for n in lengths), at_least_3s=sum(n >= 72 for n in lengths),
                camera_counts=dict(Counter(s["camera_mode"] for s in shots)))


def full_plan(hashes):
    plan, board, voice = load(PLAN), load(BOARD), load("inputs/audio/v001/timing.json")
    check(plan["frames"] == board["edit_frames"] == voice["frames"] == 3840, "全稿长度变化")
    check(plan["fps"] == board["fps"] == FPS and board["dub"] == voice["dub"], "时基或配音变化")
    for key, name in (("script", ORIGINAL), ("剧本.md", SCRIPT), ("board", "revisions/plan/v004/分镜.md")):
        sig = hashlib.sha256(json.dumps(text(OLD / name), ensure_ascii=False).encode("utf8")).hexdigest()
        check(sig == plan["sources"][key]["signature"], f"旧版来源不符 {name}")
    shots, overlays, files = [], [], []
    for i, (shot, row) in enumerate(zip(plan["shots"], board["shots"], strict=True), 1):
        sid = shot["id"]
        check(row["id"] == sid == f"S{i:02d}" and row["edit_span"] == [shot["start"], shot["end"]], sid)
        check(shot["start"] == (shots[-1]["end"] if shots else 0) and shot["end"] > shot["start"], sid)
        check(all(shot[k] == row[k] for k in ("layout", "camera", "action", "purpose")), sid)
        mode = "locked" if i in LOCKED else "focus" if i in FOCUS else "move"
        entry = {k: v for k, v in shot.items() if k not in ("first_prompt", "last_prompt", "references")}
        guides = row.get("guides", [])
        entry.update(frames=shot["end"] - shot["start"], camera_mode=mode, first=row["first"],
                     guides=guides, engine=row["engine"]["mode"])
        files.extend([row["first"], *(g["file"] for g in guides)])
        shots.append(entry)
        if shot["overlay"]:
            overlays.append(dict(shot=sid, text=shot["overlay"], source=shot["source"]))
    check(len(shots) == 82 and shots[-1]["end"] == 3840 and len(overlays) == 6, "镜头或画面字有误")
    check(all((OLD / f).is_file() for f in files), "缺少所引用原画")
    clips = {v["id"]: v for v in voice["clips"]}
    speech = []
    for i, (line, dub) in enumerate(zip(plan["speech"], voice["dub"], strict=True), 1):
        clip = clips[f"D{i:02d}"]
        check(dict(line, frames=clip["range"]) == dub, clip["id"])
        speech.append(dict(dub, id=clip["id"], file=clip["file"], sha256=binary_digest(OLD / clip["file"])))
    check(speech[3]["sha256"] == speech[12]["sha256"], "两声哎呀未使用同一片段")
    laughs = [dict(id=k, frames=v["range"], file=v["file"], speaker=v["speaker"])
              for k, v in clips.items() if k.startswith("L")]
    scenes = []
    for i, seconds in enumerate((10, 49, 55, 18, 28), 1):
        name = f"SC{i:02d}.md"
        source = f"EP001-SC{i:03d}"
        part = text(DEST / name)
        title = re.search(rf"^## {source} (.+)$", part, re.M).group(1)
        group = [s for s in shots if s["source"] == source]
        ids = [s["id"] for s in group]
        lines = [v for v in speech if v["shot"] in ids]
        expected = re.findall(r"^(?:\[(OS|VO)\] )?(达妮卡|薇斯纳)(?:\(.+?\))?：(.+)$", part, re.M)
        check(expected == [(v["tag"], v["speaker"], v["text"]) for v in lines], name)
        check([v["text"] for v in overlays if v["source"] == source] ==
              re.findall(r"^\[画面文字\] (.+)$", part, re.M), name)
        check(group[-1]["end"] - group[0]["start"] == seconds * FPS, name)
        scenes.append(dict(id=name[:-3], file=name, source=source, title=title, shot_ids=ids,
                           start=group[0]["start"], end=group[-1]["end"], speech_count=len(lines),
                           overlay_count=sum(bool(s["overlay"]) for s in group), **stats(group)))
    check([i for s in scenes for i in s["shot_ids"]] == [s["id"] for s in shots], "场次漏镜或乱序")
    return dict(schema="fishing-baseline/1", source_task=OLD.name, plan=PLAN, board=BOARD,
                original=ORIGINAL, script=SCRIPT, inputs_sha256=hashes, fps=FPS, **stats(shots),
                scenes=scenes, shots=shots, speech=speech, laughs=laughs, overlays=overlays,
                key_slots=len(files), key_paths=len(set(files)), assets=len(plan["assets"]),
                animatic=probe(ANIMATIC, 3840), dialogue=audio("inputs/audio/v001/dialogue.wav", 3840),
                preview=audio("inputs/audio/v001/preview.wav", 3840))


def actual_cut(base):
    edit, timing = load("exports/v002/edit.json"), load("revisions/cut/v002/timing.json")
    mix, board = load("inputs/audio/v003/mix.json"), load(BOARD)
    cut = probe(FILM, edit["frames"])
    check(cut["frames"] == 3375 and len(edit["shots"]) == 74, "剪辑范围变化")
    cut["sha256"] = binary_digest(OLD / FILM)
    check(cut["sha256"] == load("exports/v002/media.json")["sha256"], "剪辑文件已变")
    cut["mix"] = audio("inputs/audio/v003/mix.wav", cut["frames"])
    check(binary_digest(OLD / cut["mix"]["file"]) == mix["files"]["mix.wav"], "混音文件已变")
    selected = []
    for index, item in enumerate(edit["shots"]):
        sid, original = item["id"], base["shots"][index]
        frame_map = timing[sid]["frames"]
        check(sid == original["id"] and len(frame_map) == original["frames"], sid)
        check(timing[sid]["source"] == f"results/{sid}/{item['version']}/take.mp4", sid)
        windows = board["shots"][index].get("correction", {}).get("windows", [])
        # Count edited frames in the correction windows, excluding unused tails.
        corrected = sum(any(w["range"][0] <= f < w["range"][1] for w in windows) for f in frame_map)
        row = dict(id=sid, start=original["start"], end=original["end"], file=timing[sid]["source"],
                   retimed=frame_map != list(range(len(frame_map))), correction_frames=corrected)
        if sid in ("S38", "S39", "S40"):
            row["correction_windows"] = windows
        selected.append(row)
    check(selected[-1]["end"] == cut["frames"], "剪辑结束帧有误")
    lines = [v for v in mix["lines"] if v["id"].startswith("D")]
    subs = text(OLD / "drafts/cut/speech.srt").strip().split("\n\n")
    check(len(lines) == len(subs) == 22, "字幕条数有误")
    for old, now, subtitle in zip(base["speech"][:22], lines, subs, strict=True):
        check(old["id"] == now["id"] and old["frames"] == now["original"] and
              old["text"] == now["text"] == subtitle.splitlines()[2] and old["shot"] == now["shot"], now["id"])
    cut.update(shots=selected, shot_count=len(selected), speech=lines, cues=mix["cues"],
               laughs=[v for v in mix["lines"] if v["id"].startswith("L")],
               correction_shots=sum(bool(s["correction_frames"]) for s in selected),
               correction_frames=sum(s["correction_frames"] for s in selected))
    return cut


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build", action="store_true", help="Create missing input copies and rebuild baseline.json")
    args = cli.parse_args()
    steps = load("task.json")["steps"]
    check(steps["storyboard"]["output"] == PLAN and steps["cut"]["output"] == FILM and
          steps["animatic"]["output"] == ANIMATIC, "主片选用版本已变")
    data = full_plan(prepare(args.build))
    data["cut"] = actual_cut(data)
    path = DEST / "baseline.json"
    if args.build:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")
    check(json.loads(text(path)) == data, "baseline.json 与来源不符")
    for row in [data, *data["scenes"], data["cut"]]:
        print({k: v for k, v in row.items() if k in ("id", "frames", "shot_count", "seconds",
               "speech_count", "camera_counts", "correction_shots", "correction_frames", "key_slots", "key_paths")})


if __name__ == "__main__":
    main()
