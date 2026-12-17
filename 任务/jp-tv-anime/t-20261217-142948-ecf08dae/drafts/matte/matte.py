"""Run after analyze.py with CPU Python OpenCV, numpy and Pillow. Exact motion study 0..55."""
import os
from pathlib import Path
os.environ.update(CUDA_VISIBLE_DEVICES="-1", OPENCV_OPENCL_RUNTIME="disabled", OPENBLAS_NUM_THREADS="1")
import cv2 as cv
import numpy as np
from PIL import Image

cv.setNumThreads(2)
cv.ocl.setUseOpenCL(False)
ROOT=Path(__file__).resolve().parents[2]
M=Path("E:/AI/AnimeVoiceLocal/QA")/ROOT.name/"visual/matte"
A=M/"analysis"
Y,X=np.mgrid[:480,:864]
def ramp(x,a,b):
    return np.clip((x-a)/(b-a),0.,1.).astype(np.float32)
def gauss(x,s):
    return cv.GaussianBlur(np.float32(x),(0,0),s)
def fill(x):
    raw=(x>0).astype(np.uint8)
    cv.floodFill(raw,None,(863,479),2)
    return (raw!=2).astype(np.uint8)
def morph(x,k,op=cv.MORPH_CLOSE):
    return cv.morphologyEx(np.uint8(x),op,cv.getStructuringElement(cv.MORPH_ELLIPSE,(k,k)))
def poly(pts):
    return cv.fillPoly(np.zeros((480,864),np.uint8),[np.int32(pts)],1).astype(bool)
def save(path,arr):
    Image.fromarray(np.clip(np.rint(arr*255),0,255).astype(np.uint8)).save(path)
