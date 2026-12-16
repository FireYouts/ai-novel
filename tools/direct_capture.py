"""Run in an isolated DIRECT-Claw checkout with its own Python environment."""
from dataclasses import asdict
import json
from pathlib import Path
import sys


def run():
    from src.main_agent import EditResult, main_agent

    # The upstream CLI renders trial beams as well as the selected EditResult.
    # Record the latter before OpenCV flattens the provenance into tmp.mp4.
    original = EditResult.generate_video

    def capture(self, video_paths, output_path, *args, **kwargs):
        if Path(output_path) == Path("tmp.mp4"):
            with Path("selection.json").open("x", encoding="utf-8") as out:
                json.dump(asdict(self), out, ensure_ascii=False, indent=2,
                          default=lambda value: value.item())
        return original(self, video_paths, output_path, *args, **kwargs)

    EditResult.generate_video = capture
    try:
        main_agent()
    finally:
        EditResult.generate_video = original


if __name__ == "__main__":
    sys.path.insert(0, str(Path.cwd()))
    run()
