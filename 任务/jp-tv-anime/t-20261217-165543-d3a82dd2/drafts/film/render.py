"""Picture timing, cut points, 2D camera, physical passes, cel effects. Use the ComfyUI interpreter."""
import argparse, subprocess as sp, json, math
from pathlib import Path
from functools import lru_cache
import numpy as np
import cv2 as cv
import multiplane as fx
from math import sin,cos,pi
cv.setNumThreads(3)
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
A=ROOT/'inputs'
K=A/'keys'
W,H=fx.W,fx.H
S=W/1024  # distances in the original 1024 × 576 camera chart
cuts=json.loads((HERE/'timings.json').read_text(encoding='utf8'))
def validate(timeline):
    """Intervals are half-open. Optional 7th field is [global frame, source frame] keys."""
    plans=json.loads((HERE/'cuts.json').read_text(encoding='utf8'))
    expected=0
    for cut in timeline:
        lo,hi,_=cut[:3]
        assert len(cut) in (3,6,7) and lo==expected and hi>lo,cut
        expected=hi
        if len(cut)==3:
            continue
        tag,start,end=cut[3:6]
        assert 0<=start<=end<plans[tag][2],cut
        if len(cut)==7:
            keys=cut[6]
            assert keys[0]==[lo,start] and keys[-1]==[hi-1,end],cut
            assert all(a<c and b<=d for (a,b),(c,d) in zip(keys,keys[1:])),cut
    assert expected==768
validate(cuts)

def read(p,flag=cv.IMREAD_COLOR):
    return cv.imdecode(np.fromfile(p,np.uint8),flag)

@lru_cache(maxsize=5)
def cel(tag):
    return read(K/(tag+'.png'))

