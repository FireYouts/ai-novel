"""Use only the previous production's synthetic H3 syllables as vocal timbre."""
from pathlib import Path
import subprocess
import json
import hashlib
root=Path(__file__).resolve().parents[1]
src=root.parent/'t-20261217-043606-a0316586/results/S02/v002/take.mp4'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='e4183a79ca89d0609675f5bdc95f6dfd855dca16b84a8e999e03ad7ac9d1f7c4'
cmd=['ffmpeg','-v','error','-n','-i',str(src)]
# Build the conditioning clip from the last brief utterance. Keep the breath out of it.
effects='atrim=start=3.78:end=4.48,asetpts=PTS-STARTPTS,highpass=f=110,volume=16dB,afade=t=in:d=0.08,afade=t=out:st=0.55:d=0.14,asplit=3[a][b][c];[a]atempo=0.91[x];[b]atempo=1.04[y];[c]atempo=0.85[z];[x][y][z]concat=n=3:v=0:a=1'
subprocess.run(cmd+['-filter_complex',effects,'-ar','22050','-ac','1','-c:a','pcm_s16le',str(root/'inputs/audio/h3-timbre.wav')],check=True)
