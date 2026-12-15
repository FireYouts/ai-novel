"""Cel exposure, dialogue poses and registration in half-panel coordinates."""
import cv2 as cv, numpy as np, soundfile as sf, math, os,sys,functools
from pathlib import Path
from timeline import *
from PIL import Image,ImageFont,ImageDraw
from math import sin,cos,pi,exp
from functools import lru_cache
cv.setNumThreads(3)
W,H=1280,720
def col(h):return tuple(bytes.fromhex(h)[::-1])
def sat(x):return max(0,min(x,1))
def ease(x):
 x=sat(x);return x*x*(3-2*x)
def decay(x):return exp(-max(0,x)*8)*cos(16*x)
def poly(a,pts,c):cv.fillPoly(a,[np.int32(pts)],col(c) if type(c)==str else c,cv.LINE_AA)
def line(a,pts,c,w=2):cv.polylines(a,[np.int32(pts)],False,col(c),int(w),cv.LINE_AA)
def box(a,x,y,w,h,c):cv.rectangle(a,(int(x),int(y)),(int(x+w),int(y+h)),col(c),-1)
def oval(a,x,y,w,h,c):cv.ellipse(a,(round(x),round(y)),(round(w),round(h)),0,0,360,col(c),-1,cv.LINE_AA)
@lru_cache(None)
def font(size):return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size)
@lru_cache(400)
def ink(s,size,c,stroke):
 f=font(size);x,y,w,h=f.getbbox(s)
 im=Image.new('RGBA',(w-x+stroke*2+6,h-y+stroke*2+6))
 ImageDraw.Draw(im).text((stroke+3-x,stroke+3-y),s,font=f,fill='#'+c,stroke_width=stroke,stroke_fill='#13111d')
 return cv.cvtColor(np.asarray(im),cv.COLOR_RGBA2BGRA)
def over(a,b,x,y):
 x,y=int(x),int(y);h,w=b.shape[:2]
 left=max(x,0);right=min(x+w,a.shape[1]);top=max(y,0);bot=min(y+h,a.shape[0])
 if left>=right or top>=bot:return
 r=a[top:bot,left:right];z=b[top-y:bot-y,left-x:right-x]
 if b.shape[-1]==3:r[:]=z
 else:
    m=z[:,:,3:4].astype('float32')/255
    r[:]=r*(1-m)+z[:,:,:3]*m
def txt(a,s,x,y,size,c='fff7e6',stroke=0,angle=0):
 b=ink(s,size,c,stroke);h,w=b.shape[:2]
 if angle:
    mat=cv.getRotationMatrix2D((w/2,h/2),angle,1);mat[1,2]+=70
    b=cv.warpAffine(b,mat,(w,h+140));h+=140
 over(a,b,x-w/2,y-h/2)
@lru_cache(None)
def plate(k):
 q=int(k[1])-1;i=q%2*836;j=q//2*470
 return cv.imread('inputs/art/'+k[0]+'.png')[j:j+470,i:i+836].copy()
def camera(a,z=1,x=.5,y=.5,dx=0,dy=0):
 h,w=a.shape[:2];s=max(W/(w-12),H/(h-12))*max(1,z)
 tx=min(-5*s,max(W-(w-5)*s,(W-w*s)*x+dx))
 ty=min(-5*s,max(H-(h-5)*s,(H-h*s)*y+dy))
 return cv.warpAffine(a,np.float32([[s,0,tx],[0,s,ty]]),(W,H),flags=cv.INTER_CUBIC)
