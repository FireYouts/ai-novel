"""Local 24fps H3 comparisons, reusing the project's profile and solver."""
import json, os, sys, asyncio, tempfile, shutil, time, hashlib, subprocess
from pathlib import Path
from fractions import Fraction
import cv2
import numpy as np
T=Path(__file__).resolve().parents[1]
OLD=T.parent/'t-20261217-165543-d3a82dd2'
H=OLD/'inputs/h3'
OUT=T/'results/motion'
sys.path.insert(0,str(T.parents[2]))
from tools import tv_anime_h3 as h3
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8')
def scold_map():
 cut=next(c for c in read(OLD/'drafts/film/timings.json') if c[0]==75)
 return [int(round(v)) for v in np.interp(range(104,126),*zip(*cut[-1]))]
def get_inputs():
 where=T/'inputs/acting'
 where.mkdir(parents=True,exist_ok=True)
 src=cv2.VideoCapture(str(H/'scold.mp4'),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
 frame_map=scold_map()
 for n in [0,9,21]:
  index=frame_map[n]
  src.set(1,index)
  ok,image=src.read()
  assert ok and image.shape[:2]==(768,1344)
  ok,b=cv2.imencode('.png',image)
  assert ok
  p=where/('f%d.png'%(n+104))
  if not p.exists():p.write_bytes(b.tobytes())
  else:assert sha(p)==hashlib.sha256(b.tobytes()).hexdigest()
 src.release()
 return where
def plan(tag):
 if tag=='reseat':
  # Repeat the 39-frame source, keeping original prompt, seed and motion model.
  o=read(H/'back.json')
  prompt=o['graph']['7']['inputs']['prompt']
  files={'first.png':T/'results/keys/turn.png'}
  length,seed=o['frames'],o['seed']
 elif tag in ['ends','guide']:
  where=get_inputs()
  files={'first.png':where/'f104.png','last.png':where/'f125.png'}
  if tag=='guide':files['middle.png']=where/'f113.png'
  length,seed=22,623331
  prompt=("How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 0.92-second mark of the target video.\n\n"
   "integrated_multimodal_description: [Shot 1] Locked camera, single continuous Japanese 2D TV anime shot of the same adult maid. Her head tilts smoothly from screen left to screen right, tracking her companion. Halfway through the head movement she briefly closes both eyelids together and opens both eyes again. Her raised black gloved index finger curls naturally into a loose fist as she resumes speaking. Keep her facial proportions, eyes, bangs, hand and the fine cel lines consistent. Background and tea set remain stationary. No subtitles or text.\noverall_soundscape: soft interior ambience.\nnon_diegetic_music: N/A")
 else:raise ValueError(tag)
 job=dict(first='first.png',last='last.png' if 'last.png' in files else None,
          prompt=prompt,frames=length,width=1344,height=768,seed=seed,**h3.profile('FL2VA','standard',20))
 if tag=='guide':job['guides']=[dict(frame=9,file='middle.png')]
 graph=h3.build_graph(**job)
 if tag=='reseat':assert graph==o['graph']
 return files,job,graph
def shoot(tag):
 OUT.mkdir(exist_ok=True)
 files,job,graph=plan(tag)
 dest=OUT/(tag+'.mp4')
 assert not dest.exists()
 record={'guides':{n:[p.relative_to(T).as_posix(),sha(p)] for n,p in files.items()},'job':job,'graph':graph}
 os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TV_ANIME_FL_MMAP='1')
 os.chdir(h3.COMFY)
 assert h3._read_only_fl(job)
 status=h3.doctor(mode='FL2VA',sampler='standard',steps=20)
 if not status['ok']:raise RuntimeError(status['errors'])
 begin=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='actor-') as d:
  work=Path(d)
  for name,path in files.items():shutil.copyfile(path,work/name)
  write(work/'job.json',job)
  asyncio.run(h3._worker(work,False))
  take,=work.glob('take_*.mp4')
  subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(take),'-map','0:v:0','-c:v','copy','-an','-n',str(dest)],check=True)
 info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(dest)]))
 v,=info['streams']
 assert (v['width'],v['height'],Fraction(v['avg_frame_rate']),int(v['nb_read_frames']))==(1344,768,24,job['frames'])
 write(dest.with_suffix('.json'),dict(**record,sha256=sha(dest),seconds=round(time.monotonic()-begin,2)))
if __name__=='__main__':
 if sys.argv[1]=='plan':
  for name in ['ends','guide','reseat']:
   files,j,g=plan(name)
   print(name,scold_map() if name!='reseat' else 'match',list(files),g['10']['inputs']['conditioning'])
 else:shoot(sys.argv[1])
