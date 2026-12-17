"""Split a silent 24 fps timeline for V3.5. Keep frame hashes and sample positions exact."""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
from tempfile import TemporaryDirectory

from tools import tv_anime as tv
from plan import CANVAS, FPS, MIX, N, ranges

BASE = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-xerror", "-threads", "4"]
SPF = 48000 // FPS


def probe(path, *args):
    return json.loads(subprocess.check_output(["ffprobe", "-v", "error", *args, "-of", "json", path]))


def pictures(path):
    result = subprocess.check_output([*BASE, "-i", path, "-map", "0:v:0", "-fps_mode", "passthrough",
                                      "-hash", "sha256", "-f", "framehash", "-"], text=True)
    return [line.rsplit(",", 1)[1].strip() for line in result.splitlines() if line and line[0] != "#"]


def pcm(path):
    return subprocess.check_output([*BASE, "-i", path, "-map", "0:a:0", "-f", "s16le", "-"])


def sound(path):
    stream, = probe(path, "-select_streams", "a:0", "-show_streams")["streams"]
    tv.require((stream["sample_rate"], stream["channels"]) == ("48000", 2), "混音须为48k立体声")
    raw = pcm(path)
    tv.require(len(raw) == N*SPF*4, "音轨需32秒整")
    return raw


def source(path, final):
    stream, = probe(path, "-select_streams", "v:0", "-show_streams")["streams"]
    size = [stream["width"], stream["height"]]
    tv.require(size[0]*9 == size[1]*16 and (not final or size == CANVAS), f"画幅有误 {size}")
    tv.require(all(Fraction(stream[k]) == FPS for k in ("avg_frame_rate", "r_frame_rate")), "需恒定24帧")
    frames = probe(path, "-select_streams", "v:0", "-show_frames",
                   "-show_entries", "frame=key_frame,best_effort_timestamp_time")["frames"]
    tv.require(len(frames) == N and all(
        abs(float(f["best_effort_timestamp_time"])-i/FPS) < .00001 for i, f in enumerate(frames)
    ), f"视频需从零点连续到第{N-1}帧")
    return size, {i for i,f in enumerate(frames) if f["key_frame"]}, stream


def split(root, final):
    full = "inputs/animated.mp4" if final else "inputs/previs.mp4"
    folder = "inputs/sync" if final else "inputs/previs"
    video, mix, out = [tv.asset(root, f) for f in (full, MIX, folder)]
    sig = dict(video=full, video_sha256=tv.digest(video), fps=FPS, spans=list(map(list, ranges())))
    if final:
        sig.update(mix=MIX, mix_sha256=tv.digest(mix))
    if out.exists():
        record = tv.READ(out/"split.json")
        tv.require(sig == record["inputs"], f"输入已更改，请先为旧版 {folder} 留档")
        files = record["outputs"]
        tv.require(len(files) == len(sig["spans"]) and
                   all(tv.digest(tv.asset(out,f["file"])) == f["sha256"] for f in files),
                   f"旧版 {folder} 文件不再完整")
        return dict(folder=folder, reused=True)
    size, keys, info = source(video, final)
    reference = pictures(video) if final else []
    audio = sound(mix) if final else b""
    results = []
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/"clips"
        stage.mkdir()
        for sid, a, b in ranges():
            # Copy only when each end is an independently decodable boundary.
            copy = (info["codec_name"] == "h264" and a in keys and (b in keys or b == N)
                    and not info.get("has_b_frames"))
            name = sid + (".mov" if final else ".mp4")
            dest = stage/name
            args = [*BASE, "-ss", f"{a/FPS:.9f}", "-i", video]
            if final:
                args += ["-i", mix, "-map", "0:v:0", "-map", "1:a:0", "-af",
                         f"atrim=start_sample={a*SPF}:end_sample={b*SPF},asetpts=N/SR/TB",
                         "-c:a", "pcm_s16le"]
            else:
                args += ["-map", "0:v:0", "-an"]
            if copy:
                args += ["-c:v", "copy"]
            else:
                args += ["-c:v", "libx264", "-preset", "veryfast", "-threads:v", "4",
                         "-crf", "0" if final else "14", "-pix_fmt", info["pix_fmt"]]
            subprocess.run([*args, "-t", f"{(b-a)/FPS:.9f}", "-movflags", "+faststart", dest], check=True)
            tv.external_source(dest, size, b-a)
            row = dict(file=name, edit=[a,b], video="copy" if copy else ("lossless" if final else "preview"))
            if final:
                hashes = pictures(dest)
                raw = pcm(dest)
                tv.require(len(hashes) == b-a and hashes == reference[a:b], f"{sid} 切段像素不符")
                tv.require(raw == audio[a*SPF*4:b*SPF*4], f"{sid} 切段声音不符")
                row.update(frames_checked=len(hashes),
                           pcm_sha256=hashlib.sha256(raw).hexdigest(),
                           samples=[a*SPF, b*SPF])
            row.update(sha256=tv.digest(dest), bytes=dest.stat().st_size)
            results.append(row)
            print(sid, name, row["video"], row["bytes"], flush=True)
        tv.require(sig["video_sha256"] == tv.digest(video) and
                   (not final or sig["mix_sha256"] == tv.digest(mix)), "拆分过程中源文件变动")
        tv.WRITE(stage/"split.json", dict(inputs=sig, outputs=results))
        try:
            stage.rename(out)
        except PermissionError:
            # Windows readers may still hold a file handle after the stream probe.
            shutil.copytree(stage,out)
            tv.require(all(tv.digest(out/f['file'])==f['sha256'] for f in results),'复制后片段摘要不一致')
    return dict(folder=folder, clips=len(results), frames=N,
                over_100MB=[r["file"] for r in results if r["bytes"] > 100_000_000])
