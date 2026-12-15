"""Render EP001, frames 0..359. The stage is measured in 800 x 450 units."""
import json,math,subprocess,sys
from pathlib import Path
from functools import lru_cache
from math import sin,cos,pi,exp
import numpy as np
import cv2 as cv
from PIL import Image,ImageFont,ImageDraw
from soundtrack import root,speech,rate
cv.setNumThreads(5)
S=2
W,H=800*S,450*S
pkg=root.parents[1]/'storyboard/t-20261201-140105-4d259918/results/特别行动组禁止说实话-AI分镜'
read=lambda f:json.loads((pkg/f).read_text(encoding='utf-8-sig'))
shots=read('shot-list.json')['shots'][:5]
keys=read('storyboard-image-bindings.json')['shots'][:5]
plan=read('ltx-prompt-relay-execution.json')['groups'][0]['keyframes']
cards={}
for i,(sh,k,tm) in enumerate(zip(shots,keys,plan),1):
    assert sh['id']==k['id']==tm['shot_id'] and tm['frame_count']==sh['duration_seconds']*24
    assert k['path']==tm['keyframe_path']
    cards[i]=cv.resize(cv.imdecode(np.fromfile(pkg/k['path'],np.uint8),1),(W,H),interpolation=cv.INTER_LANCZOS4)
def ease(t,a,b):
    x=np.clip((t-a)/(b-a),0,1)
    return x*x*(3-2*x)
def beat(t,a,d):
    return exp(-((t-a)/d)**2)
def path(pts):
    return np.rint(np.array(pts)*S).astype('int32')
def mask(pts,blur=.55):
    m=cv.fillPoly(np.zeros((H,W),np.uint8),[path(pts)],255,cv.LINE_AA)
    return cv.GaussianBlur(m,(0,0),blur*S) if blur else m
def clean(img,m,r=3,pad=2):
    b=cv.dilate(m,np.ones((pad*2+1,)*2,np.uint8))
    x,y,w,h=cv.boundingRect(b)
    p=np.s_[max(0,y-28):y+h+28,max(0,x-28):x+w+28]
    z=img.copy()
    z[p]=cv.inpaint(img[p],b[p],r,cv.INPAINT_TELEA)
    return z
def blend(img,src,a):
    return cv.blendLinear(img,src,1-a,a)
def pose(x,y,deg=0,dx=0,dy=0,scale=1):
    M=cv.getRotationMatrix2D((x*S,y*S),float(deg),float(scale))
    M[:,2]+=np.float64([dx,dy])*S
    return M
