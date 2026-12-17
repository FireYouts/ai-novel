"""Play the same 124-frame event, then replay F36–119 at half speed."""
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / "exports" / "handoff-comparison.mp4"
out.parent.mkdir(exist_ok=True)
font = r"C\:/Windows/Fonts/msyhbd.ttc"


def title(text, x, y, size, color):
    return (f"drawtext=fontfile='{font}':text='{text}':fontsize={size}:"
            f"fontcolor=0x{color}:x={x}:y={y}")


sources = [
    ("results/S01/v001/take.mp4", "A", "H3    原画引导"),
    ("results/S01/v002/take.mp4", "B", "H3    原画 + 三维运动参考"),
    ("inputs/handoff.mp4", "REF", "Blender    动作预演"),
    ("results/S01/v003/take.mp4", "C", "Blender    直接渲染"),
]
args = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-n"]
filters = []
for i, (filename, key, name) in enumerate(sources):
    args += ["-i", str(root / filename)]
    filters.append(f"[{i}:v]trim=end_frame=124,setpts=PTS-STARTPTS,"
                   "scale=768:432:flags=lanczos,setsar=1,pad=784:500:8:60:0x111D31,"
                   + title(key, 18, 17, 24, "8DEEDF") + ","
                   + title(name, 95, 16, 24, "F5F5F0") + f"[p{i}]")
filters.extend([
    "[p0][p1][p2][p3]xstack=inputs=4:layout=0_0|784_0|0_500|784_500,"
    "pad=1568:1072:0:72:0x0A1324," + title("站台失物     /     接稳，再松手", 28, 19, 31, "FFFFFF")
    + "," + title(r"F  %{eif\:n\:d\:3}", 1400, 20, 28, "8DEEDF") + ",split=2[full][part]",
    "[full]" + title("原速    ·    共用拟音", 994, 24, 23, "B3C5DF") + "[normal]",
    "[part]trim=start_frame=36:end_frame=120,setpts=2*(PTS-STARTPTS),"
    "tpad=stop_mode=clone:stop=1,fps=24,trim=end_frame=168,"
    + title("半速回放    ·    静音", 994, 24, 23, "FFDBA0") + "[slow]",
    "[normal][slow]concat=n=2:v=1:a=0[v]",
    "[3:a]aresample=48000,atrim=end_sample=248000,apad=whole_len=584000[a]"
])
subprocess.run([*args, "-filter_complex", ";".join(filters), "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-threads", "4", "-crf", "15", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
