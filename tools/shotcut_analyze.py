"""Optional GPU analysis for Shotcut. Candidates never overwrite the approved ranges."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import tempfile
import torch

from beat_this.inference import File2Beats
from scenedetect import ContentDetector, detect


def analyze(media):
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp)/"song.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-i", media["song"]["path"],
                        "-vn", "-ar", "44100", "-ac", "1", wav], check=True)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        beats, bars = File2Beats(checkpoint_path="final0", device=device, dbn=False)(str(wav))
    cuts = {}
    for name, video in media["videos"].items():
        if video["kind"] != "reference":
            scenes = detect(video["path"], ContentDetector(), start_in_scene=True)
            cuts[name] = [s.frame_num for s, _ in scenes]
    return dict(beat_this=version("beat-this"), checkpoint="final0", device=device, scenedetect=version("scenedetect"),
                song_sha256=media["song"]["sha256"], beats_s=[round(float(b), 4) for b in beats],
                downbeats_s=[round(float(b), 4) for b in bars], scene_starts=cuts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("media", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = analyze(json.loads(args.media.read_text(encoding="utf8")))
    with args.output.open("x", encoding="utf8") as out:
        json.dump(result, out, indent=2)