def camera(img,x,y,z,dx=0,dy=0,angle=0):
    return cv.warpAffine(img,pose(x,y,angle,dx,dy,z),(W,H),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
def layer(img,m):
    x,y,w,h=cv.boundingRect(m)
    return (cv.merge([*cv.split(img[y:y+h,x:x+w]),m[y:y+h,x:x+w]]),x,y)
def stamp(img,part,M=None,alpha=1):
    rgba,x,y=part
    h,w=rgba.shape[:2]
    if M is None: M=pose(0,0)
    A=M.copy()
    A[:,2]+=A[:,:2]@[x,y]
    corners=A@np.array([[0,w,w,0],[0,0,h,h],[1]*4])
    l,t=np.maximum(0,np.floor(corners.min(axis=1)-2).astype(int))
    r,b=np.minimum([W,H],np.ceil(corners.max(axis=1)+2).astype(int))
    if r<=l or b<=t:return
    A[:,2]-=[l,t]
    tile=cv.warpAffine(rgba,A,(r-l,b-t),borderMode=cv.BORDER_CONSTANT)
    img[t:b,l:r]=blend(img[t:b,l:r],tile[:,:,:3],tile[:,:,3].astype('float32')*float(alpha/255))
def glow(img,x,y,r,intensity,color):
    l,t=max(0,int((x-r)*S)),max(0,int((y-r)*S))
    v=img[t:int((y+r)*S),l:int((x+r)*S)]
    yy,xx=np.ogrid[:v.shape[0],:v.shape[1]]
    a=intensity*np.exp(-4*(((xx+l)/S-x)**2+((yy+t)/S-y)**2)/r**2)
    v[:]=np.minimum(255,v+a[:,:,None]*np.float32(color))
@lru_cache(None)
def font(size):
    f=ImageFont.truetype('C:/Windows/Fonts/NotoSansSC-VF.ttf',int(size*S))
    f.set_variation_by_axes([820])
    return f
def typography(txt,x,y,size,fill,stroke=0,outline='#171322'):
    f=font(size)
    w=int(f.getlength(txt))+30
    h=int(size*S*1.65)+12
    a=Image.new('RGBA',(w,h))
    d=ImageDraw.Draw(a)
    d.text((w/2,h/2),txt,font=f,anchor='mm',fill=fill,stroke_width=stroke,stroke_fill=outline)
    return cv.cvtColor(np.array(a),cv.COLOR_RGBA2BGRA),int(x*S-w/2),int(y*S-h/2)
@lru_cache(None)
def ident(name,job):
    im=Image.new('RGBA',(520,152))
    d=ImageDraw.Draw(im)
    end=325 if len(name)==2 else 398
    d.polygon([(8,15),(end-25,15),(end,40),(end-10,129),(8,129)],fill=(21,23,36,220))
    d.polygon([(8,15),(20,15),(20,129),(8,129)],fill='#ff6739')
    d.polygon([(end-72,15),(end-51,15),(end-62,29),(end-83,29)],fill='#ff6739')
    d.polygon([(end-46,15),(end-29,15),(end-40,29),(end-57,29)],fill='#ff6739')
    d.text((41,52),name,font=font(22),fill='white',anchor='lm')
    d.text((43,101),job,font=font(12),fill='#dbdeeb',anchor='lm')
    return cv.cvtColor(np.array(im),cv.COLOR_RGBA2BGRA),0,0
def credit(img,t,end,name,job,x,y):
    s=ease(t,.07,.32)
    fade=1-ease(t,end-.24,end)
    stamp(img,ident(name,job),pose(0,0,0,x-38*(1-s),y+6*(1-fade)),s*fade)
def subtitle(img,k,t,a,b):
    if a<=t<b:
        text=shots[k-1]['dialogue_cues'][0]['text'].rstrip('。')
        stamp(img,typography(text,400,409,22,'white',4),alpha=min(1,(t-a)*24,(b-t)*24))
audio=list(speech())
def mouth(img,k,t):
    start,a=audio[0 if k==2 else 1]
    u=round((t-start+.012)*rate)
    v=a[max(0,u-1250):max(0,u+1250)]
    amp=min(1,np.sqrt((v*v).mean())*3.15) if len(v) else 0
    x,y=(343.2,145.9) if k==2 else (410.7,163.6)
    small=k==2
    # Jaw opening, dark interior, upper teeth, tongue and lower lip highlights
    size=.61 if small else 1
    w=(8.1+2.2*sin(t*19.4)+amp*1.15)*size
    h=amp**.85*(5.5 if small else 4.9)
    def curve(pts,col):
        cv.fillPoly(img,[path([(x+w*i,y+h*j-i*.55) for i,j in pts])],col,cv.LINE_AA)
    if h<1.06:
        cv.polylines(img,[path([(x-w,y+.38),(x,y-.25),(x+w,y-.36)])],False,(49,37,61),2,cv.LINE_AA)
    else:
        curve([(-1,0),(-.84,-.57),(-.48,-.88),(.52,-.94),(.87,-.63),(1,.05),(.72,.76),(.35,1),(-.45,1),(-.88,.62)],(46,30,46))
        curve([(-.9,0),(-.57,-.52),(.67,-.6),(.86,0),(.53,.7),(-.56,.68)],(79,66,130))
        curve([(-.76,.37),(-.4,.05),(.38,.15),(.72,.4),(.46,.76),(-.44,.77)],(127,129,204))
        if h>1.8:curve([(-.72,-.56),(.59,-.73),(.74,-.46),(.17,-.29),(-.45,-.26)],(224,228,242))
def head_setup(k):
    img=cards[k].copy()
    if k==2:
        outline=[(292,135),(291,124),(277,131),(282,121),(265,124),(276,113),(257,113),(267,106),(255,99),(276,96),(255,86),(280,78),(283,66),(266,63),(277,58),(284,50),(284,38),(291,20),(302,7),(317,19),(324,22),(336,24),(348,29),(372,12),(380,31),(384,50),(381,64),(390,80),(400,83),(386,89),(394,104),(399,106),(390,108),(393,125),(384,117),(379,136),(366,149),(355,145),(340,161),(329,160),(310,147),(304,140),(303,152)]
        lips=mask([(335,146),(338,141),(349,140),(350,145),(346,151),(336,151)])
    else:
        outline=[(351,152),(335,144),(342,143),(332,125),(322,124),(333,117),(309,116),(326,107),(307,93),(327,94),(305,82),(323,82),(334,62),(313,54),(333,51),(330,14),(332,0),(465,0),(468,43),(479,55),(494,53),(476,63),(485,80),(489,88),(501,89),(485,99),(469,103),(480,117),(467,113),(463,137),(453,155),(450,148),(440,168),(439,152),(418,180),(410,185),(402,183),(373,158),(370,177)]
        lips=mask([(398,163),(403,158),(420,157),(424,163),(420,169),(401,169)])
    img=clean(img,lips,4,1)
    m=mask(outline,.7)
    return clean(cards[k],m,5,1),img,m

bases={k:head_setup(k) for k in (2,4)}
# Dark temples and lenses glide down over the bridge of the nose.
lensmask=mask([(358,122),(379,122),(400,122),(405,124),(417,122),(423,119),(454,115),(452,125),(448,132),(441,135),(423,136),(417,133),(413,128),(408,128),(400,136),(394,139),(373,140),(366,138),(362,134)],.42)
glasses=layer(cards[4],lensmask)
face=clean(bases[4][1],lensmask,6,0)
# Replace the skin behind the lowered glasses using the cheek's own palette.
for y in range(122*S,142*S):
    for x in range(358*S,454*S):
        if lensmask[y,x]>0:
            b=min(1,lensmask[y,x]/100)
            face[y,x]=face[y,x]*(1-b)+cards[4][143*S,max(373*S,min(440*S,x))]*b
for k in (2,4):
    if k==2:
        poly=[(139,451),(109,418),(87,374),(57,377),(76,355),(105,347),(87,329),(59,326),(78,316),(104,317),(90,307),(127,311),(150,323),(170,345),(178,384),(169,358),(178,403),(187,431),(208,451)]
    else:
        poly=[(136,451),(109,423),(99,390),(92,376),(103,379),(103,351),(118,316),(143,296),(169,285),(161,296),(179,288),(211,286),(201,291),(183,304),(170,322),(169,345),(181,328),(176,359),(170,388),(188,420),(213,435),(211,451)]
    m=mask(poly,1)
    cards['tail',k]=layer(bases[k][0],m)
    cards['bg',k]=clean(bases[k][0],m,5,1)
def talk(k,t):
    local=t-(3 if k==2 else 10)
    _,head,matte=bases[k]
    img=cards['bg',k].copy()
    swing=sin(local*3.9)+.25*sin(local*7)
    stamp(img,cards['tail',k],pose(175,454,(3.6 if k==2 else 2.3)*swing,0,-2.2*abs(swing),1.04))
    h=head.copy()
    # Wrists share the weight of the sign. Keep the fingers attached at all times.
    lag=sin(local*3.65)*1.2+1.2*beat(local,1.79,.21)
    if k==2:
        nudge=1.5*ease(local,1.39,1.92)
        stamp(img,grips[k],pose(410,375,lag*.18,0,lag+nudge))
    else:
        stamp(img,grips[k],pose(412,343,lag*.12,0,lag-.9))
    if k==2:
        nod=beat(local,.84,.13)+.8*beat(local,1.83,.15)+beat(local,2.62,.15)
        look=ease(local,1.36,1.85)
        angle=-3.2+3.8*look+.6*nod
        dy=3.6-6*look+1.9*nod+sin(local*4)
        M=pose(331,151,angle,-3*look,dy)
        glow(h,319+46*ease(local,1.38,1.82),113,8,beat(local,1.59,.15),[104,99,85])
        subtitle(img,k,t,3.42,6.35)
    else:
        nod=beat(local,.48,.2)*.8+beat(local,1.66,.14)*1.4+beat(local,2.36,.12)*.6
        M=pose(410,157,1.8-2.5*ease(local,.45,1.36)+nod*.8,1.7*sin(local*2.2),-1+nod*3.1+1.45*sin(local*4.1))
        offset=-10.1*(1-ease(local,.015,.32))+1.4*beat(local,.325,.06)
        if offset<-.65:
            h=face.copy()
        stamp(h,glasses,pose(408,128,0,0,offset))
        glow(h,433,113,4.7,beat(local,.41,.095),[63,45,69])
    mouth(h,k,t)
    # Quick pinna flick as he stops reading and again after his correction.
    if k==2:
        ear=mask([(280,55),(286,29),(301,6),(333,31),(308,43),(292,65)],1)
        twitch=beat(local,1.47,.083)-.48*beat(local,1.60,.095)+.58*beat(local,3.38,.08)
        if abs(twitch)>.005:
            stamp(h,layer(head,ear),pose(304,47,9*twitch,0,1*twitch))
    stamp(img,layer(h,matte),M)
    if k==4:
        z=1.035+.235*ease(local,-.27,3.23)
        img=camera(img,404,145,z,0,-10*ease(local,0,3))
        # Captions stay on the screen plane.
        subtitle(img,k,t,10.18,12.97)
    else:img=camera(img,400,200,1.012)
    return img
# Move the warning lettering with the board in both close-ups.
def warning_texture():
    text=typography('这是诈骗',140,36,52,'#cb302a')
    b=np.zeros((144,560,4),np.uint8)
    stampx,x,y=text
    x0,y0=max(0,x),max(0,y)
    x1,y1=min(560,x+stampx.shape[1]),min(144,y+stampx.shape[0])
    b[y0:y1,x0:x1]=stampx[y0-y:y1-y,x0-x:x1-x]
    return b
def decal(img,quad):
    src=warning_texture()
    M=cv.getPerspectiveTransform(np.float32([(0,0),(560,0),(560,144),(0,144)]),np.float32(quad)*S)
    patch=cv.warpPerspective(src,M,(W,H),flags=cv.INTER_CUBIC)
    stamp(img,(patch,0,0))
def script_text(img,quad):
    canvas=np.zeros((160,300,4),np.uint8)
    for label,y,size in [('请把存款',45,13),('转入安全账户',105,16)]:
        part,x0,y0=typography(label,75,y/2,size,'#38313d')
        canvas[y0:y0+part.shape[0],x0:x0+part.shape[1]]=part
    hom=cv.getPerspectiveTransform(np.float32([(0,0),(300,0),(300,160),(0,160)]),np.float32(quad)*S)
    stamp(img,(cv.warpPerspective(canvas,hom,(W,H),flags=cv.INTER_CUBIC),0,0))
script_text(cards[2],[(362,207),(514,195),(505,247),(355,259)])
script_text(cards['bg',2],[(362,207),(514,195),(505,247),(355,259)])
script_text(cards[1],[(191,126),(234,127),(233,143),(190,142)])
decal(cards['bg',4],[(296,246),(522,244),(522,304),(296,306)])
grips={}
for k,shape in [(2,[(349,193),(523,182),(528,190),(511,282),(446,289),(451,335),(466,383),(430,404),(386,400),(356,385),(356,337),(374,300),(387,294),(343,296),(339,282)]),
                (4,[(288,216),(299,209),(520,208),(536,217),(537,270),(555,271),(580,319),(564,350),(525,364),(502,356),(423,356),(423,412),(394,413),(394,355),(312,357),(268,352),(242,327),(247,281),(275,256),(287,260)])]:
    mat=mask(shape,.5)
    grips[k]=layer(cards['bg',k],mat)
    # A narrow edge fill is enough for sub-pixel breathing.
    edge=cv.subtract(mat,cv.erode(mat,np.ones((19,19),np.uint8)))
    cards['bg',k]=clean(cards['bg',k],edge,3,1)
# Opening: separate planes for the tally, actor's wrist and camera track.
wide=cards[1].copy()
arm=mask([(186,149),(186,126),(189,121),(231,122),(237,125),(237,151),(234,154),(214,155),(214,161),(215,170),(210,175),(208,184),(203,197),(194,202),(192,198),(192,180),(200,174),(205,162),(207,154),(190,154)])
sign=layer(wide,arm)
wide=clean(wide,arm,4,1)
def opening(t):
    img=wide.copy()
    p=ease(t,.47,1.1)
    stamp(img,sign,pose(194,197,-24*(1-p)+4*beat(t,1.08,.12)-1.6*beat(t,1.28,.13),0,1.8*sin(4*t)+9*(1-p)))
    glow(img,729,192,17,ease(t,.27,.32)*(.48+.7*beat(t,.36,.12)),[20,40,210])
    if t<.29:
        cv.ellipse(img,(1458,384),(12,6),-4,0,360,(34,30,70),-1,cv.LINE_AA)
    move=1-(1-min(t/1.7,1))**3
    img=camera(img,268,184,1+.124*move+.009*ease(t,1.5,3))
    credit(img,t-.97,1.95,'赛斯','治安局巡查员',203,313)
    return img


# A solid, two-sided card. Project its corners about the handle in camera space.
corners=np.float32([(258,172),(543,137),(588,287),(299,346)])
def surface(img,quad):
    return cv.warpPerspective(img,cv.getPerspectiveTransform(np.float32(quad)*S,target),(620,336),flags=cv.INTER_CUBIC)
target=np.float32([(0,0),(620,0),(620,336),(0,336)])
front=surface(cards[2],[(350,192),(528,181),(508,284),(339,298)])
flipart=cards[3].copy()
decal(flipart,[(285,211),(545,176),(561,244),(302,287)])
reverse=surface(flipart,corners)
rim=np.uint8(np.zeros((336,620)))
cv.fillPoly(rim,[np.int32([(2,48),(41,8),(580,6),(613,35),(613,296),(582,331),(36,331),(2,301)])],255,cv.LINE_AA)
# Cover the thumb printed in the upper left of the reference when the hand lets go.
reverse[:45,:49]=cv.flip(reverse[:45,-49:],1)
fingers=mask([(120,222),(144,169),(166,135),(183,119),(247,109),(289,131),(311,157),(310,169),(299,174),(282,173),(286,181),(278,187),(261,186),(258,190),(259,199),(256,209),(243,213),(237,213),(227,228),(207,245),(182,252),(165,264),(146,264),(129,253)])
glove=layer(cards[3],fingers)
board=mask([(252,171),(526,137),(544,138),(550,151),(583,273),(576,288),(530,301),(454,317),(403,329),(324,348),(304,344),(297,335)],.3)
body=clean(cards[3],cv.max(board,fingers),6,3)
def ink(img,pts,rgb):
    cv.fillPoly(img,[path(pts)],rgb[::-1],cv.LINE_AA)
# Reconstruct the obscured jacket and blue credential in the gap between the two faces.
under=body.copy()
ink(under,[(218,155),(302,130),(380,126),(543,120),(586,232),(586,301),(323,354),(268,285)],(49,40,54))
ink(under,[(328,132),(379,122),(514,125),(497,300),(366,339)],(49,40,66))
for j in range(5):
    cv.line(under,(868+j*2,263),(859+j*2,623),(59+j*3,43+j*3,52+j*3),2,cv.LINE_AA)
ink(under,[(221,150),(360,109),(370,201),(380,315),(340,342),(257,269)],(61,49,62))
ink(under,[(272,210),(364,158),(379,318),(343,338)],(43,35,47))
ink(under,[(524,112),(558,166),(577,185),(497,285)],(67,54,62))
ink(under,[(300,267),(432,233),(459,319),(351,354),(322,328)],(29,31,65))
ink(under,[(306,270),(430,238),(454,316),(350,349),(326,325)],(56,74,135))
ink(under,[(310,272),(328,268),(349,339),(332,327)],(88,111,178))
for j in range(12):
    a=j/11
    loc=(int(795+a*280),int(255+118*sin(a*pi)-4*a))
    for r,c in [(7,(43,65,110)),(4,(88,171,229)),(1,(177,225,255))]:
        cv.ellipse(under,loc,(17,9 if j%2 else 5),54-108*a,0,360,c,r,cv.LINE_AA)
body=blend(body,under,cv.GaussianBlur(cv.dilate(board,np.ones((7,7),np.uint8)),(0,0),2).astype('float32')/255)
handfront=layer(cards[3],mask([(433,354),(443,330),(463,316),(520,309),(529,314),(551,343),(480,378),(449,371)]))
def flip(t):
    a=t-7
    progress=ease(a,.21,.69)
    rot=pi*progress+.112*beat(a,.73,.066)-.046*beat(a,.88,.07)
    # Unit basis at the grip, including the artwork's tilt and keystone.
    kick=beat(a,.48,.19)
    sine,cosine=sin(rot),cos(rot)
    c=corners.mean(0)
    ex=(corners[1]-corners[0]+corners[2]-corners[3])*.25
    ey=(corners[2]-corners[1]+corners[3]-corners[0])*.25
    def project(i,j,z):
        u=i*cosine+z*sine
        depth=-i*sine+z*cosine
        v=ex*u+ey*j+(corners[0]+corners[2]-corners[1]-corners[3])*.25*u*j
        return c+[kick*8,-kick*8]+v/(1+depth*.206)
    img=body.copy()
    # The handle base stays inside the bottom glove.
    cv.line(img,(884,619),(897,655),(52,43,60),39,cv.LINE_AA)
    cv.line(img,(878,619),(894,653),(98,84,96),19,cv.LINE_AA)
    p=np.float32([project(i,j,0) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    for z in np.linspace(-.041,.041,9):
        q=[project(i,j,z) for i,j in [(-.95,-.95),(.95,-.95),(.95,.95),(-.95,.95)]]
        cv.fillConvexPoly(img,path(q),(53,44,58),cv.LINE_AA)
    if cosine<0:p=p[[1,0,3,2]]
    if abs(cosine)>.012:
        mat=cv.getPerspectiveTransform(target,p*S)
        patch=reverse if cosine<0 else front
        if abs(sine)>.005:
            patch=cv.convertScaleAbs(patch,alpha=1-.35*abs(sine))
        q=cv.warpPerspective(cv.merge([*cv.split(patch),rim]),mat,(W,H),flags=cv.INTER_CUBIC)
        stamp(img,(q,0,0))
    stamp(img,handfront)
    stamp(img,glove,pose(112,258,12*kick+beat(a,.15,.09),-13*kick,-7*kick))
    if .24<a<.66:
        # A short exposure softens the edge when it moves fastest.
        blurred=cv.blur(img,(int(36*kick)+1,3))
        img=blend(img,blurred,mask([(195,105),(597,105),(601,330),(211,360)],10).astype('float32')*(float(kick*.78)/255))
    # A glint crosses the metal bevel at the catch.
    glow(img,306+227*ease(a,.66,1.04),173-27*ease(a,.66,1.04),22,beat(a,.82,.123),[106,113,125])
    push=.042*ease(a,.48,.89)+.021*beat(a,.71,.075)+.052*ease(a,.52,3.6)
    return camera(img,420,239,1.014+push,0,3*beat(a,.71,.046))
# Last insert: the arm pivots back at the elbow while the headset stays on the desk.
raw=cards[5]
arm5=mask([(539,120),(549,100),(565,100),(602,100),(624,125),(643,177),(652,210),(652,234),(638,265),(628,280),(607,296),(597,318),(588,332),(576,344),(557,365),(532,378),(520,381),(513,380),(507,373),(507,365),(521,337),(543,301),(529,313),(513,340),(504,357),(502,367),(495,371),(489,369),(488,361),(494,340),(504,321),(516,295),(505,299),(493,317),(484,342),(476,350),(467,349),(463,343),(465,327),(470,310),(483,284),(507,271),(524,258),(537,254),(557,259),(565,240),(548,204),(540,184),(546,171),(535,147)],.6)
arm5[:330]=np.rint(arm5[:330]*np.clip((np.arange(330)[:,None]-215)/115,0,1)).astype('uint8')
forearm=layer(raw,arm5)
desk=raw.copy()
# The actor bends the elbow. Paint through to the vest, desk rail and cast shadow.
vest=raw.copy()
vest[431:644,896:1224]=cv.resize(cv.flip(raw[431:644,846:954],1),(328,213))
desk=blend(desk,vest,mask([(438,302),(460,270),(498,232),(531,208),(612,228),(612,322),(448,322)],7).astype('float32')/255)
# Dark fabric behind the raised wrist.
ink(desk,[(498,220),(550,188),(636,180),(637,251),(620,297),(599,318),(481,314),(481,281)],(53,46,60))
ink(desk,[(501,258),(545,229),(614,257),(559,312),(487,312),(470,290)],(66,58,71))
ink(desk,[(548,310),(589,278),(626,273),(601,317),(539,316)],(46,42,54))
ink(desk,[(533,178),(546,179),(522,302),(510,306)],(95,83,98))
# Clean wall at the far side of the sleeve.
for y in range(294,560):
    x0=int(1270-(y-302)*.04)
    desk[y,x0:1320]=raw[y,1320:1320+1320-x0]
desk[353:595,1120:1348]=cv.GaussianBlur(desk[353:595,1120:1348],(17,17),5)
# Sample an unobstructed section of the same desk, matching perspective.
for x in range(861,1253):
    offset=round((x-870)*.027)
    for y in range(625+offset,784):
        if y>678+offset and x<916:continue
        if y>706 and x<941:continue
        srcx=843+round(24*cos(x/68))
        col=raw[y-offset,srcx].astype(float)
        alpha=min(1,(x-861)/23,(1253-x)/30)
        if y>680+offset:
            alpha*=min(1,(784-y)/13)
            col*=.92
        desk[y,x]=np.clip(col*alpha+desk[y,x]*(1-alpha),0,255)
desk[536:626,881:967]=raw[536:626,860:946]
desk[544:626,880:982]=cv.GaussianBlur(desk[544:626,880:982],(13,13),4)
desk[623:657,850:1060]=cv.GaussianBlur(desk[623:657,850:1060],(51,3),8)
desk[337:586,1280:1360]=cv.GaussianBlur(desk[337:586,1280:1360],(25,13),7)
desk[595:785,868:1288]=cv.GaussianBlur(desk[595:785,868:1288],(5,5),1.2)
cv.ellipse(desk,(930,682),(43,51),-6,173,380,(53,44,58),10,cv.LINE_AA)
cv.ellipse(desk,(929,682),(45,53),-6,196,349,(114,101,111),3,cv.LINE_AA)
cv.circle(desk,(964,736),39,(46,39,50),-1,cv.LINE_AA)
cv.circle(desk,(964,734),34,(96,83,94),-1,cv.LINE_AA)
cv.circle(desk,(970,737),31,(61,55,63),-1,cv.LINE_AA)
cv.circle(desk,(972,738),8,(100,89,92),2,cv.LINE_AA)
cv.ellipse(desk,(968,734),(33,34),-6,180,275,(187,156,164),2,cv.LINE_AA)
# Feather shoulder and cuff at the fixed pivot.
top_mask=mask([(462,0),(710,0),(710,147),(661,201),(619,171),(515,221),(454,202)],9)
anchor=layer(raw,top_mask)
slump_mask=mask([(351,0),(513,0),(516,34),(498,66),(475,88),(460,115),(448,128),(433,126),(403,108),(389,97),(368,79),(347,77),(342,53)],2)
tired=layer(raw,slump_mask)
desk=clean(desk,slump_mask,4,0)
def console(t):
    a=t-13
    img=desk.copy()
    lift=ease(a,.35,1.18)
    dy=-6*(1-ease(a,0,.25))-2*beat(a,.31,.04)-30*lift
    stamp(img,anchor)
    slump=ease(a,.53,1.49)
    stamp(img,tired,pose(464,75,5.3*slump,-1.8*slump,5.8*slump,1+.028*slump))
    shadow=mask([(477,369),(505,351),(616,339),(587,370),(518,394)],6)
    img=blend(img,cv.convertScaleAbs(img,alpha=.69),shadow.astype('float32')*float((1-.68*lift)/255))
    stamp(img,forearm,pose(577,138,-6*lift,9*lift,dy,1-.05*lift))
    img=camera(img,405,329,1.101,0,1.35*beat(a,.255,.038))
    credit(img,a-.23,1.8,'宣传科人员','拍摄执行',37,60)
    return img
def render(f):
    t=f/24
    if f<72:return opening(t)
    if f<168:return talk(2,t)
    if f<240:return flip(t)
    if f<312:return talk(4,t)
    return console(t)
if __name__=='__main__':
    if len(sys.argv)>1:
        for arg in sys.argv[1:]:
            frame=render(int(arg))
            cv.imwrite('check'+arg+'.jpg',cv.resize(frame,(800,450),interpolation=cv.INTER_AREA),[cv.IMWRITE_JPEG_QUALITY,96])
    else:
        output_path=root/'exports'/'EP001-开场15秒.mp4'
        cmd=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s','1600x900','-r','24','-i','-','-i',str(root/'results/mix.wav'),'-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','fast','-crf','15','-c:a','aac','-b:a','192k','-movflags','+faststart',str(output_path)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        for f in range(360):
            proc.stdin.write(render(f).tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('ffmpeg')
