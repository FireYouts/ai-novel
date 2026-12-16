"""Full-res V2.1 master and two pairs of auditions, at identical timecodes within each pair."""
import argparse
from pathlib import Path
import os
import subprocess
import sys
import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
STOCK = ROOT / "任务/storyboard-video/t-20261215-073430-5d31b3e7"
sys.path[:0] = [str(ROOT), str(STOCK)]
from tools import funk_cli, funk_cut, novel_tasks
from flat_film import Film, gl, VERT


def plate():
    # Three independent channels for ink, small type and the rising sun.
    ink, sub, red = layers = [Image.new("L", (1240, 928)) for _ in range(3)]
    face = Path(os.environ['WINDIR']) / 'Fonts/NotoSerifSC-VF.ttf'
    def serif(size, weight):
        font = ImageFont.truetype(str(face), size)
        font.set_variation_by_axes([weight])
        return font
    title = ImageDraw.Draw(ink)
    title.text((347, 445), "逆", font=serif(430, 870), anchor="mm", fill=255)
    title.text((783, 406), "光", font=serif(450, 850), anchor="mm", fill=255)
    title.polygon([(90,675),(810,629),(1030,624),(483,662)], fill=255)
    d = ImageDraw.Draw(sub)
    roman = ImageFont.truetype(str(face.parent / "timesbd.ttf"), 52)
    for i, letter in enumerate("SUNBRINGER"):
        d.text((187+83*i, 727),letter,font=roman,anchor="mm",fill=255)
    seal = ImageDraw.Draw(red)
    seal.rounded_rectangle((1020,382,1114,568),radius=12,fill=255)
    for i,ch in enumerate("挽昼"):
        seal.text((1067,426+85*i),ch,font=serif(78,760),anchor="mm",fill=0)
    def glint(x,y,r):
        seal.polygon([(x-r,y),(x-r*.14,y-r*.14),(x,y-r*1.75),
                      (x+r*.14,y-r*.14),(x+r,y),(x+r*.14,y+r*.14),
                      (x,y+r*1.75),(x-r*.14,y+r*.14)],fill=255)
    glint(981,211,49)
    glint(1046,176,18)
    glint(925,237,13)
    return np.stack(layers, axis=-1).tobytes()


class Finish(Film):
    def __init__(self):
        super().__init__(soften=True)
        # Preserve the earlier highlight treatment. Reduce the luminance step
        # in the hand memory and carry cyan into their shadows.
        frag = (STOCK / 'flat_grade.frag').read_text(encoding='utf8')
        frag = frag.replace('c=title(c,px);', '''
            if (time>11.15 && time<11.94){
                float l=dot(c,vec3(.213,.715,.072));
                float isMemory = float(original>=5100 && original<=5450);
                vec3 m=mix(vec3(l),c,.88);
                m=m*vec3(.95,.924,.865)+vec3(.012,.014,.045);
                c=mix(c,m,isMemory);
            }
            c=title(c,px);
        ''')
        frag = frag.replace('float age=time-27.81666666;', 'float age=time-27.96666666;')
        self.p = self.c.program(vertex_shader=VERT,fragment_shader=frag)
        self.surface = self.c.vertex_array(self.p,[])
        self.p['frameTex']=0
        self.p['typeTex']=1
        self.p['soften']=True
        self.p['plainBars']=True
        self.tt.write(plate())
        self.tt.build_mipmaps(0,3)
        self.ft.use(0)
        self.tt.use(1)

    def frame(self, src, frame, rect):
        if self.current != src:
            self.ft.write(self.story.fetch(src))
            self.current=src
        self.p['original']=src
        self.p['time']=(frame-36)/60
        self.p['crop']=rect
        self.surface.render(vertices=3)
        return self.fb.read(components=3,alignment=1)


