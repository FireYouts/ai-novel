"""钓一条就走 • 24 fps 分镜舞台。用比例坐标绘制骨架、分层和表情。"""
import json
import math
import sys
import tempfile
import wave
from functools import lru_cache
from pathlib import Path
import numpy as np
try:
    import skia
except ImportError:
    sys.path.append(str(Path(tempfile.gettempdir()) / "tv_fishing_skia"))
    import skia

ROOT = Path(__file__).resolve().parents[2]
def read(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8-sig"))

BOARD = read("drafts/board.json")
SHOTS = BOARD["shots"]
ACT = read("drafts/acting.json")
with wave.open(str(ROOT / "inputs/audio/v001/dialogue.wav")) as stream:
    assert (stream.getframerate(),stream.getnchannels(),stream.getsampwidth()) == (48000,1,2)
    dry = np.frombuffer(stream.readframes(stream.getnframes()), "<i2").reshape((-1,2000)).astype(float)
rms = np.sqrt((dry**2).mean(axis=1))
MOUTH = {k:np.zeros(len(rms)) for k in ('v','d')}
for line in ACT["speech"] + ACT["reactions"]:
    a,b = line["range"]
    voice = 'd' if line.get("speaker") == '达妮卡' else 'v'
    loud = rms[a:b]
    MOUTH[voice][a:b] = np.clip((loud-85)/max(200,np.percentile(loud,80)),0,1)

BGS = {'under':('lake',0,442),'lake':('lake',450,814),
       'pier':('pier',0,404),'reverse':('pier',410,814),
       'cafe':('restaurant-clear',0,813),'shops':('shops',0,814),
       'palace':('garden',0,418),'hedge':('garden',424,841)}

@lru_cache(None)
def scenery(name):
    data = (ROOT / f"inputs/art/v002/bg-{name}.png").read_bytes()
    return skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(data)).makeRasterImage()

@lru_cache(2048)
def color(s):
    if isinstance(s,str):
        if s.startswith('#') and len(s)==7:
            return 0xff000000 | int(s[1:],16)
        from PIL import ImageColor
        s = ImageColor.getrgb(s)
    return skia.Color(*[max(0,min(255,round(i))) for i in s])

@lru_cache(4096)
def brush(s,w=0):
    p = skia.Paint(Color=color(s),AntiAlias=True)
    if w:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(max(.12,w))
        p.setStrokeJoin(skia.Paint.kRound_Join)
        p.setStrokeCap(skia.Paint.kRound_Cap)
    return p

def path(pts, closed=False):
    a=skia.Path()
    a.moveTo(*pts[0])
    for q in pts[1:]:
        if len(q)==2:
            a.lineTo(*q)
        elif len(q)==4:
            a.quadTo(*q)
        else:
            a.cubicTo(*q)
    if closed:
        a.close()
    return a

