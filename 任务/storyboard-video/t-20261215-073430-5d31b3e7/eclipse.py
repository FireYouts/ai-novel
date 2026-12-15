"""Horizontal third cut. Run this file from the task directory, then verify_eclipse.py."""
import argparse
import math
import os
from pathlib import Path
import subprocess
import time
import moderngl as gl
import numpy as np
from PIL import Image,ImageFont,ImageDraw

from eclipse_cut import shots,write
from eclipse_embers import Embers
from eclipse_mesh import cells,MESH
from remix import Source,VERT
from render import energy
from verify import ROOT,FPS,FRAMES,SOURCE,START_MS
from verify_eclipse import MOVIE

FOCUS=[(.38,.285),(.735,.461),(.526,.259),(.241,.41),(.53,.336),(.442,.103),
       (.266,.663),(.782,.285),(.699,.537),(.43,.397),(.259,.549),(.516,.571),
       (.5,.366),(.5,.326),(.5,.218),(.5,.675),(.50,.243),(.41,.5),(.639,.877),(.348,.472),(.50,.5),(.58,.47),(.50,.50)]
LAMPS=[(1.,.57,.149),(1.,.08,.125),(.13,.487,1.)]
FX=dict(dusk=1,charcoal=2,palm=3,seal=3,run=4,dash=5,fist=6,split=7,footage=8)
AR=16/9

def mask():
    fonts=Path(os.environ['WINDIR'])/'Fonts'
    m=[Image.new('L',(3840,2160)) for _ in range(2)]
    a,b=[ImageDraw.Draw(im) for im in m]
    def setline(p,s,font,sz,y,tracking,weight=0):
        f=ImageFont.truetype(str(fonts/font),sz*2)
        if weight: f.set_variation_by_axes([weight])
        width=sum(f.getlength(ch) for ch in s)+2*(len(s)-1)*tracking
        x=1920-width/2
        for ch in s:
            p.text((round(x),2*y),ch,fill=255,font=f,anchor='lm')
            x+=f.getlength(ch)+2*tracking
    setline(a,'挽昼','NotoSerifSC-VF.ttf',177,765,36,890)
    setline(b,'SUNBRINGER','timesbd.ttf',29,902,16)
    setline(b,'FUNK MANDALA     /     FAN EDIT','times.ttf',18,995,6)
    for sign in [-1,1]:
        def x(q):return 1920+sign*q*2
        def star(r,y,dx,dy):
            a.polygon([(x(r-dx),2*y),(x(r-2),2*y-6),(x(r),2*(y-dy)),(x(r+2),2*y-6),
                       (x(r+dx),2*y),(x(r+2),2*y+6),(x(r),2*(y+dy)),(x(r-2),2*y+6)],fill=255)
        star(247,780,37,24)
        star(309,780,9,13)
        a.polygon([(x(276),1558),(x(562),1560),(x(276),1562)],fill=229)
    return np.stack(m,axis=-1).tobytes()

def setval(p,**vals):
    for k,v in vals.items():
        if k in p:p[k].value=v

def clamp(t,a=0.,b=1.):return min(max(t,a),b)

def orbit(q,u,age,hit,snap):
    # Accelerate into an impact or recoil, then let the camera settle.
    mode=q['curve']
    k={'flow':u+.066*math.sin(math.pi*2*u),'in':.29*u+.71*u**3,
       'settle':.78*(1-(1-u)**5)+.22*u}[mode]
    z,x,y,angle=[a+(b-a)*k for a,b in zip(*q['camera'])]
    z*=1.+.045*hit+.008*snap
    angle+=hit*1.08*math.sin(141.*age)
    x+=.008*hit*math.sin(age*174.)
    y+=.012*hit*math.sin(age*128.+.7)
    a=math.radians(angle)
    c,s=abs(math.cos(a)),abs(math.sin(a))
    # Pan only inside the plate. Keep extra room at the side for the virtual lens.
    z=max(z,c+AR*s+.015)
    w=(c+s/AR)/z*.5
    h=(c+AR*s)/z*.5
    x=clamp(x,w+.004,1.-w-.004)
    y=clamp(y,h+.004,1.-h-.004)
    depth=(.71 if q['plate'] in [1,5,9,12] else 1.)
    sign=(1 if q['wind']>=0 else -1)
    offset=(.088*sign*(k-.50)*depth,.034*math.sin(k*math.pi)*depth)
    return (z,x,y,angle),offset

