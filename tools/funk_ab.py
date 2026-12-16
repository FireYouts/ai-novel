"""Game-independent entry point. Preserve engine IDs so old projects remain editable."""
import argparse
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(
        description="游戏音乐剪辑 · A 版 Shotcut MCP，B 版 DIRECT-Claw",
        epilog="示例：py -3 tools/funk_ab.py A start --game 绝区零 --music 配乐.wav")
    parser.add_argument("engine", type=str.upper, choices=["A", "B"])
    parser.add_argument("command", nargs=argparse.REMAINDER, help="用 A --help 或 B --help 查看命令")
    args = parser.parse_args()
    if args.engine == "A":
        from tools.genshin_shotcut import main as run
    else:
        from tools.genshin_direct_claw import main as run
    sys.argv = [f"{sys.argv[0]} {args.engine}", *args.command]
    run()


if __name__ == "__main__":
    main()
