"""Cut six. Preserve the 30 Hz performance and add sixteen musical beats after the door."""
import argparse
import csv
import json
import subprocess

from flat_cut import SRC, source_index
import natural_cut as short
from verify import FPS, ROOT, OUT, SOURCE

VIDEO = ROOT/'exports/挽昼-余晖-横屏.mp4'
SOUND = ROOT/'exports/挽昼-余晖-音效版.mp4'
CLEAN = ROOT/'exports/挽昼-余晖-无水印音效版.mp4'
SKY = ROOT/'inputs/afterglow/余晖天空.png'
EDL = OUT/'余晖剪辑表.json'
MAP = OUT/'余晖逐帧来源.csv'
FIRST = 66.208333333
LENGTH = 2395
GAIN = -4.75
shots = []


def join(q, kind='source'):
    n = shots[-1]['end'] if shots else 0
    shots.append({**q, 'id':len(shots)+1, 'start':n, 'end':n+q['end']-q['start'], 'type':kind})


def play(title, a, b, left=148):
    join(dict(title=title, start=0, end=2*(b-a+1), first=a, last=b, speed=1.,
              natural=True, rect=[left,138,1624,712]))


for q in short.shots:
    if q['end'] <= 246:
        join(q)
assert shots[-1]['end'] == 246
play('广场上跑来的同伴',5310,5379)
play('相迎，鞠躬',5501,5535)
play('街景，粉红',5678,5695)
play('街景，淡蓝',5696,5712)
play('金色人群',5788,5805,142)
assert shots[-1]['end'] == 562
play('同伴从眼前跑过',5806,5850)
play('她停下来',5900,5924)
play('顺着目光看向塔顶',6042,6076,142)
assert shots[-1]['end'] == 772
join(dict(title='余晖，三只飞鸟',start=0,end=106,first=0,last=105,rect=[0,0,1891,831],
          natural=False,speed=1.,background=SKY.relative_to(ROOT).as_posix()),'sky')
play('逆光中的雕像',6121,6137)
assert shots[-1]['end'] == 912
for q in short.shots:
    if q['start'] >= 350:
        join(q)
assert shots[-1]['end'] == LENGTH


def plan():
    data = dict(video=SRC.relative_to(ROOT).as_posix(), music=SOURCE.relative_to(ROOT).as_posix(),
                fps=FPS, frames=LENGTH, music_offset_seconds=FIRST, gain_db=GAIN, source_fps=30,
                convention='帧号从零起。输出 end 不含，输入 last 含。sky 为独立 60 fps 合成镜，源帧为镜内序号。',
                shots=shots)
    EDL.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    with MAP.open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['输出帧','成片秒','段号','源片','源帧','源片秒','原曲秒'])
        for s in shots:
            asset,rate=(SKY,60) if s['type']=='sky' else (SRC,30)
            for n in range(s['start'],s['end']):
                k=source_index(s,n)
                out.writerow([n,f'{n/FPS:.6f}',s['id'],asset.name,k,f'{k/rate:.6f}',f'{FIRST+n/FPS:.6f}'])


def export(cpu=False, clean=False):
    from flat_film import Film
    from afterglow_flight import Flight
    film=Film(soften=True)
    film.p['plainBars']=clean
    flight=Flight(film, SKY)
    enc=(['-c:v','libx264','-preset','fast','-crf','15'] if cpu else
         ['-c:v','h264_nvenc','-preset','p7','-tune','hq','-rc','vbr','-cq','15','-b:v','14M','-bf','3'])
    af=(f'asetpts=N/SR/TB,atrim=start={FIRST}:duration={LENGTH/FPS:.9f},asetpts=N/SR/TB,'
        f'apad=whole_dur={LENGTH/FPS:.9f},afade=t=in:d=0.006,afade=t=out:st={LENGTH/FPS-.07:.9f}:d=0.07,'
        f'volume={GAIN}dB')
    dest = CLEAN if clean else VIDEO
    audio = (['-c:a','copy','-metadata:s:a:0','title=FUNK MANDALA · 立体声混音']
             if clean else ['-af',af,'-c:a','aac','-b:a','256k'])
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-framerate','60',
         '-i','pipe:0','-i',SOUND if clean else SOURCE,'-map','0:v:0','-map','1:a:0','-filter_threads','4',
         '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
         *enc,'-maxrate','20M','-bufsize','24M','-g','120','-colorspace','bt709',
         '-color_trc','bt709','-color_primaries','bt709',*audio,
         '-metadata','title=挽昼 × FUNK MANDALA · 余晖'+('（无水印音效版）' if clean else ''),
         '-metadata','comment=非官方二创。人物来自绝区零《日陨之前》二维片段。纪念塔远景用 AI 背景和手工飞鸟动画合成。',
         '-movflags','+faststart',dest]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for s in shots:
            # Let the existing time-based title and fade use the short cut's clock.
            offset = 562 if s['start'] >= 912 else 0
            local = dict(s,start=s['start']-offset,end=s['end']-offset)
            for n in range(s['start'],s['end']):
                rgb = flight.render(n-s['start']) if s['type']=='sky' else film.render(local,n-offset)
                proc.stdin.write(rgb)
    if proc.returncode:
        raise RuntimeError(proc.returncode)
    print(dest, LENGTH, 'frames', dest.stat().st_size, 'bytes')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--cpu-encode',action='store_true')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--plan',action='store_true')
    mode.add_argument('--clean',action='store_true',help='Plain letterbox and unchanged audio from cut seven')
    opts=parser.parse_args()
    if not opts.clean:
        plan()
    if not opts.plan:
        export(opts.cpu_encode,opts.clean)