class Render:
    def __init__(self,w,h):
        self.w,self.h=w,h
        self.bass,self.hats=energy()
        self.orig=Source()
        self.c=c=gl.create_standalone_context(require=430)
        self.embers=Embers(c)
        source=lambda n:(ROOT/n).read_text(encoding='utf8')
        self.p=c.program(vertex_shader=source('eclipse.vert'),fragment_shader=source('eclipse.frag'))
        self.post=c.program(vertex_shader=VERT,fragment_shader=source('eclipse_post.frag'))
        self.final=c.vertex_array(self.post,[])
        def tex(size,n,data):
            x=c.texture(size,n,data)
            x.repeat_x=x.repeat_y=False
            x.build_mipmaps(0,5)
            return x
        ink=c.program(vertex_shader=VERT,fragment_shader=source('eclipse_ink.frag'))
        flat=c.vertex_array(ink,[])
        self.plates=[]
        for i,im in enumerate(cells()):
            paint=tex(im.size,3,im.tobytes())
            output=tex(im.size,4,None)
            layer=c.framebuffer([output])
            layer.use()
            paint.use(0)
            setval(ink,paint=0,strength=.79 if i in (13,14,15,20) else .96)
            flat.render(vertices=3)
            output.build_mipmaps(0,5)
            self.plates.append(output)
            layer.release()
            paint.release()
        self.video=c.texture((1424,801),3)
        self.video.repeat_x=self.video.repeat_y=False
        with np.load(MESH) as d:grid=d['depth'].astype('f4')/65535
        self.z=c.texture_array(grid.shape[::-1],1,grid.tobytes(),dtype='f4')
        self.z.repeat_x=self.z.repeat_y=False
        self.letters=tex((3840,2160),2,mask())
        a,b=385,217
        coords=np.stack(np.meshgrid(np.linspace(-.024,1.024,a),np.linspace(-.029,1.029,b)),axis=2).astype('f4')
        idx=np.arange(a*b,dtype='i4').reshape(b,a)[:-1,:-1,None]+np.array([0,1,a,1,a,a+1],'i4')
        self.grid=c.vertex_array(self.p,[(c.buffer(coords.tobytes()),'2f','coord')],c.buffer(idx.tobytes()))
        self.buf=tex((w,h),4,None)
        self.fb=c.framebuffer([self.buf],c.depth_renderbuffer((w,h)))
        self.target=c.simple_framebuffer((w,h),components=4)
        setval(self.p,art=0,depthGrid=1)
        setval(self.post,scene=0,typeMask=2)
        print(c.info['GL_RENDERER'],len(shots),'shots',flush=True)

    def render(self,q,n):
        age=(n-q['start'])/FPS
        u=(n-q['start'])/(q['end']-q['start']-1)
        tm=n/FPS
        bass=float(self.bass[n])
        hats=float(self.hats[n])
        plate=q['plate']
        hit=q['impact']*math.exp(-age*16.5)
        snap=math.exp(-((tm+.004)%(60/102.4))*17.)*bass
        if plate==12:snap=0
        cam,off=orbit(q,u,age,hit,snap)
        x,y=FOCUS[plate]
        zoom,cx,cy,a=cam
        a=math.radians(a)
        aim=(.5+zoom*((x-cx)*math.cos(a)-(y-cy)*math.sin(a)/AR),
             .5+zoom*((x-cx)*math.sin(a)*AR+(y-cy)*math.cos(a)))
        self.fb.use()
        self.fb.clear(.012,.009,.026,1.)
        self.c.enable(gl.DEPTH_TEST)
        if plate==21:
            k=round((147.46+2.12*u)*24)
            eye=np.frombuffer(self.orig.get(k),np.uint8).reshape(1080,1920,3)
            self.video.write(eye[139:940,306:1730].tobytes())
            self.video.use(0)
        else:
            self.plates[min(plate,20)].use(0)
        self.z.use(1)
        c=q['palette']
        args=dict(plate=plate,time=tm,age=age,u=u,hit=hit,bass=bass,lamp=LAMPS[c])
        setval(self.p,**args,camera=cam,orbit=off,focus=FOCUS[plate])
        self.grid.render()
        self.c.disable(gl.DEPTH_TEST)
        burst=q['impact']*math.exp(-age*2.5)
        self.embers.draw(tm,age,q['id'],q['dust']*.72,q['wind'],c,burst,bass)
        self.target.use()
        self.buf.build_mipmaps(0,5)
        self.buf.use(0)
        self.letters.use(2)
        shutter=clamp((u-.84)/.16)**2 if q['curve']=='in' else 0.
        setval(self.post,**args,aim=aim,fx=FX.get(q['effect'],0),treble=hats,snap=snap,wind=q['wind'],shutter=shutter)
        self.final.render(vertices=3)
        return self.target.read(components=3,alignment=1)

