"""Check visibility of each 8-bit matte on the final exposure timeline."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

if __package__:
    from .tv_anime_patch import _mask
else:
    from tv_anime_patch import _mask


def cells(path: Path, group: dict) -> list[np.ndarray]:
    """Return the original, unscaled grayscale planes in drawing order."""
    count = len(group["cells"])
    if count not in (1, 4):
        raise ValueError("蒙版须与单格或四格画稿对应")
    side = 1 if count == 1 else 2
    w, h = group["crop"][:2]
    try:
        with Image.open(path) as image:
            if (image.format != "PNG" or image.mode != "L" or image.n_frames != 1
                    or image.size != (side*w, side*h)):
                raise ValueError(f"蒙版需 {side*w}×{side*h} 的单张 8 位灰度 PNG")
            return [np.array(image.crop((x, y, x+w, y+h)), dtype=np.uint8)
                    for y in range(0, image.height, h) for x in range(0, image.width, w)]
    except OSError as exc:
        raise ValueError(f"无法读取蒙版 {path}") from exc


def validate(path: Path, group: dict, canvas, offsets=None) -> None:
    """Use per-cel shifts before tracking, then the supplied final per-frame offsets."""
    planes = cells(path, group)
    if all(plane.min() > 0 for plane in planes):
        raise ValueError("蒙版需包含保留底片的黑区")
    w, h, x, y = group["crop"]
    width, height = canvas
    cx, cy, rx, ry = _mask(group)
    # Match patch._graph's pixel centers, fourth-power falloff and 8-bit alpha.
    fx = ((np.arange(w) + .5 - cx) / rx)**4
    fy = ((np.arange(h) + .5 - cy) / ry)**4
    feather = np.clip(2.45 * (1 - fx - fy[:, None]), 0, 1)
    rows = group["cells"]
    if offsets is None:
        positions = group.get("shifts", [[0, 0]] * len(rows))
        expected = len(rows)
    else:
        positions = offsets
        first = rows[0]["span"][0]
        expected = rows[-1]["span"][1] - first
    if (not isinstance(positions, (list, tuple)) or len(positions) != expected
            or any(not isinstance(p, (list, tuple)) or len(p) != 2
                   or any(type(v) is not int for v in p) for p in positions)):
        raise ValueError("蒙版位移须与格数或实际帧数对应，使用整数像素 [dx,dy]")

    for i, (plane, cell) in enumerate(zip(planes, rows)):
        # Qwen thresholds regeneration at .5. Ordinary compositing preserves soft alpha.
        active = plane * feather >= 1
        if group.get("inpaint"):
            if plane.max() < 128:
                raise ValueError(f"第 {i+1} 格重绘蒙版峰值需至少 128，二值蒙版请用 0 和 255")
            active &= plane >= 128
        if not active.any():
            raise ValueError(f"第 {i+1} 格蒙版与羽化裁区没有有效重叠")
        indices = (i,) if offsets is None else range(cell["span"][0]-first, cell["span"][1]-first)
        for k in indices:
            dx, dy = positions[k]
            left, top = x + dx, y + dy
            if 0 <= left <= width-w and 0 <= top <= height-h:
                continue
            x0, x1 = max(0, -left), min(w, width-left)
            y0, y1 = max(0, -top), min(h, height-top)
            if x0 >= x1 or y0 >= y1 or not active[y0:y1, x0:x1].any():
                frame = "" if offsets is None else f" F{first+k:03}"
                raise ValueError(f"第 {i+1} 格{frame} 位移后可画区完全超出画布")
