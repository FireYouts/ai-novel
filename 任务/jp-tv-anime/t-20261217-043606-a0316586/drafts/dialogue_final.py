"""Render the revised lip cels and the clean skin matte for S02 v003."""
from dialogue_cels import ROOT, render

if __name__ == "__main__":
    render(ROOT / "inputs/spoken-clean.mp4", final=True)
