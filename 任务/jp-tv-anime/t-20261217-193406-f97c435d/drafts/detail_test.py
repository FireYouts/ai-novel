"""Blind A/B safety check: temporal vs frame-wise SR on native H3 video crops. CPU only."""
import os,sys,json,importlib.util,time,hashlib,subprocess as sp
from pathlib import Path
os.environ.update(CUDA_VISIBLE_DEVICES='',BASICSR_JIT='False')
import cv2 as cv, numpy as np, torch
from torch import nn
t=Path(__file__).resolve().parents[1]
src=t.parent/'t-20261217-165543-d3a82dd2/inputs/h3'
out=t/'results/detail'
out.mkdir(parents=True,exist_ok=True)
cache=Path('E:/AI/AnimeUpscaleCache')
a=cache/'AnimeSR'
sys.path[:0]=[str(a/'official'),str(a/'BasicSR-1.4.2')]
import basicsr.utils
from basicsr.utils.logger import get_root_logger
basicsr.utils.get_root_logger=get_root_logger
spec=importlib.util.spec_from_file_location('vsr_arch',a/'official/animesr/archs/vsr_arch.py')
arch=importlib.util.module_from_spec(spec)
spec.loader.exec_module(arch)
torch.set_num_threads(3)
cv.setNumThreads(1)
class AnimeVideoV3(nn.Module):
 # SRVGGNetCompact, same weights and layer order as tools/tv_anime_enhance.py
 def __init__(self):
  super().__init__()
  layers=[]
  for i in range(17):
   layers.extend([nn.Conv2d(64 if i else 3,64,3,padding=1),nn.PReLU(64)])
  self.body=nn.Sequential(*layers,nn.Conv2d(64,48,3,padding=1))
 def forward(self,rgb):
  return nn.functional.pixel_shuffle(self.body(rgb),4)+nn.functional.interpolate(rgb,scale_factor=4,mode='nearest')
def tensor(roi):
 return torch.from_numpy(cv.cvtColor(roi,cv.COLOR_BGR2RGB)).permute(2,0,1).unsqueeze(0).float()/255
def im(x):
 return cv.cvtColor((x[0].permute(1,2,0).clamp(0,1)*255).round().byte().numpy(),cv.COLOR_RGB2BGR)
def make_label(frame,s):
 cv.putText(frame,s,(9,21),cv.FONT_HERSHEY_SIMPLEX,.52,(210,243,244),1,cv.LINE_AA)
 return frame
@torch.inference_mode()
def run():
 start=time.monotonic()
 v2=arch.MSRSWVSR(num_feat=64,num_block=[5,3,2],netscale=4)
 v3=AnimeVideoV3()
 files=[a/'AnimeSR_v2.pth',cache/'realesr-animevideov3.pth']
 v2.load_state_dict(torch.load(files[0],map_location='cpu',weights_only=True),strict=True)
 v3.load_state_dict(torch.load(files[1],map_location='cpu',weights_only=True)['params'],strict=True)
 v2.eval();v3.eval()
 names=['Bicubic','AnimeSR v2 80%','Real-ESRGAN AnimeVideo-v3']
 # frames are native video frames, not the edited and re-exposed timeline
 with sp.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1656x340','-r','24','-i','-','-an','-c:v','libx264','-threads','3','-crf','13','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'native.mp4')],stdin=sp.PIPE) as enc:
  crops=[]
  for tag,lo,hi,left,top,details in [('scold',20,30,403,100,{25:110}),('back',0,20,784,0,{0:165,8:274,12:185,16:130})]:
   cap=cv.VideoCapture(str(src/(tag+'.mp4')),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
   cap.set(1,lo);frames=[]
   for i in range(lo,hi+1):
    ok,bgr=cap.read(); assert ok
    frames.append(bgr[top:top+308,left:left+552].copy())
   cap.release()
   data=list(map(tensor,frames))
   state=torch.zeros(1,64,308,552);fb=torch.zeros(1,3,1232,2208)
   for k,x in enumerate(data):
    f=k+lo
    fb,state=v2.cell(torch.cat([data[max(0,k-1)],x,data[min(len(data)-1,k+1)]],1),fb,state)
    plain=cv.resize(frames[k],(1104,616),interpolation=cv.INTER_CUBIC)
    def shrink(arr):return cv.resize(im(arr),(1104,616),interpolation=cv.INTER_LANCZOS4)
    methods=[plain,cv.addWeighted(shrink(fb),.8,plain,.2,0),shrink(v3(x))]
    def tile(arr,name):
     area=cv.copyMakeBorder(arr,32,0,0,0,cv.BORDER_CONSTANT,value=(43,34,25))
     return make_label(area,f'{name}    {tag} {f}')
    panel=np.hstack([tile(cv.resize(m,(552,308),interpolation=cv.INTER_AREA),n) for m,n in zip(methods,names)])
    enc.stdin.write(panel.tobytes())
    if f in details:
     x0=max(0,2*details[f]-200);y0=85 if tag=='back' else 61
     crops.append(np.hstack([tile(m[y0:y0+355,x0:x0+408],n)for m,n in zip(methods,names)]))
   print(tag,round(time.monotonic()-start,1))
  enc.stdin.close();assert enc.wait()==0
 cv.imencode('.png',np.vstack(crops))[1].tofile(str(out/'compare.png'))
 metadata=dict(total_seconds=round(time.monotonic()-start,1),device='CPU',torch=torch.__version__,cv=cv.__version__,weights={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files})
 (out/'test.json').write_text(json.dumps(metadata,indent=2),encoding='utf8')
if __name__=='__main__':run()
