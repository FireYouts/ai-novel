"""Render two fresh AnimeSR v2 B passes of S01, then compare to each other and to the approved B.

Run using ComfyUI's python.exe -B -X utf8 drafts/replay.py. Pass --verify to
recheck existing files with ffmpeg/ffprobe and standard Python only.
"""
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess as sp
import sys

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT.parent / "t-20261217-094936-5c065774"
OUT = ROOT / "exports"
RESULTS = ROOT / "results"
ARMS = ("old", "new")
sys.path.insert(0, str(ORIGINAL / "drafts"))
import animesr as engine


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def render(arm):
    manifest = read(ORIGINAL / "results/animesr.json")
    if (engine.sha(engine.SRC) != manifest["input_sha256"] or
            engine.sha(engine.PLAN) != manifest["source_json_sha256"] or
            engine.FILES != manifest["files_sha256"]):
        raise ValueError("Source, exposure sheet or weights changed")
    engine.DEST = OUT / (arm + ".mp4")
    engine.REPORT = RESULTS / (arm + ".json")
    # The archived script exclusively creates its output and receipt.
    start = stamp()
    engine.main()
    receipt = read(engine.REPORT)
    receipt.update(start_utc=start, end_utc=stamp(), pid=os.getpid(),
                   render_script_sha256=engine.sha(Path(engine.__file__)),
                   source_task=ORIGINAL.name, output="exports/" + engine.DEST.name)
    engine.REPORT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest_json(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inspect(path):
    video, audio = engine.probe(path)
    cmd = ["ffprobe", "-v", "error", "-show_entries"]
    frames = json.loads(sp.check_output(cmd + ["frame=pts:stream=time_base", "-select_streams", "v:0",
                                             "-of", "json", path]))
    time_base = Fraction(frames["streams"][0]["time_base"])
    pts = [Fraction(row["pts"])*time_base for row in frames["frames"]]
    if pts != [Fraction(i, 24) for i in range(54)]:
        raise ValueError(f"{path.name} does not have 54 successive 24 Hz timestamps")
    packets = json.loads(sp.check_output(cmd + ["packet=pts,dts,duration,size:stream=time_base",
                                              "-select_streams", "a:0", "-of", "json", path]))
    if not packets["packets"] or audio["codec_name"] != "aac":
        raise ValueError("Expected original AAC track")
    lines = sp.check_output(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-fps_mode",
                             "passthrough", "-hash", "sha256", "-f", "framehash", "-"]).decode().splitlines()
    pixels = [line.rsplit(",", 1)[1].strip() for line in lines if line and not line.startswith("#")]
    if len(pixels) != 54 or not all(len(s) == 64 for s in pixels):
        raise ValueError("Short frame decode")
    holds = [i for i in range(1, 54) if pixels[i] == pixels[i-1]]
    return dict(sha256=engine.sha(path), streams=[video, audio], aac=engine.aac(path),
                audio_packet_timing_and_sizes=digest_json(packets), frame_pts="n/24", holds=holds,
                decoded_yuv420p_frame_sha256=pixels)


def verify():
    approved = ORIGINAL / "exports/animesr.mp4"
    files = {"approved": approved, **{a: OUT / (a + ".mp4") for a in ARMS}}
    if any(a.samefile(b) for a in files.values() for b in files.values() if a != b):
        raise ValueError("The deliverables must be independent files")
    runs = {k: inspect(p) for k, p in files.items()}
    original = read(ORIGINAL / "results/animesr.json")
    source = inspect(engine.SRC)
    sheet = read(engine.PLAN)
    for name, data in runs.items():
        receipt = original if name == "approved" else read(RESULTS / (name + ".json"))
        if receipt["sha256"] != data["sha256"] or receipt["input_sha256"] != source["sha256"]:
            raise ValueError("Source or render no longer matches its receipt")
        if receipt["source_json_sha256"] != engine.sha(engine.PLAN):
            raise ValueError("Exposure plan differs")
    pairs = {}
    for a, b in (("old", "new"), ("approved", "old"), ("approved", "new")):
        left, right = runs[a], runs[b]
        changes = [n for n, (x,y) in enumerate(zip(left["decoded_yuv420p_frame_sha256"],
                                                  right["decoded_yuv420p_frame_sha256"])) if x != y]
        pairs[a + "_vs_" + b] = dict(different_frames=changes, equal_frames=54-len(changes),
                                    file_identical=left["sha256"] == right["sha256"],
                                    streams_identical=left["streams"] == right["streams"])
    sound = all(data["aac"] == source["aac"] and data["audio_packet_timing_and_sizes"] ==
                source["audio_packet_timing_and_sizes"] for data in runs.values())
    timing = all(data["holds"] == sheet["holds"] for data in runs.values())
    matched = all(not p["different_frames"] and p["streams_identical"] for p in pairs.values())
    report = dict(shot="S01", frames=54, fps=24, seconds=2.25, source_task=ORIGINAL.name,
                  source_sha256=source["sha256"], source_audio_sha256=source["aac"],
                  source_packet_timing_and_sizes=source["audio_packet_timing_and_sizes"],
                  planned_holds=sheet["holds"], audio_matches_source=sound, holds_match_sheet=timing,
                  comparisons=pairs, runs=runs, verified=matched and sound and timing)
    print(json.dumps({k: v for k, v in report.items() if k in
                      ("audio_matches_source", "holds_match_sheet", "comparisons", "verified")}))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--arm", choices=ARMS, help="Render only one arm in a fresh process")
    args = parser.parse_args()
    if not args.verify:
        for folder in (OUT, RESULTS):
            folder.mkdir(exist_ok=True)
        if args.arm:
            render(args.arm)
            sys.exit(0)
        if (RESULTS / "pixels.json").exists():
            raise FileExistsError("Previous run preserved. Use --verify.")
        for arm in ARMS:
            sp.run([sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
                    "--arm", arm], check=True)
    audit = verify()
    if args.verify:
        if audit != read(RESULTS / "pixels.json"):
            raise ValueError("Results changed since the original evaluation")
    else:
        with (RESULTS / "pixels.json").open("x", encoding="utf-8") as f:
            json.dump(audit, f, indent=2, ensure_ascii=False)
            f.write("\n")
    sys.exit(0 if audit["verified"] else 1)