class Frame:
    def __init__(self,n,i):
        self.shot=SHOTS[n-1]
        self.n,self.i,self.N=n,i,self.shot['use'][1]
        self.f=self.shot['edit_span'][0]+i
        self.surface=skia.Surface(1280,540)
        self.g=self.surface.getCanvas()
        self.g.clear(0xffe4ede9)

    def bg(self,name,zoom=1,cx=.5,cy=.5):
        file,y0,y1=BGS[name]
        im=scenery(file)
        scale=min(im.width()/1280,(y1-y0)/540)/max(zoom,1.)
        w,h=1280*scale,540*scale
        x=max(0,min(im.width()-w,im.width()*cx-w/2))
        y=max(y0,min(y1-h,y0+(y1-y0)*cy-h/2))
        self.g.drawImageRect(im,skia.Rect.MakeXYWH(x,y,w,h),skia.Rect.MakeWH(1280,540),
                             skia.SamplingOptions(skia.FilterMode.kLinear))
    def ink(self,func,obj,fill,outline,width):
        if fill is not None:
            func(obj,brush(fill))
        if outline is not None and width>0:
            func(obj,brush(outline,round(width,2)))
    def poly(self,pts,fill,outline=None,width=2):
        if len(pts)>1:
            self.ink(self.g.drawPath,path(pts,True),fill,outline,width)
    def line(self,pts,fill,width=2):
        if len(pts)>1:
            self.ink(self.g.drawPath,path(pts),None,fill,width)
    def ellipse(self,x,y,rx,ry,fill,outline=None,width=2):
        self.ink(self.g.drawOval,skia.Rect.MakeLTRB(x-abs(rx),y-abs(ry),x+abs(rx),y+abs(ry)),fill,outline,width)
    def circle(self,x,y,r,fill,outline=None,width=2):
        self.ellipse(x,y,r,r,fill,outline,width)
    def rect(self,x0,y0,x1,y1,fill,outline=None,width=2):
        self.ink(self.g.drawRect,skia.Rect.MakeLTRB(min(x0,x1),min(y0,y1),max(x0,x1),max(y0,y1)),fill,outline,width)

    def person(self,who,x,y,h,face=1,tilt=0,expr='neutral',gaze=None,L=None,R=None,
               knees=None,feet=None,wing=0,mask='',warm=False,back=False,net='',nod=0):
        if h<=0:
            return
        v=who=='v'
        face=max(-1,min(1,face))
        k=h/1000
        a=math.radians(tilt)
        co,si=math.cos(a),math.sin(a)
        def loc(pt):
            u,b=(pt[0]-x)/k,(pt[1]-y)/k
            return (u*co+b*si,b*co-u*si)
        g=self.g
        g.save()
        g.translate(x,y)
        g.rotate(tilt)
        g.scale(k,k)
        # 远侧衣摆、后发与翼在身体后，前臂按持物落点反解肘弯。
        P,E,C,A=self.poly,self.ellipse,self.circle,self.line
        ink='#693d43' if v else '#302940'
        edge='#a5673a' if v else '#1f3440'
        hair='#ffcf71' if v else '#264957'
        shade='#e19a49' if v else '#152e41'
        light='#fff1b1' if v else '#5ac1bc'
        skin='#ffebde'
        silk='#fdfaff'
        shadow='#c6bedb'
        main='#86d4bd' if v else '#383344'
        trim='#ca9043' if v else '#7d8baf'
        jewel='#20c4c9'
        swing=math.sin(.11*self.f+1.8*v)*6
        q=1 if not back else -1
        def gem(u,z,r,fill=jewel):
            P([(u,z-r),(u+r*.75,z),(u,z+r),(u-r*.75,z)],fill,ink,2)
            A([(u-r*.33,z),(u,z-r*.6),(u+r*.3,z)],silk,2)
        if v and not warm:
            for s in (-1,1):
                for j in (0,1):
                    tip=s*(127+wing*187+34*j+swing)
                    dy=235+90*j+(1-wing)*108
                    P([(0,169),(s*113,126-j*9,tip,dy),(s*89,251+j*163,0,189)],
                      (255,200,218,176),'#db8c91',2.6)
                    A([(0,173),(s*97,185+j*44,tip,dy)],'#fff0aa',3)
        def tresses():
            if v:
                s=1 if face<0 else -1
                g.save()
                g.scale(s,1)
                g.rotate(swing*.75,43,-50)
                P([(32,-44),(50,-183,165,-124,140,-15),(124,98,220,64,143,184),
                   (122,230,191,229,108,313),(96,329,108,349,123,358),
                   (41,341,122,268,86,239),(45,198,137,162,89,106),(31,66,83,-26,32,-44)],hair,edge,3)
                for j in (0,1,2):
                    u,z=121-8*j,40+j*92
                    P([(u,z-51),(u+51,z+54,u-32,z+63),(u+36,z+48,u-8,z+74),
                       (u+9,z+24,u-46,z+47),(u-5,z+24,u,z-51)],shade,edge,2)
                    A([(u+12,z-17),(u+29,z+12,u+4,z+30)],light,6)
                P([(58,-66),(128,-93),(112,-36),(147,60),(101,30),(88,-29),(58,-28)],main,edge,3)
                g.restore()
            else:
                for s in (-1,1):
                    P([(0,-46),(s*113,-23,s*93,102),(s*116,277,s*174,393,0,447),
                       (s*81,327,s*5,261,0,-46)],hair,edge,3)
                    P([(s*117,336),(s*104,420,0,447),(s*72,411,s*86,352)],light)
                E(0,441,26,12,'#b73541',ink,3)
                P([(0,450),(-95,528),(-37,513),(-29,543),(0,499),(39,546),(36,513),(95,531)],light,edge,3)
        if not back:
            tresses()
        sit=0 if not knees or v else min(208,max(0,(611-sum(loc(p)[1] for p in knees)/2)*1.4))
        for s in (-1,1):
            P([(0,357),(s*98,384),(s*183,572 if v else 820-sit),(s*67,506 if v else 726-sit)],
              main,ink,3)
            if not v:
                P([(s*95,489),(s*163,770-sit),(s*64,721-sit)],'#abc5df',ink,2)
                gem(s*135,664-sit*.75,32,shadow)
            knee=loc(knees[0 if s*q==1 else 1]) if knees else (s*48,622)
            foot=loc(feet[0 if s*q==1 else 1]) if feet else (s*53,880)
            ankle=(foot[0],foot[1]-28)
            for start,stop,r1,r2 in [((s*43,403),knee,42,28),(knee,ankle,28,16)]:
                u,z=start
                m,b=stop
                g.save()
                g.translate(u,z)
                g.rotate(math.degrees(math.atan2(u-m,b-z)))
                d=math.hypot(u-m,b-z)
                P([(-r1,0),(-r1,-r1,r1,-r1,r1,0),(r1+4,d*.28,r2,d),(0,d+r2*1.43,-r2,d),
                   (-r1-8,d*.33,-r1,0)],silk,ink,3)
                P([(-r1+2,0),(-r1+18,3),(-r2+3,d),(-r1-4,d*.28,-r1+2,0)],shadow)
                if not v and r1==42:
                    P([(-r1,0),(r1,0),(r1,d*.41),(-r1,d*.41)],skin,ink,2)
                    gem(0,d*.42,17)
                g.restore()
            C(*knee,25,silk)
            g.save()
            g.translate(*foot)
            g.scale(1 if face>.2 or (face>=-.2 and s>0) else -1,1)
            P([(-21,-37),(15,-39),(22,-23),(68,-11,55,0),(-18,0)],silk if v else main,ink,3)
            if not v:
                P([(-19,-15),(-6,0),(9,-15)],'#ba2844')
            gem(11,-21,10)
            g.restore()
        P([(-93,156),(-56,144),(0,167),(49,141),(94,152),(62,317),(91,379),
           (-81,390),(-59,318)],main,ink,3)
        P([(-86,357),(0,388),(87,352),(143,488),(0,454,-148,491)],main,ink,3)
        for s in (-2,-1,0,1,2):
            u=s*46
            z=477-abs(s)*14
            P([(u-31,387),(u+28,397),(u+21,z-12),(u,z+12),(u-22,z-10)],
              silk if v else '#4ac1c4',trim,3)
        P([(-71,151),(-33,136),(0,185),(35,137),(66,154),(98,223,56,257),
           (48,311),(0,384),(-50,317),(-60,259),(-99,206,-71,151)],silk,ink,3)
        P([(-67,244),(0,267),(65,240),(0,288)],shadow)
        gem(0,266,18)
        E(0,128,38,37,skin,ink,3)
        if not v:
            P([(-62,160),(-31,190),(0,204),(31,190),(62,160),(0,180)],shadow,ink,2)
            gem(0,193,13,'#9d96b5')
        P([(-46,110),(42,110),(39,151),(0,170),(-41,151)],'#216775' if v else main,ink,3)
        gem(0,151,18)
        if v:
            P([(-74*q,383),(-134*q,358),(-135*q,409),(-89*q,398),(-59*q,440),(-26*q,377)],
              '#fb9695',ink,3)
            gem(-81*q,390,15)
            if net:
                s=q if net=='L' else -q
                A([(s*91,355),(s*148,466)],ink,13)
                A([(s*91,355),(s*148,466)],'#ad6f42',8)
                E(s*156,498,43,51,(199,237,235,147),ink,6)
                for u in (-18,0,18):
                    A([(s*156+u,455),(s*156+u,541)],'#719eab',2)
                    A([(s*119,498+u),(s*195,498+u)],'#719eab',2)
        if warm:
            P([(-96,120),(1,186),(97,117),(176,245),(170,468),(0,523,-153,464),
               (-173,264)],'#eed1a8','#875b47',4)
            for j in range(3):
                z=243+78*j
                P([(-152,z+84),(-17,z-9,132,z-66),(163,z-38),(83,z-28,-152,z+84)],'#c39577')
                A([(-135,z+54),(-35,z-32,117,z-75)],'#ffebcd',9)
        if back and not v:
            tresses()
        def arm(s,pt):
            # Use the hand contact point as the IK constraint, allow foreshortening.
            su,sz=s*86,174
            tu,tz=loc(pt) if pt is not None else (s*139,436+s*7)
            dx,dz=tu-su,tz-sz
            d=max(1,math.hypot(dx,dz))
            bend=min(101,math.sqrt(max(0,146**2-(d/2)**2)))
            if pt is None:
                bend=13
            sense=1 if dx*s<0 else -1
            if dz>0:
                sense=1
            u=(su+tu)*.5+s*sense*bend*dz/d
            z=(sz+tz)*.5-s*sense*bend*dx/d
            if tz<sz and abs(dx)<85:
                u=su+s*bend
                z=(sz+tz)/2
            if pt is None and warm:
                return
            if not warm:
                A([(su,sz),(u,z)],ink,48)
                A([(su,sz),(u,z)],skin if v else '#53475b',42)
                E(su,sz+18,39,38,main,ink,3)
                P([(su-s*28,sz+4),(su+s*19,sz-36),(su+s*48,sz-23),(su+s*33,sz+10)],
                  main if v else silk,ink,2)
            A([(u,z),(tu,tz)],ink,44)
            A([(u,z),(tu,tz)],main if v else '#504052',38)
            g.save()
            g.translate(tu,tz)
            g.rotate(math.degrees(math.atan2(u-tu,tz-z)))
            glove=silk if v else '#302c3b'
            P([(-19,-30),(-34,-57),(-21,-66),(-10,-63),(0,-71),(10,-65),(19,-67),(35,-53),(17,-28)],
              silk,ink,2.6)
            self.rect(-22,-34,22,-20,trim if v else ('#c02841' if s*q>0 else main),ink,2.5)
            E(0,-3,21,25,glove,ink,2.6)
            for j in range(4):
                A([(-14+j*9,0),(-10+j*8,20-abs(j-1)*3)],ink,10)
                A([(-14+j*9,0),(-10+j*8,19-abs(j-1)*3)],glove,7)
            E(-15*s,0,11,15,glove,ink,2)
            g.restore()
        arm(q,L)
        arm(-q,R)
        g.rotate(nod)
        self.head(v,face,expr,gaze,back,mask,ink,edge,hair,shade,light,main,skin,silk,shadow,gem)
        if back and v:
            g.save()
            g.translate(38 if face>=0 else -38,0)
            tresses()
            g.restore()
        g.restore()

    def head(self,v,face,expr,gaze,back,mask,ink,edge,hair,shade,light,main,skin,silk,shadow,gem):
        P,E,C,A=self.poly,self.ellipse,self.circle,self.line
        fx=face*20
        E(0,-6,102,109,hair,edge,3)
        if not v:
            for s in (-1,1):
                for j in range(3):
                    u=s*(85-j*6)
                    z=30+24*j
                    P([(u,z-66),(u+s*28,z+21,u+s*76,z+10),(u+s*21,z+58,u-s*13,z+18)],
                      hair,edge,2.7)
                    P([(u,z-12),(u+s*31,z+24,u+s*68,z+13),(u+s*10,z+41,u,z-12)],light)
            for j in range(-5,6):
                a=j*.255
                C(102*math.sin(a),-107*math.cos(a)-1,16,silk,edge,1.8)
            A([(-95,-34),(-65,-136,65,-136,95,-34)],edge,12)
            A([(-95,-34),(-65,-136,65,-136,95,-34)],'#bc3740',7)
            for s in (-1,1):
                P([(s*88,-33),(s*113,-21),(s*94,0)],silk,edge,2)
            gem(0,-111,15)
        else:
            P([(-47,-73),(-109,-119),(-111,-65),(-76,-58),(-120,-26),(-56,-18)],main,edge,2)
            for s in (-1,1):
                P([(s*66,2),(s*148,-6),(s*71,37)],skin,ink,2.4)
                P([(s*85,8),(s*124,1),(s*86,22)],'#df927a')
        if back:
            if not v:
                for j in range(4):
                    gem(0,-85+j*29,12,'#b880e6' if j==3 else light)
            return
        P([(-82,-22),(-84,55,fx+1,101),(90,61,82,-31),(0,-111,-82,-22)],skin,ink,2.5)
        P([(-75,-13),(-28,-4,52,-22),(78,18),(69,-55),(-75,-55)],'#f7c2ad')
        gx,gy=gaze if gaze is not None else (.55*face,0)
        closed=expr in ('closed','laugh') or ((self.f+(29 if v else 63))%103 in (0,1)
                                               and expr not in ('shock','angry'))
        rx=18 if v else 19
        ry=(20 if v else 15) + {'smug':-5,'tired':-8,'shock':7,'angry':-3}.get(expr,0)
        for s in (-1,1):
            u=36*s+fx*.80
            z=13
            if closed:
                A([(u-18,z+3),(u,z-10,u+18,z+3)],ink,4)
            else:
                E(u,z,rx+2,ry,silk)
                dx,dy=u+min(6,max(-6,gx*6)),z+gy*ry*.26
                iw=min(rx-3,ry*.79)
                ih=min(ry*.94,ry-abs(dy-z))
                E(dx,dy,iw,ih,'#5cb838' if v else '#36aac8',ink,2)
                E(dx,dy+ih*.5,.77*iw,ih*.44,'#cbf66a' if v else '#8bedee')
                E(dx,dy-1,iw*.42,ih*.8,'#235142' if v else '#233651')
                C(dx-4,dy-ih*.43,min(iw*.4,4.8),silk)
                A([(u-21*s,z-ry*.37),(u,z-ry*1.57,u+s*22,z-ry*.58),(u+s*27,z-ry*.9)],ink,4)
            slope={'angry':-13,'sad':12,'tired':6,'shock':3,'smug':-6}.get(expr,0)
            bz=z-ry-11
            A([(u-16*s,bz-slope*.5),(u,bz-8,u+19*s,bz+slope*.5)],edge,2.5)
            if expr in ('sad','laugh','smile','smug','shock'):
                for j in range(3):
                    A([(u+j*5-6,37),(u+j*5-9,44)],'#ef9c8c',1.4)
        A([(fx*1.3,31),(fx*1.3-1,34)],'#bb7373',2)
        sound=MOUTH['v' if v else 'd'][self.f]
        gap=5 if expr=='shock' else 8 if expr=='laugh' else 0
        opening=max(gap,sound*11)
        if opening>1:
            E(fx,58,8+opening*.48,opening,'#852f42',ink,2)
            E(fx,58+opening*.49,6+opening*.2,opening*.34,'#f79b95')
        else:
            curve=8 if expr in ('smile','laugh','smug') else -5 if expr in ('sad','angry') else 1
            A([(fx-12,56),(fx,56+curve,fx+13,56-(expr=='smug')*5)],ink,2.4)
        for s in (-1,1):
            P([(s*42,-69),(s*101,-70,s*102,31,s*58,76),(s*79,34,s*57,-21)],
              hair,edge,2.4)
            P([(s*23,-83),(s*72,-61,s*70,1),(s*40,-14,s*23,-83)],hair,edge,2.4)
        for j in range(-2,3):
            u=j*21
            z=-16+10*(j%2==0)
            P([(u-11,-77),(u-26,-36,u+11,z),(u+4,-35,u+23,-69)],hair)
            A([(u-14,-58),(u-15,-27,u+11,z)],edge,1.7)
            P([(u-9,-59),(u,-49),(u+10,-55),(u+12,-44),(u+3,-40),(u-10,-45)],light)
        if v:
            A([(-58,-83),(0,-38),(58,-83)],edge,4)
            gem(0,-37,16)
        if mask:
            z=10 if mask=='on' else -77
            A([(-100,z-4),(-62+fx,z)],'#203040',8)
            A([(63+fx,z),(101,z-5)],'#203040',8)
            for s in (-1,1):
                u=fx*.7+s*40
                E(u,z,37,30,(104,206,247,37),'#172c3c',8)
                A([(u-28,z-10),(u-19,z-28,u+6,z-24)],'#d1fbff',3)
            A([(fx*.7-6,z-7),(fx*.7,z-13,fx*.7+6,z-7)],'#152535',6)

    def pixels(self):
        return self.surface.toarray(colorType=skia.ColorType.kRGBA_8888_ColorType)
