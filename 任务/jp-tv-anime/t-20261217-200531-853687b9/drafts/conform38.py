"""Stream-copy preserved GOPs, patch selected YUV samples and insert two AnimeSR retakes."""
from pathlib import Path
import cv2 as cv, numpy as np, subprocess as sp, sys, json, hashlib
A=Path(__file__).resolve().parents[1]
W=A.parent/'t-20261217-182355-2b80df5b'
F=W/'exports/v001/film.mp4'
SRC=W/'inputs/animated.mp4'
T=A/'inputs/animated.mp4'
D=Path('E:/AI/AnimeVoiceLocal/QA')/A.name/'gops'
D.mkdir(exist_ok=True,parents=True)
FF=['ffmpeg','-y','-nostdin','-v','error','-xerror','-threads','3']
bounds=[0,75,154,191,448,484,564,576,768]
PATCH=[114,115,116,568,569]
cv.setNumThreads(2)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hashes(path):
 z=sp.check_output([*FF,'-i',str(path),'-map','0:v','-fps_mode','passthrough','-f','framemd5','-']).decode()
 return [line.split(',')[-1].strip() for line in z.splitlines() if line and line[0]!='#']
def micro(lo,hi,src):
 # Correct only changed pixels. Both BGR observations come from the same decoder.
 # Convert differences using OpenCV/FFmpeg's default SD coefficients, leave source YUV
 # and its 709 tags intact. Masked cells do not introduce a full-frame matrix change.
 cap=cv.VideoCapture(str(F),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,3])
 pkt=2048*1152*3//2
 dst=D/f'new{lo}.mp4'
 pipe=[*FF,'-i',str(src),'-pix_fmt','yuv420p','-f','rawvideo','-']
 sink=[*FF,'-f','rawvideo','-pix_fmt','yuv420p','-s','2048x1152','-r','24','-i','-',
       '-an','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
       '-c:v','libx264','-threads','5','-bf','0','-preset','fast','-crf','11','-maxrate','33M','-bufsize','25M',str(dst)]
 with sp.Popen(pipe,stdout=sp.PIPE) as dec,sp.Popen(sink,stdin=sp.PIPE) as enc:
  for n in range(lo,hi):
   yuv=dec.stdout.read(pkt)
   assert len(yuv)==pkt
   if n in PATCH:
    cap.set(1,n)
    base=cap.read()[1]
    fix=cv.imdecode(np.fromfile(A/f'results/micro38/{n}.png',np.uint8),1)
    b,g,r=cv.split(cv.subtract(fix,base,dtype=cv.CV_32F))
    def sub(x):return cv.resize(x,(1024,576),interpolation=cv.INTER_AREA)
    delta=np.concatenate([(r*.257+g*.504+b*.098).ravel(),sub(-.148*r-.291*g+.439*b).ravel(),sub(.439*r-.368*g-.071*b).ravel()])
    yuv=np.rint(np.frombuffer(yuv,dtype=np.uint8)+delta).clip(0,255).astype('uint8').tobytes()
   enc.stdin.write(yuv)
  assert not dec.stdout.read(1)
  enc.stdin.close()
  assert dec.wait()==enc.wait()==0
 cap.release()
def prepare():
 sp.run([*FF,'-i',str(SRC),'-map','0:v','-c','copy','-f','segment','-segment_frames',','.join(map(str,bounds[1:-1])),'-reset_timestamps','1',str(D/'old%d.mp4')],check=True)
 for ix in [1,6]:micro(bounds[ix],bounds[ix+1],D/f'old{ix}.mp4')
def assemble():
 assert not T.exists()
 parts=[]
 for j,lo in enumerate(bounds[:-1]):
  src=D/(f'new{lo}.mp4' if lo in (75,154,448,564) else f'old{j}.mp4')
  assert src.exists(),src
  parts.append('file '+src.name)
 (D/'pieces.txt').write_text('\n'.join(parts)+'\n')
 out=D/'animated.mp4'
 sp.run([*FF,'-f','concat','-safe','1','-i',str(D/'pieces.txt'),'-an','-c:v','copy','-bsf:v','setts=pts=N*512:dts=N*512:duration=512','-video_track_timescale','12288','-movflags','+faststart',str(out)],check=True)
 stamps=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_entries','packet=pts_time,flags','-of','json',str(out)]))['packets']
 assert len(stamps)==768 and all(abs(float(row['pts_time'])*24-i)<.002 for i,row in enumerate(stamps))
 old,new=map(hashes,[SRC,out])
 assert len(old)==len(new)==768
 same=[i for i in range(768) if old[i]==new[i]]
 assert all(i in same for i in range(768) if not (75<=i<191 or 448<=i<484 or 564<=i<576))
 assert out.stat().st_size < 100*1024**2
 import shutil
 shutil.copyfile(out,T)
 rec=dict(baseline=sha(SRC),master=sha(T),input_frame_hash_matches=len(same),gop_reencoded=[[75,154],[154,191],[448,484],[564,576]],micro=PATCH,layout_retakes=[[154,191],[448,484]],timing='zero based, exclusive ends',size=T.stat().st_size)
 print(rec)
 (A/'results/conform.json').write_text(json.dumps(rec,indent=2),encoding='utf8')
if __name__=='__main__':{'prepare':prepare,'assemble':assemble}[sys.argv[1]]()
