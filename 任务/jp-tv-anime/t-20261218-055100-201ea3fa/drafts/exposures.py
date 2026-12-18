"""Export actual render poses at their timeline frames, never a turnaround as a pose."""
from pathlib import Path
import json, subprocess, sys

root=Path(__file__).resolve().parents[1]
board=json.loads((root/'drafts/board.json').read_text(encoding='utf-8'))
out=root/'inputs/poses'
out.mkdir(exist_ok=True)
for s in board['shots']:
    sid=s['id']
    if len(sys.argv)>1 and sid not in sys.argv[1:]:continue
    for p in s['poses']:
        f=p['frame']
        dest=out/f"{sid}-{f:02d}.jpg"
        cmd=['ffmpeg','-y','-v','error','-i',str(root/s['source']),'-an','-vf',
            f"select=eq(n\\,{f}),format=yuvj444p",'-frames:v','1','-q:v','2',str(dest)]
        subprocess.run(cmd,check=True)
        assert dest.is_file()
    print(sid,flush=True)
