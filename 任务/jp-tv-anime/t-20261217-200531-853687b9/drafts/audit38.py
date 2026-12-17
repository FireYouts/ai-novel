"""Inspect both final films on the same timeline, with the same crop and decoder."""
from pathlib import Path
import json,sys,hashlib
import numpy as np
import cv2 as cv
from PIL import Image,ImageDraw
from compare38 import BG,TEXT,FADE,GOLD,MINT,RAIL,OLD,NEW,ROOT,text
cv.setNumThreads(3)
OUT=ROOT/'results'
KEYS=[154,186,454,459,466,467,468,480,484]
def frames(path,needed):
 cap=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,3])
 assert cap.get(5)==24 and int(cap.get(7))==768
 out={}
 for n in range(768):
  ok,img=cap.read()
  assert ok and img.shape==(1152,2048,3)
  if n in needed:out[n]=img
 assert not cap.grab()
 cap.release()
 return out
def pair(frames,start,end,bbox):
 x,y,w,h=bbox
 prev=None
 l=[]
 for i in range(start,end+1):
  cur=cv.cvtColor(frames[i][y:y+h,x:x+w],cv.COLOR_BGR2GRAY)
  if prev is not None:l.append(round(float(cv.absdiff(cur,prev).mean()),3))
  prev=cur
 return dict(frames=[start,end],face_xywh=bbox,change=l,peak=max(l))
def card(old,new,ids,name,description):
 w,h=656,369
 margin,gap=24,12
 canvas=Image.new('RGB',(2*margin+gap+2*w,85+len(ids)*(h+gap)+56),BG)
 d=ImageDraw.Draw(canvas)
 for k,label,color in [(0,'V3.7   原版',GOLD),(1,'V3.8   修订',MINT)]:
  x=margin+k*(w+gap)
  text(d,x,42,label,color,30,align='left')
  for j,n in enumerate(ids):
   y=85+j*(h+gap)
   rgb=cv.cvtColor((old,new)[k][n],cv.COLOR_BGR2RGB)
   canvas.paste(Image.fromarray(rgb).resize((w,h),Image.Resampling.LANCZOS),(x,y))
   d.rounded_rectangle((x+10,y+10,x+108,y+46),radius=8,fill=BG)
   text(d,x+59,y+28,f'F{n:03}',color,21)
 text(d,margin,canvas.height-30,description,TEXT,21,align='left')
 canvas.save(OUT/name,quality=96,subsampling=0)
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run():
 regions=[(113,117,[900,0,800,800]),(567,570,[545,0,1040,1040])]
 points=set(KEYS)
 for a,b,_ in regions:points.update(range(a,b+1))
 old,new=(frames(p,points) for p in (OLD,NEW))
 audit=dict(baseline=digest(OLD),film=digest(NEW),fps=24,decoded_frames_each=768,
  metric='Mean absolute difference of consecutive cv2 grayscale crops. Pixel change is not a score of character similarity.',
  transitions=[{'V3.7':pair(old,*roi),'V3.8':pair(new,*roi)} for roi in regions])
 print(audit['transitions'])
 (OUT/'final-check.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
 card(old,new,[154,186,467,480],'body.jpg','同帧对照    /    先看凳面与膝盖，再看第二圈的头、肩、腰和腿向。帧号从零开始。')
 card(old,new,[459,466,467,468,484],'turn.jpg','第二圈    /    回望与飞吻衔接。原片和新版均在 F484 切入同一近景。')
if __name__=='__main__':run()
