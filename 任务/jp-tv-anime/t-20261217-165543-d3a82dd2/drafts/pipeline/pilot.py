"""A cut-aligned side by side check on the original audio before the new AnimeSR pass."""
from pathlib import Path
import subprocess as sp
import sys,tempfile
ROOT=Path(__file__).resolve().parents[2]
OLD=ROOT.parent/'t-20261217-142948-ecf08dae'
if __name__=='__main__':
    out=ROOT/'revisions/pilot/Q版碰掌.mp4'
    out.parent.mkdir(parents=True,exist_ok=True)
    assert not out.exists()
    with tempfile.TemporaryDirectory() as work:
        film=Path(work)/'pilot.mkv'
        sp.run([sys.executable,'-B',str(ROOT/'drafts/film/render.py'),'--span','690','768','--output',str(film)],check=True)
        sp.run(['ffmpeg','-nostdin','-n','-v','error','-xerror','-threads','3','-ss','28.75','-i',str(OLD/'exports/v001/film.mp4'),
                '-i',str(film),'-i',str(ROOT/'inputs/mix.wav'),'-filter_complex_threads','3',
                '-filter_complex','[0:v]scale=960:540:flags=lanczos,setsar=1,format=yuv420p[l];'
                    '[1:v]scale=960:540:flags=lanczos,setsar=1,format=yuv420p[r];[l][r]hstack=inputs=2:shortest=1[v];'
                    '[2:a]atrim=start_sample=1380000:end_sample=1536000,asetpts=PTS-STARTPTS[a]',
                '-map','[v]','-map','[a]','-t','3.25','-c:v','libx264','-threads','4','-crf','15',
                '-c:a','aac','-b:a','192k','-movflags','+faststart',str(out)],check=True)
