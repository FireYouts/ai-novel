"""One local Qwen edit, shared between both directions. Coordinates in 2x pixels."""
import json
import subprocess as sp
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parents[2]))
from tools import tv_anime as tv, tv_anime_geometry as geo, tv_anime_ink as ink

KEY = 5
W, H, X, Y = 1216, 896, 320, 0
D = ROOT / "revisions/key"
D.mkdir(exist_ok=True, parents=True)
GUIDE, LINE, DEST = (D / name for name in ("source.png", "control.png", "qwen.png"))
PROMPT = ("Restore this exact frame of Japanese TV animation. Repair the blurry broken ink lines, "
          "blocky compression and smears. Clean thin tapered colored outlines with flat cel colors "
          "and crisp hard edged shadows. Keep this exact left profile, eye open with relaxed upper lid, "
          "same gaze, single narrow teal iris, tiny existing reflection, eyelashes, light cheek hatching, "
          "closed lips, ear, bangs and dark violet hair locks at their current positions. "
          "Preserve exact facial silhouette, proportions and color palette. Same sky, sea, red scarf. "
          "No extra marks or hair strands, no changes to pose or composition.")

def main():
    if not GUIDE.exists():
        sp.run(["ffmpeg","-nostdin","-v","error","-n","-i",ROOT/"inputs/source.mp4","-vf",
                f"select=eq(n\\,{KEY}),scale=2048:1152:flags=lanczos:in_color_matrix=bt709,"
                f"format=rgb24,crop={W}:{H}:{X}:{Y}", "-frames:v","1","-update","1",GUIDE],check=True)
    if not LINE.exists():
        tv.WRITE(D/"control.json",geo.control_map(GUIDE,LINE,"canny",grid=1))
    if "--prepare" in sys.argv:
        return
    if not DEST.exists():
        receipt = ink.generate(GUIDE,DEST,"qwen",PROMPT,W,H,42105,control=LINE,strength=.85)
        tv.WRITE(D/"qwen.json",receipt)
    result=tv.READ(D/"qwen.json")
    assert (result["sha256"],result["input_sha256"],result["control_sha256"]) == tuple(
        tv.digest(x) for x in (DEST,GUIDE,LINE))
    metrics=geo.compare(GUIDE, DEST, grid=1)
    (D/"geometry.json").write_text(json.dumps(metrics,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    assert metrics["ok"]
    print(result["seconds"])
if __name__=="__main__":
    main()
