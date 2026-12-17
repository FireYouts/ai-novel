"""Measure local translation of the source features. No optical flow or retiming."""
from pathlib import Path
import json
import numpy as np
from audit_motion import exposure_pairs
from scipy.signal import fftconvolve
import subprocess as sp

ROOT=Path(__file__).resolve().parents[1]
GUIDES=json.loads((ROOT/'inputs/cels/prompts.json').read_text(encoding='utf8'))
# In/out frames for each local drawing. Match the original exposures exactly.
GROUPS=[(0,4),(4,11),(11,16),(16,20),
        (177,187),(187,197),(197,200),(200,203),
        (203,207),(207,210),(210,213),(213,216),
        (216,220),(220,225),(225,237),(237,248)]


def translation(ref,now,x,y,w,h,offset=18):
    target=ref[y:y+h,x:x+w].astype(float)
    patch=now[y-offset:y+h+offset,x-offset:x+w+offset].astype(float)
    # Match using luminance mean squared error over the same inner face region.
    def sums(p):
        z=np.pad(np.cumsum(np.cumsum(p,0),1),((1,0),(1,0)))
        return z[h:,w:]-z[:-h,w:]-z[h:,:-w]+z[:-h,:-w]
    error=sums(patch**2)-2*fftconvolve(patch,target[::-1,::-1],'valid')+np.sum(target**2)
    j,i=np.unravel_index(np.argmin(error),error.shape)
    return [int(i-offset),int(j-offset)]


def collect():
    src=ROOT.parent/GUIDES[0]['guideSource']
    # Decode only the area that contains all measured landmarks.
    raw=sp.check_output(['ffmpeg','-v','error','-i',src,'-an','-vf',
        'crop=960:760:280:64,extractplanes=y','-pix_fmt','gray','-f','rawvideo','-'])
    frames=np.frombuffer(raw,np.uint8).reshape(248,760,960)
    output=[]
    held={i for ns in exposure_pairs().values() for i in ns}
    for k,(a,b) in enumerate(GROUPS):
        g=GUIDES[k//4]
        w,h,x,y=g['crop']
        ref=g['frames'][k%4]
        # Only track the features surrounded by hair. Keep the outside silhouette from the video.
        box=(75,132,276,322) if k<4 else (112,103,212,213) if k<8 else (118,128,226,201)
        offsets=[translation(frames[ref],frames[i],x-280+box[0],y-64+box[1],*box[2:]) for i in range(a,b)]
        # A temporal enhancer can vary by a pixel on a held pose.
        # Preserve the first registration across the entire original exposure.
        assert a not in held
        for i in range(a+1,b):
            if i in held:
                offsets[i-a] = offsets[i-a-1]
        print(k,a,b,offsets)
        output.append(dict(page=k//4,slot=k%4,reference=ref,span=[a,b],crop=g['crop'],offsets=offsets))
    file=ROOT/'drafts/registration.json'
    with file.open('x',encoding='utf8') as f:
        json.dump(output,f,indent=2)
        f.write('\n')


if __name__=='__main__':
    collect()
