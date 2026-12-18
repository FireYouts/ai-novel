"""按工作板截取 S50 横幅试映与同格预演对照。不会更改选片、工作板或音轨。

py -3 drafts/pilot/S50.py v001
"""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import argparse
import json
import os
import re
import subprocess
import wave


ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return (ROOT / path).read_text("utf-8-sig")


def sha(path):
    return sha256((ROOT / path).read_bytes()).hexdigest()


def test(path, size):
    streams = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", path]
    ))["streams"]
    v, a = streams
    assert [v["width"], v["height"]] == size
    assert Fraction(v["avg_frame_rate"]) == 24 and int(v["nb_read_frames"]) == 51
    assert int(a["sample_rate"]) == 48000 and int(a["channels"]) == 2
    assert abs(float(a["duration"]) - 51 / 24) < .001
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", path, "-f", "null", "-"], check=True)


def build(version):
    board = json.loads(read("drafts/board.json"))
    s = next(s for s in board["shots"] if s["id"] == "S50")
    assert s["use"] == [0, 51] and s["edit_span"] == [2126, 2177] and not s["lines"]
    assert board["fps"] == 24 and board["delivery"]["crop_xywh"] == [0, 100, 1344, 567]
    folder = ROOT / "results" / "S50" / version
    raw = folder / "take.mp4"
    assert sha(raw) == json.loads(read(folder / "media.json"))["sha256"]
    prev = ROOT / s["animatic"]["file"]
    wav = ROOT / "inputs/audio/v001/preview.wav"
    with wave.open(str(wav)) as mix:
        assert mix.getframerate() == 48000 and mix.getnchannels() == 2
        assert mix.getnframes() >= 2177 * 2000
    out = ROOT / "results" / "S50" / "preview" / version
    out.mkdir(exist_ok=True, parents=True)
    side = out / "compare.mp4"
    screening = out / "S50.mp4"
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-i", raw, "-i", prev, "-i", wav]
    # 转成 4:4:4 后再取奇数高度，保留第 666 行。成片按 64:27 输出。
    prep = ("[0:v]trim=start_frame=0:end_frame=51,setpts=PTS-STARTPTS,format=yuv444p,"
            "crop=1344:567:0:100:exact=1,setsar=1")
    audio = ("[2:a]atrim=start_sample=4252000:end_sample=4354000,asetpts=PTS-STARTPTS[a]")
    codec = ["-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "15",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart"]
    font = (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "msyhbd.ttc")
    assert font.is_file()
    fontpath = font.as_posix().replace(":", r"\:")

    def banner(name, note, color):
        draw = f"drawtext=fontfile='{fontpath}':fontsize=20:y=11"
        return (f"setsar=1,pad=1280:584:0:44:color=0x0c202c,"
                f"{draw}:text='{name}':x=20:fontcolor={color},"
                f"{draw}:text='{note}':x=w-tw-20:fontcolor=0xc2d5e1")

    cut = prep + ",scale=1920:810:flags=lanczos,format=yuv420p[v];" + audio
    duo = ";".join([
        "[1:v]trim=end_frame=51,setpts=PTS-STARTPTS,scale=1280:540," +
        banner("01    动态预演   /   v003", "S50    交竿", "0xffcf9a") + "[top]",
        prep + ",scale=1280:540:flags=lanczos," +
        banner("02    原画试拍   /   " + version, "24 fps     同格对照     51 格", "0x89e6d2") + "[bottom]",
        "[top][bottom]vstack=inputs=2,format=yuv420p[v]", audio])
    for dst, graph, size in [(screening, cut, [1920, 810]), (side, duo, [1280, 1168])]:
        subprocess.run([*cmd, "-filter_complex", graph, *codec, dst], check=True)
        test(dst, size)
    files = {p.relative_to(ROOT).as_posix(): sha(p) for p in (raw, prev, wav, screening, side)}
    data = dict(id="S50", version=version, fps=24, frames=51, use=s["use"], timeline=s["edit_span"],
                source_crop=board["delivery"]["crop_xywh"], preview_audio_samples=[4252000, 4354000],
                note="两段试映均用 v001 试演混音的原时点。对照上为预演，下为本拍次。H3 原声留在 take.mp4。",
                sha256=files)
    (out / "preview.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf8")
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    args = parser.parse_args()
    if not re.fullmatch(r"v\d{3,}", args.version):
        parser.error("需要拍次版本")
    build(args.version)
