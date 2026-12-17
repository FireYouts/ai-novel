"""Use the checked-in script by default. No online loading or web service."""
from pathlib import Path
import runpy
root = Path(__file__).resolve().parents[2] / "ai-novel"
entry = root / "任务/jp-tv-anime/t-20261217-103614-a85ad1b4/drafts/cosy3.py"
runpy.run_path(str(entry), run_name="__main__")
