"""Matte the C tracking shot, keyed to the source-frame coordinates. Run analyze.py first."""
from pathlib import Path
import json
import cv2 as cv
import numpy as np
cv.setNumThreads(2)
R=Path(__file__).resolve().parents[2]
A=Path("E:/AI/AnimeVoiceLocal/QA")/R.name/"visual/matte/analysis"
OUT=R/'inputs/mattes/run'
Y,X=np.mgrid[:768,:1344].astype(np.float32)
def ramp(x,a,b):
    return np.clip((x-a)/(b-a),0,1)
def soft(m,s):
    return cv.GaussianBlur(m.astype(np.float32),(0,0),s)
def morph(m,d,op=cv.MORPH_CLOSE):
    return cv.morphologyEx(np.uint8(m),op,cv.getStructuringElement(cv.MORPH_ELLIPSE,(d,d)))>0
def major(m,size):
    _,idx,stats,_=cv.connectedComponentsWithStats(np.uint8(m))
    return (stats[idx,cv.CC_STAT_AREA]>size)&(idx>0)
def envelope(pts):
    return cv.fillPoly(np.zeros(X.shape,np.uint8),[np.int32(pts)],1)>0
def decode(name,i,flag=0):
    return cv.imdecode(np.fromfile(A/f'{name}{i:03}.png',np.uint8),flag)
