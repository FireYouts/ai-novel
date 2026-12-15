"""Sunbringer • an audio-reactive, procedural eclipse film. Python 3.12, GL 4.3."""
from pathlib import Path
import os, subprocess as sp, time, sys, tempfile
import numpy as np
from scipy.signal import butter, sosfilt
import moderngl as gl
from PIL import Image, ImageFont, ImageDraw
from verify import ROOT, SOURCE, MOVIE, CUTS_MS, frame, FPS, FRAMES, START_MS

CUT = np.array([frame(x) for x in CUTS_MS])
assert CUT[-1] == FRAMES
# Offset of each main phrase in the supplied recording, deliberately not time-stretched.
BEAT = 60 / 102.4
VERT = """#version 430
out vec2 uv;
void main(){
    uv = vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    gl_Position = vec4(uv*2.-1.,0.,1.);
}"""

def energy():
    src = sp.check_output(["ffmpeg","-v","error","-i",SOURCE,"-af",f"asetpts=N/SR/TB,atrim=start={START_MS/1000},asetpts=N/SR/TB",
                           "-ac","1","-ar","24000","-f","f32le","-"])
    a = np.frombuffer(src, "<f4")
    def curve(band):
        raw = sosfilt(butter(3,band,fs=24000,btype="bandpass",output="sos"),a)
        env = np.sqrt(np.mean(np.pad(raw,(0,400))[:FRAMES*400].reshape(-1,400)**2,axis=1))
        env /= np.quantile(env,.98)
        for i in range(1,len(env)):
            env[i] = max(env[i],env[i-1]*.84)
        return np.minimum(env,1.15)
    return curve((36,130)), curve((3000,9500))

def titleplates():
    fonts = Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
    for i,(name,roman) in enumerate([("德蕾琪娜","DRACAENE"),("林德薇恩","LINDVERNE"),
                                      ("艾尔妲","ELDREDA"),("挽昼","THREE AS ONE")]):
        art = Image.new("L",(2160,3840))
        pen = ImageDraw.Draw(art)
        def write(txt,fontfile,sz,y,spacing,weight=0):
            f = ImageFont.truetype(str(fonts/fontfile),sz*2)
            if weight: f.set_variation_by_axes([weight])
            width = sum(f.getlength(c) for c in txt)+(len(txt)-1)*spacing*2
            x = 1080-width/2
            for c in txt:
                pen.text((x,2*y),c,font=f,anchor="lm",fill=255)
                x += f.getlength(c)+spacing*2
        def ornament(y,l,r):
            for side in (-1,1):
                x = lambda d: 1080+2*side*d
                pen.line((x(l+14),2*y,x(r),2*y),fill=188,width=2)
                for p,w,h in [(l,6,9),(r,2,3)]:
                    pen.polygon([(x(p-w),2*y),(x(p),2*(y-h)),(x(p+w),2*y),(x(p),2*(y+h))],fill=240)
        if i!=3:
            write(name,"NotoSerifSC-VF.ttf",83,1500,17,570)
            write(roman,"times.ttf",27,1604,10)
            ornament(1604,157,237)
            write(["I","II","III"][i],"times.ttf",39,318,4)
            ornament(318,55,152)
        else:
            write("SUNBRINGER","times.ttf",40,789,13)
            write(name,"NotoSerifSC-VF.ttf",192,948,39,690)
            write(roman,"times.ttf",26,1133,10)
            ornament(1133,178,253)
        yield art.tobytes()

