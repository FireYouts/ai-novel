"""Render the two new acting ranges at 1344x756 using the original lens and effects."""
import sys,math,json,hashlib
from pathlib import Path
import cv2 as cv,numpy as np
A=Path(__file__).resolve().parents[1]
R=A.parent/'t-20261217-165543-d3a82dd2'
sys.path.insert(0,str(R/'drafts/film'))
import multiplane as fx,render as rr
from multiplane import W,H,S,px,kernel
OUT=A/'results/retake'
M=A/'results/mattes'
D=Path('E:/AI/AnimeVoiceLocal/QA')/A.name/'gops'
D.mkdir(exist_ok=True,parents=True)
def read(tag):
 v=cv.VideoCapture(str(OUT/(tag+'.mp4')),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 frames=[]
 while True:
  ok,b=v.read()
  if not ok:break
  assert b.shape==(768,1344,3)
  frames.append(b)
 v.release()
 assert len(frames)==39
 return frames
def ride(im,i,n,xy):
 # Same timing of the entrance, floor, reflection and window flashes as the first cut.
 # Anchor the new drawings at their measured stool contacts. Hold out the background.
 mask=fx.read(M/f'{i:03}.png',cv.IMREAD_GRAYSCALE).astype(np.float32)/255
 # Replace torn upper cels with time-local RIFE drawings. The fast diagonal
 # forearm in drawing 5 is preserved from the actor, not the interpolated wrist.
 if i in (5,6,9,10):
  fix=fx.read(A/f'results/bridge/{i:03}.png',cv.IMREAD_UNCHANGED)
  y,x=np.mgrid[:512,:512].astype(np.float32)
  opacity=np.clip(np.minimum(x,511-x)/34,0,1)*np.clip(((231 if i==5 else 512)-y)/24,0,1)
  rgb=im.copy()
  patch=rgb[:512,640:1152]
  patch[:]=np.rint(patch*(1-opacity[:,:,None])+fix[:,:,:3]*opacity[:,:,None])
  am=mask[:512,640:1152]
  am[:]=am*(1-opacity)+fix[:,:,3]*(opacity/255)
  im=rgb
 ix,iy=xy
 t=min(n/13,1)
 u=.82*rr.ease((n-7)/11)+.18*rr.ease((n-18)/17)
 cx=-.48+1.14*(1-(1-t)**2)+.025*u
 x=round(cx*W)
 foot=px(505+3*math.sin(.42*n)+45*u)
 scale=(px(473)+px(36)*u)/iy
 phase=px(n*32-(13-min(n,13))*min(n,13)*.65)
 tile=fx.garden()
 shift=(np.arange(W)+phase)%(tile.shape[1]*2)
 shift=np.minimum(shift,tile.shape[1]*2-1-shift)
 bg=tile[px(10):px(10)+H,shift].copy()
 shadow=np.zeros((H,W),np.uint8)
 cv.ellipse(shadow,(x,foot+px(1)),(px(133),px(14)),0,0,360,98,-1,cv.LINE_AA)
 shadow=cv.GaussianBlur(shadow,(kernel(35),kernel(35)),10*S)
 bg=cv.subtract(bg,cv.merge([shadow]*3)).astype(np.float32)
 tr=np.float32([[scale,0,x-scale*ix],[0,scale,foot-scale*iy]])
 fg=cv.warpAffine(im*mask[:,:,None],tr,(W,H),flags=cv.INTER_CUBIC)
 alpha=cv.warpAffine(mask,tr,(W,H),flags=cv.INTER_CUBIC).clip(0,1)
 np.clip(fg,0,alpha[:,:,None]*255,out=fg)
 if n<9:
  blur=(kernel(19-2*n),1)
  fg=cv.blur(fg,blur)
  alpha=cv.blur(alpha,blur)
 d=H-foot
 row=slice(foot-1,foot-d-1,-1)
 box=(kernel(23),kernel(5))
 bg[foot:]+=np.linspace(.24,0,d,dtype=np.float32)[:,None,None]*(cv.blur(fg[row],box)-bg[foot:]*cv.blur(alpha[row],box)[:,:,None])
 out=bg*(1-alpha[:,:,None])+fg
 for center,k in [(1,.48),(14,.16)]:
  dx=np.arange(W,dtype=np.float32)-px(512+(center-n)*203)
  out+=(np.float32([191,237,255])-out)*np.exp(-.5*(dx/(73*S))**2)[None,:,None]*k
 return out.clip(0,255).astype(np.uint8)
def layout(tag):
 if tag=='seat':
  frames=read('seat')
  from lips38 import question
  for n,i in enumerate(range(37)):
   src=question(frames,i,n+154)
   yield rr.cam(src,1.05-.045*rr.ease(n/36))
 else:
  from trail38 import trail
  frames=read(tag)
  coords=json.loads((M/'feet.json').read_text(encoding='utf-8-sig'))
  from shoe38 import clean_shoe
  # First crossing keeps the existing slide arc. Turn only after we can read
  # both eyes. The 39-frame raw take has repeated cels, expose 36 frames.
  exposure=[0]*9+list(range(1,18))+[19,21,23,25,27,29,30,31,33,35]
  assert len(exposure)==36 and len(coords)==36
  for n,i in enumerate(exposure):
   im=ride(clean_shoe(frames[i],i,frames[29]),i,n,coords[i])
   plate=trail(im,n+448)
   im=rr.post(plate,n+448,'E1',448,484,n/35)
   if n>=9:
    # Let passing streaks continue above and below the tracked eyes.
    y,x=np.ogrid[:360,704:1344]
    zone=np.clip((1.18-((x-1035)/255)**2-((y-175)/176)**2)*3,0,1)[:,:,None]
    patch=im[:360,704:]
    patch[:]=np.rint(patch*(1-zone)+plate[:360,704:]*zone)
   yield im
def render(tag):
 import torch,master,subprocess as sp
 lo=154 if tag=='seat' else 448
 imgs=[cv.cvtColor(im,cv.COLOR_BGR2RGB) for im in layout(tag)]
 dest=D/f'new{lo}.mp4'
 if dest.exists():raise FileExistsError(dest)
 model=master.init()
 def tensor(n):
  return torch.from_numpy(imgs[n]).permute(2,0,1).unsqueeze(0).cuda().float().div_(255)
 with torch.inference_mode(),sp.Popen(master.encoder([0] if lo==154 else [0,11],dest),stdin=sp.PIPE) as sink:
  for n in range(len(imgs)):
   if n==0 or (lo==448 and n==11):
    fb=torch.zeros(1,3,H*4,W*4,device='cuda')
    state=torch.zeros(1,64,H,W,device='cuda')
    prev=cur=tensor(n)
   nxt=tensor(n+1) if n<len(imgs)-1 and not (lo==448 and n==10) else cur
   fb,state=model.cell(torch.cat((prev,cur,nxt),1),fb,state)
   sr=fb[0].permute(1,2,0).clamp(0,1).mul_(255).round_().to(torch.uint8).contiguous().cpu().numpy()
   small=cv.resize(sr,(2048,1152),interpolation=cv.INTER_LANCZOS4)
   lines=cv.resize(imgs[n],(2048,1152),interpolation=cv.INTER_CUBIC)
   sink.stdin.write(cv.addWeighted(small,.8,lines,.2,0).tobytes())
   prev,cur=cur,nxt
  sink.stdin.close()
  assert sink.wait()==0
 rec=dict(engine='AnimeSR v2',commit=master.COMMIT,weight=master.FILES[master.WEIGHT],mix=[.8,.2],source=tag,start=lo,frames=len(imgs),layout=[W,H],sha256=master.digest(dest))
 (OUT/(tag+'-sr.json')).write_text(json.dumps(rec,indent=2),encoding='utf8')
if __name__=='__main__':render(sys.argv[1].removeprefix('sr_'))
