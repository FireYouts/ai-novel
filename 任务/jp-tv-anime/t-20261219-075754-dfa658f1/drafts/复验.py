"""Run from any directory with Python 3, Pillow, FFmpeg and this repository."""
import json
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
repo = root.parents[2]
sys.path.insert(0, str(repo))
from tools import tv_anime as tv, tv_anime_layers as layers, tv_anime_directing as stage

output = root / "results"
player = (output / "导演拉片室.html").read_text(encoding="utf-8-sig")
tables = json.loads(re.search(r"(?m)^const archive=(.+);$", player)[1])
for rows, expected, last in zip(tables, [78, 146], [6360, 12709], strict=True):
    assert len(rows) == expected and rows[0][0] == 0 and rows[-1][1] == last
    for i, row in enumerate(rows):
        assert row[0] < row[1] and (not i or rows[i - 1][1] == row[0])
    print("Index", len(rows), last)
source = root.parent / "t-20261219-073327-f59862d3"
shots = tv.READ(source / "drafts/board.json")["shots"]
design = tv.READ(root / "drafts/钓台三镜演出.json")
stage.transfer(design, shots)
assert stage.notes(design) == (output / "钓台三镜演出.md").read_text(encoding="utf8")
print("Selected duration", sum(stage.duration(s) for s in shots))
reference = root.parent / "t-20261218-125013-dbf32f11/inputs/keys/v004/S16-24.png"
assert tv.digest(root / "inputs/S16-24.png") == tv.digest(reference)
windows = []
for spec, name in [("视线摄影表", "谁在等她开口"), ("反向视线摄影表", "她在等谁")]:
    src = f"results/{name}.mp4"
    record = layers.render(root, f"inputs/{spec}.json", src, verify=True)
    boxes = record["framing"]
    assert len(boxes) == 72 and all(b == boxes[0] for b in boxes[:16])
    assert all(b == boxes[47] for b in boxes[47:])
    windows.append(boxes)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", str(root / src),
                                   "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"])
    size = 896 * 512
    assert len(raw) == size * 72
    assert raw[:size] != raw[-size:]
    print(name, record["media"], record["sha256"])
assert windows[0][0] != windows[1][0] and windows[0][47:] == windows[1][47:]
for doc in [*output.glob("*.md"), repo / "docs/日式TV动画导演分镜.md"]:
    text = doc.read_text(encoding="utf-8-sig")
    for link in re.findall(r"\]\(([^)\s]+)\)", text):
        if "://" not in link and not link.startswith("#"):
            assert (doc.parent / link.split("#")[0]).is_file(), (doc, link)
print("Verified research links and photography records.")
