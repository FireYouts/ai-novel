"""CPU geometry checks and isolated control images for tiled animation drawings."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.signal import correlate


def _sheet(path, grid):
    with Image.open(path) as image:
        if not isinstance(grid, int) or grid < 1 or image.width % grid or image.height % grid:
            raise ValueError("Expected a square grid of equal, complete cells")
        return image.convert("L")


def _boxes(image, grid):
    w, h = image.width // grid, image.height // grid
    return [(x, y, x+w, y+h) for y in range(0, image.height, h) for x in range(0, image.width, w)]


def _canny(gray, sigma):
    """Sobel gradient, interpolated nonmaximum suppression and connected hysteresis."""
    smooth = ndi.gaussian_filter(gray, sigma)
    dy, dx = (ndi.sobel(smooth, axis=ax)/8 for ax in (0, 1))
    mag = np.hypot(dx, dy)
    step = np.stack((dy, dx)) / np.maximum(mag, 1e-6)
    xy = np.indices(mag.shape, dtype=np.float32)
    ridge = ((mag > ndi.map_coordinates(mag, xy-step, order=1, mode="nearest")) &
             (mag >= ndi.map_coordinates(mag, xy+step, order=1, mode="nearest")))
    return ndi.binary_propagation(ridge & (mag >= 8/sigma), np.ones((3, 3)),
                                  mask=ridge & (mag >= 3/sigma))


def control_map(guide: Path, dest: Path, kind: str, grid: int = 2):
    """Save RGB PNG. Each cell is filtered independently, with reflected boundaries."""
    if kind not in ("canny", "lineart"):
        raise ValueError("kind must be canny or lineart")
    sheet = _sheet(guide, grid)
    result = Image.new("L", sheet.size)
    scale = max(.8, min(sheet.size) / grid / 512)
    for box in _boxes(sheet, grid):
        gray = np.asarray(sheet.crop(box), np.float32)
        if kind == "canny":
            ink = _canny(gray, 1.15*scale).astype(np.uint8)*255
        else:
            # XDoG with equal DC weights and a soft threshold on the dark side.
            dog = ndi.gaussian_filter(gray, .8*scale) - ndi.gaussian_filter(gray, 1.7*scale)
            ink = (255*(1+np.tanh(np.minimum(dog+1.3, 0)/4))).round().astype(np.uint8)
        result.paste(Image.fromarray(ink), box)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as fp:
        result.convert("RGB").save(fp, format="PNG")
    return dict(kind=kind, algorithm="Canny" if kind == "canny" else "XDoG",
                size=list(sheet.size), grid=grid, scale=round(scale, 5))


# All distances below are fractions of the original drawing's width and height.
# A fixed lattice gives the same tolerances for unequal guide and output sizes.
_N, _STEP, _HALF, _R = 256, 32, 24, 16
# A sudden extra displacement is more visible than a persistent drawing difference.
# At 256 samples, accept two pixels of correlated change but flag a three-pixel jump.
_LIMITS = dict(min_match=.55, min_support=.65, min_agreement=.72, max_offset=.012,
               max_span=.026, max_local=.019, max_step=.01, max_local_step=.01)


def _field(image):
    """Clipped, signed gradient vectors. Brightness offsets have no effect."""
    gray = np.asarray(image.resize((_N, _N), Image.Resampling.LANCZOS), np.float32)
    p = ndi.gaussian_filter(gray, 1.1)
    g = (ndi.sobel(p, axis=1)+1j*ndi.sobel(p, axis=0))/8
    length = np.abs(g)
    return g * (np.clip((length-2)/14, 0, 1) / np.maximum(length, 1e-6))


def _evidence(g):
    # A blank cell or one straight edge cannot constrain both axes.
    xy = np.stack((g.real.ravel(), g.imag.ravel()))
    small, large = np.linalg.eigvalsh(xy @ xy.T)
    y, x = np.where(np.abs(g) > .22)
    return bool(small >= max(18, large*.025) and len(x) >= 120
                and min(np.ptp(x), np.ptp(y)) >= _N/5)


def _agreement(a, b):
    """Fraction of strong contours with a nearby contour in the other drawing."""
    a, b = np.abs(a), np.abs(b)
    distance = ndi.distance_transform_edt(b < .18)
    return float(np.mean(distance[a >= .22] <= 4))


def _matches(a, b):
    # Each template searches the corresponding neighbourhood of its own panel.
    # Normalise by both local energies. For a straight line, score only the
    # displacement component across the line, never arbitrary drift along it.
    side = 2*_HALF+1
    ref = np.pad(a, _HALF)
    other = np.pad(b, _HALF+_R)
    squares = ndi.uniform_filter(np.abs(other)**2, side, mode="constant") * side**2
    centers = range(_STEP//2, _N, _STEP)
    shifts = np.full((len(centers), len(centers), 2), np.nan)
    dy, dx = np.mgrid[-_R:_R+1, -_R:_R+1]
    penalty = .003*np.hypot(dx, dy)
    scores = []
    for i, y in enumerate(centers):
        for j, x in enumerate(centers):
            tile = ref[y:y+side, x:x+side]
            energy = np.array([(tile.real**2).sum(), (tile.imag**2).sum()])
            total = energy.sum()
            if total < 12:
                continue
            search = other[y:y+side+2*_R, x:x+side+2*_R]
            power = squares[y+_HALF:y+_HALF+2*_R+1, x+_HALF:x+_HALF+2*_R+1]
            dot = correlate(search, tile, mode="valid", method="fft").real
            score = np.clip(dot / np.sqrt(total*np.maximum(power, 8)), 0, 1)
            pos = np.unravel_index(np.argmax(score-penalty), score.shape)
            scores.append(float(score[pos]))
            if score[pos] >= _LIMITS["min_match"]:
                shifts[i, j] = np.where(energy >= .18*total, [dx[pos], dy[pos]], np.nan)
    return shifts/_N, np.array(scores)


def _coherent(shifts):
    """Largest signed excursion corroborated by at least one adjacent patch."""
    out = np.zeros(2)
    for axis in (0, 1):
        for sign in (-1, 1):
            a = np.nan_to_num(shifts[:, :, axis])*sign
            pair = np.minimum(a, ndi.maximum_filter(a, footprint=[[0,1,0],[1,0,1],[0,1,0]],
                                                     mode="constant"))
            if pair.max() > abs(out[axis]):
                out[axis] = sign*pair.max()
    return out


def _numbers(value):
    return np.round(np.asarray(value, dtype=float), 6).tolist()


def _cell(guide, candidate, index):
    a, b = _field(guide), _field(candidate)
    result = dict(index=index, ok=False, reasons=[])
    if not _evidence(a) or not _evidence(b):
        result["reasons"].append("insufficient_edges")
        return result, None
    shifts, scores = _matches(a, b)
    support = float(np.mean(scores >= _LIMITS["min_match"])) if scores.size else 0.
    agreement = min(_agreement(a, b), _agreement(b, a))
    valid = np.isfinite(shifts)
    result.update(patches=len(scores), support=_numbers(support), agreement=_numbers(agreement),
                  median_match=_numbers(np.median(scores)) if scores.size else None,
                  axis_matches=valid.sum((0, 1)).tolist())
    if valid.sum((0, 1)).min() < 4 or min(valid.any(2).any(d).sum() for d in (0, 1)) < 3:
        result["reasons"].append("insufficient_matches")
        return result, None
    low, offset, high = np.nanpercentile(shifts, (10, 50, 90), axis=(0, 1))
    span = high-low
    local = _coherent(shifts-offset)
    result.update(offset=_numbers(offset), span=_numbers(span), local=_numbers(local))
    for failed, reason in [(support < _LIMITS["min_support"], "low_support"),
                           (agreement < _LIMITS["min_agreement"], "contour_mismatch"),
                           (max(abs(offset)) > _LIMITS["max_offset"], "translation"),
                           (max(span) > _LIMITS["max_span"], "shape_spread"),
                           (max(abs(local)) > _LIMITS["max_local"], "local_deformation")]:
        if failed:
            result["reasons"].append(reason)
    result["ok"] = not result["reasons"]
    return result, (offset, shifts)


def compare(guide: Path, candidate: Path, grid: int = 2):
    """Compare corresponding cells, then changes in their residual displacements.

    Offsets are [right, down] fractions of the source cell dimensions. Each
    transition compares candidate-minus-guide fields, never two raw poses.
    """
    source, drawing = _sheet(guide, grid), _sheet(candidate, grid)
    boxes = zip(_boxes(source, grid), _boxes(drawing, grid))
    return _compare(((source.crop(a), drawing.crop(b)) for a, b in boxes), grid)


def compare_arrays(guide, candidate):
    """Single-cell version for two equal H×W uint8 luma planes or matching crops."""
    return compare_sequence([(guide, candidate)])


def detail(guide, candidate, matte):
    """Look for a moved feature too small to be supported by two whole-cell patches."""
    if not (guide.shape == candidate.shape == matte.shape and matte.ndim == 2):
        raise ValueError("Expected equal luma and matte dimensions")
    labels, _ = ndi.label(matte >= 64)
    matches = []
    for k, box in enumerate(ndi.find_objects(labels), 1):
        valid = labels[box] == k
        if valid.sum() < 100 or min(valid.shape) < 8:
            continue
        # Match signed edges, restricted to each editable component. Do not
        # anchor the search to the surrounding plate (which is unchanged).
        h, w = valid.shape
        r = min(32, max(12, round(max(w, h)*.1)))
        top, left = (s.start for s in box)
        region = (slice(max(0, top-r), top+h+r), slice(max(0, left-r), left+w+r))
        pad = [(max(0, r-i), max(0, i+n+r-full))
               for i, n, full in zip((top, left), (h, w), guide.shape)]

        def field(im):
            p = ndi.gaussian_filter(np.pad(im[region].astype(np.float32), pad, mode="edge"), 1.)
            grad = (ndi.sobel(p, axis=1)+1j*ndi.sobel(p, axis=0))/8
            return grad/np.maximum(6., np.abs(grad))

        target = field(guide)[r:r+h, r:r+w] * valid
        energy = float((abs(target)**2).sum())
        if energy < 40:
            continue  # No structural anchor in a flat fill. The enclosing crop is still checked.
        search = field(candidate)
        corr = correlate(search, target, mode="valid", method="fft").real
        power = correlate(abs(search)**2, valid.astype("float32"), mode="valid", method="fft")
        score = np.clip(corr/np.sqrt(np.maximum(power, 10)*energy), 0, 1)
        dy, dx = np.mgrid[-r:r+1, -r:r+1]
        best = np.unravel_index(np.argmax(score-.005*np.hypot(dx, dy)), score.shape)
        offset = [int(dx[best]), int(dy[best])]
        tolerance = max(3, min(8, round(max(w, h)*.035)))
        moved = max(map(abs, offset)) > tolerance and score[best] > .42
        matches.append(dict(box=[left, top, w, h], offset_px=offset, limit_px=tolerance,
                            match=round(float(score[best]), 4), ok=not bool(moved)))
    return dict(ok=all(m["ok"] for m in matches), matches=matches)


def compare_sequence(pairs):
    """Stream ordered (guide, candidate) luma pairs. Keep only patch statistics."""
    def images():
        for guide, candidate in pairs:
            a, b = np.asarray(guide), np.asarray(candidate)
            if a.shape != b.shape or a.ndim != 2 or a.dtype != np.uint8 or b.dtype != np.uint8 or not a.size:
                raise ValueError("Expected two equally sized HxW uint8 planes")
            yield Image.fromarray(a), Image.fromarray(b)
    return _compare(images(), 1)


def _compare(pairs, grid):
    cells, transitions = [], []
    previous = None
    sizes = set()
    for i, (a, b) in enumerate(pairs):
        sizes.add((a.size, b.size))
        row, current = _cell(a, b, i)
        row["cell_size"] = list(a.size)
        cells.append(row)
        if i:
            step = dict(cells=[i-1, i], ok=False)
            if previous is None or current is None:
                step["reason"] = "insufficient_matches"
            else:
                delta = current[0] - previous[0]
                local = _coherent(current[1] - previous[1] - delta)
                step.update(offset_change=_numbers(delta), local_change=_numbers(local),
                            ok=bool(max(abs(delta)) <= _LIMITS["max_step"]
                                    and max(abs(local)) <= _LIMITS["max_local_step"]))
            transitions.append(step)
        previous = current
    size, other = map(list, next(iter(sizes))) if len(sizes) == 1 else (None, None)
    return dict(ok=bool(cells) and all(r["ok"] for r in cells+transitions), grid=grid, cell_size=size,
                candidate_cell_size=other, units="cell_fraction_xy",
                method="signed gradient patch NCC + symmetric contour coverage",
                limits=dict(_LIMITS), cells=cells, transitions=transitions)
