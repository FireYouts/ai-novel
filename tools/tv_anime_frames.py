"""Make review indexes for 24 fps TV cuts. Never change source video, timing or audio."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw


def signatures(movie):
    """Hash native decoded planes before any scaling. Reject incomplete or irregular timelines."""
    probe = json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
        "-show_entries", "frame=best_effort_timestamp_time,width,height,pix_fmt,color_range,color_space",
        "-of", "json", str(movie)]))
    frames = probe["frames"]
    if not frames:
        raise ValueError("缺少视频帧")
    fmt = {(f["width"], f["height"], f["pix_fmt"], f.get("color_range"), f.get("color_space"))
           for f in frames}
    if len(fmt) != 1 or any(abs(float(f["best_effort_timestamp_time"])-i/24) > .00001
                            for i, f in enumerate(frames)):
        raise ValueError("画面格式变化或时间戳不符，请直接复查原片")
    lines = sp.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-noautorotate", "-i", str(movie),
        "-map", "0:v:0", "-fps_mode", "passthrough", "-hash", "sha256", "-f", "framehash", "-"
    ], text=True).splitlines()
    hashes = [line.split(",")[-1].strip() for line in lines if line and not line.startswith("#")]
    if len(hashes) != len(frames) or any(not re.fullmatch("[0-9a-f]{64}", h) for h in hashes):
        raise ValueError("逐帧摘要不完整")
    return hashes, (frames[0]["width"], frames[0]["height"])


def spans(hashes, start, stop, full=False):
    if not 0 <= start < stop <= len(hashes):
        raise ValueError("复查范围须为原片帧号，前闭后开")
    result = []
    for i in range(start, stop):
        if not full and result and hashes[i] == hashes[i-1]:
            result[-1][1] += 1
        else:
            result.append([i, i+1])
    return result


def sheets(movie, folder, groups, size):
    # Only the local preview sheets are downscaled. Detailed crops and listening remain separate.
    w = 272 if size[0] >= size[1] else max(1, round(272 * size[0] / size[1]))
    h = round(w * size[1] / size[0])
    cols, rows = (6, 3) if w >= h else (8, 2)
    step = cols * rows
    args = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-noautorotate", "-i", str(movie),
            "-map", "0:v:0", "-vf", f"scale={w}:{h}:flags=lanczos", "-fps_mode", "passthrough",
            "-frames:v", str(groups[-1][1]), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    names = []
    with sp.Popen(args, stdout=sp.PIPE) as proc:
        try:
            pos = 0
            for i in range(groups[-1][1]):
                buf = proc.stdout.read(w*h*3)
                if len(buf) != w*h*3:
                    raise ValueError(f"缩图解码中断于 F{i}")
                if pos == len(groups) or i != groups[pos][0]:
                    continue
                slot = pos % step
                if not slot:
                    height = (min(len(groups)-pos, step)+cols-1)//cols
                    sheet = Image.new("RGB", (cols*w, height*(h+18)), "#102334")
                    draw = ImageDraw.Draw(sheet)
                x, y = (slot % cols)*w, (slot // cols)*(h+18)
                sheet.paste(Image.frombytes("RGB", (w, h), buf), (x, y+18))
                n = groups[pos][1]-i
                title = f"F{i:03}" + (f"-{i+n-1:03}  x{n}" if n > 1 else "")
                draw.text((x+7, y+2), title, fill="#e3f7f9")
                pos += 1
                if slot == step-1 or pos == len(groups):
                    names.append(f"frames{len(names)}.jpg")
                    sheet.save(folder/names[-1], quality=94, subsampling=0)
            if proc.wait() or pos != len(groups):
                raise ValueError("复查索引不完整")
        finally:
            if proc.poll() is None:
                proc.kill()
    return names, step


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(movie, out, *, full=False, focus=None):
    if out.exists():
        raise FileExistsError(out)
    before = sha(movie)
    hashes, size = signatures(movie)
    start, stop = focus or (0, len(hashes))
    groups = spans(hashes, start, stop, full)
    out.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)/"review"
        folder.mkdir()
        names, page = sheets(movie, folder, groups, size)
        if sha(movie) != before:
            raise ValueError("生成索引时源片已变化")
        index = dict(sha256=before, fps=24, canvas=size, frames=len(hashes), range=[start, stop],
                     full=full, decoded_sha256=hashes, spans=groups, page_size=page,
                     pages={name:sha(folder/name) for name in names})
        (folder/"index.json").write_text(json.dumps(index, indent=2)+"\n", encoding="utf8")
        folder.rename(out)
    return dict(frames=stop-start, tiles=len(groups), pages=len(names), index=str(out/"index.json"),
                instruction="按原片帧号复查，区间前闭后开。必须完整看听原片，疑点用 --full --focus 起止帧另取索引。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--full", action="store_true", help="逐帧展开，包含相同曝光")
    parser.add_argument("--focus", nargs=2, type=int, metavar=("START", "STOP"))
    a = parser.parse_args()
    print(json.dumps(build(a.movie.resolve(), a.out, full=a.full, focus=a.focus), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, sp.SubprocessError) as e:
        sys.exit(f"帧索引失败，请复查原片。{e}")
