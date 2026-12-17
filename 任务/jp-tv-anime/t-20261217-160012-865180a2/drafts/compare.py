"""Render inspection copies only. Never mutate model outputs.
ComfyUI bundled python.exe -B -X utf8 drafts/compare.py
"""
import json, subprocess as sp, tempfile, hashlib, wave
from pathlib import Path
from functools import lru_cache
from fractions import Fraction
from PIL import Image, ImageDraw, ImageFont
import cv2 as cv
import numpy as np
cv.setNumThreads(2)
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT.parent/'t-20261217-142948-ecf08dae'/'inputs'
OUT=ROOT/'exports'
KEY=SRC/'keys/C0.png'
VOICE=SRC/'dialogue/d2.wav'
SOURCES=dict(old=SRC/'h3/scold.mp4',**{t:ROOT/f'inputs/{t}.mp4' for t in 'ABCD'})
TITLES={'old':('旧','H3  ·  旧版 6 步','864 × 480'),
        'A':('A','H3  ·  仅提高分辨率','1344 × 768'),
        'B':('B','H3  ·  Turbo v4  6 步','1344 × 768'),
        'C':('C','H3  ·  标准 20 步','1344 × 768'),
        'D':('D','Wan 2.2  ·  5B  20 步','1280 × 704')}