def hair_bands(i,hair):
    # Natural hair and ribbon paths across the uprights, traced on a 264-wide review proxy.
    keys={
       0:([68,58,35,25,21,22,26,36,43,44,35],[89,72,60,57,57,60,62,65,64,61,52]),
       2:([64,56,30,23,21,26,36,49,52,49,34],[88,71,61,59,63,69,71,72,72,63,50]),
       4:([62,55,32,24,23,28,42,52,54,49,34],[86,70,60,58,62,68,74,74,68,60,42]),
       5:([64,54,32,22,22,34,43,56,62,53,38],[84,68,60,62,67,77,83,84,79,65,41]),
       7:([59,49,26,18,26,48,64,70,67,52,37],[80,64,60,63,73,90,92,94,87,67,44]),
       8:([62,53,31,19,24,46,65,71,67,52,34],[78,64,58,64,77,96,104,106,94,71,45]),
       9:([45,33,30,21,32,71,89,94,87,56,35],[87,68,64,72,91,112,122,120,104,74,44]),
       11:([49,37,33,22,38,90,110,106,91,61,37],[85,68,66,76,105,134,142,138,122,91,43]),
       12:([49,42,36,21,38,88,110,107,91,60,36],[75,62,63,78,117,137,142,139,122,83,43]),
       13:([50,47,37,32,68,119,132,127,106,63,37],[83,68,66,91,133,153,163,154,137,98,44]),
    }
    t=min(i,13)
    l=max(k for k in keys if k<=t); h=min(k for k in keys if k>=t)
    scale=640/264
    xx=np.arange(1344,dtype=np.float32)
    def center(lane):
        line=np.array(keys[l][lane])+(np.array(keys[h][lane])-np.array(keys[l][lane]))*((t-l)/max(h-l,1))
        z=np.interp(xx,np.arange(11)*24*scale,line*scale)
        return soft(z[None],7)
    rib=center(0);tail=center(1)
    dist=abs(Y-rib)
    diff=abs(Y-tail)
    x0=np.interp(t,[0,5,8,10,11,13],[15,74,116,89,154,171])
    weight=ramp(X,x0-5,x0+32)
    if i>=13:weight*=ramp(X,241,284)
    if i>=5:
        # Thin strokes cross bright mullions, refine the proxy knots at source scale.
        path=[
          [67,54,47,52,57,78,87,97,113,123,144,151,153,153,148,134],
          [54,45,42,51,63,82,107,127,150,160,167,168,168,163,153,135],
          [55,50,50,59,85,112,179,182,202,216,224,226,217,203,187,160],
          [53,43,47,57,83,111,178,230,255,264,268,263,249,233,215,179],
          [38,39,65,81,115,156,232,272,292,309,315,311,300,280,253,219],
          [41,38,47,99,124,159,241,293,333,348,356,350,335,320,297,265],
          [45,47,51,100,138,196,272,340,374,388,395,396,391,372,344,309],
        ][(i-5)//2]
        trace=np.float32(np.interp(xx,np.arange(140,516,25),path))[None]
        trace=soft(trace,4)
        slope=np.gradient(trace,axis=1)
        measured=abs(Y-trace)/(1+slope*slope)**.5
        fade=ramp(X,127,151)*ramp(X,555,510)
        dist=fade*measured+(1-fade)*dist
    ribbon=weight*ramp(dist,13,6)
    if i>13:
        return np.maximum(hair,ribbon*ramp(X,244,269)*ramp(X,525,493))
    band=ramp(diff,18+X*.026,10+X*.018)*ramp(X,0,28)
    if i>=11:band*=ramp(X,65+(i-11)*43,120+(i-11)*43)
    if i>=13:band*=ramp(X,301,333)
    limit=np.maximum(ramp(diff,82,54),ramp(dist,24,12))
    limit=np.maximum(limit,ramp(X,486,547))
    mask=np.maximum.reduce([hair.astype(np.float32)*limit,band,ribbon])
    return np.where((X<580)&(Y<tail+68),mask,hair)
def mattes(i):
    img=decode("x",i,1)
    b,g,r=cv.split(img.astype(np.float32))
    hue,sat,val=cv.split(cv.cvtColor(img,cv.COLOR_BGR2HSV))
    p=decode("p",i)/255.
    prior=np.median([decode("p",j) for j in range(max(0,i-2), min(56,i+3))],axis=0)/255.
    dx=round(-.37*i)
    # Independent dark seat and three feet, no floor reflection.
    stool=(r<162)&(g<114)&(b<118)&(X>547+dx)&(X<724+dx)&(Y>527)&(Y<582)
    stool=major(morph(morph(stool,3,cv.MORPH_OPEN),7),40)
    stool|=(X>=560+dx)&(X<=701+dx)&(Y>=542)&(Y<568)
    # The gold rings and reflected highlights are inside the carved legs.
    levels=[571,588,599,621,636,644,649,660,670,678,682]
    for centers,radii in (
      ([593,592,591,586,584,581,580,579,578,577,577],[18,16,14,13,13,15,12,11,10,8,4]),
      ([642,641,640,637,636,634,633,632,630,630,630],[14,12,10,10,13,10,10,8,5,0,0]),
      ([678,676,673,670,668,667,666,665,664,664,664],[20,18,15,13,14,15,12,11,10,4,0])):
        axis=np.interp(Y[:,0],levels,centers)[:,None]+dx
        radius=np.interp(Y[:,0],levels,radii)[:,None]
        stool|=(Y>=571)&(Y<683)&(abs(X-axis)<radius)
    # Opaque head, torso, skirt, gloves, extended legs.
    roi=envelope([(508,24),(648,24),(747,48),(772,146),(748,256),(768,317),
                  (801,358),(861,383),(1075,559),(1054,629),(911,683),(697,683),(694,547),
                  (526,545),(473,518),(435,455),(542,357),(590,338),(594,232),(558,181),(509,115)])
    score=np.where((X<692)&(Y>255),.55*p+.45*prior,p)
    body=roi&(score>.64)
    body|=envelope([(592,77),(663,61),(704,93),(715,132),(698,199),(668,219),
                    (710,343),(782,393),(709,493),(662,522),(536,529),(508,491),
                    (528,432),(622,346),(624,205),(580,161)])
    body&=~((X<690+dx)&(Y>563))
    body=major(morph(morph(body,3,cv.MORPH_OPEN),5),100)
    # A stationary vertical window bar runs immediately behind the nose.
    lift=np.interp(i,[0,3,8,12,18,24,55],[0,0,4,8,12,13,13])
    cheek=np.interp(Y[:,0]-lift,[70,105,127,140,150,157,161,167,174,186,205,211,239,270],
                    [754,748,739,729,724,735,735,732,733,730,723,718,708,735])[:,None]-.347*i
    body[(X>cheek)&(Y>118)&(Y<269)]=False
    body[(Y>215)&(Y<294)&(X>695)&(b-r>14)]=False
    # Hair and ribbon move across the bright pillar, then fall behind the transparent wing.
    xstart=np.interp(i,[0,7,10,12,14,16,18,20,22,24,26],[0,0,0,6,28,112,186,236,260,267,428])
    bottom=np.interp(i,[0,6,10,12,15,18,21,24,28],[239,298,367,425,480,524,589,612,592])
    zone=(X>xstart-9)&(X<637)&(Y<bottom)&(Y<535+np.maximum(0,(485-X)*.5))
    hair=(hue>=10)&(hue<31)&(sat>52)&(r>118)&(Y>57)
    ribbon=(hue>=69)&(hue<104)&(sat>34)&(g>75)&(Y<418)
    hair|=ribbon
    hair&=zone&((X>204)|(Y<414))
    hair&=~((X<54)&(Y<80))
    hair&=~((X>350)&(X<480)&(Y<107))
    hair&=~((X<536)&(Y>372)&(p<.24)&(r-b<72)&(hue<69))
    hair&=(Y>27)&~((X<530)&(i>23)&(Y<225))
    if i>=20:
        hair|=(Y>72)&(Y<328)&(X>549-.19*Y)&(X<601)
    hair&=~((X<524)&(Y>497)&(i>=24))
    # Reject the carved uprights and snow highlights alongside the ponytail.
    start=np.interp(i,[0,4,6,8,10,12,14,16,18,20,22,24],[30,51,72,94,125,159,201,258,298,332,386,476])
    hair&=~((X>335)&(X<530)&(Y<start+(472-X)*1.43)&~ribbon)
    hair&=~((X>120)&(X<247)&(sat<85)&(hue<16)&(Y>220)&(Y<325))
    hair=major(morph(morph(hair,7,cv.MORPH_OPEN),21),1200)
    hair=morph(hair,3,cv.MORPH_DILATE)
    # Fill small holes without closing the gap between the two locks.
    holes,ids,stats,_=cv.connectedComponentsWithStats(np.uint8(~hair))
    hair|=stats[ids,cv.CC_STAT_AREA]<2300
    if i<=18:
        hair=hair_bands(i,hair)
    if i>13:
        hair=hair.astype('float32')
        hair[(X>454)&(X<514)&(Y<129)]=0
        hair[(X>454)&(X<509)&(Y<209)&(i>15)]=0
    if 14<=i<=18:
        hair[(X<181)&(Y>295)]=0
    if i>=19:
        hair[(X<441)&(Y>405)&(i>=23)]=0
    hair=np.maximum(hair,(p>.82)&(X>510)&(X<628)&(Y>72)&(Y<323)&(b-r<34))
    # Retain glassy pink membranes without the blue stream behind the actor.
    wing=envelope([(231,195),(486,187),(687,350),(540,477),(364,547),(323,530),(339,474),(225,433)])
    tint=ramp(r-g,23,47)*ramp(r+b-2*g,20,50)*ramp(r,145,203)
    tint*=ramp(Y,221 if i>8 else 173,307 if i>8 else 218)
    tint*=ramp(X,248,318)
    wing=soft(cv.morphologyEx(tint*wing,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(53,22))),2.8)*.8
    pony=soft(hair,1.55)
    if i>=20:pony*=np.maximum(ramp(X,385,494),np.float32(ramp(float(i),23,20)))
    result=np.maximum.reduce([pony,soft(body,.97),soft(stool,.84),wing])
    result*=soft(major(morph(result>.22,25),2550),2)
    result[(X>cheek+2)&(Y>118)&(Y<265)]=0
    result[(b-r>41)&(Y>457)&(X<557+dx)]=0
    return result.clip(0,1)
if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    for i in range(56):
        alpha=mattes(i)
        cv.imencode('.png',np.rint(alpha*255).astype(np.uint8))[1].tofile(OUT/f'{i:03}.png')
    feet=[[round(620-.37*i,2),681] for i in range(56)]
    (OUT/'feet.json').write_text(json.dumps(feet)+'\n',encoding='utf8')
