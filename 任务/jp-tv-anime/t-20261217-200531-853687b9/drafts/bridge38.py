"""RIFE 4.7 on the upper body only. Preserve the full frame coordinates and render time."""
import sys
from pathlib import Path
A=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(A.parent/'t-20261217-193406-f97c435d/drafts'))
from inbetween import torch,cv,np,load_rife,WEIGHTS,sha
from retake38 import read,M,fx
DIR=A/'results/bridge'
@torch.inference_mode()
def run():
 torch.set_num_threads(5)
 model=load_rife()
 frames=read('turn_back')
 DIR.mkdir(exist_ok=True)
 def layer(i):
  mask=fx.read(M/f'{i:03}.png',0)
  return np.dstack([cv.cvtColor(frames[i],cv.COLOR_BGR2RGB),mask])
 def crop(im):
  return torch.from_numpy(im[:512,640:1152].copy()).permute(2,0,1).unsqueeze(0).float()/255
 for a,b in [(4,7),(8,11)]:
  x,y=crop(layer(a)),crop(layer(b))
  for n in (a+1,a+2):
   z=model(x,y,timestep=(n-a)/(b-a),scale_list=[8,4,2,1],training=False,fastmode=True,ensemble=True)
   result=z[0].clamp(0,1).mul(255).round().to(torch.uint8).permute(1,2,0).numpy()
   assert result.shape==(512,512,4)
   cv.imencode('.png',cv.cvtColor(result,cv.COLOR_RGBA2BGRA))[1].tofile(DIR/f'{n:03}.png')
 print(sha(WEIGHTS))
if __name__=='__main__':run()
