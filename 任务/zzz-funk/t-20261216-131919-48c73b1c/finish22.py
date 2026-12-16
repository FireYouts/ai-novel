"""《逆光》V2.2. Read the verified frame map and encode the graded master once."""
from pathlib import Path
import subprocess, sys, tempfile
import av
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'t-20261216-113602-2d904798'))
from finish21 import Film, VERT, ROOT, STOCK, funk_cli, plate

class Grade(Film):
    def __init__(self):
        super().__init__(soften=True)
        src=(STOCK/'flat_grade.frag').read_text(encoding='utf8')
        # Previous title position, 25 frames of unlettered face before its reveal.
        src=src.replace('float age=time-27.81666666;', 'float age=time-28.56666667;')
        src=src.replace('S(30.025,30.53,time)','S(30.625,31.13,time)')
        src=src.replace('c=title(c,px);','''
        if(original>=6749 && original<=6769){
            float w = S(6749.,6757.,float(original))*(1.-S(6762.,6769.,float(original)));
            float l=dot(c,vec3(.213,.715,.072));
            c*=1.-w*S(.39,1.,l)*vec3(.245,.142,.068);
        }
        c=title(c,px);
        ''')
        self.p=p=self.c.program(vertex_shader=VERT,fragment_shader=src)
        self.surface=self.c.vertex_array(p,[])
        p['frameTex']=0
        p['typeTex']=1
        p['soften']=True
        p['plainBars']=True
        self.tt.write(plate())
        self.tt.build_mipmaps(0,3)
        self.ft.use(0)
        self.tt.use(1)

def draw(plan):
    g=Grade()
    for shot in plan['shots']:
        indices=shot['indices']
        if shot['src']!='v1':
            assert indices==list(range(shot['first'],shot['last']+1))
            with av.open(str(ROOT/shot['path'])) as source:
                for j,f in enumerate(source.decode(video=0)):
                    if j<indices[0]: continue
                    if j>indices[-1]: break
                    assert round(f.time*60)==j
                    yield f.to_ndarray(format='rgb24',src_colorspace='ITU709').tobytes()
            continue
        prev=None
        for n,k in enumerate(indices,shot['start']):
            if k!=prev or n>=1714:
                if g.current!=k:
                    g.ft.write(g.story.fetch(k))
                    g.current=k
                g.p['original']=k
                g.p['time']=n/60
                g.p['crop']=shot['rect']
                g.surface.render(vertices=3)
                rgb=g.fb.read(components=3,alignment=1)
            prev=k
            yield rgb

def save(out,version):
    if out.exists(): raise FileExistsError(out)
    plan,_=funk_cli.locked_plan(BASE,funk_cli.current(BASE,version))
    assert plan['frames']==1869 and plan['fps']==60
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        file=Path(temp)/'master.mp4'
        cmd=['ffmpeg','-v','error','-nostdin','-xerror','-n','-f','rawvideo','-pix_fmt','rgb24',
             '-s','1920x1080','-framerate','60','-i','pipe:0','-i',ROOT/plan['audio'],
             '-map','0:v:0','-map','1:a:0','-filter_threads','4','-vf',
             'scale=1920:1080:flags=lanczos:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1',
             '-c:v','libx264','-preset','slow','-tune','animation','-threads:v','14','-crf','12',
             '-maxrate','38M','-bufsize','53M','-g','120','-colorspace','bt709','-color_trc','bt709',
             '-color_range','tv','-color_primaries','bt709','-c:a','aac','-b:a','320k','-ar','48000',
             '-metadata','title=挽昼 · 逆光 / SUNBRINGER × FUNK MANDALA · V2.2',
             '-metadata','comment=非官方二创。绝区零《日陨之前》原画，远景含 AI 辅助背景与手工飞鸟。',
             '-movflags','+faststart',file]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
            for i,data in enumerate(draw(plan),1):
                enc.stdin.write(data)
                if i%300==0: print(i,flush=True)
        if enc.returncode or i!=1869: raise ValueError((enc.returncode,i))
        file.rename(out)
        print(out,out.stat().st_size)

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--version',type=int,choices=(1,2),default=2)
    ap.add_argument('--out',type=Path)
    a=ap.parse_args()
    name='挽昼-逆光-V2.2定剪.mp4' if a.version==2 else '挽昼-逆光-V2.2.mp4'
    save(a.out or BASE/'exports'/name,a.version)
