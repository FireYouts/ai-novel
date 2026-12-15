"""Frame-accurate short edit. No interpolation, generated faces or burnt-in player marks."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent/'t-20261215-073430-5d31b3e7'
sys.path.insert(0, str(PREV))
from flat_cut import SRC, source_index
from verify import SOURCE, FPS
import natural_cut
from afterglow import SKY

OUT = ROOT/'results'
DEST = ROOT/'exports'
MOVIE = DEST/'挽昼-逆光-高燃反差版.mp4'
MASTER = DEST/'逆光-混音.flac'
EDL = OUT/'剪辑表.json'
LEDGER = OUT/'逐帧来源.csv'
FRAMES = 1869
OFFSET = 74.975
SHIFT = 36
shots = []


def rel(p):
    return Path(os.path.relpath(p, ROOT)).as_posix()


def take(name, first, last, crop=148, *, size=None, sky=False):
    a = shots[-1]['end'] if shots else 0
    expected = (last-first+1)*(1 if sky else 2)
    d = size or expected
    r = [crop,138,1624,712] if isinstance(crop,int) else crop
    assert d >= last-first+1 and d > 1
    shot = dict(id=len(shots)+1, title=name, start=a, end=a+d, first=first, last=last,
                rect=r, speed=round(expected/d,5), natural=not sky and d==expected,
                type='sky' if sky else 'source')
    if sky:
        shot['background'] = rel(SKY)
    shots.append(shot)


# The two eyes meet on the central axis. Cut before the bright ignition.
take('战斗中的金瞳',7058,7075,[255,175,1358,596])
take('暖光，睁开蓝眼',5014,5030,[286,183,1416,621])
take('同伴俯身',5045,5061,55)
take('对视，转身',5117,5141,178)
take('拉住手跑起来',5142,5177,178)
take('身影由右往左掠过',5816,5843)
take('她停在原地',5897,5913)
assert shots[-1]['end']==316
take('两只先行，第三只追上',0,105,[0,0,1891,831],sky=True)
take('红影逼近',6245,6262,78)
take('逆光回身',6617,6645,163)
take('瞳孔收紧',6646,6660,172)
take('提步，踏地',6695,6720,154)
assert shots[-1]['end']==598

# Keep the source animation intact through the close-up. The warm insert
# replaces most of the sustained white glare. Its vertical light becomes
# the falling blue stroke in the very next shot.
for q in natural_cut.shots:
    if q['start'] < 562:
        continue
    if q['first'] == 7078:
        take('金瞳化白',7078,7085)
        take('记起两人推开门的瞬间',5209,5235,146)
    elif q['first'] == 7097:
        take('门缝中的光变成一道蓝光',7101,7108,148)
    else:
        assert shots[-1]['end'] == q['start']+SHIFT
        take(q['title'], q['first'], q['last'], q['rect'], size=q['end']-q['start'])
assert shots[-1]['end']==FRAMES


def plan():
    OUT.mkdir(exist_ok=True)
    DEST.mkdir(exist_ok=True)
    data=dict(video=rel(SRC), music=rel(SOURCE), fps=FPS, frames=FRAMES, source_fps=30,
              music_offset_seconds=OFFSET, gain_db=-4.75, shots=shots,
              convention='输出段起始含、结束不含。原片源帧首尾均含。sky 按 60 fps 从零合成。')
    EDL.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    with LEDGER.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['输出帧','成片秒','段号','源片','源帧','源片秒','原曲秒'])
        for q in shots:
            src, rate = (SKY,60) if q['type']=='sky' else (SRC,30)
            for n in range(q['start'],q['end']):
                k=source_index(q,n)
                w.writerow([n, f'{n/FPS:.6f}',q['id'],src.name,k,f'{k/rate:.6f}',f'{OFFSET+n/FPS:.6f}'])


def render(cpu=False):
    from flat_film import Film
    from afterglow_flight import Flight
    film=Film(soften=True)
    film.p['plainBars']=True
    birds=Flight(film,SKY)
    enc = (['-c:v','libx264','-preset','fast','-crf','15'] if cpu else
           ['-c:v','h264_nvenc','-preset','p7','-tune','hq','-rc','vbr','-cq','15',
            '-b:v','15M','-bf','3'])
    cmd=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
         '-framerate','60','-i','pipe:0','-i',MASTER,'-map','0:v:0','-map','1:a:0',
         '-filter_threads','4','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1',
         *enc,'-maxrate','22M','-bufsize','26M','-g','120','-colorspace','bt709','-color_trc','bt709',
         '-color_primaries','bt709','-c:a','aac','-b:a','320k','-metadata','title=挽昼 × FUNK MANDALA · 逆光',
         '-metadata','comment=非官方二创。角色来自《绝区零》挽昼角色展示《日陨之前》二维片段。纪念塔远景含 AI 背景和手工飞鸟动画。',
         '-metadata:s:a:0','title=FUNK MANDALA · 立体声混音','-movflags','+faststart',MOVIE]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for q in shots:
            # Rebase the title/fade clock to the existing grade without retiming the action.
            local=dict(q,start=q['start']-SHIFT,end=q['end']-SHIFT)
            prev=None
            for n in range(q['start'],q['end']):
                k=source_index(q,n)
                if q['type']=='sky':
                    rgb=birds.render(k)
                elif k!=prev or n>=1705:
                    rgb=film.render(local,n-SHIFT)
                proc.stdin.write(rgb)
                prev=k
    if proc.returncode:
        raise RuntimeError(proc.returncode)
    print(MOVIE, MOVIE.stat().st_size, 'bytes')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--plan',action='store_true')
    p.add_argument('--cpu',action='store_true')
    opts=p.parse_args()
    plan()
    if not opts.plan:
        from backlight_audio import mix
        mix()
        render(opts.cpu)