def main(i):
    def f(*values):return int(round(np.interp(i,[0,5,10,15,20,30,40,55],values)))
    x=np.array(Image.open(A/f"x{i:03}.png")).astype(np.float32)
    r,g,b=x.transpose(2,0,1)
    p=np.array(Image.open(A/f"p{i:03}.png")).astype(np.float32)/255
    group=[np.array(Image.open(A/f"p{n:03}.png")) for n in range(max(i-2,0),min(i+3,56))]
    prior=np.median(group,axis=0)/255
    base=f(356,352,349,345,342,335,330,320)
    cx=f(427,435,451,456,463,473,479,491)
    cy=f(85,90,98,102,103,105,108,109)
    # The ponytail shares its colour with the floor. Use only the upper corridor.
    hair=ramp(r-b,16,48)*ramp(g-b,-3,15)*ramp(r,105,146)
    hair*=ramp(Y,206,181)*ramp(X,cx+25,cx)
    hair*=1-ramp(Y,154,183)*ramp(X,202,272)
    hair*=1-ramp(Y,142,175)*ramp(78-X,2,45)*ramp(i,15,0)
    hair*=1-ramp(X,182,218)*ramp(Y,128,151)
    pick=morph(hair>.65,9)
    labels,n=cv.connectedComponents(pick)
    counts=np.bincount(n.ravel())
    hparts=(counts[n]>1150)&(n!=0)
    core = morph(hparts,18,cv.MORPH_OPEN)[:210,:cx-49]
    valid = np.nonzero(core.sum(0)>16)[0]
    valid = valid[((valid<217)|(valid>307)) & (valid>(42 if 2<=i<=47 else -1))]
    if i==21:
        valid=valid[valid>65]
    a0 = np.argmax(core,axis=0)
    a1 = core.shape[0]-1-np.argmax(core[::-1],axis=0)
    if len(valid)>4:
        xaxis=np.arange(864)
        def smooth(arr):
            return gauss(np.float32(np.interp(xaxis,valid,arr[valid]))[None],8.0)
        lo=smooth(a0)
        hi=smooth(a1)
        lo=np.maximum(lo,hi-np.interp(xaxis,[0,115,280,395],[46,58,71,80]))
        end=max(valid.min(), 48 if 5<i<44 else 0)
        border = 6 if i==0 else 24
        pony=ramp(Y-lo,-3,3)*ramp(hi-Y,-3,3)*ramp(cx-X,30,63)
        pony*=ramp(X-end,-border,border) if end else 1
        pony=np.maximum(pony,gauss(hparts & (X>cx-130) & (X<cx-10),1.5))
    else:
        pony=gauss(hparts,1.2)
    # The green ribbon sails separately at the start.
    band=(g-r>22)&(g-b>-5)&(Y<115)&(X<cx-11)&(b>55)
    band &= (Y < (67+.17*abs(X-204))) | (X>cx-100)
    band=morph(band & (((i<=4)&(Y>22))|(X>cx-101)),7)
    pony=np.maximum(pony,gauss(band,.9))
    # Pink glass against blue or wood. Preserve changing opacity including motion blur.
    wing=ramp(r-g,17,36)*ramp(r+b-2*g,20,52)
    wing*=poly([(142,125),(304,87),(416,165),(431,239),(290,327),(255,333),(281,266),(174,240)])
    wing*=ramp(r,110,150)
    wing*=np.where(Y>260,ramp(r-g,43,66),1)
    wing=gauss(cv.morphologyEx(wing,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(46,15))),2.8)
    wing*=np.float32(.69)
    wing*=np.maximum(ramp(Y,261,224),ramp(X,257,290))
    # The three short legs and the seat have high, consistent contrast.
    stool=(r<139)&(g<96)&(b<96)&(X>base-5)&(X<base+108)&(Y>=338)&(Y<428)
    stool&=(Y<362)|((X>base+5)&(X<base+97))
    stool=morph(morph(stool,4,cv.MORPH_OPEN),5)
    stool[Y>426]=0
    stool=gauss(stool,.83)
    stool=np.maximum(stool,gauss((X>=base+6)&(X<base+95)&(Y>339)&(Y<357),1))
    # Restrict opaque parts to kinematic envelopes, then keep fine edges from IS-Net.
    k=f(247,221,207,199,194,193,194,195)
    hx=f(448,466,496,515,528,541,553,569)
    sy=f(415,411,400,391,386,382,381,380)
    knee=f(547,546,542,540,540,543,544,555)
    left=f(364,376,389,396,401,414,418,436)
    head=poly([(left-58,cy-77),(cx-4,cy-82),(cx+51,cy-46),(cx+64,cy+6),
               (cx+43,cy+43),(cx+12,cy+65),(cx-43,cy+72),(left,cy+22),(left-52,cy)])
    neck=poly([(cx-34,cy+20),(cx+29,cy+36),(cx+22,cy+82),(cx+52,k+24),(442,271),
               (386,258),(408,178),(399,143)])
    ankle=poly([(knee-37,k+31),(knee,k-2),(knee+11,k+56),
                (hx+51,sy-37),(hx+81,sy-30),(hx+65,sy+5),(hx-7,sy+9),(hx-6,sy-44)])
    tt=f(441,450,453,450,448,450,449,449)
    thigh=poly([(428,229),(knee-37,k-6),(knee+7,k+8),(knee+4,264),(tt+8,339),(403,342)])
    skirt=poly([(403,218),(465,248),(442,333),(393,349),(360,342),(309,337),(341,286),(334,263)])
    body=head | neck | ankle | thigh | skirt
    # Remove blue sky and the reflected floor in weak regions.
    sky=(b-r>18)&(Y<191)&((X<cx-92)|(Y<cy-61)|((Y>cy+19)&(X<cx-47)))
    inhead=((X-cx)/45)**2+((Y-cy)/56)**2 < 1
    prob=.66*p+.34*prior
    score=np.where(head,np.maximum(p,prior),prob)
    mask=(score>.69)&body
    mask[sky&~inhead]=False
    mask|=inhead
    mask|=(((X-cx+61)/24)**2+((Y-cy+54)/18)**2 <1)
    mask|=poly([(cx-63,cy-47),(cx-30,cy-48),(cx-21,cy-3),(cx-67,cy+5),(cx-85,cy-17)])
    mask|=skirt & (((g-r>2)|(b-r>6)|(r-g>39))&(Y<321))
    mask|=poly([(410,185),(cx-7,cy+39),(cx+17,189),(464,213),(443,283),(418,326),(372,331),(352,308),(371,276),(400,244)])
    # Cut the lit floor away from shoes and the gap between thighs.
    floor=(r-b>42)&(g-b>8)&(Y>320)&(X>437)&(Y<sy-25)
    mask&=~(floor & (score<.92))
    mask|=(X<486)&(X>410)&(Y>=285)&(Y<338)&(score>.47)&(r-g>35)
    mask&=~((X<cx-100)&(Y>108)&(Y<235))
    mask&=~((r+9<b)&(Y>105)&(Y<177)&(X<cx-32)&(X<414))
    mask&=~((Y<cy-61)&(b>r+4))
    mask&=~((r-b>55)&(Y>315)&(X>450)&(g-b>20)&(score<.96))
    mask=gauss(fill(morph(morph(mask,9,cv.MORPH_OPEN),9)),1.08)
    out=np.maximum.reduce([mask,stool,pony,wing])
    _,comps=cv.connectedComponents((out>.03).astype(np.uint8))
    out[np.bincount(comps.flatten())[comps]<130]=0
    return np.clip(out,0,1)

if __name__=="__main__":
    (M/"run").mkdir(exist_ok=True,parents=True)
    reverse=np.array(Image.open(A/"reverse.png")).astype(np.float32)/255
    save(M/"reverse.png",ramp(reverse,.07,.96))
    for i in range(56):
        save(M/"run"/f"{i:03}.png",main(i))
