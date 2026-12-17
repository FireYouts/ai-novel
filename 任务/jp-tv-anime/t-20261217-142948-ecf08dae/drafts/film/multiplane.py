"""Exposure effects: multiplane tracking, reflected light, contact shadow and one mouth cel."""
import numpy as np
import cv2 as cv
from pathlib import Path
import math
from functools import lru_cache
A=Path(__file__).resolve().parents[2]/'inputs'
def read(p,flag=1):
    return cv.imdecode(np.fromfile(p,np.uint8),flag)
@lru_cache(maxsize=1)
def garden():
    bg=read(A/'keys/gallery.png')
    bg=cv.resize(bg,(1420,600),interpolation=cv.INTER_AREA)
    return cv.boxFilter(bg,-1,(23,3))
def track(still,idx,n):
    # The camera accelerates to match Vesna, then coasts as she leaves the frame.
    rev=idx<0
    if rev:
        mask=read(A/'mattes/reverse.png',0)
        p=n/13; sx=1.05
        cx=-.48+1.14*(1-(1-min(p,1))**2)
        ix,iy=485,435
    else:
        mask=read(A/'mattes/run'/f'{idx:03}.png',0)
        p=n/67
        sx=1.04+.12*math.sin(math.pi*p)
        cx=.463+.16*p - .94*max(0,1-n/15)**2 + 1.16*max(0,1-(67-n)/16)**2
        ix=394+13*math.sin(5*p)
        iy=421
    # Floor and windows travel at different screen speeds.
    u=min(n,13); phase=(n*32 - (13-u)*u*.65)
    passx=round(phase)
    bg= garden()
    shift=(np.arange(1024)+passx)%(bg.shape[1]*2)
    shift=np.where(shift>=bg.shape[1],2*bg.shape[1]-shift-1,shift)
    bg=bg[10:586,shift].copy()
    foot=int(505+3*math.sin(.42*n))
    x=int(cx*1024)
    # Foreground camera motion and light contacts on waxed wood.
    el=np.zeros((576,1024),np.uint8)
    cv.ellipse(el,(x,foot+1),(133,14),0,0,360,98,-1,cv.LINE_AA)
    el=cv.GaussianBlur(el,(35,35),10)
    bg=cv.subtract(bg,cv.merge([el,el,el]))
    offset=np.float32([[sx,0,x-sx*ix],[0,sx,foot-sx*iy]])
    fg=cv.warpAffine(still,offset,(1024,576),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    alpha=cv.warpAffine(mask,offset,(1024,576),flags=cv.INTER_LINEAR)
    alpha[:,:2]=0
    if n<9: blur=19-2*n
    elif not rev and n>=57:blur=1+2*(n-56)
    else:blur=1
    if blur>1:
        fg=cv.blur(fg,(blur,1))
        alpha=cv.blur(alpha,(blur,1))
    # Small reflection below the stool on the polished floor.
    d=576-foot
    a=alpha[foot-d:foot,:][::-1].astype(np.float32)/255
    a=cv.blur(a,(23,5))*np.linspace(.24,0,d,dtype=np.float32)[:,None]
    refl=cv.blur(fg[foot-d:foot][::-1],(19,5))
    bg[foot:]=(bg[foot:]*(1-a[:,:,None])+refl*a[:,:,None]).astype(np.uint8)
    alpha=alpha[:,:,None].astype(np.float32)/255
    merged=(bg*(1-alpha)+fg*alpha).astype(np.uint8)
    # Fast white/gold highlights from mullions crossing the foreground.
    for center in ([1,14] if rev else [3,25,54]):
        cx=round(512+(center-n)*203)
        if -200<cx<1224:
            gauss=np.exp(-.5*((np.arange(1024)-cx)/73.0)**2)
            mix=gauss[None,:,None]*np.float32(.48 if center in (3,1) else .16)
            merged=(merged*(1-mix)+np.array([191,237,255])[None,None,:]*mix).astype(np.uint8)
    return merged

def syllable(img,f):
    # Hand-ink the tiny replacement syllable on the still maid's face.
    if f<736 or f>=746:return img
    h=[2,4,7,8,8,8,6,5,3,1][f-736]
    w=[5,6,8,8,8,8,7,6,6,5][f-736]
    out=img.copy()
    x,y=622,194
    cv.ellipse(out,(x,y),(w,h),0,0,360,(72,55,88),-1,cv.LINE_AA)
    if h>=3:cv.ellipse(out,(x,y+1),(w-2,h-2),0,0,360,(99,96,183),-1,cv.LINE_AA)
    if h>=6:cv.ellipse(out,(x,y+3),(w-3,2),0,0,360,(151,162,247),-1,cv.LINE_AA)
    return out

def question(frame,n):
    # Dubbing exposure for the tilted head: six vowel attacks, timed from the selected take.
    if n<7 or n>34:return frame
    vowels=[(7,2),(8,4),(11,4),(12,2),(13,1),(14,5),(16,6),(17,1),
            (18,3),(19,4),(20,2),(21,1),(22,3),(23,1),(24,4),(25,1),
            (26,2),(28,5),(30,6),(32,4),(33,2),(34,1)]
    h=int(round(np.interp(n,*zip(*vowels))))
    if h<=1:return frame
    x=int(round(np.interp(n,[6,8,10,12,16,20,34],[470,472,471,472,476,475,476])))
    y=int(round(np.interp(n,[6,8,10,12,14,18,20,26,30,34],[181,187,201,204,204,207,208,207,206,206])))
    w=4+h//2
    result=frame.copy()
    cv.ellipse(result,(x,y),(w,h),-28,0,360,(75,65,147),-1,cv.LINE_AA)
    if h>2:
        cv.ellipse(result,(x+1,y+1),(w-2,h-2),-28,0,360,(114,98,207),-1,cv.LINE_AA)
    if h>4:
        cv.ellipse(result,(x+1,y+2),(w-3,2),-28,0,360,(150,157,244),-1,cv.LINE_AA)
    return result

def kissTint(im,i):
    # Only correct the green flare on the lower left wings.
    if i<18:return im
    patch=im[235:,:450]
    hsv=cv.cvtColor(patch,cv.COLOR_BGR2HSV)
    h,s,v=cv.split(hsv)
    amt=(np.clip((h.astype(np.float32)-31)/12,0,1)*np.clip((83-h.astype(np.float32))/9,0,1)
         *np.clip((s.astype(np.float32)-31)/32,0,1)*np.clip((v.astype(np.float32)-164)/42,0,1))
    amt=cv.GaussianBlur(amt,(13,13),3)[:,:,None]*.72
    hsv[:,:,0]=169
    hsv[:,:,1]=np.minimum(hsv[:,:,1],73)
    im=im.copy()
    im[235:,:450]=np.uint8(patch*(1-amt)+cv.cvtColor(hsv,cv.COLOR_HSV2BGR)*amt)
    return im
