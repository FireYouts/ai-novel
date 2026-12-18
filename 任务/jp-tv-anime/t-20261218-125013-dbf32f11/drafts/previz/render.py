"""Generate silent 64:27 action tests, then attach them to the production board."""
import argparse
import concurrent.futures
import importlib
import json
import os
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw
from stage import Frame, SHOTS, ROOT, BOARD

def scene(n):
    if n<=7 or 32<=n<=37:
        return 'dive'
    if n<32:
        return 'morning'
    return 'action' if n<=62 else 'dusk'

def frame(n,i):
    c=Frame(n,i)
    importlib.import_module(scene(n)).draw(c,n,i/max(1,c.N-1))
    return c.pixels()

def sample(a,b,path):
    cols=3
    im=Image.new("RGB",(400*cols,184*(b-a+1)),"#112232")
    d=ImageDraw.Draw(im)
    for n in range(a,b+1):
        for k,t in enumerate((.04,.5,.96)):
            i=round((SHOTS[n-1]['use'][1]-1)*t)
            row=(n-a)*184
            im.paste(Image.fromarray(frame(n,i)).resize((400,169)),(k*400,row))
            d.text((k*400+6,row+169),f'S{n:02}  +{i:03}',fill='#bbede9')
    im.save(path,quality=94)

def encode(args):
    n,folder=args
    p=folder / f'S{n:02}.mp4'
    cmd=['ffmpeg','-loglevel','error','-nostdin','-n','-f','rawvideo','-s','1280x540',
         '-framerate','24','-pixel_format','rgba','-i','pipe:0','-an','-c:v','libx264','-pix_fmt','yuv420p',
         '-threads','2','-crf','14','-preset','veryfast','-movflags','faststart',str(p)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i in range(SHOTS[n-1]['use'][1]):
            proc.stdin.write(frame(n,i).tobytes())
    if proc.returncode:
        raise RuntimeError(n)
    return n

def bind(folder,start,stop):
    for n,s in enumerate(SHOTS,1):
        if not start<=n<=stop:
            assert (ROOT/s['animatic']['file']).is_file()
            continue
        p=folder/f'S{n:02}.mp4'
        assert p.is_file() and p.stat().st_size and s['use'][0]==0
        s['animatic']={'file':p.relative_to(ROOT).as_posix(),
                       'method':'分层动作预演 · '+s['layout'].split('，')[0]+' / '+s['engine']['mode']}
    BOARD['animatic_audio']=[{'file':'inputs/audio/v001/preview.wav','frames':[0,BOARD['edit_frames']],'gain_db':0}]
    (ROOT/'drafts/board.json').write_text(json.dumps(BOARD,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument('op',choices=['sample','encode','bind'])
    ap.add_argument('start',type=int,nargs='?',default=1)
    ap.add_argument('stop',type=int,nargs='?',default=len(SHOTS))
    ap.add_argument('--out',type=Path)
    ap.add_argument('--version',default='v001')
    a=ap.parse_args()
    folder=ROOT/'inputs'/'previz'/a.version
    if not 1<=a.start<=a.stop<=len(SHOTS):
        ap.error('镜号超出范围')
    if a.op=='sample':
        sample(a.start,a.stop,a.out)
    elif a.op=='encode':
        folder.mkdir(exist_ok=True,parents=True)
        with concurrent.futures.ProcessPoolExecutor(max_workers=min(6,os.cpu_count() or 2)) as pool:
            for i in pool.map(encode,[(n,folder) for n in range(a.start,a.stop+1)]):
                print(f'S{i:02}',flush=True)
    else:
        bind(folder,a.start,a.stop)