# x, y, natural opening width and height, tilt, attitude. Coordinates exclude neighboring panels.
mouth={'N1':(260,87,37,16,29,1),'A2':(214,128,10,2,-6,0),'A3':(237,142,33,35,16,-1),'A4':(271,114,19,13,-21,-1),
'B1':(236,100,19,3,0,-1),'B2':(240,195,37,7,6,-1),'B3':(236,139,8,6,-18,0),'B4':(226,130,24,20,-17,1),
'C4':(292,134,22,16,-20,1),'D2':(243,129,39,24,-26,1),'D3':(242,145,38,5,12,-1),'D4':(113,121,20,3,7,-1),
'E1':(217,130,30,24,-16,-1),'E2':(262,121,29,6,8,-1),'E3':(226,113,26,10,-10,1),
'F1':(138,86,27,18,30,1),'F3':(159,72,26,27,21,-1),'F4':(232,116,51,14,-24,1),
'G1':(238,122,20,16,10,1),'G2':(247,114,7,5,0,0),'G3':(220,99,10,3,0,-1),
'H1':(232,109,26,5,-4,-1),'H3':(142,105,9,5,24,-1),'H4':(241,151,37,3,-12,1),
'I1':(187,151,16,2,0,0),'I2':(236,115,9,5,37,0),'I3':(228,101,42,16,15,-1),
'J2':(231,137,33,36,9,-1),'J3':(216,131,22,2,-28,1),'J4':(210,119,33,2,-17,1),
'N2':(233,139,8,2,-15,0)}
eyes={'A2':[(194,104,9,10,-19),(228,89,15,10,-17)],'G3':[(196,311-235,13,6,2),(234,76,12,6,-5)],'B3':[(203,117,13,7,-8),(247,102,14,10,-22)],'B2':[(243,119,21,8,11),(309,132,16,6,9)],'E2':[(249,71,15,7,10),(294,80,14,7,14)],'E3':[(199,78,16,8,-5),(241,70,14,8,-12)],'H4':[(200,104,19,9,-4),(256,94,16,8,-15)],'H1':[(199,71,13,6,-16),(244,61,15,7,-3)],'G2':[(228,94,12,6,6),(266,91,12,7,-5)],'J3':[(175,107,10,5,-13),(218,84,16,6,-20)],'J4':[(167,90,14,8,-22),(232,60,20,8,-16)]}
speech={}
for c in cues:
 a=sf.read(take(c['id']))[0]
 for j in range(c['end']-c['start']):
    q=a[max(0,j*1000-120):j*1000+1040];v=np.sqrt(np.mean(q*q)) if len(q) else 0
    speech[j+c['start']]=(c, v)
@lru_cache(256)
def pose(k,level,blink):
 a=plate(k).copy()
 if k in mouth and level>=0:
    x,y,w,h,tilt,emotion=mouth[k]
    # Separate closed, half, rounded and accented cel mouths. Maintain ink and skin color around the chin.
    x*=2;y*=2;w*=2;h*=2
    th=tilt*pi/180
    def points(p):
        p=np.float32(p);X=p[:,0];Y=p[:,1]
        return np.column_stack((x+X*cos(th)-Y*sin(th),y+X*sin(th)+Y*cos(th)))
    if h>6 or k in ('H4','J3','J4','D3','B1','G3','A2','N2','I1'):
        h=max(11,h)
        mask=np.zeros(a.shape[:2],np.uint8)
        poly(mask,points([(-w*.58,-h*.62),(w*.58,-h*.62),(w*.56,h*.58),(-w*.56,h*.58)]),255)
        # Interior cel matte sampled along the cheek.
        xx,yy=np.int32(points([(0,-.55*h-4)])[0])
        area=a[yy-2:yy+3,xx-3:xx+4]
        skin=tuple(map(int,np.median(area.reshape(-1,3),axis=0)))
        if skin[2]<185:skin=(150,185,243)
        a[mask>0]=skin
    if level==0:
        u=np.linspace(-.45,.45,17);p=points([(i*w,emotion*w*(.045-.39*i*i)) for i in u])
        line(a,p,'532e30',2 if w>=45 else 1)
    else:
        mw=max(w*.96,18)*[0,.68,.92,1,.54][level];mh=max(w*.52,h)*[0,.28,.59,.94,.79][level]
        u=np.linspace(-1,1,18);curve=np.sqrt(1-u**2)
        top=-mh*.48*curve**.68+.09*emotion*mw*(.2-u*u)
        bot=mh*.55*curve**1.2+.09*emotion*mw*(.2-u*u)
        def patch(aa,bb,c,border=False):
            p=points(list(zip(u*mw/2,aa))+list(zip(u[::-1]*mw/2,bb[::-1])))
            poly(a,p,c)
            if border:line(a,np.vstack([p,p[:1]]),'422333',2 if w>27 else 1)
        patch(top,bot,'642f3a',True)
        patch(bot-(bot-top)*.48*curve,bot-.65*curve,'df8173')
        if mw>21 and level>1 and level!=4:patch(top+.45*curve,top+(bot-top)*.19*curve,'ffeadb')
 if blink:
    for x,y,w,h,tilt in eyes.get(k,[]):
        b=np.array([[[2*x+2*w*u,2*y+.49*h*(1-u*u)+w*u*tilt*.0349] for u in np.linspace(-1,1,17)]],np.int32)
        cv.ellipse(a,(2*x,2*y),(2*w,2*h+1),tilt,0,360,(142,178,233),-1,cv.LINE_AA)
        line(a,b[0],'392331',3)
 if k in ('D4','E3','K1','I1'):
    # One overlay for the on-set prop, corner pins defined separately for each shot.
    badge=plate('I1')[230:402,490:679]
    corners={'D4':[(408,236),(464,234),(462,294),(403,294)],'E3':[(457,330),(579,330),(579,453),(457,453)],'K1':[(461,171),(583,135),(630,264),(499,310)],'I1':[(490,230),(679,230),(679,402),(490,402)]}
    if k in ('K1','D4','E3'):
        dst=np.float32(corners[k])
        mat=cv.getPerspectiveTransform(np.float32([(0,0),(188,0),(188,171),(0,171)]),dst)
        if k=='K1':poly(a,[(460,170),(581,132),(632,273),(514,313)],'31242a')
        if k=='E3':poly(a,[(456,331),(582,333),(579,431),(508,456),(457,430)],'472e27')
        cv.warpPerspective(badge,mat,(836,470),dst=a,borderMode=cv.BORDER_TRANSPARENT)
 if k=='C1':txt(a,'禁止说实话',446,346,31,'fef2d0',0,-9)
 if k=='N3':
    txt(a,'涉案',235,92*2,23,'a62d28',0,-9);txt(a,'物证',228,211,23,'a62d28',0,-9)
 return a

