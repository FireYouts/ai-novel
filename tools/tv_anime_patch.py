"""Register translated drawings and composite them on the original 24 fps exposures."""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory


FF = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-n"]
FPS = 24


def _video(path):
    raw = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams",
                           "-of", "json", str(path)])
    video, = json.loads(raw)["streams"]
    if Fraction(video["avg_frame_rate"]) != FPS:
        raise ValueError("局部配准与合成需要 24 fps 原片")
    return video


def _mask(group):
    w, h, _, _ = group["crop"]
    return group.get("mask") or [w/2, h/2, w/2, h/2]


def _region(group):
    """Use the inner face of the mask, excluding the feathered edge and most background."""
    w, h, x, y = group["crop"]
    cx, cy, rx, ry = _mask(group)
    x0 = x + max(0, math.floor(cx - .65*rx))
    y0 = y + max(0, math.floor(cy - .65*ry))
    x1 = x + min(w, math.ceil(cx + .65*rx))
    y1 = y + min(h, math.ceil(cy + .65*ry))
    return x0, y0, x1, y1


def _match(target, plane, x, y, radius):
    """Integer translation minimizing squared luma error. Search only valid windows."""
    import numpy as np
    from scipy.signal import fftconvolve

    if not np.ptp(target):
        return [0, 0]
    h, w = target.shape
    left, top = max(x-radius, 0), max(y-radius, 0)
    patch = plane[top:y+h+radius, left:x+w+radius].astype(np.float64)
    integral = np.pad((patch*patch).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    sums = integral[h:, w:] - integral[:-h, w:] - integral[h:, :-w] + integral[:-h, :-w]
    # The target norm is constant. Round away FFT noise before breaking ties by distance.
    error = np.rint(sums - 2*fftconvolve(patch, target[::-1, ::-1], mode="valid"))
    dy, dx = np.nonzero(error == error.min())
    dx, dy = dx + left-x, dy + top-y
    best = np.argmin(dx*dx + dy*dy)
    return [int(dx[best]), int(dy[best])]


def _luma(path, width, height, count):
    import numpy as np

    cmd = [*FF, "-threads", "2", "-i", str(path), "-map", "0:v:0", "-vf", "extractplanes=y",
           "-frames:v", str(count), "-fps_mode", "passthrough", "-pix_fmt", "gray",
           "-threads", "1", "-f", "rawvideo", "-"]
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        for n in range(count):
            raw = proc.stdout.read(width*height)
            if len(raw) != width*height:
                raise ValueError(f"配准参考视频在 F{n} 提前结束")
            yield np.frombuffer(raw, dtype=np.uint8).reshape(height, width)
        if proc.wait():
            raise RuntimeError("参考视频解码失败")


def register(reference: Path, groups: list[dict], holds: list[int]) -> list[list[list[int]]]:
    """Return one [dx,dy] per source frame per group, relative to its first span start."""
    import numpy as np

    held = set(holds)
    offsets = []
    anchors, starts = defaultdict(list), defaultdict(list)
    for i, group in enumerate(groups):
        cells = group["cells"]
        start, stop = cells[0]["span"][0], cells[-1]["span"][1]
        offsets.append([[0, 0] for _ in range(stop-start)])
        if group.get("track", 0):
            for j, cell in enumerate(cells):
                anchors[cell["frame"]].append((i, j))
                starts[cell["span"][0]].append((i, j))
    if not anchors:
        return offsets
    video = _video(reference)
    w, h = video["width"], video["height"]
    # Two sequential reads support references late in a span. Only small reference
    # windows go to disk. In RAM retain one decoded plane and the active templates.
    with TemporaryDirectory(prefix="tv-register-") as tmp:
        for n, plane in enumerate(_luma(reference, w, h, max(anchors)+1)):
            for i, j in anchors.get(n, ()):
                x, y, right, bottom = _region(groups[i])
                np.save(Path(tmp)/f"{i}-{j}.npy", plane[y:bottom, x:right])
        active = {}
        count = max(groups[i]["cells"][j]["span"][1] for rows in starts.values() for i, j in rows)
        for n, plane in enumerate(_luma(reference, w, h, count)):
            for i, j in starts.get(n, ()):
                active[i] = (groups[i]["cells"][j], np.load(Path(tmp)/f"{i}-{j}.npy"))
            for i, (cell, target) in list(active.items()):
                group = groups[i]
                k = n - group["cells"][0]["span"][0]
                if n in held:
                    offsets[i][k] = offsets[i][k-1][:] if k else [0, 0]
                elif n != cell["frame"]:
                    x, y, _, _ = _region(group)
                    offsets[i][k] = _match(target, plane, x, y, group["track"])
                if n+1 == cell["span"][1]:
                    del active[i]
    return offsets


def _position(start, offsets, axis, origin):
    # A balanced lookup keeps expression depth logarithmic on long moving shots.
    # Overlay's x/y and enable counters can disagree. Use presentation time for both.
    changes = [(start+k, origin+xy[axis]) for k, xy in enumerate(offsets)
               if not k or xy[axis] != offsets[k-1][axis]]

    def lookup(lo, hi):
        if hi-lo == 1:
            return str(changes[lo][1])
        mid = (lo+hi)//2
        return f"if(lt(24*t,{changes[mid][0]-.5}),{lookup(lo, mid)},{lookup(mid, hi)})"

    return lookup(0, len(changes))


def _graph(groups, offsets, matrix, levels, mattes=None):
    # Overlay on 4:4:4 to avoid rounding odd x/y down to chroma sample boundaries.
    # Replicate each input chroma sample into its 2x2 block, then average it back.
    # Explicit matrices prevent an RGB round trip if the plate has no color tags.
    scale = (f"scale=iw:ih:in_range={levels}:out_range={levels}:"
             f"in_color_matrix={matrix}:out_color_matrix={matrix}")
    ops = [f"[0:v:0]settb=1/24,setpts=N,{scale}:flags=neighbor,format=yuv444p[base]"]
    previous = "base"
    matte_index = len(groups)
    for i, (group, placement) in enumerate(zip(groups, offsets)):
        w, h, x, y = group["crop"]
        cells = group["cells"]
        first = cells[0]["span"][0]
        if len(cells) not in (1, 4) or len(placement) != cells[-1]["span"][1]-first:
            raise ValueError("画稿需一格或四格，配准表须覆盖整组")
        if any(len(xy) != 2 or any(type(k) is not int for k in xy) for xy in placement):
            raise ValueError("配准表只接受整数像素偏移")
        cx, cy, rx, ry = _mask(group)
        alpha = (f"255*clip(2.45*(1-pow((X+0.5-{cx})/{rx},4)"
                 f"-pow((Y+0.5-{cy})/{ry},4)),0,1)")
        outputs = "".join(f"[p{i}_{j}]" for j in range(len(cells)))
        ops.append(f"[{i+1}:v:0]format=gbrp,split={len(cells)}{outputs}")
        masked = mattes and mattes[i] is not None
        if masked:
            matte_index += 1
            outputs = "".join(f"[m{i}_{j}]" for j in range(len(cells)))
            ops.append(f"[{matte_index}:v:0]format=gray,split={len(cells)}{outputs}")
            alpha = f"alpha(X,Y)*({alpha})/255"
        for j, cell in enumerate(cells):
            a, b = cell["span"]
            shift = placement[a-first:b-first]
            xp, yp = _position(a, shift, 0, x), _position(a, shift, 1, y)
            name = f"{i}_{j}"
            crop = "" if len(cells) == 1 else f"crop=iw/2:ih/2:{j%2}*iw/2:{j//2}*ih/2:exact=1,"
            layer = (f"[p{name}]{crop}scale={w}:{h}:flags=lanczos:out_color_matrix={matrix}:"
                     f"out_range={levels},format=yuva444p,setsar=1,")
            if masked:
                # The matte follows this cel's offset. Black exposes the actual
                # moving plate at time t, including within a multi-frame exposure.
                ops.append(f"[m{name}]{crop}setsar=1[mask{name}]")
                ops.append(layer[:-1]+f"[src{name}]")
                layer = f"[src{name}][mask{name}]alphamerge,"
            ops.append(layer +
                       f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='{alpha}':i=nearest[ink{name}]")
            ops.append(f"[{previous}][ink{name}]overlay=x='{xp}':y='{yp}':format=yuv444:"
                       f"enable='between(24*t,{a-.5},{b-.5})':eof_action=repeat[c{name}]")
            previous = f"c{name}"
    ops.append(f"[{previous}]{scale}:flags=area:out_h_chr_pos=128:out_v_chr_pos=128,format=yuv420p[out]")
    return ";\n".join(ops)


def _expose(decode, encode, size, held):
    """Re-expose the previous complete composite, even across a cel or group boundary."""
    previous = None
    count = 0
    with sp.Popen(decode, stdout=sp.PIPE) as reader, sp.Popen(encode, stdin=sp.PIPE) as writer:
        while frame := reader.stdout.read(size):
            if len(frame) != size:
                raise ValueError("底片解码得到不完整画面")
            if count not in held:
                previous = frame
            writer.stdin.write(previous)
            count += 1
        writer.stdin.close()
        if reader.wait() or writer.wait() or not count:
            raise RuntimeError("局部补画合成失败")
    return count


def compose(base: Path, source: Path, dest: Path, groups: list[dict], sheets: list[Path],
            offsets: list[list[list[int]]], holds: list[int], *, mattes: list[Path | None] | None = None) -> dict:
    """Composite in group order. Keep the original soundtrack, frame count and timing."""
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    if len(groups) != len(sheets) or len(groups) != len(offsets):
        raise ValueError("每组须有一张画稿与一份配准表")
    if mattes is not None and len(mattes) != len(groups):
        raise ValueError("逐格蒙版需与补画组对应")
    if any(type(n) is not int or n < 1 for n in holds):
        raise ValueError("停留帧须有前一帧")
    video = _video(base)
    w, h = video["width"], video["height"]
    if video["pix_fmt"] != "yuv420p" or w % 2 or h % 2:
        raise ValueError("高清底片需要偶数画幅的 yuv420p 视频")
    colors = {"colorspace": video.get("color_space", "bt709"), "color_range": video.get("color_range", "tv")}
    for key, option in (("color_primaries", "color_primaries"), ("color_transfer", "color_trc")):
        if key in video:
            colors[option] = video[key]
    # Raw frames have no stream side data. Mark the frames themselves, since some
    # encoders ignore output-only transfer and primary tags on untagged raw input.
    tags = ":".join(f"{'range' if key == 'color_range' else key}={value}" for key, value in colors.items())
    graph = _graph(groups, offsets, colors["colorspace"], colors["color_range"], mattes)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="tv-patch-", dir=dest.parent) as tmp:
        work = Path(tmp)
        script, output = work/"graph.txt", work/"output.mp4"
        script.write_text(graph, encoding="ascii")
        decode = [*FF, "-filter_complex_threads", "2", "-threads", "2", "-i", str(base)]
        for sheet in [*sheets, *(m for m in mattes or [] if m is not None)]:
            decode.extend(["-threads", "1", "-i", str(sheet)])
        decode += ["-/filter_complex", str(script), "-map", "[out]", "-fps_mode", "passthrough",
                   "-pix_fmt", "yuv420p", "-threads", "1", "-f", "rawvideo", "-"]
        encode = [*FF, "-f", "rawvideo", "-pixel_format", "yuv420p", "-video_size", f"{w}x{h}",
                  "-framerate", "24", "-i", "-", "-i", str(source), "-map", "0:v:0",
                  "-map", "1:a:0", "-c:a", "copy", "-c:v", "libx264", "-crf", "12", "-preset", "medium",
                  "-threads", "4", "-pix_fmt", "yuv420p", "-vf", f"setparams={tags}",
                  "-movflags", "+faststart", str(output)]
        frames = _expose(decode, encode, w*h*3//2, set(holds))
        if (any(n >= frames for n in holds) or any(g["cells"][-1]["span"][1] > frames for g in groups)
                or int(video.get("nb_frames", frames)) != frames):
            raise ValueError("原片帧数与配准区间或停留帧不符")
        # Publish the completed file atomically without replacing another process's output.
        dest.hardlink_to(output)
    return dict(frames=frames, fps=FPS, canvas=[w, h], holds=sorted(set(holds)), colors=colors,
                groups=[dict(crop=g["crop"], cells=g["cells"], mask=_mask(g), track=g.get("track", 0),
                             offsets=xy) for g, xy in zip(groups, offsets)],
                mask_power=4, feather=2.45, sampling="lanczos", hold_mode="repeat_previous_composite",
                codec="libx264", crf=12, preset="medium", pix_fmt="yuv420p", audio="copy")