@lru_cache(maxsize=1)
def take(tag):
    cap=cv.VideoCapture(str(A/'h3'/(tag+'.mp4')),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert cap.isOpened() and abs(cap.get(cv.CAP_PROP_FPS)-24)<1e-6,tag
    assert (cap.get(cv.CAP_PROP_FRAME_WIDTH),cap.get(cv.CAP_PROP_FRAME_HEIGHT))==(1344,768),tag
    parts=[]
    while True:
        ok,frame=cap.read()
        if not ok:break
        parts.append(frame)
    cap.release()
    plan=json.loads((HERE/'cuts.json').read_text(encoding='utf8'))[tag]
    assert len(parts)==plan[2],tag
    return parts

def ease(f):
    x=min(max(0,f),1)
    return x*x*(3-2*x)
def frameid(f,cut):
    lo,hi,_,_,s,e=cut[:6]
    keys=cut[6] if len(cut)==7 else [(lo,s),(hi-1,e)]
    return int(round(np.interp(f,*zip(*keys))))

def cam(src,z=1.0,x=.5,y=.5,jx=0,jy=0):
    h,w=src.shape[:2]
    # Fit the lens into a centered 16:9 area first. At unit zoom 1344×768
    # contributes exactly rows 6..761, without a resample or squeezing the face.
    scale=min(w/W,h/H)
    cw,ch=W*scale,H*scale
    step=scale/z
    left=(w-cw)*.5+(cw-W*step)*x+jx*cw
    top=(h-ch)*.5+(ch-H*step)*y+jy*ch
    bias=.5*(step-1)
    mat=np.float32([[step,0,left+bias],[0,step,top+bias]])
    return cv.warpAffine(src,mat,(W,H),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REFLECT_101)

def glints(im,f,n=12,star=False):
    fx=np.zeros_like(im)
    for k in range(n):
        p=k*5.338
        a=(f+k*3)%18/18
        x=int(((.5+.47*sin(p))*W-a*85*S)%W)
        y=int(H*(.45+.45*sin(p*4.63))-a*63*S)
        rr=round((2+sin(k)*1.6)*S)
        radius=round(rr*sin(a*pi))
        if radius<1:continue
        cv.circle(fx,(x,y),radius,(84,132,167),-1,cv.LINE_AA)
        if star and k%3==0:
            cv.line(fx,(x,y-radius*3),(x,y+radius*3),(109,181,220),1,cv.LINE_AA)
            cv.line(fx,(x-2*radius,y),(x+2*radius,y),(109,181,220),1,cv.LINE_AA)
    return cv.addWeighted(cv.add(im,fx),1,cv.GaussianBlur(fx,(21,21),4*S),2.8,0)

def lines(im,f,n,amount=1,ray=False):
    rng=np.random.default_rng(319+f//2)
    fx=np.zeros_like(im)
    for i in range(n):
        y=round(S*rng.integers(0,576))
        k=rng.random()
        if ray:
            a=rng.random()*pi*2
            x,y=int(W*(.5+.84*cos(a))),int(H*(.47+.88*sin(a)))
            x1,y1=int(W*(.5+(.35+.3*k)*cos(a))),int(H*(.47+(.31+.32*k)*sin(a)))
        else:
            x=round(S*rng.integers(-150,1024)); x1=x+round(S*rng.integers(25,300)); y1=y+round(S*rng.integers(-4,5))
            if H*.14 < y < H*.85 and W*.20 < (x+x1)/2 < W*.85:continue
        cv.line(fx,(x,y),(x1,y1),(96,118,133),round(S*(1+(k>.94))),cv.LINE_AA)
    return cv.addWeighted(im,1,fx,amount,0)

def sparks(im,f):
    fx=np.zeros_like(im)
    rng=np.random.default_rng(738)
    p=f-576
    for k in range(98):
        t=((p+rng.uniform(0,24))%21)/21
        dx=rng.uniform(-825,103);dy=-rng.uniform(120,540)
        t0=t*.87
        pt=lambda a:(round(S*(332+dx*a)),round(S*(489+dy*a+418*a*a)))
        c=170*(1-t)
        cv.line(fx,pt(t0),pt(t),(c*.23,c*.77,c*1.42),round(S*rng.integers(1,4)),cv.LINE_AA)
    return cv.addWeighted(cv.add(im,fx),1,cv.GaussianBlur(fx,(17,17),3.0*S),1.6,0)

def skid(im,f,z,x,y):
    """Continue the B3 scrape into B2. Use the two real foot contacts in the tracked view."""
    layer=np.zeros_like(im)
    rng=np.random.default_rng(600)
    beat=(f-600)/48.
    hit=beat**5
    for i in range(170):
        near=i%5!=0
        cx=(563 if near else 722)*z - (W*(z-1))*x
        cy=(661 if near else 666)*z - (H*(z-1))*y
        age=((f-600)+rng.uniform(0,15))%15/15
        reach=-rng.uniform(214,930)*(1+.38*hit)
        up=rng.uniform(120,488)
        def pt(s):
            dx=reach*s
            return int(cx+dx), int(cy+.13*dx-up*s*(1-s))
        light=rng.uniform(.43,.98)*(1-age)**1.35*(.47+hit*1.3)*(.39 if not near else 1)
        if abs(reach)*age>cx+80:continue
        c=(light*99,light*190,light*249)
        cv.line(layer,pt(age),pt(age*.85),c,1+(i%7==0),cv.LINE_AA)
    core=cv.GaussianBlur(layer,(13,13),3.1)
    halo=cv.resize(cv.GaussianBlur(cv.resize(core,(W//4,H//4)),(17,17),4),(W,H))
    return cv.addWeighted(cv.add(im,layer),1,cv.addWeighted(core,2.5,halo,3.2,0),1,0)

def post(im,f,key,lo,hi,u):
    if key=='F1' and f==32: im=cv.convertScaleAbs(im,alpha=.81,beta=67)
    if 204<=f<=215:im=glints(im,f,10)
    if 281<=f<290 or 315<=f<320:im=glints(lines(im,f,56,.81,True),f,34,True)
    if 448<=f<484 or 320<=f<388:im=lines(im,f,40,.28)
    if 510<=f<527: im=glints(im,f,14,True)
    if 556<=f<560: im=glints(im,f,14)
    if 576<=f<600: im=sparks(im,f)
    if 576<=f<690: im=lines(im,f,74,.45,f>=649 if lo!=657 else f>=657)
    if 692<=f<696:im=lines(im,f,70,.91,True)
    return im

def frame(f,cut,previs=False):
    lo,hi,key,*movie=cut
    u=(f-lo)/max(1,hi-lo-1)
    src=cel(key)
    jx=jy=0.
    z=1.004
    x=y=.5
    if movie and (not previs or movie[0] in ('scold','grin','q','run')):
        tag=movie[0]
        ix=frameid(f,cut)
        src=take(tag)[ix]
    if not previs:
        if lo==320:
            return post(fx.track(src,ix,f-lo),f,key,lo,hi,u)
        if lo==448:
            return post(fx.track(src,-1,f-lo),f,key,lo,hi,u)
        if lo==735:src=fx.syllable(src,f,ix)
        if lo==484:src=fx.kissTint(src,ix)
        if lo==154:src=fx.question(src,ix,f)
        if lo==204:src=fx.grin(src,ix,f)
        if lo in (52,259):src=fx.lip_release(src,take(tag),f)
    if lo==0:z=1.015+.042*u; x=.58
    if key=='F0':z=1.08-.078*ease(u)
    if key=='F1':z=1.10-.065*u; jy=(1-u)*.022*sin(f*3)
    if key=='F3':z=1.04+.13*ease(u); x=.79; y=.61
    if lo==52:z=1.025+.031*ease(u)
    if lo==75:z=1.01+.059*u; x=.53; y=.32
    if lo==154:z=1.05-.045*ease(u)
    if lo==191:z=1.55; x=.64;y=.25
    if lo==204:z=1.012+.11*ease(u); x=.70;y=.53
    if key=='H0':z=1.079-.05*u; jy=.012*math.exp(-4*u)*cos(3*pi*u)
    if key=='H1':z=1.01+.105*ease(u)
    if key=='H2':z=1.136-.128*ease(u);x=.58
    if key=='H3':z=1.38-.37*ease(u); x=.59
    if key=='D0':z=1.04+.18*ease(u);jx=sin(f*3)*.008
    if key=='D1':z=1.18-.178*ease(min(u*2.4,1));jy=.013*math.exp(-6*u)*cos(8*pi*u)
    if lo==320:z=1.05+.13*ease(u);x=.9-.61*u
    if lo==388:z=1.005+.079*ease(u); x=.56; y=.23
    if lo==448:z=1.05+.094*ease(u);x=.71
    if lo==459:z=1.16-.088*ease(u);x=.74;y=.018
    if lo==484:z=1.018+.083*ease(u);x=.61
    if lo==529:z=1.14-.13*u;x=.34;y=.39
    if lo==555:z=1.097-.092*ease(u)
    if lo==564:z=1.44+.16*ease(u);x=.59;y=.26
    if lo==576:z=1.22-.19*ease(u);y=.72; jy=.006*sin(1.2*f)
    if lo==600:
        z=1.025+.076*u+.185*u**6
        x=.70-.53*u
        y=.14+.12*u
    if lo in (649,657):z=1.025+.14*ease(u);x=.69;jy=sin(f*2)*.007
    if lo==672:z=1.04+.093*ease(u);x=.37
    if key=='Q0':z=1.14-u*.09
    if lo in [692,697]:z=1.01+.19*math.exp(-.147*(f-692)); jy=.022*sin(f*1.6)*math.exp(-.23*(f-692))
    if lo==719:z=1.012+.048*u
    if lo==735:z=1.37; x=.59; y=.22
    im=cam(src,z,x,y,jx,jy)
    if lo==600: im=skid(im,f,z,x,y)
    return post(im,f,key,lo,hi,u)

def render(path,previs,lo=0,hi=768):
    if not (0<=lo<hi<=768):raise ValueError("Check frame range")
    print(path,'range',lo,hi,flush=True)
    quality=['-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p'] if previs else ['-c:v','libx264rgb','-qp','0','-preset','ultrafast','-threads','4']
    cmd=['ffmpeg','-v','error','-xerror','-n','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-framerate','24','-i','-','-an',*quality,'-bf','0',str(path)]
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        for cut in cuts:
            for f in range(max(lo,cut[0]),min(hi,cut[1])):
                im=frame(f,cut,previs)
                assert im.shape==(H,W,3) and im.dtype==np.uint8,(f,im.shape)
                proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('video encode error')
    print("rendered",hi-lo,flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--previs',action='store_true')
    ap.add_argument('--output',type=Path)
    ap.add_argument('--span',nargs=2,type=int,default=(0,768))
    opt=ap.parse_args()
    if opt.previs:
        cuts=json.loads((HERE/'blocking.json').read_text(encoding='utf8'))
        validate(cuts)
    elif not opt.output:
        ap.error('Supply a new lossless layout path with --output')
    render(opt.output if opt.output else A/'previs.mp4',opt.previs,*opt.span)
