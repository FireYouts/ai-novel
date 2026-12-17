"""Offline A/B/C trial. A for the profile is the archived V3.2 drawing and film."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parents[2]))
from tools import tv_anime as tv, tv_anime_geometry as geo, tv_anime_ink as ink, tv_anime_finish as finish

OLD = ROOT.parent/"t-20261217-073721-905dc0a3"
PAGE = OLD/"revisions/finish/v001/g001"
BASE = OLD/"revisions/finish/v003/base.mp4"
FILM = OLD/"exports/v004/film.mp4"
GROUP = tv.READ(OLD/"exports/v004/composite.json")["groups"][0]
STATION = ROOT/"inputs/building"
PROMPT = ("Clean up the thin ink lines of this same seaside railway station in Japanese TV cel animation. "
          "Preserve exactly the four distinct frames in a 2 by 2 layout, no gutters. "
          "Match each camera position, scale, roof edges, walls, posts, clock, windows, shadows, "
          "soft blue daylight and clouds. Clean glass reflections and fine wooden trim. "
          "Keep every building edge at its original coordinates. No new objects, signage or people.")


def run(scene, variant, prepare=False):
    face = scene == "face"
    guide = (PAGE if face else STATION)/"guide.png"
    path = ROOT/"revisions"/scene
    path.mkdir(parents=True, exist_ok=True)
    if face:
        prev = tv.READ(PAGE/"draw.json")["result"]
        assert prev["input_sha256"] == tv.digest(guide)
        prompt = prev["graph"]["6"]["inputs"]["prompt"]
        w, h, seed = prev["width"], prev["height"], prev["seed"]
        if variant == "A":
            assert tv.digest(PAGE/"ink.png") == prev["sha256"]
            return
    else:
        prompt, w, h, seed = PROMPT, 1152, 928, 42105
    kwargs = {}
    if variant != "A":
        kind = {"B": "canny", "C": "lineart"}[variant]
        control = path/(kind+".png")
        if not control.is_file():
            meta = geo.control_map(guide, control, kind)
            tv.WRITE(control.with_suffix(".json"), dict(meta, source=tv.digest(guide), sha256=tv.digest(control)))
        meta = tv.READ(control.with_suffix(".json"))
        assert meta["source"] == tv.digest(guide) and meta["sha256"] == tv.digest(control)
        kwargs.update(control=control, strength=.85)
    if prepare:
        return
    dest = path/(variant+".png")
    receipt = dest.with_suffix(".json")
    if not receipt.exists():
        print("Rendering", scene, variant, flush=True)
        stat = ink.generate(guide, dest, "qwen", prompt, w, h, seed, **kwargs)
        tv.WRITE(receipt, stat)
    result = tv.READ(receipt)
    assert result["sha256"] == tv.digest(dest) and result["input_sha256"] == tv.digest(guide)
    assert result["graph"] == ink.graph("qwen", prompt, w, h, seed, **kwargs)
    if kwargs:
        assert result["control_sha256"] == tv.digest(control)
    print(scene, variant, result["seconds"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", choices=["face", "building"])
    parser.add_argument("variants", nargs="?", default="ABC")
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    for variant in args.variants:
        run(args.scene, variant, args.prepare)
