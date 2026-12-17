"""A separate editorial test. Keep F448..483 as 36 frames. 18 drawings on twos."""
import cv2 as cv,sys,os,subprocess as sp, json
import numpy as np,torch
from PIL import Image,ImageFont,ImageDraw
from pathlib import Path
T=Path(__file__).resolve().parents[1]
OLD=T.parent/'t-20261217-165543-d3a82dd2'
film=T.parent/'t-20261217-182355-2b80df5b/exports/v001/film.mp4'
sys.path.insert(0,str(OLD/'drafts/film'))
import master
out=T/'exports/timing.mp4'
@torch.inference_mode()
def shoot():
 model=master.init()
 cap=cv.VideoCapture(str(T/'results/motion/reseat.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 imgs=[]
 for n in range(18):
  ok,img=cap.read(); assert ok
  imgs.append(cv.cvtColor(img[6:-6],cv.COLOR_BGR2RGB))
 cap.release()
 fb=torch.zeros(1,3,3024,5376,device='cuda')
 state=torch.zeros(1,64,756,1344,device='cuda')
 def tensor(n):
  return torch.from_numpy(imgs[n]).permute(2,0,1).unsqueeze(0).cuda().float().div_(255)
 frames=[]
 for n in range(18):
  fb,state=model.cell(torch.cat((tensor(max(0,n-1)),tensor(n),tensor(min(n+1,17))),1),fb,state)
  sr=fb[0].permute(1,2,0).clamp(0,1).mul(255).round().byte().contiguous().cpu().numpy()
  enhanced=cv.resize(sr,(2048,1152),interpolation=cv.INTER_LANCZOS4)
  original=cv.resize(imgs[n],(2048,1152),interpolation=cv.INTER_CUBIC)
  frames.append(cv.addWeighted(enhanced,.8,original,.2,0))
 # Original E1 lead-in and the back shot occupy F448..483.
 # Decode the existing master with the BT.709 conversion made explicit.
 duration=4
 cmd=['ffmpeg','-nostdin','-v','error','-ss','18','-i',str(film),'-map','0:v:0','-vf','scale=in_color_matrix=bt709:out_range=full,format=rgb24','-frames:v','96','-f','rawvideo','pipe:1']
 args=['ffmpeg','-nostdin','-y','-v','error','-f','rawvideo','-s','2048x648','-pix_fmt','rgb24','-r','24','-i','-', '-ss','18','-i',str(film),'-map','0:v:0','-map','1:a:0','-t',str(duration),'-c:a','aac','-b:a','224k','-c:v','libx264','-threads','3','-preset','fast','-crf','14','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',str(out)]
 header=Image.new('RGB',(2048,72),'#10232c')
 d=ImageDraw.Draw(header)
 font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',27)
 d.text((32,36),'原片   /   第二圈回头',font=font,fill='#f4c897',anchor='lm')
 d.text((1056,36),'试剪   /   修正首图 · 18 张画面各停两帧',font=font,fill='#abefe2',anchor='lm')
 with sp.Popen(cmd,stdout=sp.PIPE) as base,sp.Popen(args,stdin=sp.PIPE) as enc:
  for i in range(432,528):
   a=np.frombuffer(base.stdout.read(2048*1152*3),dtype=np.uint8).reshape(1152,2048,3)
   b=frames[(i-448)//2] if 448<=i<484 else a
   head=header.copy()
   ImageDraw.Draw(head).text((983,36),'F'+str(i),font=font,fill='white',anchor='rm')
   enc.stdin.write(np.asarray(head).tobytes())
   enc.stdin.write(np.hstack([cv.resize(p,(1024,576),interpolation=cv.INTER_AREA)for p in (a,b)]).tobytes())
  enc.stdin.close()
  assert enc.wait()==base.wait()==0
 info=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(out)]))['streams']
 assert len(info)==2 and int(info[0]['nb_read_frames'])==96 and float(info[1]['duration'])==4.
 print(out.name,len(frames),'drawings',info[1]['duration'],'seconds')
if __name__=='__main__':shoot()
