"""Check the independent exports. Build the single shared media sample for both review arms."""
import json
from pathlib import Path
import subprocess as sp
import sys

from replay import HERE, BASE, tv
from tools import tv_anime_batch as batch

E = HERE/'results/evidence'
FRAMES = [0,32,50,57,101,115,174,195,219,252,272,284,301,341,401,435,
          463,490,506,538,558,569,585,635,664,683,690,692,705,723,740,767]
DETAIL = [(101,556,302), (219,873,501), (490,1090,258), (723,250,295)]
A = HERE/'exports/V36/film.mp4'
B = HERE/'exports/v001/film.mp4'
ORIG = BASE/'exports/v001/film.mp4'


def ff(movie, *args):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-threads','4',
                            '-i',str(movie),'-filter_threads','3', *args])


def frames(movie):
    result = ff(movie, '-map','0:v:0','-map','0:a:0','-fps_mode','passthrough',
                '-c:v','rawvideo','-c:a','pcm_s32le','-f','framehash','-hash','sha256','-')
    rows = [x.split(',') for x in result.decode().splitlines() if x and x[0]!='#']
    video = [r for r in rows if int(r[0])==0]
    audio = [r for r in rows if int(r[0])==1]
    tv.require(len(video)==768 and [int(r[2]) for r in video]==list(range(768)), '帧序错误')
    tv.require(audio and sum(int(r[3]) for r in audio)==1536000,'音轨不完整')
    return dict(video=[r[-1].strip() for r in video],
                audio=[[int(r[2]),int(r[3]),r[-1].strip()] for r in audio])


def check():
    E.mkdir(parents=True,exist_ok=True)
    data = frames(ORIG)
    names = {}
    for tag,p in [('source',ORIG), ('V36',A), ('V37',B)]:
        names[tag] = tv.digest(p)
        if tag!='source':
            tv.require(frames(p)==data,'不同的图像或音轨')
    tv.require(len(set(names.values()))==1,'码流或封装不一致')
    tv.WRITE(E/'pixels.json',dict(**data, sha256=names, frame_count=768, samples=1536000))
    print('Three matching masters, 768 YUV frames and 1536000 stereo samples',flush=True)


def visuals():
    expr = '+'.join(f'eq(n\\,{n})' for n in FRAMES)
    ff(B,'-vf',f'select={expr},scale=224:126:flags=area,tile=4x8','-frames:v','1','-q:v','2','-n',str(E/'overview.jpg'))
    from PIL import Image
    detail = Image.new('RGB',(768,544))
    for i,(n,x,y) in enumerate(DETAIL):
        rgb = ff(B,'-vf',f'select=eq(n\\,{n}),format=rgb24,crop=384:272:{x}:{y}',
                 '-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-')
        detail.paste(Image.frombytes('RGB',(384,272),rgb),(384*(i%2),272*(i//2)))
    detail.save(E/'detail.png')
    ff(B,'-ac','1','-ar','24000','-c:a','pcm_s16le','-n',str(E/'review.wav'))
    tv.WRITE(E/'index.json',dict(overview=FRAMES, detail=DETAIL, audio='0–32s, mono 24kHz',
             sha256={n:tv.digest(E/n) for n in ['overview.jpg','detail.png','review.wav']}))


def packets():
    files = batch.collect(HERE, 'v001')
    # V3.6 packets are existing pack outputs. Only JSON whitespace is removed, equally on both sides.
    for path,obj in files.items():
        tv.require(tv.READ(BASE/path)==obj, f'导演资料变化 {path}')
    for name,doc in [('A',files),('B',batch.brief(files))]:
        (E/(name+'.json')).write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n', encoding='utf8')
        print(name, len(json.dumps(doc,ensure_ascii=False,separators=(',',':'))))


if __name__=='__main__':
    if len(sys.argv)==1:
        check()
        visuals()
        packets()
    elif sys.argv[1]=='packets':
        packets()
    else:
        raise SystemExit('Run without arguments in a fresh workspace, or use packets to check the reports.')
