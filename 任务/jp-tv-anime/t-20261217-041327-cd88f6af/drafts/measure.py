"""Find the case by its saturated blue, then verify candidate frames visually."""
import json
from pathlib import Path
import subprocess

import numpy as np

root = Path(__file__).resolve().parents[1]


def measure(source):
    data = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(root / source), "-an", "-vf", "scale=512:288:flags=area",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
    ])
    frames = np.frombuffer(data, dtype=np.uint8).reshape(-1, 288, 512, 3)
    if len(frames) != 124:
        raise ValueError("expected 124 frames")
    result = []
    for frame, rgb in enumerate(frames):
        r, g, b = rgb.astype(np.int16).transpose(2, 0, 1)
        mask = (b > 176) & (b - g > 65) & (b - r > 103) & (g > 83) & (r < 124)
        mask[:41] = False
        # Locate the outermost columns supported by more than eight blue pixels.
        cols = np.flatnonzero(mask.sum(axis=0) > 8)
        result.append(dict(frame=frame, area=int(mask.sum()),
                           span=[int(cols[0]), int(cols[-1])] if len(cols) else None))
    return result


if __name__ == "__main__":
    sources = dict(A="results/S01/v001/take.mp4", B="results/S01/v002/take.mp4",
                   C="results/S01/v003/take.mp4", previz="inputs/handoff.mp4")
    report = {key: measure(src) for key, src in sources.items()}
    for key, samples in report.items():
        print(key, "last detected", next(s for s in reversed(samples) if s["span"]))
        print([(s["frame"], s["area"]) for s in samples if s["frame"] in (0, 64, 76, 80, 84, 88, 96, 104, 108, 110, 120)])
    (root / "results/blue.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
