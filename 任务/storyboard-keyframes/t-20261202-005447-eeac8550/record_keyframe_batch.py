#!/usr/bin/env python3
"""Record an ImageGen batch and promote approved candidates non-destructively."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parent
V2 = ROOT / "results" / "特别行动组禁止说实话-分镜关键帧" / "v2-animation"
LOG = V2 / "keyframe-generation.json"


parser = argparse.ArgumentParser()
parser.add_argument("manifest", type=Path)
args = parser.parse_args()
manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
data = json.loads(LOG.read_text(encoding="utf-8"))
shot_map = {shot["id"]: shot for shot in data["shots"]}

for entry in manifest["attempts"]:
    shot = shot_map[entry["id"]]
    for ref in entry.get("add_references", []):
        shot["references"] = [old for old in shot["references"] if old.get("id") != ref["id"]]
        shot["references"].append(ref)
    promote_existing = entry.get("promote_existing")
    if promote_existing:
        attempt = next(old for old in shot["attempts"] if old.get("version") == promote_existing)
        attempt["status"] = entry["status"]
        attempt["reason"] = entry["reason"]
    else:
        attempt = {key: value for key, value in entry.items() if key not in {"id", "selected", "add_references", "promote_existing"}}
        shot["attempts"] = [old for old in shot["attempts"] if old.get("version") != attempt["version"]]
        shot["attempts"].append(attempt)
    if entry.get("selected"):
        source = V2 / attempt["output"]
        target = V2 / "assets" / "keyframes" / f"{entry['id']}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        shot["selected_file"] = str(target.relative_to(V2)).replace("\\", "/")
        shot["status"] = "selected"

LOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"RECORDED {len(manifest['attempts'])} attempts")