mouth.update({'P2':(209,95,29,13,12,-1),'P3':(246,133,40,27,29,1),'Q2':(231,107,21,15,16,-1),'M3':(306,95,11,11,-13,-1)})
# Articulated foreground drawings. Each silhouette is drawn on its own exposure sheet.
parts={
'B1':((45,234),-21,[(0,167),(19,126),(56,104),(64,90),(107,68),(137,58),(182,31),(208,35),(211,47),(180,71),(153,83),(139,99),(122,100),(129,126),(126,146),(104,150),(111,189),(140,234),(0,234)]),
'G1':((142,172),-26,[(41,0),(136,0),(125,47),(161,105),(175,126),(153,179),(111,164),(98,108),(82,91),(99,59),(90,38)]),
'G2':((145,224),-16,[(102,230),(116,167),(128,146),(123,73),(159,65),(169,112),(155,153),(171,189),(171,230)]),
'M2':((13,223),13,[(0,160),(61,124),(93,130),(142,110),(156,80),(202,41),(263,55),(276,103),(262,146),(222,171),(193,183),(162,196),(151,235),(0,235)]),
'H3':((81,227),18,[(66,202),(144,150),(184,120),(205,94),(225,86),(229,52),(248,46),(243,96),(235,149),(200,169),(186,184),(178,191),(169,211),(141,224),(133,235),(60,235)]),
'K2':((10,144),-13,[(0,112),(76,107),(106,119),(159,9),(178,3),(179,24),(143,124),(138,162),(102,182),(92,211),(0,202)]),
'I1':((271,233),-13,[(215,235),(219,208),(247,84),(268,76),(284,23),(321,25),(372,49),(377,98),(350,228),(339,235)]),
'N2':((117,232),8,[(39,176),(62,109),(127,134),(155,134),(175,155),(173,200),(150,218),(126,235),(79,235),(60,208),(64,190)]),
'H1':((106,235),-7,[(46,235),(64,145),(91,127),(93,90),(150,85),(155,123),(166,151),(168,184),(132,211),(120,235)]),
'N3':((86,235),12,[(32,167),(48,58),(79,58),(86,26),(161,33),(175,49),(163,101),(169,106),(132,184),(106,199),(96,235),(52,235)]),
'F3':((94,209),-10,[(62,178),(108,134),(150,109),(185,99),(211,100),(221,91),(332,92),(343,100),(331,116),(271,122),(210,135),(190,154),(111,190)])}
@lru_cache(None)
def separate(k):
 center,ang,points=parts[k]
 m=np.zeros((470,836),np.uint8);poly(m,np.array(points)*2,255)
 m=cv.dilate(m,np.ones((5,5),np.uint8))
 base=pose(k,-1,False);rect=cv.boundingRect(m)
 clean=cv.inpaint(cv.resize(base,(418,235)),cv.resize(m,(418,235)),5,cv.INPAINT_TELEA)
 return m,cv.resize(clean,(836,470)),cv.GaussianBlur(m,(5,5),1)
def gesture(k,a,t,u):
 if k not in parts or k=='B1':return a
 (x,y),ang,points=parts[k];m,bg,alpha=separate(k)
 r=decay(t*.92)
 if k=='M2':r=-.54*abs(sin((t-.06)*pi/.29))**2*(1-ease((t-.38)*4))
 if k in ['H1','N2']:r=.45*cos(pi*u)-.15
 if k=='H3':r=.71-.82*ease(u*2)
 if k=='N3':r=decay(t*.8)
 if k=='F3':r=-decay(t*1.55)
 if k in ['G1','G2','B1']:r=decay(t*1.2)+.028*sin(t*7)
 # Hold the final drawing; action accents land on twos.
 if k in ('G1','G2','I1','K2','N3','F3'):r*=.16
 elif k=='H3':r*=.13
 else:r*=.45
 if abs(r)<.008:return a
 mat=cv.getRotationMatrix2D((2*x,2*y),ang*r,1)
 if k=='I1':mat[1,2]+=r*145
 if k=='K2':mat[0,2]-=r*96
 if k=='N3':mat[1,2]+=r*72
 b=a.copy();cv.copyTo(bg,m,b)
 front=cv.warpAffine(a,mat,(836,470),borderMode=cv.BORDER_REPLICATE)
 mask=cv.warpAffine(alpha,mat,(836,470),borderMode=cv.BORDER_REPLICATE)
 cv.copyTo(front,mask,b)
 if abs(r)>.082 and k not in ('N2','H1','H3'):b=cv.GaussianBlur(b,(11,3),3)
 return b
