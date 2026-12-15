"""Render a traditional cut from a single 2D sequence of the supplied demo."""
import argparse
import os
import subprocess
import time
from pathlib import Path

import av
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import flat_cut
from flat_cut import SRC, source_index
from verify import SOURCE, ROOT, FPS, FRAMES, START_MS

SIZE=(1920,1080)
VERT="""#version 330
out vec2 uv;
void main(){
    uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    gl_Position=vec4(uv*2.-1.,0.,1.);
}"""

def typeplate():
    """An original planar ink title in the bright space at frame left, plus a cinnabar star."""
    fonts=Path(os.environ['WINDIR'])/'Fonts'
    layers=[Image.new('L',(1240,928)) for _ in range(3)]
    title,roman,stamp=[ImageDraw.Draw(m) for m in layers]
    f=ImageFont.truetype(str(fonts/'NotoSerifSC-VF.ttf'),426)
    f.set_variation_by_axes([900])
    title.text((362,435),'挽',fill=255,font=f,anchor='mm')
    title.text((795,410),'昼',fill=255,font=f,anchor='mm')
    tf=ImageFont.truetype(str(fonts/'timesbd.ttf'),58)
    text='SUNBRINGER'
    gap=(790.-sum(tf.getlength(ch) for ch in text))/(len(text)-1)
    pos=191
    for ch in text:
        roman.text((pos,713),ch,font=tf,fill=255,anchor='lm')
        pos+=tf.getlength(ch)+gap
    # Thin custom stroke, a long taper and a three-star seal.
    title.polygon([(102,667),(495,651),(848,640),(997,640),(734,650),(408,666)],fill=255)
    title.polygon([(84,671),(198,660),(320,661)],fill=255)
    def star(x,y,w,h):
        stamp.polygon([(x-w,y),(x-4,y-5),(x,y-h),(x+4,y-5),(x+w,y),(x+4,y+5),
                       (x,y+h),(x-4,y+5)],fill=255)
    star(1000,212,38,66)
    star(1054,206,15,26)
    star(955,221,12,17)
    return np.stack(layers,axis=-1).tobytes()

class Stock:
    def __init__(self):
        self.src=av.open(str(SRC))
        self.st=self.src.streams.video[0]
        self.st.thread_type='AUTO'
        self.st.thread_count=6
        assert (self.st.width,self.st.height)==SIZE and abs(float(self.st.average_rate)-30)<.002
        self.i=-1000
    def fetch(self,i):
        assert 4965<=i<=7242
        if i==self.i:return self.rgb
        if i<self.i or i-self.i>=75:
            self.src.seek(int((i-1)/30*1000000),backward=True)
            self.iterator=self.src.decode(self.st)
        for f in self.iterator:
            j=round(f.time*30)
            if j<i:continue
            assert j==i and abs(f.time*30-j)<.01
            self.i=j
            self.rgb=f.to_ndarray(format='rgb24',src_colorspace='ITU709').tobytes()
            return self.rgb
        raise ValueError(i)

class Film:
    def __init__(self, soften=False):
        self.story=Stock()
        self.c=c=gl.create_standalone_context(require=330)
        self.p=p=c.program(vertex_shader=VERT,fragment_shader=(ROOT/'flat_grade.frag').read_text(encoding='utf8'))
        self.surface=c.vertex_array(p,[])
        self.fb=c.simple_framebuffer(SIZE,components=4)
        self.ft=c.texture(SIZE,3)
        self.tt=c.texture((1240,928),3,typeplate())
        for tex in (self.ft,self.tt):
            tex.repeat_x=tex.repeat_y=False
        self.tt.build_mipmaps(0,3)
        p['frameTex']=0
        p['typeTex']=1
        p['soften']=soften
        self.current=-1
        self.fb.use()
        self.ft.use(0)
        self.tt.use(1)

    def render(self,s,n):
        k=source_index(s,n)
        if self.current!=k:
            self.ft.write(self.story.fetch(k))
            self.current=k
        self.p['original']=k
        self.p['time']=n/FPS
        self.p['crop']=s['rect']
        self.surface.render(vertices=3)
        return self.fb.read(components=3,alignment=1)

def export(proof=None,phase=.48,cpu=False,cut=flat_cut):
    cut.plan()
    shots, MP4, COVER = cut.shots, cut.MP4, cut.COVER
    film=Film(getattr(cut, 'SOFTEN', False))
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
         '-framerate','60','-i','pipe:0']
    if proof:
        cmd+=['-vf',f'scale=264:-2,tile=5x{(len(shots)+4)//5}:padding=2',
              '-frames:v','1','-update','1','-q:v','2',proof]
    else:
        enc=['-c:v','libx264','-preset','fast','-crf','15'] if cpu else [
             '-c:v','h264_nvenc','-preset','p7','-tune','hq','-rc','vbr','-cq','15','-b:v','15M','-bf','3']
        af=(f'asetpts=N/SR/TB,atrim=start={START_MS/1000}:duration={FRAMES/FPS},asetpts=N/SR/TB,'
            'apad=whole_dur=30.55,afade=t=in:d=0.006,afade=t=out:st=30.48:d=0.07')
        if getattr(cut, 'GAIN_DB', 0):
            af+=f',volume={cut.GAIN_DB}dB'
        cmd+=['-i',SOURCE,'-map','0:v:0','-map','1:a:0','-filter_threads','4',
              '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
              *enc,'-maxrate','21M','-bufsize','24M','-g','120','-colorspace','bt709',
              '-color_trc','bt709','-color_primaries','bt709','-af',af,'-c:a','aac','-b:a','256k',
              '-metadata','title=挽昼 × FUNK MANDALA · 全程二维剪辑',
              '-metadata','comment=画面来源：绝区零《挽昼角色展示丨日陨之前》P1 二维片段 / BGM：FUNK MANDALA / 非官方二次剪辑',
              '-movflags','+faststart',MP4]
    start=time.monotonic()
    frames=0
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for s in shots:
            seq=[s['start']+round((s['end']-1-s['start'])*phase)] if proof else range(s['start'],s['end'])
            for n in seq:
                rgb=film.render(s,n)
                proc.stdin.write(rgb)
                frames+=1
                if n==1761 and not proof:
                    Image.frombytes('RGB',SIZE,rgb).save(COVER,quality=97,subsampling=0)
    if proc.returncode:raise RuntimeError(proc.returncode)
    print(frames,'frames',round(time.monotonic()-start,1),'s',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--proof',type=Path)
    parser.add_argument('--phase',type=float,default=.48)
    parser.add_argument('--cpu-encode',action='store_true')
    opts=parser.parse_args()
    export(opts.proof,opts.phase,opts.cpu_encode)
