"""21.78-second companion edit. Frame ranges are half open in the output."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'t-20261215-125232-d97945df'
sys.path.insert(0, str(BASE))
import backlight as parent
from flat_cut import SRC, source_index
from verify import SOURCE

EX = HERE/'exports'
OUT = HERE/'results'
MOVIE = EX/'挽昼-逆光-21秒短剪.mp4'
MASTER = EX/'逆光短剪-混音.flac'
COUNT = 1307
START, JOIN, SKIP, FADE = 3823600, 478640, 224882, 576  # source start, output cut centre, skipped samples, transition width
SHOTS = []


def take(name,first,last,rect=148,length=None):
    a = SHOTS[-1]['end'] if SHOTS else 0
    native = 2*(last-first+1)
    d = length or native
    assert d>=native>1
    if isinstance(rect,int):
        rect=[rect,138,1624,712]
    SHOTS.append(dict(id=len(SHOTS)+1,title=name,start=a,end=a+d,first=first,last=last,
                      rect=rect,natural=(native==d),speed=round(native/d,6),type='source'))


# The first image now includes both eyes. Match the gold iris to the last smile.
take('金瞳迎面而来',7054,7071,[202,157,1472,646])
take('暖光睁眼',5014,5030,[286,183,1416,621])
take('转身，拉她跑起来',5123,5175,178)
take('背后的红影',6245,6262,78,37)
take('回望',6620,6645,163)
take('鞋跟触地',6695,6720,154)
assert SHOTS[-1]['end']==317

# Drop the centres of long sweeps instead of speeding up the drawings.
take('蓝光破开',6721,6730,154)
take('光线划过发梢，旋身',6760,6793,102)
take('取势',6794,6802,55)
take('星光收束',6840,6856,55,35)
assert SHOTS[-1]['end']==458
take('白星破开',6857,6865,55)
take('蓝焰展开',6866,6882,55)
take('蓝焰扫过画面，红色从右侧进入',6920,6951,55)
take('红蓝正面相撞',7030,7041)
assert SHOTS[-1]['end']==598

# Keep the door flashback and the answer from the two companions at their original speed.
for q in parent.shots:
    if q['start']<1160:
        continue
    # Use the nearest 60 Hz frame to the beat after the sample-accurate music cut.
    # Borrow one exposure from the silhouette and return it to the flying fragments.
    assert SHOTS[-1]['end']==q['start']-562-int(7167<=q['first']<=7211)
    last = 7237 if q['first']==7211 else q['last']
    duration = q['end']-q['start'] + {7152:-1,7211:1}.get(q['first'],0)
    take(q['title'],q['first'],last,q['rect'],duration)
assert SHOTS[-1]['end']==COUNT


def source_audio(n):
    return (START+800*n+(SKIP if n*800>=JOIN else 0))/48000


def plan():
    EX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    rel=lambda p: Path(os.path.relpath(p,HERE)).as_posix()
    data=dict(video=rel(SRC),music=rel(SOURCE),frames=COUNT,fps=60,source_fps=30,
              song=dict(rate=48000,start=START,cut=JOIN,skip=SKIP,crossfade=FADE),
              convention='成片起帧含，止帧不含，原片首尾帧均含。音乐按 48 kHz 样本记时，过渡区原曲秒按占比更高的声部记录。',
              shots=SHOTS)
    (OUT/'剪辑表.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    with (OUT/'逐帧来源.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['输出帧','成片秒','段号','源片','源帧','源片秒','原曲秒'])
        for q in SHOTS:
            for n in range(q['start'],q['end']):
                k=source_index(q,n)
                w.writerow([n,f'{n/60:.6f}',q['id'],SRC.name,k,f'{k/30:.6f}',f'{source_audio(n):.6f}'])


def render(cpu=False):
    from flat_film import Film
    film=Film(soften=True)
    film.p['plainBars']=True
    enc=(['-c:v','libx264','-preset','fast','-crf','15'] if cpu else
         ['-c:v','h264_nvenc','-preset','p7','-tune','hq','-rc','vbr','-cq','15','-b:v','15M','-bf','3'])
    cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
         '-framerate','60','-i','pipe:0','-i',MASTER,'-map','0:v','-map','1:a','-filter_threads','4',
         '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1',
         *enc,'-g','120','-maxrate','22M','-bufsize','26M','-colorspace','bt709','-color_trc','bt709',
         '-color_primaries','bt709','-c:a','aac','-b:a','320k','-cutoff','19000','-metadata','title=挽昼 × FUNK MANDALA · 逆光短剪',
         '-metadata','comment=非官方二创。画面取自《绝区零》挽昼角色展示《日陨之前》二维片段。',
         '-movflags','+faststart',MOVIE]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for q in SHOTS:
            prev=None
            for n in range(q['start'],q['end']):
                k=source_index(q,n)
                # Advance the lettering clock only as far as the fully inked title.
                # Keep the animation moving through the final blink. No black tail.
                clock=min(n+526,1780)
                if k!=prev or 1143<=n<=1184:
                    local=dict(q,start=clock,end=clock+2,first=k,last=k)
                    rgb=film.render(local,clock)
                proc.stdin.write(rgb)
                prev=k
    if proc.returncode:
        raise RuntimeError(proc.returncode)
    print(MOVIE,MOVIE.stat().st_size)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--plan',action='store_true')
    parser.add_argument('--cpu',action='store_true')
    args=parser.parse_args()
    plan()
    if not args.plan:
        from spark_audio import mix
        mix()
        render(args.cpu)