def video(proof,phase):
    w,h=(768,432) if proof else (1920,1080)
    film=Render(w,h)
    inp=['ffmpeg','-y','-v','error','-f','rawvideo','-s',f'{w}x{h}','-pix_fmt','rgb24','-r','60','-i','pipe:0']
    if proof:
        output=['-vf',f'scale=240:135,tile=5x{math.ceil(len(shots)/5)}:padding=4',
                '-frames:v','1','-q:v','2','-update','1',proof]
    else:
        af=f'asetpts=N/SR/TB,atrim=start={START_MS/1000}:duration=30.55,asetpts=N/SR/TB,apad=whole_dur=30.55,afade=t=in:d=0.006,afade=t=out:st=30.48:d=0.07'
        output=['-i',SOURCE,'-map','0:v:0','-map','1:a:0','-filter_threads','4','-af',af,
                '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
                '-c:v','h264_nvenc','-preset','p6','-tune','hq','-rc','vbr','-cq','15','-b:v','16M',
                '-maxrate','21M','-bufsize','24M','-g','120','-bf','3','-colorspace','bt709',
                '-color_trc','bt709','-color_primaries','bt709','-c:a','aac','-b:a','256k','-movflags','+faststart',
                '-metadata','title=挽昼 × FUNK MANDALA · 日蚀',
                '-metadata','comment=非官方二创 / 角色与动作参考：绝区零 挽昼EP Triple Threat / 原皮造型 AI 原画与三维合成 / FUNK MANDALA',
                MOVIE]
    start=time.monotonic()
    with subprocess.Popen(inp+output,stdin=subprocess.PIPE) as proc:
        for q in shots:
            if not proof:print(q['id'],q['title'],round(time.monotonic()-start,1),flush=True)
            frames=[q['start']+round(phase*(q['end']-q['start']-1))] if proof else range(q['start'],q['end'])
            for n in frames:
                rgb=film.render(q,n)
                proc.stdin.write(rgb)
                if not proof and n==1746:
                    Image.frombytes('RGB',(w,h),rgb).save(ROOT/'results/原皮横屏封面.jpg',quality=97)
    if proc.returncode:raise RuntimeError(proc.returncode)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--proof',type=Path)
    p.add_argument('--phase',type=float,default=.45)
    args=p.parse_args()
    write()
    video(args.proof,args.phase)