def export(plan, film, out, start, stop, alt=False, cpu=False):
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    full = start==0 and stop==1869
    enc = (['-c:v','libx264','-preset','slow','-crf','14','-threads','12','-tune','animation'] if cpu else
           ['-c:v','h264_nvenc','-preset','p7','-tune','hq','-rc','vbr','-cq','13','-spatial-aq','1','-aq-strength','7',
            '-b:v','19M' if full else '7M','-bf','3'])
    width, height = (1920,1080) if full else (960,540)
    vf = (f'scale={width}:{height}:flags=lanczos:in_range=full:out_range=tv:'
          'out_color_matrix=bt709,format=yuv420p,setsar=1')
    cmd = ['ffmpeg','-nostdin','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24',
           '-s','1920x1080','-framerate','60','-i','pipe:0','-i',ROOT/plan['audio'],
           '-map','0:v:0','-map','1:a:0','-filter_threads','4','-vf',vf,
           '-af',f'atrim=start_sample={start*800}:end_sample={stop*800},asetpts=N/SR/TB',
           *enc,'-maxrate','23M','-bufsize','27M','-g','120','-colorspace','bt709',
           '-color_trc','bt709','-color_primaries','bt709','-c:a','aac','-b:a','320k',
           '-metadata','title=挽昼 · 逆光 / SUNBRINGER × FUNK MANDALA',
           '-metadata','comment=非官方二创。绝区零《日陨之前》二维片段，远景含 AI 背景与手工飞鸟。',
           '-movflags','+faststart',out]
    count = 0
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
        for shot in plan['shots']:
            a,b = max(start,shot['start']),min(stop,shot['end'])
            if a>=b:
                continue
            previous=None
            if shot['src']!='v1' and not (alt and shot['start']==0):
                with av.open(str(ROOT/shot['path'])) as video:
                    for j,f in enumerate(video.decode(video=0)):
                        if a <= j-shot['first']+shot['start'] < b:
                            encoder.stdin.write(f.to_ndarray(format='rgb24',src_colorspace='ITU709').tobytes())
                            count+=1
                continue
            for i in range(a,b):
                idx=shot['indices'][i-shot['start']]
                rect=shot['rect']
                if alt and i<34:
                    idx=6782+i//2
                    rect=[106,138,1624,712]
                if alt and 986<=i<1020:
                    idx=5402+(i-986)//2
                    rect=[412,175,1470,645]
                if idx!=previous or i>=1705:
                    rgb=film.frame(idx,i,rect)
                encoder.stdin.write(rgb)
                previous=idx
                count+=1
    if encoder.returncode or count!=stop-start:
        raise ValueError((encoder.returncode,count,stop-start))
    print(out, count, out.stat().st_size, flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--version',type=int,default=2)
    parser.add_argument('--cpu',action='store_true')
    parser.add_argument('--out',type=Path)
    a=parser.parse_args()
    folder=funk_cli.current(BASE,a.version)
    film=Finish()
    if a.pilot and a.version==3:
        out=a.out or folder/'pilot'
        for version in (2,3):
            plan,_=funk_cli.locked_plan(BASE,funk_cli.current(BASE,version))
            for name,lo,hi in [('相遇',70,260),('手套',664,794),('红潮',986,1160)]:
                export(plan,film,out/f'{name}-{version}.mp4',lo,hi,cpu=a.cpu)
    elif a.pilot:
        plan=funk_cut.compile_cut(novel_tasks.read_json(folder/'edit.json'),
                                  novel_tasks.read_json(BASE/'inputs/media.json'))
        plan['audio']=(BASE.parent/'t-20261216-093645-7dcec1e6/exports/逆光V2-配乐.flac').relative_to(ROOT)
        out=a.out or folder/'pilot'
        for name,alt,lo,hi in [('A-双瞳',False,0,208),('B-独自迎战',True,0,208),
                               ('C-迎面撞色',False,879,1160),('D-插入合影',True,879,1160)]:
            export(plan,film,out/(name+'.mp4'),lo,hi,alt=alt,cpu=a.cpu)
    else:
        plan,_=funk_cli.locked_plan(BASE,folder)
        out=a.out or BASE/'exports'/('挽昼-逆光-V2.1定剪.mp4' if a.version==3 else '挽昼-逆光-V2.1重剪.mp4')
        export(plan,film,out,0,1869,cpu=a.cpu)
