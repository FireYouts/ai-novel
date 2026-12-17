"""Reproduce the 54-frame Gaia CG plate with the installed Topaz Video AI 5.3.1."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parents[2]))
from tools import tv_anime_enhance as enhance


SRC = ROOT / "inputs/source.mp4"
PLAN = ROOT / "inputs/source.json"
DEST = ROOT / "exports/gaia.mp4"
REPORT = ROOT / "results/gaia.json"
APP = Path(os.environ.get("WIND_TOPAZ_APP", "E:/Tool/TopazVideo"))
META = Path(os.environ.get("WIND_TOPAZ_META", "C:/ProgramData/Topaz Labs LLC/Topaz Video AI/models"))
DATA = Path(os.environ.get("WIND_TOPAZ_DATA", APP / "Topaz models"))
FILTER = "tvai_up=model=gcg-5:scale=2:device=0:vram=0.65:instances=1:download=0"
VF = f"{enhance.DECODE},{FILTER},format=rgb48le,{enhance.ENCODE}"
SIZE = 2048*1152*3//2


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe(path):
    fields = ("stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_read_frames,duration,"
              "color_range,color_space,color_primaries,color_transfer,sample_rate,channels,start_time")
    return json.loads(sp.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                                       fields, "-of", "json", path]))["streams"]


def aac(path):
    raw = sp.check_output(["ffmpeg", *enhance.FF, "-i", path, "-map", "0:a:0",
                           "-c:a", "copy", "-f", "data", "-"])
    return hashlib.sha256(raw).hexdigest()


def main():
    if DEST.exists() or REPORT.exists():
        raise FileExistsError("Keep previous renders and reports intact")
    meta = META / "gcg-5.json"
    model = json.loads(meta.read_text(encoding="utf8"))
    app_version = sp.check_output(["powershell.exe", "-NoProfile", "-Command",
                                   "(Get-Item -LiteralPath $env:TVAI_APP_EXE).VersionInfo.ProductVersion"],
                                  env=dict(os.environ, TVAI_APP_EXE=str(APP / "Topaz Video AI.exe"))).decode().strip()
    if (app_version != "5.3.1.0" or model["gui"]["name"] != "Gaia - Computer Generated"
            or (model["shortName"], model["version"], model["frames"]) != ("gcg", "5", 5)
            or not any(DATA.glob("gcg-v5-*-2x-*.tz"))):
        raise RuntimeError("Need Topaz Video AI 5.3.1 and local Gaia CG v5 2x")
    holds = json.loads(PLAN.read_text(encoding="utf8"))["holds"]
    if not holds or holds != sorted(set(holds)) or not all(type(i) is int and 0 < i < 54 for i in holds):
        raise ValueError("Invalid zero-based hold frames")
    src, audio = probe(SRC)
    if ((src["width"], src["height"], src["avg_frame_rate"], src["nb_read_frames"]) !=
            (1024, 576, "24/1", "54") or audio["codec_name"] != "aac"):
        raise ValueError("Expected 54 frames at 1024x576 / 24 fps with AAC")
    start = time.monotonic()
    env = dict(os.environ, TVAI_MODEL_DIR=os.path.join(META, ""), TVAI_MODEL_DATA_DIR=os.path.join(DATA, ""))
    cmd = [APP / "ffmpeg.exe", *enhance.FF, "-i", SRC, "-map", "0:v:0", "-vf", VF,
           "-fps_mode", "passthrough", "-pix_fmt", "yuv420p", "-f", "rawvideo", "pipe:1"]
    raw = sp.check_output(cmd, env=env)
    if len(raw) != 54*SIZE:
        raise RuntimeError(f"Unexpected raw stream size {len(raw)}")
    seconds = round(time.monotonic()-start, 3)
    print(f"Gaia CG rendered 54 frames in {seconds}s, GPU released", flush=True)
    # All original frames reach the five-frame network. Only the final exposure
    # stage repeats its previous image for frames on the camera hold list.
    frames = []
    for n in range(54):
        frames.append(frames[-1] if n in holds else memoryview(raw)[n*SIZE:(n+1)*SIZE])
    # Limit predictions to the last picture. Give duplicate inputs a large
    # residual threshold to code them as skips. Check equality after decoding.
    params = "bframes=0:ref=1:scenecut=0:weightp=0:zones=" + "/".join(f"{n},{n},q=51" for n in holds)
    enc = enhance._encoder(SRC, DEST, 1024, 576, "yuv420p")
    enc[enc.index("-crf")+1] = "12"
    enc[-1:-1] = ["-x264-params", params]
    DEST.parent.mkdir(parents=True, exist_ok=True)
    sp.run(enc, input=b"".join(frames), check=True)
    video, copied = probe(DEST)
    digest = aac(SRC)
    if (digest != aac(DEST) or copied != audio or
            (video["width"], video["height"], video["avg_frame_rate"], video["nb_read_frames"],
             video["pix_fmt"], video["color_space"], video["color_range"]) !=
            (2048, 1152, "24/1", "54", "yuv420p", "bt709", "tv")):
        raise RuntimeError("Video or AAC verification failed")
    hashes = sp.check_output(["ffmpeg", *enhance.FF, "-i", DEST, "-map", "0:v:0", "-fps_mode",
                              "passthrough", "-f", "framehash", "-"]).decode().splitlines()
    hashes = [line.split(",")[-1].strip() for line in hashes if line and line[0] != "#"]
    repeated = [i for i in range(1, len(hashes)) if hashes[i] == hashes[i-1]]
    if len(hashes) != 54 or repeated != holds:
        raise RuntimeError(f"Decoded holds mismatch {repeated} vs {holds}")
    report = dict(source="inputs/source.mp4", input_sha256=sha(SRC), source_json_sha256=sha(PLAN),
                  version=f"Topaz Video AI {app_version}", model=model["gui"]["name"], id="gcg-5",
                  model_json_sha256=sha(meta), window_frames=model["frames"], native_scale=2,
                  filter=VF, gaia_seconds=seconds, frames_processed=54, holds=holds,
                  decoded_identical_to_previous=repeated, video="libx264 CRF 12 medium",
                  x264_params=params, streams=[video, copied], audio="AAC stream copy",
                  aac_sha256=digest, sha256=sha(DEST), output="exports/gaia.mp4")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("x", encoding="utf8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"Verified {len(repeated)} exact holds and unchanged AAC", flush=True)


if __name__ == "__main__":
    main()
