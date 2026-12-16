"""Carry 18 frames of blue fragments into the sunlit sky, retaining the original movement."""
from pathlib import Path
import sys, json, subprocess
import av
import numpy as np
from scipy.ndimage import gaussian_filter
BASE = Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'t-20261216-113602-2d904798'))
from finish21 import Finish,ROOT

def frames():
    film=Finish()
    sky=ROOT/json.loads((BASE/'inputs/media.json').read_text('utf8'))['videos']['v2']['path']
    y,x=np.mgrid[0:842,0:1920].astype('f')
    radius=np.hypot((x-425)/1590,(y-355)/1320)
    def ramp(x):
        t=np.clip(x,0,1)
        return t*t*(3-2*t)
    with av.open(str(sky)) as video:
        for j,f in enumerate(video.decode(video=0)):
            if j<2: continue
            if j>=20: break
            arr=np.frombuffer(film.frame(7211+(j-2)//2,1529+j-1,[52,138,1816,796]),'u1').reshape(1080,1920,3).copy()
            old=arr[119:961].astype('f')/255
            new=f.to_ndarray(format='rgb24',src_colorspace='ITU709')[119:961].astype('f')/255
            highlight=gaussian_filter(old[:,:,1]*.65+old[:,:,2]*.35,2.5)
            # A softly feathered opening travels from the tower towards the incoming bird.
            # The midtones part later than the slivers of light, without a full-screen flash.
            t=(j-1)/19
            local=(.38-radius)*.46+(highlight-.30)*.32
            progress=ramp((t-.09+local*(4*t*(1-t)))/.86)
            a=progress[:,:,None]
            rgb=np.sqrt(old*old*(1-a)+new*new*a)
            rgb+=4*a*(1-a)*np.array([.053,.032,.013],dtype='f')
            arr[119:961]=np.clip(rgb*255+.5,0,255)
            yield arr.tobytes()

if __name__=='__main__':
    dest=BASE/'inputs/碎光入日.mkv'
    cmd=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
         '-framerate','60','-i','pipe:0','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv444p',
         '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
         '-c:v','libx264','-qp','0','-preset','fast',dest]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i,data in enumerate(frames()):
            proc.stdin.write(data)
    if proc.returncode or i!=17: raise RuntimeError('合成中断')