class Film:
    def __init__(self,w,h):
        self.bass,self.hat = energy()
        self.size=w,h
        self.ctx=c=gl.create_standalone_context(require=430)
        print(c.info['GL_RENDERER'],self.size,flush=True)
        self.letters=c.texture_array((2160,3840,4),1,b''.join(titleplates()))
        self.letters.build_mipmaps(0,4)
        self.letters.repeat_x=self.letters.repeat_y=False
        self.field=c.texture(self.size,4,dtype="f2")
        self.field.repeat_x=self.field.repeat_y=False
        self.hdr=c.framebuffer([self.field])
        self.screen=c.simple_framebuffer(self.size,components=4)
        self.passes=[]
        for fn in ["sky.frag","lens.frag"]:
            prog=c.program(vertex_shader=VERT, fragment_shader=(ROOT/fn).read_text(encoding='utf8'))
            self.passes.append((prog,c.vertex_array(prog,[])))
        self.passes[1][0]["sky"]=0
        self.passes[1][0]["titles"]=1

    def draw(self,n):
        i = int(np.searchsorted(CUT,n,side="right"))
        sec=n/FPS
        phase=(sec-9.37)/BEAT
        hit=np.exp(-6.4*((phase+.012)%1)) if i!=18 else 0
        vals={"shot":i,"t":sec,"u":(n-CUT[i-1])/(CUT[i]-CUT[i-1]),
              "age":(n-CUT[i-1])/FPS,"hit":hit,"bass":self.bass[n],"high":self.hat[n],
              "pix":2/self.size[0]}
        # Accumulate three temporal samples in linear light. Stay inside the shot
        # on cuts and apply type and tone mapping only after the exposure.
        for j,(p,vao) in enumerate(self.passes):
            for k,v in vals.items():
                if k in p: p[k].value=v
            if j==0:
                self.hdr.use()
                vao.render(vertices=3)
                self.ctx.enable(gl.BLEND)
                for frac in (1/6, 2/6):
                    weight=1/(6*frac+1)
                    self.ctx.blend_func=(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
                    p['t'].value=sec+frac/FPS
                    p['u'].value=vals['u']+frac/(CUT[i]-CUT[i-1])
                    p['age'].value=vals['age']+frac/FPS
                    p['weight'].value=weight
                    vao.render(vertices=3)
                self.ctx.disable(gl.BLEND)
                p['weight'].value=1.
            else:
                self.screen.use()
                self.field.build_mipmaps(0,8)
                self.field.use(0)
                self.letters.use(1)
                vao.render(vertices=3)
        return self.screen.read(components=3,alignment=1)

def render():
    film = Film(1080,1920)
    video = ["-c:v","h264_nvenc","-preset","p6","-tune","hq","-rc","vbr","-cq","16",
             "-b:v","10M","-maxrate","18M","-bufsize","24M","-g","120","-bf","3"]
    if "--cpu-encode" in sys.argv:
        video = ["-c:v","libx264","-preset","fast","-crf","16","-maxrate","22M","-bufsize","28M"]
    cmd = ["ffmpeg","-hide_banner","-v","error","-y","-f","rawvideo","-s","1080x1920",
           "-pix_fmt","rgb24","-r",str(FPS),"-i","-","-i",SOURCE,"-map","0:v","-map","1:a",
           "-vf","scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
           *video,"-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
           "-af",f"asetpts=N/SR/TB,atrim=start={START_MS/1000}:duration={FRAMES/FPS},asetpts=N/SR/TB,apad=whole_dur={FRAMES/FPS},afade=t=in:d=0.006,afade=t=out:st=30.48:d=0.07",
           "-c:a","aac","-b:a","256k","-movflags","+faststart","-metadata","title=挽昼 · FUNK MANDALA",MOVIE]
    MOVIE.parent.mkdir(exist_ok=True)
    start=time.perf_counter()
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        for n in range(FRAMES):
            data = film.draw(n)
            if n == 1732:
                (ROOT/"results").mkdir(exist_ok=True)
                Image.frombytes("RGB",film.size,data).save(ROOT/"results/封面.jpg",quality=96)
            proc.stdin.write(data)
            if not n%180: print(n,round(time.perf_counter()-start,2),flush=True)
    if proc.returncode: raise SystemExit(proc.returncode)
    print("seconds",time.perf_counter()-start)

if __name__ == "__main__":
    if "--proof" in sys.argv:
        film = Film(540,960)
        frames=[(int(a)+int(b))//2 for a,b in zip(CUT,CUT[1:])]+[1598,1720]
        root=Path(tempfile.gettempdir())
        with sp.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-s","540x960","-pix_fmt","rgb24",
                       "-i","-","-vf","scale=243:432,tile=5x4:padding=3","-frames:v","1",
                       "-q:v","2","-update","1",root/"sun-proof.jpg"],stdin=sp.PIPE) as proc:
            for n in frames: proc.stdin.write(film.draw(n))
    else: render()
