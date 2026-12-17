"""Mute synchronized comparisons. No retiming beyond exact repeated exposures."""
import subprocess as sp,sys,json
from pathlib import Path
from PIL import Image, ImageFont,ImageDraw
import numpy as np,cv2 as cv
from motion_test import T,OUT,H,scold_map
cv.setNumThreads(2)
D=T/'exports'
D.mkdir(exist_ok=True)
bold=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',23)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',19)
def grab(p,indices):
 cap=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 assert cap.isOpened()
 keep={}
 for i in range(max(indices)+1):
  ok,img=cap.read(); assert ok and img.shape==(768,1344,3)
  if i in indices:keep[i]=img
 cap.release()
 return [keep[i] for i in indices]
def strip(width,names,footer=False):
 im=Image.new('RGB',(width,54 if not footer else 46),'#10232c')
 draw=ImageDraw.Draw(im)
 for j,s in enumerate(names):
  draw.text((width*j//len(names)+17,im.height//2),s,font=small if footer else bold,anchor='lm',fill='#f4c897' if j==0 or footer else '#abefe2')
 return np.array(im)[:,:,::-1].copy()
def compare(tag):
 back=tag=='body'
 if back:
  titles=['原始 E1  ·  单首帧','校正 E1  ·  同提示、同种子']
  n=39; width=840
  stacks=[grab(H/'back.mp4',range(n)),grab(OUT/'reseat.mp4',range(n))]
  def panel(frame):
   return cv.resize(frame,(width,480),interpolation=cv.INTER_AREA)
  checks=[0,4,8,12,16,26,38]
 else:
  titles=['原取帧  ·  未超分','H3  ·  首尾帧','H3  ·  首尾帧 ＋ 闭眼引导']
  n=22; width=602
  stacks=[grab(H/'scold.mp4',scold_map())]+[grab(OUT/(name+'.mp4'),range(n)) for name in ('ends','guide')]
  def panel(frame):
   all_view=cv.resize(frame,(width,344),interpolation=cv.INTER_AREA)
   crop=frame[12:446,345:1085]
   return np.vstack([all_view,np.full((4,width,3),35,np.uint8),cv.resize(crop,(width,354),interpolation=cv.INTER_AREA)])
  checks=[0,6,9,10,11,12,15,21]
 W=width*len(titles);head=strip(W,titles)
 frames=[]
 for i in range(n):
  x=np.hstack([panel(a[i]) for a in stacks])
  for k in range(1,len(stacks)):x[:,k*width-1:k*width+1]=[44,35,16]
  frames.append(x)
 Ht=head.shape[0]+frames[0].shape[0]+46
 def caption(i,mode):
  text='原生源帧 %02d / 38'%i if back else '对应时间线 F%03d'%(104+i)
  return strip(W,[mode+'     /     '+text,'观察双膝、腰带、翅根与视线' if back else '观察双眼开合、刘海和收指'],True)
 def pack(i,mode):return np.vstack([head,frames[i],caption(i,mode)])
 video=D/(tag+'.mp4')
 with sp.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-s',str(W)+'x'+str(Ht),'-pix_fmt','bgr24','-r','24','-i','-','-an','-c:v','libx264','-crf','14','-threads','4','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(video)],stdin=sp.PIPE) as enc:
  for repeat in (1,1,4):
   for i in range(n):
    enc.stdin.write(pack(i,'原速' if repeat==1 else '四分之一速').tobytes()*repeat)
  enc.stdin.close(); assert enc.wait()==0
 rows=[]
 for i in checks:
  c=frames[i]
  if not back:c=c[348:]
  tile=cv.resize(c,(1104,round(c.shape[0]*1104/c.shape[1])),interpolation=cv.INTER_AREA)
  tx=('S%02d'%i) if back else ('F%d'%(104+i))
  cv.rectangle(tile,(0,0),(65,28),(44,35,16),-1)
  cv.putText(tile,tx,(5,21),0,.55,(205,255,255),1,cv.LINE_AA)
  rows.append(tile)
 cv.imencode('.jpg',np.vstack([strip(1104,[s.split('  ·')[0]+(' + 引导' if '闭眼' in s else ' + 首尾' if s=='H3  ·  首尾帧' else '') for s in titles])]+rows),[1,95])[1].tofile(str(OUT/(tag+'.jpg')))
 info=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(video)]))
 v,=info['streams']
 assert int(v['nb_read_frames'])==6*n and v['avg_frame_rate']=='24/1'
 print(tag,6*n,W,Ht)
if __name__=='__main__':
 for q in sys.argv[1:]:compare(q)