INK='#10273A'; DIM='#AFC8D6'; WHITE='#FAFEFF'
BG=(58,39,16)
HUES=dict(old='#DDE8EE',A='#63E5CD',B='#FFC875',C='#A9C2FF',D='#EEAFE9')
FPS=24
N=90
def read(p):
    return json.loads(p.read_text(encoding='utf8'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
@lru_cache(maxsize=30)
def font(size,bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/'+('msyhbd.ttc' if bold else 'msyh.ttc'),size)
def txt(d,x,y,s,size,fill=WHITE,bold=False,align="lm"):
    d.text((x,y),s,anchor=align,font=font(size,bold),fill=fill)
def as_bgr(im):
    return cv.cvtColor(np.asarray(im),cv.COLOR_RGB2BGR)
@lru_cache(maxsize=16)
def bar(t,small):
    a,title,res=TITLES[t]
    h=64 if small else 86
    im=Image.new("RGB",(1280,h),INK)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((27,10,27+h-14,h-10),11,HUES[t])
    txt(d,27+(h-14)/2,h//2-1,a,27 if small else 36,INK,True,'mm')
    txt(d,43+h,h//2-1,title,30 if small else 38,WHITE,True)
    txt(d,1248,h//2-1,res,27 if small else 34,HUES[t],True,'rm')
    return as_bgr(im)
@lru_cache(maxsize=5)
def footer(t):
    im=Image.new('RGB',(2560,84),INK)
    d=ImageDraw.Draw(im)
    txt(d,37,40,'达妮卡举指     /     局部对照     '+str('ABCD'.index(t)+1)+'   /   4',32,WHITE,True)
    txt(d,2523,40,'同一原画     ·     同一参考配音     ·     无超分与补帧     ·     动作时刻有差异',29,DIM,False,'rm')
    return as_bgr(im)
def window(frame,w,h,cx,cy,scale):
    fh,fw=frame.shape[:2]
    a=fh*scale/h
    m=np.float32([[a,0,fw*cx-w*a/2],[0,a,fh*cy-h*a/2]])
    return cv.warpAffine(frame,m,(w,h),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
def compose(items):
    canvas=np.full((1536,2560,3),BG,np.uint8)
    if len(items)==4:
        for i,(t,b) in enumerate(items.items()):
            x,y=(i%2)*1280,(i//2)*768
            canvas[y:y+64,x:x+1280]=bar(t,True)
            w=round(b.shape[1]/b.shape[0]*704)
            left=x+(1280-w)//2
            canvas[y+64:y+768,left:left+w]=cv.resize(b,(w,704),interpolation=cv.INTER_AREA)
    else:
        for i,(t,b) in enumerate(items.items()):
            x=i*1280
            canvas[:86,x:x+1280]=bar(t,False)
            canvas[86:-84,x:x+1280]=window(b,1280,1366,.498,.455,.91)
        canvas[-84:]=footer(t)
    canvas[:,1278:1282]=BG
    return canvas
def decode(t):
    c=cv.VideoCapture(str(SOURCES[t]),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert c.isOpened(),t
    return c
def reel(destination):
    # Start the chosen line 75 ms into each 90-frame comparison, as in S02.
    with tempfile.TemporaryDirectory(prefix='compare-dan-') as tmp:
        track=Path(tmp)/'reference.wav'
        with wave.open(str(VOICE),'rb') as inp,wave.open(str(track),'wb') as out:
            assert (inp.getframerate(),inp.getsampwidth(),inp.getnchannels())==(48000,2,1)
            out.setparams(inp.getparams())
            clip=b'\0'*(3600*2)+inp.readframes(inp.getnframes())
            assert len(clip)<360000
            out.writeframes(clip.ljust(360000,b'\0')*5)
        cmd=['ffmpeg','-hide_banner','-loglevel','error','-xerror','-n','-nostdin','-f','rawvideo',
             '-pix_fmt','bgr24','-video_size','2560x1536','-framerate','24','-i','-','-i',str(track),
             '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
             '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:v','libx264','-threads','5',
             '-preset','fast','-crf','14','-force_key_frames','expr:gte(n,n_forced*90)','-c:a','aac','-b:a','160k',
             '-movflags','+faststart',str(destination)]
        with sp.Popen(cmd,stdin=sp.PIPE) as proc:
            for group in [list('ABCD')]+[['old',t] for t in 'ABCD']:
                caps={t:decode(t) for t in group}
                for i in range(N):
                    col={}
                    for t,cap in caps.items():
                        ok,b=cap.read()
                        assert ok,(t,i)
                        col[t]=b
                    proc.stdin.write(compose(col).tobytes())
                for c in caps.values():c.release()
                print('encoded',group,flush=True)
            proc.stdin.close()
            assert proc.wait()==0
def snap(tag,i):
    cap=decode(tag)
    cap.set(cv.CAP_PROP_POS_FRAMES,i)
    ok,im=cap.read()
    cap.release()
    assert ok
    return im
def poster(idx):
    # Equal relative crop sizes. The D glove has already dropped beside the cup.
    tile=388
    im=Image.new('RGB',(tile*5+6*12,1050),INK)
    d=ImageDraw.Draw(im)
    txt(d,28,56,'达妮卡举指    /    同刻画面对照',39,WHITE,True)
    txt(d,im.width-28,58,f'F{idx:02d}      {idx/FPS:.3f} 秒     ·     原生视频     ·     24 帧/秒',26,'#93D5CC',True,'rm')
    for i,t in enumerate(SOURCES):
        a,title,res=TITLES[t]
        x=12+i*(tile+12)
        d.rounded_rectangle((x,110,x+tile-1,187),12,HUES[t])
        txt(d,x+16,148,a,29,INK,True)
        txt(d,x+81,148,res,24,INK,True)
        b=snap(t,idx)
        def put(region,y):
            im.paste(Image.fromarray(cv.cvtColor(region,cv.COLOR_BGR2RGB)),(x,y))
        put(window(b,tile,210,.5,.49,.955),200)
        put(window(b,tile,249,.595,.302,.335),421)
        cx,cy=(.447,.739) if t=='D' else (.376,.429)
        put(window(b,tile,265,cx,cy,.52),681)
        txt(d,x+tile/2,978,title,22,HUES[t],True,'mm')
    txt(d,im.width/2,1021,'各列展示构图、眼睛和手套。各版动作时机不同，D 的手已放下，局部取景随之下移。',21,DIM,False,'mm')
    return im
def comparison():
    # Compare the input to the old finishing pass with the actual old export.
    movie=SRC.parent/'exports/v001/film.mp4'
    assert read(movie.with_name('review.json'))['sha256']==sha(movie)
    cap=cv.VideoCapture(str(movie),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert cap.isOpened()
    cap.set(cv.CAP_PROP_POS_FRAMES,101)
    ok,b=cap.read()
    cap.release()
    assert ok and b.shape[:2]==(1152,2048)
    scenes=[('旧','生成原片','864 × 480',snap('old',26),HUES['old']),
            ('旧','上版成片','2048 × 1152',b,HUES['old']),
            ('A','仅提高生成分辨率','1344 × 768',snap('A',26),HUES['A']),
            ('C','提高分辨率并改用标准采样','1344 × 768',snap('C',26),HUES['C'])]
    im=Image.new('RGB',(1440,1120),INK)
    d=ImageDraw.Draw(im)
    for i,(tag,description,size,frame,col) in enumerate(scenes):
        x=8+(i%2)*716
        y=10+(i//2)*526
        d.rounded_rectangle((x+10,y+4,x+62,y+52),9,col)
        txt(d,x+36,y+28,tag,28,INK,True,'mm')
        txt(d,x+81,y+28,description,27,WHITE,True)
        txt(d,x+695,y+28,size,23,col,True,'rm')
        tile=window(frame,708,455,.509,.345,.617)
        im.paste(Image.fromarray(cv.cvtColor(tile,cv.COLOR_BGR2RGB)),(x,y+61))
    txt(d,720,1086,'上排为同一帧放大前后，下排为同一原画重新生成。请看食指、手套关节与睫毛。',24,DIM,False,'mm')
    return im
def motion():
    times=[45,47,48,49,51]
    wit,hei=404,255
    im=Image.new('RGB',(126+len(times)*(wit+10),182+hei*3+90),INK)
    d=ImageDraw.Draw(im)
    txt(d,31,54,'转头与收指   /   H3 三组近看',38,WHITE,True)
    txt(d,im.width-30,57,'1344 × 768      ·      同一原画      ·      24 帧/秒',27,DIM,False,'rm')
    for i,j in enumerate(times):
        x=116+i*(wit+10)
        txt(d,x+wit/2,134,f'F{j}     {j/FPS:.3f} s',26,WHITE,True,'mm')
    for row,t in enumerate('ABC'):
        y=170+(hei+10)*row
        d.rounded_rectangle((20,y+hei/2-36,94,y+hei/2+36),12,HUES[t])
        txt(d,57,y+hei/2,t,35,INK,True,'mm')
        cap=decode(t)
        cap.set(cv.CAP_PROP_POS_FRAMES,times[0])
        for j in range(times[0],times[-1]+1):
            ok,b=cap.read()
            assert ok
            if j in times:
                tile=window(b,wit,hei,.509,.353,.602)
                im.paste(Image.fromarray(cv.cvtColor(tile,cv.COLOR_BGR2RGB)),(116+times.index(j)*(wit+10),y))
        cap.release()
    txt(d,im.width/2,im.height-38,'A  旧版 Turbo     /     B  Turbo v4     /     C  标准 20 步                       对照眼睑、刘海边缘与指尖。三次生成动作不同。',25,DIM,False,'mm')
    return im
def verify(path,size,n,has_audio):
    probe=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(path)]))
    v,=[s for s in probe['streams'] if s['codec_type']=='video']
    assert (v['width'],v['height'])==size
    assert Fraction(v['avg_frame_rate'])==FPS and int(v['nb_read_frames'])==n
    a=[s for s in probe['streams'] if s['codec_type']=='audio']
    assert bool(a)==has_audio
    sp.run(['ffmpeg','-v','error','-xerror','-threads','3','-i',str(path),'-f','null','-'],check=True)
    return dict(size=size,frames=n,fps=FPS,has_audio=has_audio,sha256=sha(path))
def checks():
    rec={}
    old=read(SOURCES['old'].with_suffix('.json'))
    for t,p in SOURCES.items():
        s=read(p.with_suffix('.json'))
        item=verify(p,tuple(map(int,TITLES[t][2].split(' × '))),93 if t=='D' else 90,t!='D')
        assert item['sha256']==s['sha256']
        if t in 'ABC':
            assert s['key_sha256']==sha(KEY) and s['source_sha256']==sha(SOURCES['old'])
            assert s['graph']['7']['inputs']['prompt']==old['graph']['7']['inputs']['prompt']
            assert s['graph']['12']['inputs']['noise_seed']==623331
        if t=='D':assert s['source']['image_sha256']==sha(KEY) and s['seed']==623331
        if t!='old':
            mem=read(ROOT/f'results/mem-{t}.json')
            assert mem['exit']==0 and mem['tag']==t
            item.update({k:mem[k] for k in ['elapsed_s','max_gpu','max_ram','max_rss','min_commit_free']})
        rec[t]=item
    aux=ROOT/'inputs/B480.mp4'
    item=verify(aux,(864,480),90,True)
    raw=read(aux.with_suffix('.json'))
    assert raw['sha256']==item['sha256'] and raw['key_sha256']==sha(KEY)
    raw['graph']['7']['inputs'].update(width=1344,height=768)
    assert raw['graph']==read(SOURCES['B'].with_suffix('.json'))['graph']
    mem=read(ROOT/'results/mem-B480.json')
    assert mem['exit']==0 and mem['tag']=='B480'
    item.update({k:mem[k] for k in ['elapsed_s','max_gpu','max_ram','max_rss','min_commit_free']})
    rec['B480']=item
    return rec
def selected(out):
    # Reuse C's H.264 packets verbatim and replace the synthetic sound with the same reference line.
    sp.run(['ffmpeg','-v','error','-n','-nostdin','-i',str(SOURCES['C']),'-i',str(VOICE),
            '-map','0:v:0','-map','1:a:0','-c:v','copy','-af','adelay=75:all=1,apad=whole_dur=3.75',
            '-c:a','aac','-b:a','160k','-movflags','+faststart',str(out)],check=True)
    def packets(p):
        return sp.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:v:0','-c:v','copy',
                                '-f','hash','-hash','sha256','-']).decode().strip()
    result=verify(out,(1344,768),90,True)
    result['source']='C'
    result['video_packets']=packets(out)
    assert result['video_packets']==packets(SOURCES['C'])
    return result
if __name__=='__main__':
    dst=OUT/'四方案同屏.mp4'
    sheet=OUT/'举指同刻.png'
    doc=ROOT/'results/验片数据.json'
    seq=OUT/'转头与收指.png'
    evidence=OUT/'原片与上版成片.png'
    full=OUT/'C原画幅与原配音.mp4'
    assert not any(p.exists() for p in (dst,sheet,doc,seq,evidence,full))
    info=checks()
    reel(dst)
    poster(26).save(sheet)
    motion().save(seq)
    comparison().save(evidence)
    report=dict(source=info,selected=selected(full),first_sha256=sha(KEY),audio_sha256=sha(VOICE),
                compare=verify(dst,(2560,1536),450,True),poster_sha256=sha(sheet),
                motion_sha256=sha(seq),evidence_sha256=sha(evidence),
                full=[0,90],pairs={t:[90*i,90*(i+1)] for i,t in enumerate('ABCD',1)})
    doc.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(report)
