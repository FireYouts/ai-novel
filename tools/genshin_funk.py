"""原神放克短片。运行 py -3 tools/genshin_funk.py --help 查看命令。"""
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.funk_cli import main


if __name__ == "__main__":
    main("genshin-funk", "原神")
