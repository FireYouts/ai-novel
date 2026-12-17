"""Reuse the original E1 sparks and smoke before the speed-line pass."""
from functools import lru_cache
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

OLD = Path(__file__).resolve().parents[2] / "t-20261217-165543-d3a82dd2"
W, TOP = 640, 336


@lru_cache(maxsize=1)
def _plates():
    # Recover the effect in the old lens coordinates, before lines and AnimeSR.
    directory = str(OLD / "drafts/film")
    if directory not in sys.path:
        sys.path.insert(0, directory)
    import render
    cut = next(c for c in render.cuts if c[:4] == [459, 484, "E1", "back"])
    cap = cv.VideoCapture(str(OLD / "inputs/h3/back.mp4"), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 2])
    plates = {}
    idx = -1
    try:
        for f in range(462, 484):
            where = render.frameid(f, cut)
            while idx < where:
                ok, src = cap.read()
                if not ok:
                    raise RuntimeError(f"Missing back.mp4 frame {idx+1}")
                idx += 1
            zoom = 1.16 - .088 * render.ease((f - cut[0]) / (cut[1] - cut[0] - 1))
            plates[f] = render.cam(src, zoom, .74, .018)[TOP:, :W].copy()
    finally:
        cap.release()
    return plates


def _ramp(x):
    u = np.clip(x, 0, 1)
    return u * u * (3 - 2 * u)


def _key(plate, f):
    b, g, r = cv.split(plate.astype(np.float32))
    y, x = np.ogrid[TOP:756, :W]
    x, y = x.astype(np.float32), y.astype(np.float32)
    # Soft garbage mattes below the former wings, away from the old glove and legs.
    if f < 464:
        area = _ramp((y - 532 - .16*x)/32) * _ramp((544 - x)/30)
        puff = area * _ramp((y-613)/62)
    elif f < 466:
        area = _ramp((y-449)/35) * _ramp((y-.77*x-168)/55) * _ramp((W-x)/53)
        area *= np.maximum(_ramp((473-x)/25), _ramp((y-587)/49))
        puff = area * _ramp((y-503-25*_ramp((50-abs(x-163))/27))/42)
        area *= _ramp((516-x)/32)
    else:
        area = _ramp((y-338)/48) * _ramp((y-1.12*x-172)/57)
        high = _ramp((197-x)/93)
        low = _ramp((y-575)/72) * _ramp((477-x)/96)
        puff = area * np.maximum(high, low)
        if f < 468:
            puff = np.maximum(area, _ramp((y-687)/46)) * _ramp((y-.65*x-353)/67) * _ramp((570-x)/70)

    smoke = (_ramp((b - 162)/94) * _ramp((b-r+30)/25) * _ramp((36-b+r)/18)
             * _ramp((g-130)/58) * puff)
    sigma = float(np.interp(f, [462, 464, 468, 476], [2, 5, 10, 21]))
    smoke = cv.GaussianBlur(smoke, (0, 0), sigma)
    smoke *= _ramp((484-f)/7) * _ramp((W-x)/50) * _ramp((y-TOP)/38)
    # Pull only the warm high-frequency highlights. Reject the stationary sunlit column.
    if f < 470:
        bright = _ramp((g - cv.GaussianBlur(g, (0, 0), 5) - 9)/47)
        gold = _ramp((r-b-3)/29) * _ramp((r-183)/44) * _ramp((g-137)/38)
        pillar = _ramp((103-abs(x-(211-11*(f-462))))/28) * _ramp((629-y)/39)
        spark = bright * gold * area * (1-pillar) * _ramp((470-f)/4)
        glow = cv.GaussianBlur(spark + .38*smoke, (0, 0), 9)
        spark = np.clip(spark + 1.12*glow*(1-smoke), 0, 1) * _ramp((W-x)/32) * _ramp((y-TOP)/28)
    else:
        spark = np.zeros_like(smoke)
    return smoke, spark


def trail(bgr, f):
    """Composite onto a 1344×756 BGR uint8 plate, using zero-based film frames."""
    if not 462 <= f < 484:
        return bgr
    if bgr.shape != (756, 1344, 3) or bgr.dtype != np.uint8:
        raise ValueError("Expected a 1344x756 BGR uint8 camera plate")
    src = _plates()[f]
    smoke, spark = _key(src, f)
    out = bgr.copy()
    part = out[TOP:, :W].astype(np.float32)
    # Remove dark wall and floor colours from the translucent edges of both keys.
    part += smoke[:, :, None] * (np.maximum(src, np.float32([250, 237, 241])) - part)
    part += spark[:, :, None] * (np.maximum(src, np.float32([179, 226, 255])) - part)
    out[TOP:, :W] = np.rint(part).clip(0, 255).astype(np.uint8)
    return out
