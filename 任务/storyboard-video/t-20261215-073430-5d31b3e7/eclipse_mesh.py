"""Precompute normalized inverse depth on the camera grid. These arrays are also shipped."""
from pathlib import Path
import hashlib
import os
import sys

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parent
PLATES = BASE/'inputs'/'eclipse'
MESH = PLATES/'depth.npz'
NAMES = ['eldreda','lindverne','dracaene','trio','sky','impact']
SHA = 'afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c'

def cells():
    for i,name in enumerate(NAMES):
        with Image.open(PLATES/(name+'.png')) as page:
            n=1 if i==3 else 2
            w,h=page.width//n,page.height//n
            # Exclude the join between two panels from every mipmap.
            margin=7 if n==2 else 0
            for y in range(n):
                for x in range(n):
                    yield page.crop((x*w+margin,y*h+margin,(x+1)*w-margin,(y+1)*h-margin)).convert('RGB')

def bake(model):
    import onnxruntime as ort
    from scipy.ndimage import gaussian_filter
    with model.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==SHA
    cfg=ort.SessionOptions()
    cfg.intra_op_num_threads=6
    sess=ort.InferenceSession(str(model),cfg,providers=['CPUExecutionProvider'])
    mesh=[]
    for i,im in enumerate(cells()):
        grid=np.asarray(im.resize((686,392),Image.Resampling.LANCZOS),dtype=np.float32)/255.
        tensor=((grid-[.485,.456,.406])/[.229,.224,.225]).transpose(2,0,1)[None].astype(np.float32)
        d=sess.run(None,{'pixel_values':tensor})[0].squeeze()
        near,far=np.percentile(d,[99.8,.2])
        z=gaussian_filter(np.clip((d-far)/(near-far),0,1),1.6)
        mesh.append(np.rint(65535*z).astype('uint16'))
        print(i,im.size,d.shape,round(float(near),2),round(float(far),2),flush=True)
    np.savez_compressed(MESH,depth=np.stack(mesh))

if __name__=='__main__':
    bake(Path(sys.argv[1]) if len(sys.argv)>1 else Path(os.environ['TEMP'])/'wanzhou-depth-v2-small.onnx')
