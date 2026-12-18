"""Place seven complete dialogue takes on a single timeline, preserving sub-frame in-points."""
from pathlib import Path
import json
import numpy as np
import soundfile as sf
p=Path(__file__).resolve().parents[1]
takes=json.loads((p/"inputs/dialogue/timing.json").read_text(encoding="utf8"))
samples=np.zeros(48000*30)
for row in takes["lines"]:
    data,sr=sf.read(p/row['path'])
    assert sr==48000
    i=round(sr*row["start"])
    samples[i:i+len(data)]=data
sf.write(p/"inputs/dry.wav",samples,sr,subtype="PCM_16")
