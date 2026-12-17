"""Extract shot S01. Validate the first 54 decoded YUV frames byte for byte."""
import hashlib, json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / "t-20261217-073721-905dc0a3"
original = OLD / "exports/v001/film.mp4"
N = 54
for folder in ["inputs", "exports", "results", "revisions"]:
    (ROOT / folder).mkdir(exist_ok=True)
src = ROOT / "inputs/source.mp4"
sha = hashlib.sha256(original.read_bytes()).hexdigest()
assert sha == "559764ce1d40a31e5182659669d5df68071aa306f02139502f651e83f9393a34"
if not src.exists():
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-n", "-i", original, "-t", "2.25",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "0", "-pix_fmt", "yuv420p",
                    "-colorspace", "bt709", "-color_range", "tv", "-c:a", "copy",
                    "-movflags", "+faststart", src], check=True)
def digest(path):
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-frames:v", str(N),
                                    "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"])
    assert len(data) == 1024*576*3//2*N
    return hashlib.sha256(data).hexdigest()
yuv = digest(src)
assert yuv == digest(original)
exp = json.loads((OLD / "inputs/turn-v2.json").read_text(encoding="utf-8"))["exposures"][:N]
assert len(exp) == N
meta = dict(shot="S01", original=original.relative_to(ROOT.parent).as_posix(),
            sha256=sha, yuv420p_sha256=yuv, frames=N, fps=24, duration=2.25, exposures=exp,
            holds=[i for i in range(1, N) if exp[i] == exp[i-1]])
(ROOT / "inputs/source.json").write_text(json.dumps(meta, indent=2)+"\n", encoding="utf8")
print(meta)
