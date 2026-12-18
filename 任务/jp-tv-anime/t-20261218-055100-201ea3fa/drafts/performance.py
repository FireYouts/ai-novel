"""Mouth & eyelid animation cels in the local 832x466 layout of each shot."""
import wave
from pathlib import Path
from math import sin, cos, exp, radians, pi
import skia as s
import numpy as np
from firefly import _paint, _path, _glow, _star, _disc

# mouth centre, slope, half-width, blush tone, lip corner lift, max opening
MOUTH={
'A0':(549,342,-14,22,0xf3c8c1,4.6,21),
'A1':(515,326,14,15,0xf2c6bb,-.6,14),
'C0':(485,272,-23,17,0xf6c6be,3.3,18),
'C1':(455,311,-29,11,0xf4c4bd,0,13),
'C2':(499,278,12,16,0xf4c3bb,3,14),
'A2':(498,290,-23,10,0xf5cac2,-.8,16),
'A3':(503,296,-16,22,0xf5c9bf,4,16)}
# Key exposure of syllables. Vertical opening alone cannot convey rounded vowels.
SHAPES={2:[(38,.82,1),(42,.49,.83),(47,.88,1.08),(53,.64,.93),(66,.56,.86),(71,.87,.6),(75,.45,.72),(82,.92,1.08),(85,.42,.75)],
3:[(109,.51,.79),(116,.82,.6),(121,.41,.64),(134,.65,.58),(138,.94,1),(143,.86,1.12),(147,.32,.73),(151,.48,.61)],
4:[(178,.42,1.05),(182,.83,1),(186,.29,.79),(191,1,1.12),(196,.53,.88)],
10:[(484,.39,.96),(488,.84,1),(492,.58,.59),(496,.97,.84),(499,.42,.8)],
11:[(540,.78,1),(544,.13,.77),(546,.64,.92),(549,.59,.53)],
12:[(573,1,.86),(577,.51,.67),(580,.2,.56)],
13:[(610,.75,.54),(613,.12,.75),(615,.66,.91),(618,.26,.72),(621,.92,1.04),(625,.24,.72)]}
def voice():
    with wave.open(str(Path(__file__).resolve().parents[1]/'inputs/dry.wav')) as f:
        samples=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)
    env=np.sqrt(np.mean(samples.reshape(720,2000)**2,axis=1))
    env=np.convolve(env,[.28,.55,.17],'same')
    return np.clip(env/np.quantile(env,.91),0,1)
ENV=voice()
def lips(c,shot,key,frame,at=None):
    x,y,a,w,col,sm,h=MOUTH[key]
    if at: x,y,a,w,col,sm,h=at
    seq=SHAPES[shot]
    env=ENV[frame]
    if not seq[0][0]-1<=frame<=seq[-1][0]+1 or env<.016:return
    times,opens,widths=zip(*seq)
    amp=(.53+.6*env)*np.interp(frame,times,opens)
    amp*=min(1,env*7)
    if amp<.095:return
    c.save()
    c.translate(x,y)
    c.rotate(a)
    # local cel backing, soft edge kept within the flat cheek region
    p=_paint(col)
    p.setMaskFilter(s.MaskFilter.MakeBlur(s.BlurStyle.kNormal_BlurStyle,1.2))
    c.drawOval(s.Rect.MakeLTRB(-1.48*w,-10,1.48*w,12),p)
    size=w*np.interp(frame,times,widths)*(.72+.28*amp)
    d=amp*h
    u=-.24*d+.22*sm
    b=.82*d+.8*sm
    lip=_path((-size,0),(-.75*size,u*.65,-.10*size,u*1.52,.20*size,u*1.18),
               (.65*size,u*.84,.89*size,0,size,-.7),
               (.74*size,b*1.77,-.62*size,b*1.49,-size,0),())
    c.drawPath(lip,_paint(0x933e42))
    c.save()
    c.clipPath(lip,doAntiAlias=True)
    c.drawOval(s.Rect.MakeLTRB(-.93*size,b*.48,size*.76,b*1.75),_paint(0xf38d85))
    if d>4 and size>9:
        c.drawPath(_path((-size,u-5),(size,u-5),(size,-.5),(.2*size,u+3.5,-.28*size,u+2.2,-size,.15),()),_paint(0xfff5eb))
    c.restore()
    c.drawPath(lip,_paint(0x602930,.93,.92))
    c.drawLine(-size-1,-.6,-size+1.5,.5,_paint(0x592829,1.26))
    c.drawLine(-2,b+3,3,b+2.7,_paint(0xffeddf,.93,.84))
    c.restore()

# Hand laid upper lid and lower lash endpoints at the actual eye angle.
# x0,y0 x1,y1, upper control, lower control, corner sign
LIDS={
'A0':[(433,292,521,280,481,258,466,330,-1),(571,261,605,211,579,218,602,279,1)],
'A1':[(418,192,497,230,466,207,431,225,-1),(564,244,654,246,592,235,647,284,1)],
'A3':[(363,228,441,214,401,204,373,258,-1),(502,195,588,161,527,168,581,202,1)]}
BLINK={2:60,3:126,13:633}
def blink(c,key,shot,f):
    if shot not in BLINK:return
    gap=f-BLINK[shot]
    close={-2:.37,-1:.94,0:1,1:1,2:.53,3:.14}.get(gap,0)
    if not close:return
    for x,y,X,Y,ux,uy,lx,ly,side in LIDS[key]:
        bottom=((1-close)*ux+close*lx,(1-close)*uy+close*ly)
        C0=(x+(X-x)*.05,y)
        C1=(X-(X-x)*.05,Y)
        bx,by=bottom
        off=close*(5 if key=='A0' else 2.7)
        left=y+off
        right=Y+off
        mask=_path((x-1,y-3),(ux,uy-6,X+1,Y-3),(X+1,right+1.5),
                   (bx,by+4,x-1,left+1.5),())
        c.drawPath(mask,_paint(0xf1bdb5 if key=='A0' else 0xebbaaf))
        lash=_path((x-6 if side<0 else x,left-2.6),(bx,by-5,X+7 if side>0 else X,right-2.6),
                   (bx,by+6,x-6 if side<0 else x,left-2.6),())
        c.drawPath(lash,_paint(0x321a24))
        xx,yy=(x,left) if side<0 else (X,right)
        c.drawPath(_path((xx,yy-1),(xx+side*9,yy-6),(xx-side*6,yy+2),()),_paint(0x301923))

def pose(c,key,shot,f):
    if key in MOUTH:
        lips(c,shot,key,f)
        blink(c,key,shot,f)
    # Keyed specular glints on the jewels, not random particles on the faces.
    jewel={'C0':(408,123,184),'A0':(526,143,66),'A1':(539,445,134),
           'A2':(463,90,575),'A3':(588,430,622),'C1':(405,149,490),'C2':(546,374,546)}.get(key)
    if jewel:
        x,y,t=jewel
        a=exp(-((f-t)/4)**2)
        _glow(c,(x,y),37,0x82e8ff,.55*a)
        _star(c,(x,y),16*a,0xfffce9,a)