def star(a,x,y,v):
 if v<=0:return
 for s,c in [(v,'ffd787'),(.68*v,'fffefa')]:
    poly(a,[(x+s*cos(i*pi/4)*(.15 if i%2 else 1),y+s*sin(i*pi/4)*(.15 if i%2 else 1)) for i in range(8)],c)
mouth.update({'R4':(234,98,21,26,0,-1),'S2':(230,127,53,38,14,-1),'S3':(244,101,49,21,14,-1)})
def act(k,t,u,f):
 if k=='B1':
    k=('R1' if t<.083 else 'R2' if t<.166 else 'R3' if t<.25 else 'R4' if u<.86 else 'B1')
 if k=='I3':
    k='S1' if t<.12 else 'S2' if t<.66 else 'S3' if t<1.12 else 'I3' if u<.83 else 'S4'

 c,v=speech.get(f//2*2,(None,0))
 if not c:c,v=speech.get(f,(None,0))
 level=-1
 if k in mouth:
    if c and c['id'] not in [8,10,12,16,34,37,38,42]:
        level=0 if v<.012 else 1 if v<.036 else 2 if v<.078 else 3
        if level>1 and (f//2)%7==4:level=4
        if k in ['R4','S2','A3','E1','J2','F3','P3','Q2','F1','G1','B4','D2','N1','C4'] and level==3:level=-1
    elif v2 and k not in ('P2','I3'):level=0
    elif k in ('B3','A3','J2','B4','E1','F4','D2','P3','G1','P2','Q2','N1','F1','F3','C4','I3'):level=-1
 pct=.23+((f-round(t*24))*37%49)/100
 blink=k in eyes and .25<t<2.7 and pct<u<pct+.09*u/max(t,.01)
 a=gesture(k,pose(k,level,blink),int(t*12)/12,u)
 if k in ['K1','P1','I1','E3','A1','G4','Q3','E4']:
    x,y={'K1':(282,79),'P1':(259,148),'I1':(294,126),'E3':(257,177),'A1':(222,185),'G4':(321,155),'Q3':(162,126),'E4':(290,150)}[k]
    a=a.copy();star(a,x*2,y*2,60*max(0,1-abs(u-.48)*5))
 if k=='K3':
    a=a.copy();txt(a,'反诈片道具',479,263,54,'a23526',0,7);line(a,[(323,236),(627,199),(636,287),(331,325),(323,236)],'a63828',6)
 punch=k in ('A3','I1','I3','K4','F3','E1','F2','G1','C1','C2','J2','Q2','M3','F1','B1','P4','K2','C4','B2')
 z=1.034+.08*ease(u)
 if punch:z=1.105-.094*decay(t)+.052*u
 if k in ['N3','E3','D3','H1','P2','K3','F2','E2']:z=1.06+.23*ease(u)
 if k in ['D4','G4','I4','H3','C3','Q4','J1']:z=1.18-.16*ease(u)
 cx={'N3':.07,'D4':.22,'K1':.65,'F2':.23,'H3':.31,'N1':.64,'M4':.7,'A4':.61}.get(k,.5)
 cy=.39
 if k=='P2' and f>2820:cy=1-ease(t*3);z=1.58-.32*ease(t*3)
 if k=='H2':cy=1-ease(u);z=1.20-.15*ease(u)
 if k=='D4':cx=.12;cy=.24;z=1.31+.16*ease(u)
 if k in ('S2','S3','S4','I3'):z=1.03+.10*u
 if k=='K3':cy=.65
 if k=='E4':cy=.18;cx=.6;z=1.12+.07*ease(u)
 if k=='H3':cy=.47;z=1.07+.07*ease(u)
 if k=='C2':cy=.16;z=1.02+.05*sin(pi*u)
 dx=6*sin(2*pi*u);dy=5*sin(u*pi*2+.3)
 if punch:dy+=28*decay(t*1.2)
 if k in ['C2','I4']:dy=11*sin(t*13);dx=10*cos(t*7)
 if k=='M2':dx=12*decay((t+.22)%.29)
 return camera(a,z,cx,cy,dx,dy)
