"""按 funk_cut 编译的源帧号串流剪辑 CFR 素材。全片仅压制一次。"""

import os
from pathlib import Path
import subprocess
import tempfile


FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
SR = 48000
BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-color_range", "tv"]


def _audio(plan, root, pcm):
    # 先重采样再按样本取段。单独保留浮点 PCM 可检查尾音，无需靠容器时长估算。
    start = round(plan["audio_in_s"] * SR)
    length = round(plan["frames"] * SR / plan["fps"])
    trim = f"aresample={SR},atrim=start_sample={start}:end_sample={start + length},asetpts=N/SR/TB"
    result = subprocess.run([
        *FFMPEG, "-i", root / plan["audio"], "-map", "0:a:0", "-af", trim,
        "-ac", "2", "-ar", str(SR), "-f", "f32le", pcm,
    ], capture_output=True)
    if result.returncode:
        raise ValueError("音轨解码失败 " + result.stderr.decode("utf8", "replace")[-500:])
    missing = length - pcm.stat().st_size // 8  # 双声道，每声道 4 字节
    if missing < 0 or missing >= length or missing * plan["fps"] >= SR:
        raise ValueError(f"音轨长度不匹配，还差 {missing} 个立体声样本，请检查混音或入点")
    if missing:
        with pcm.open("ab") as file:
            file.write(bytes(missing * 8))


def _write_shot(shot, root, width, height, sink):
    indices = shot["indices"]
    first, last = indices[0], indices[-1]
    # CFR 容器时间基可能舍入到两帧之间。提前半帧寻到关键帧，按 PTS
    # 丢弃目标之前的帧，此后只数实际解码帧，不用 fps 滤镜修正时间。
    cut = f"{max(0, (first - .5) / shot['source_fps']):.9f}"
    x, y, w, h = shot["rect"]
    # 同比例、偶数边界的镜头可以直接缩放，避免 4:2:0 → 4:4:4 → 4:2:0
    # 的重复采样抹掉彩色细线。奇数裁切或居中补边时仍需逐像素定位。
    aligned = w * height == h * width and all(n % 2 == 0 for n in (x, y, w, h))
    pre = "" if aligned else "format=yuv444p,"
    post = "" if aligned else f"format=yuv444p,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
    # 时间基与帧周期相同的片源若直接 trim，半帧边界可能被舍入到前一帧。
    vf = (
        f"settb=AVTB,trim=start={cut},setpts=PTS-STARTPTS,{pre}crop={w}:{h}:{x}:{y},"
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2:"
        f"flags=lanczos:out_color_matrix=bt709:out_range=tv,{post}format=yuv420p"
    )
    command = [
        *FFMPEG, "-copyts", "-start_at_zero", "-noaccurate_seek", "-ss", cut,
        "-threads", "4", "-noautorotate", "-i", root / shot["path"], "-map", "0:V:0",
        "-filter_threads", "3", "-vf", vf, "-frames:v", str(last - first + 1),
        "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1",
    ]
    size = width * height * 3 // 2
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        current = first - 1
        for target in indices:
            while current < target:
                frame = decoder.stdout.read(size)
                current += 1
                if len(frame) != size:
                    raise ValueError(f"{shot['path']} 源帧 {current} 解码不完整")
            sink.write(frame)
        if decoder.wait():
            raise ValueError(f"{shot['path']} 镜头解码失败")


def render(plan: dict, root: Path, output: Path, *, preview: bool) -> None:
    """试剪减半长宽，帧序、帧率、配乐位置保持一致。已有目标一律保留。"""
    root, output = Path(root).resolve(), Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"文件已存在，请换版本名 {output}")
    if sum(len(s["indices"]) for s in plan["shots"]) != plan["frames"]:
        raise ValueError("取帧表总长与成片帧数不符")
    divisor = 2 if preview else 1
    width, height = plan["width"] // divisor, plan["height"] // divisor
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".funk-") as folder:
        pcm, video = Path(folder) / "mix.pcm", Path(folder) / "render.mp4"
        _audio(plan, root, pcm)
        command = [
            *FFMPEG, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{width}x{height}",
            # 裸帧管道不携带颜色标签。声明已转换的矩阵，防止编码器再转换一次。
            "-framerate", str(plan["fps"]), *BT709, "-i", "pipe:0",
            "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", pcm,
            "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-threads:v", "8",
            "-preset", "veryfast" if preview else "fast", "-crf", "21" if preview else "16",
            *BT709,
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", video,
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            for shot in plan["shots"]:
                _write_shot(shot, root, width, height, encoder.stdin)
        if encoder.returncode:
            raise ValueError("成片编码失败，请检查 FFmpeg 的 libx264 和 AAC 支持")
        # 同卷硬链接原子发布；即使渲染期间同名文件出现也不会覆盖。
        os.link(video, output)
