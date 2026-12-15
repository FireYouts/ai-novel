"""Rebuild both cuts from the user-provided sources, without any network access."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import time

import av
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent
EP=ROOT/'inputs/Triple Threat.mp4'
MUSIC=ROOT/'inputs/FUNK MANDALA.m4a'
FPS=60
TOTAL=1833
FORMATS={'竖屏':(1080,1920),'横屏':(1920,1080)}
POSTER=[154.54,18.79,101.54]
def dest(layout): return ROOT/f'exports/挽昼-角色混剪-{layout}.mp4'

# In/out times refer to the supplied EP. Frame intervals in the EDL are half-open.
# Moves are pairs of x centres on the active image. Zoom applies to the tall version.
shots=[]
def shot(ms,title,a,b,x=.5,y=.5,z=1.,style=0,impulse=0.,label=-1,ramp=1.):
    def pair(v): return list(v) if isinstance(v,tuple) else [v,v]
    n=(ms*60+500)//1000
    if shots: shots[-1]['end']=n
    shots.append(dict(id=len(shots)+1,start=n,end=TOTAL,title=title,in_sec=a,out_sec=b,
                      center_x=pair(x),center_y=pair(y),zoom=pair(z),style=style,
                      impact=impulse,label=label,ramp=ramp))

# Living room → groceries → match the tilt of the body across the change of location.
shot(0,'手柄 · 开局',.65,2.51,.51,.58,(1.22,1.02),impulse=.6)
shot(585,'三个人的沙发',3.04,7.97,style=1)
shot(2345,'货架之间',77.48,79.23,(.445,.50),.38,1.,impulse=.25)
shot(2925,'一瞬分神',79.30,79.62,.521,.42,1.04)
shot(3220,'购物车滑出',79.68,80.11,style=2)
shot(3515,'购物车里',82.41,83.22,(.464,.413))
shot(4100,'摇摇欲坠',83.38,84.30,(.646,.705),style=3)
shot(4685,'仰身 · 货架',85.31,86.66,.236,style=4)
shot(5270,'仰身 · 冷光',86.67,88.17,.234,style=4,impulse=.6)
shot(5855,'腾空',88.22,89.0,(.602,.618),impulse=.72)
shot(6440,'手掌遮挡',13.42,14.13,(.306,.477))
shot(7035,'三色分栏',14.6,17.44,style=5,impulse=.25)
shot(8205,'异色双瞳',147.54,149.95,style=6)
shot(8790,'余光',149.95,150.04,style=7)
# First drop. Green dot → projected streets → location shared.
shot(9370,'德蕾琪娜 · 戴镜',18.1,19.28,.514,.49,1.,8,.95,0)
shot(10540,'指尖微光',29.65,31.41,(.35,.47),style=9)
shot(11125,'光点落地',31.63,32.90,.50,.57,1.02)
shot(11715,'城市升起',32.98,35.44,(.345,.372),impulse=.57,ramp=.72)
shot(12885,'光幕定位',96.18,98.35,(.494,.542),style=10)
shot(13470,'坐标接力',98.63,99.49,.535,.51,1.02,impulse=.35)
# Second drop. Driver → eyes → hand → dial → headlight.
shot(14055,'林德薇恩 · 接收',99.94,102.19,(.540,.557),.44,(1.02,1.11),0,.95,1,.65)
shot(15225,'后视镜',63.45,64.22,(.662,.683),.424,1.36,11)
shot(15810,'换挡',64.38,65.04,(.521,.326),.55,1.)
shot(16105,'转速',106.59,107.35,.492,impulse=.25)
shot(16395,'前灯',107.84,108.72,(.583,.53),impulse=.5)
shot(16690,'过弯',113.54,115.40,(.53,.442),style=12,impulse=.67)
shot(17565,'方向盘',61.14,63.30,(.502,.475),.39,1.015)
shot(18150,'尾灯划过',59.77,60.94,(.486,.71),ramp=1.3)
# Third drop. Downward motion and a breath before the final impact.
shot(18740,'艾尔妲 · 俯冲',41.03,42.64,(.684,.634),.46,1.0,0,.8,2)
shot(19910,'掠过高楼',42.75,46.16,(.541,.503),impulse=.19,ramp=1.36)
shot(21085,'破窗',48.29,50.02,(.31,.321),impulse=.90,ramp=.62)
shot(21670,'回身',52.40,52.7,(.512,.490),impulse=.45)
shot(22255,'凝视',147.44,149.99,(.439,.568),.50,(1.02,1.20),13)
# Convergence. Cut the car into the previous eye-line; finish on three faces.
shot(23425,'汽车入画',150.34,153.42,(.74,.718),style=14,impulse=1.,ramp=.53)
shot(24010,'驾驶室',115.88,117.54,(.477,.45),.38,1.,15)
shot(24595,'指令',71.69,72.84,(.699,.668),.36,1.,impulse=.49)
shot(25180,'冲过街口',119.04,120.32,(.621,.582),impulse=.46,ramp=1.24)
shot(25770,'桥上会合',163.38,166.88,(.609,.577),impulse=.65,ramp=.72)
shot(26355,'打开箱子',167.20,167.98,(.391,.447),style=16)
shot(26940,'金光照亮三人',168.05,169.58,style=17)
shot(27820,'挽昼 · 三人海报',168.22,169.57,style=18,label=3)

def edl():
    assert shots[0]['start']==0 and all(q['end']>q['start'] for q in shots)
    manifest={'fps':FPS,'frames':TOTAL,'source_fps':24,'music_in_sec':75.575,
              'picture':str(EP.relative_to(ROOT)),'music':str(MUSIC.relative_to(ROOT)),
              'poster_stills_sec':POSTER,'shots':shots}
    (ROOT/'results/remix-edl.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

class Source:
    def __init__(self):
        self.video=av.open(str(EP))
        self.stream=self.video.streams.video[0]
        self.stream.thread_type='AUTO'
        self.stream.thread_count=5
        self.last=-500
        assert abs(float(self.stream.average_rate)-24)<.01
        assert (self.stream.width,self.stream.height)==(1920,1080)

    def get(self,idx):
        if self.last==idx: return self.rgb
        if idx<self.last or self.last+64<idx:
            self.video.seek(int(max(0,idx-1)/24*1e6),backward=True)
            self.decoder=self.video.decode(video=0)
        for f in self.decoder:
            n=round(f.time*24)
            if n<idx: continue
            assert n==idx,(n,idx)
            self.last=n
            self.rgb=f.to_ndarray(format='rgb24').tobytes()
            return self.rgb
        raise ValueError(idx)

def artwork(w,h,label):
    """Original type and flat-ink ornaments; all footage stays on the GPU."""
    root=Path(os.environ['WINDIR'])/'Fonts'
    vertical=h>w
    overlay=Image.new('RGBA',(w,h))
    p=ImageDraw.Draw(overlay)
    ink='#0a0c16'
    colors=['#57ffee','#ff4376','#ffdc39']
    def text(s,sz,x,y,col,zh=False,stroke=0,anchor='mm',tracking=0):
        font=ImageFont.truetype(str(root/('NotoSansSC-VF.ttf' if zh else 'ariblk.ttf')),sz)
        if zh: font.set_variation_by_axes([950 if font.get_variation_axes()[0]['maximum']>=950 else 900])
        if not tracking:
            p.text((x,y),s,font=font,fill=col,anchor=anchor,stroke_width=stroke,stroke_fill=ink)
        else:
            x-=(font.getlength(s)+(len(s)-1)*tracking)/2
            for ch in s:
                p.text((x,y),ch,font=font,fill=col,anchor='lm',stroke_width=stroke,stroke_fill=ink)
                x+=font.getlength(ch)+tracking
    def star(x,y,r,c):
        points=[(x+math.cos(i*math.pi/4)*r*(.25 if i%2 else 1),
                 y+math.sin(i*math.pi/4)*r*(.25 if i%2 else 1)) for i in range(8)]
        p.polygon(points,fill=c)
    if label<3:
        cn,en=[('德蕾琪娜','DRACAENE'),('林德薇恩','LINDVERNE'),('艾尔妲','ELDREDA')][label]
        c=colors[label]
        x=100 if vertical else 142
        y=1428 if vertical else 751
        sz=95 if vertical else 104
        length=len(cn)*sz
        p.rectangle((x-16,y-73,x+length+12,y+67),fill=ink)
        p.rectangle((x-16,y+68,x+length-21,y+116),fill=c)
        for j in range(3):
            p.rectangle((x+length+26+j*16,y-73,x+length+33+j*16,y-27),fill=c)
        text(cn,sz,x,y-10,'#fffde9',True,1,'lm')
        text(en,31,x+length/2-18,y+89,ink,tracking=5)
        star(x+length+11,y+55,37,c)
    else:
        x=w//2
        y=1540 if vertical else 738
        sz=234 if vertical else 224
        # Broken rays and a four-point glint carry the eclipse motif from cut one.
        for side in [-1,1]:
            for j in range(4):
                z=x+side*(267+29*j)
                h0=[16,60,9,20][j]
                p.polygon([(z,y-8),(z+side*(77+j*6),y-42),(z,y+h0)],fill='#ffe336')
        text('挽昼',sz,x+12,y+13,'#ff3668',True,14)
        text('挽昼',sz,x-8,y-5,'#57e8fa',True,7)
        text('挽昼',sz,x,y,'#fff036',True,6)
        star(x+214,y-75,53,'#ffffff')
        star(x-239,y+55,32,'#ffffff')
        p.rectangle((x-228,y+119,x+229,y+173),fill='#fff233')
        text('SUNBRINGER',36,x,y+143,ink,tracking=10)
        text('FUNK MANDALA',32,x,y-146,'#ffffff',stroke=3,tracking=8)
        text('绝区零   /   TRIPLE THREAT     ×     FUNK MANDALA',24,x,h-80 if vertical else 1003,
             '#eeeef9',True,1,tracking=2)
    return overlay.tobytes()

VERT="""#version 430
out vec2 uv;
void main() {
  uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
  gl_Position=vec4(uv*2.-1.,0.,1.);
}"""
def blend(pair,t):
    return pair[0]+(pair[1]-pair[0])*t

def frame_num(q,u):
    t=blend((q['in_sec'],q['out_sec']),u**q['ramp'])
    return min(int(q['out_sec']*24),round(t*24))

class Remix:
    def __init__(self):
        self.source=Source()
        self.ctx=c=gl.create_standalone_context(require=430)
        self.p=p=c.program(vertex_shader=VERT,fragment_shader=(ROOT/'remix.frag').read_text(encoding='utf8'))
        self.vao=c.vertex_array(p,[])
        self.footage=c.texture((1920,1080),3)
        self.footage.repeat_x=self.footage.repeat_y=False
        self.poster=c.texture_array((1920,1080,3),3,b''.join(self.source.get(round(t*24)) for t in POSTER))
        self.poster.build_mipmaps(0,3)
        self.poster.repeat_x=self.poster.repeat_y=False
        self.types={}
        self.fb={}
        for layout,size in FORMATS.items():
            self.types[layout]=tx=c.texture_array((*size,4),4,b''.join(artwork(*size,j) for j in range(4)))
            tx.repeat_x=tx.repeat_y=False
            self.fb[layout]=c.simple_framebuffer(size,components=4)
        p['foot']=0
        p['poster']=1
        p['glyph']=2
        self.last=None

    def draw(self,q,n,layout):
        u=(n-q['start'])/max(1,q['end']-q['start']-1)
        k=frame_num(q,u)
        if k!=self.last:
            self.footage.write(self.source.get(k))
            self.footage.build_mipmaps(0,3)
            self.last=k
        fb=self.fb[layout]
        fb.use()
        self.footage.use(0)
        self.poster.use(1)
        self.types[layout].use(2)
        eased=.45*u+.55*u*u*(3.-2.*u)
        p=self.p
        params={'u':u,'t':n/FPS,'age':(n-q['start'])/FPS,'impulse':q['impact'],
                'style':q['style'],'vert':layout=='竖屏','label':q['label'],
                'center':(blend(q['center_x'],eased),blend(q['center_y'],eased)),
                'zoom':blend(q['zoom'],eased)}
        for name,val in params.items():
            if name in p: p[name].value=val
        self.vao.render(vertices=3)
        return fb.read(components=3,alignment=1)

def encode(layout,cpu):
    w,h=FORMATS[layout]
    codec=['-c:v','h264_nvenc','-preset','p6','-tune','hq','-rc','vbr','-cq','16',
           '-b:v','9M','-maxrate','12500k','-bufsize','15M','-g','120','-bf','3']
    if cpu:
        codec=['-c:v','libx264','-crf','16','-preset','fast','-maxrate','12500k','-bufsize','15M']
    af=('asetpts=N/SR/TB,atrim=start=75.575:duration=30.55,asetpts=N/SR/TB,'
        'apad=whole_dur=30.55,afade=t=in:d=0.006,afade=t=out:st=30.48:d=0.07')
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-s',f'{w}x{h}','-pix_fmt','rgb24',
         '-r',str(FPS),'-i','-','-i',str(MUSIC),'-map','0:v','-map','1:a','-filter_threads','4',
         '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
         *codec,'-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
         '-af',af,'-c:a','aac','-b:a','256k','-movflags','+faststart',
         '-metadata',f'title=挽昼 × FUNK MANDALA · {layout}混剪',
         '-metadata','comment=画面来源：绝区零官方《挽昼EP | Triple Threat》 / BV1dQ1AzPE8k · 音乐：FUNK MANDALA',
         str(dest(layout))]
    return subprocess.Popen(cmd,stdin=subprocess.PIPE)

def proof(film,layout,phase,path):
    w,h=FORMATS[layout]
    cols,width=(6,170) if h>w else (4,270)
    with subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-s',f'{w}x{h}',
            '-pix_fmt','rgb24','-i','-','-vf',f'scale={width}:-2,tile={cols}x{math.ceil(len(shots)/cols)}:padding=3',
            '-frames:v','1','-q:v','2','-update','1',str(path/f'{layout}-{phase}.jpg')],stdin=subprocess.PIPE) as pr:
        for q in shots:
            n=q['start']+round((q['end']-q['start']-1)*phase)
            pr.stdin.write(film.draw(q,n,layout))
    if pr.returncode: raise RuntimeError('Proof failed')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--proof',type=Path)
    parser.add_argument('--phase',type=float,default=.5)
    parser.add_argument('--cpu-encode',action='store_true')
    args=parser.parse_args()
    edl()
    film=Remix()
    if args.proof:
        for layout in FORMATS: proof(film,layout,args.phase,args.proof)
    else:
        start=time.monotonic()
        writers={name:encode(name,args.cpu_encode) for name in FORMATS}
        try:
            for shot_data in shots:
                print(shot_data['id'],shot_data['title'],round(time.monotonic()-start,2),flush=True)
                for frame in range(shot_data['start'],shot_data['end']):
                    for layout,proc in writers.items():
                        rgb=film.draw(shot_data,frame,layout)
                        proc.stdin.write(rgb)
                        if frame==1744:
                            Image.frombytes('RGB',FORMATS[layout],rgb).save(ROOT/f'results/混剪封面-{layout}.jpg',quality=97)
        finally:
            for proc in writers.values():
                proc.stdin.close()
            codes=[proc.wait() for proc in writers.values()]
            if any(codes): raise RuntimeError(codes)
