"""Verify picture, sound and the edit ledger. Run with py -3 -X utf8 verify_backlight.py."""
import csv
import json
import sys
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 't-20261215-073430-5d31b3e7'))
import verify_afterglow as ref
import verify_eclipse as video
import verify_sound as sound
from verify import FPS, SOURCE
from verify_flat import ORIGINAL, digest

OUT, EX = ROOT / 'results', ROOT / 'exports'
MOVIE = EX / '挽昼-逆光-高燃反差版.mp4'
EDL = OUT / '剪辑表.json'
FRAMES, START, INSERT = 1869, 3598800, (316, 422)
HITS = [598, 879, 1160, 1442, 1705]
SAMPLES = FRAMES * 800


def ledger(layout):
    plan = json.loads(EDL.read_text(encoding='utf-8-sig'))
    if ((ROOT/plan['video']).resolve() != ref.SRC or (ROOT/plan['music']).resolve() != SOURCE
            or (plan['frames'], plan['fps'], plan['source_fps']) != (FRAMES, FPS, 30)
            or abs(plan['music_offset_seconds'] - START/48000) > 1e-6):
        raise ValueError('剪辑表输入或时间基不符')
    with (OUT/'逐帧来源.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows) != FRAMES:
        raise ValueError('来源行数与成片帧数不符')
    keys = np.full(FRAMES, -1, dtype=int)
    original, output, count = [], [], 0
    for j, (q, s) in enumerate(zip(plan['shots'], layout, strict=True), 1):
        a, b, left, right = q['start'], q['end'], q['first'], q['last']
        sky = q['type'] == 'sky'
        if q['type'] not in ('source', 'sky') or sky != ((a, b) == INSERT) or j != q['id']:
            raise ValueError(f'第 {j} 段类型或编号有误')
        src, rate = (ref.SKY, 60) if sky else (ref.SRC, 30)
        if sky:
            if (ROOT/q['background']).resolve() != src or (left, right) != (0, b-a-1):
                raise ValueError('天空补镜来源不符')
        else:
            x, y, w, h = q['rect']
            if not (4965 <= left <= right <= 7242 and 0 <= x < x+w <= 1920 and 0 <= y < y+h <= 1080):
                raise ValueError(f'第 {j} 段源片范围有误')
            if q['natural']:
                if b-a != 2*(right-left+1):
                    raise ValueError(f'第 {j} 段原速长度错误')
                count += b-a
        for i in range(a,b):
            row, span = rows[i], b-a-1
            k = left + ((i-a)*(right-left)+span//2)//max(1,span)
            if ((int(row['输出帧']), int(row['段号']), row['源片'], int(row['源帧'])) != (i,j,src.name,k)
                    or abs(float(row['成片秒']) - i/FPS) > 1e-6
                    or abs(float(row['原曲秒']) - i/FPS - START/48000) > 1e-6
                    or abs(float(row['源片秒']) - k/rate) > 1e-6):
                raise ValueError(f'第 {i} 帧时间或来源不符')
            marker = {'镜号': i, '抽帧': i}
            if not sky:
                if q['natural'] and k != left+(i-a)//2:
                    raise ValueError(f'第 {i} 帧未按双显取帧')
                keys[i] = k
                marker.update({'源片抽帧': k, '源片裁切': q['rect']})
                original.append(marker)
            output.append(marker)
        s.update({'来源': src.name, '来源帧': int(rows[s['抽帧']]['源帧'])})
    return keys, original, output, count


def pictures(layout, checks):
    wanted = {s['抽帧']: j for j, s in enumerate(layout)}
    sheet = Image.new('RGB', (5*330, ((len(layout)+4)//5)*218), '#10121a')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype('C:/Windows/Fonts/consola.ttf', 16)
    peaks, dark, gray, pts = [], [], [], []
    with av.open(str(MOVIE)) as src:
        v = src.streams.video[0]
        v.thread_type, v.thread_count = 'AUTO', 5
        checks['横屏视频规格'] = (v.width,v.height,v.average_rate,v.name) == (1920,1080,FPS,'h264')
        checks['画面时长'] = abs(float(v.duration*v.time_base)-FRAMES/FPS) < .001
        for i, f in enumerate(src.decode(v)):
            if f.pts*f.time_base != Fraction(i,FPS) or f.format.name != 'yuv420p':
                raise ValueError(f'第 {i} 帧时间或格式错误')
            plane = f.planes[0]
            y = np.frombuffer(plane,np.uint8).reshape(-1,plane.line_size)[:1080,:1920]
            peaks.append((y[:112].max(),y[968:].max(),y[36:98,1616:1884].max()))
            if y[119:961].max() < 24:
                dark.append(i)
            gray.append(y[::8,::8].flatten())
            pts.append(f.time)
            if i in wanted:
                j = wanted[i]
                x, t = j%5*330+5, j//5*218+5
                sheet.paste(f.to_image().resize((320,180), Image.Resampling.LANCZOS),(x,t))
                draw.text((x+3,t+183),f'{j+1:02}   00:{i//60:02}:{i%60:02}   F{i:04}',fill='#e3f5ff',font=font)
    sheet.save(OUT/'抽帧.jpg', quality=95, subsampling=0)
    if len(pts) != FRAMES:
        raise ValueError(f'已解码 {len(pts)} 帧，应有 {FRAMES} 帧')
    with patch.object(video,'START_MS',74975):
        hits = video.accents(np.asarray(gray),np.asarray(pts),layout)
    bars = list(map(int,np.max(peaks,axis=0)))
    checks.update({'上下黑边及角标区无水印': max(bars)<=22,
                   '无意外黑帧': not dark or dark == list(range(dark[0],FRAMES)) and dark[0]>=FRAMES-15,
                   '主切点': [h['目标帧'] for h in hits]==HITS and all(h['入镜偏差帧']==0 for h in hits),
                   '主切点画面变化': all(h['目标帧正负一帧有可测变化'] for h in hits)})
    return {'完整解码帧数': len(pts),'时长秒':len(pts)/FPS,'上边下边原角标峰值Y':bars,
            '全黑帧号':dark,'主切点':hits,'抽帧标记':'分:秒:帧，帧从零开始'}


def tracks(checks):
    paths = [EX/f'逆光-{s}.flac' for s in ('混音','音效','配乐')] + [MOVIE]
    with patch.object(sound,'SAMPLES',SAMPLES):
        raw = [sound.pcm(p) for p in paths]
        song = sound.pcm(SOURCE, START)
    mix, fx, bed, aac = raw
    info = [sound.inspect_track(p,s) for p,s in zip(paths,raw)]
    encoded, music = sound.alignment(aac,mix), sound.alignment(bed,song)
    error = float(np.max(np.abs(mix.astype(float)-bed-fx)))
    checks.update({
        '各轨48kHz双声道': all(t['采样率']==48000 and t['声道数']==2 and t['音轨起点秒']==0 for t in info),
        '无损分轨时长位深': all(t['编码']=='flac' and t['位深']==24 and
            t['容器样本数_每声道']==t['解码样本数_截去编码填充后']==SAMPLES for t in info[:3]),
        '音效及配乐能复原混音': error<=2**-22 and sound.rms_db(fx)>-85,
        'AAC时长': info[3]['编码']=='aac' and len(aac)==SAMPLES and abs(info[3]['容器样本数_每声道']-SAMPLES)<=1,
        '混音及成片峰值': max(info[0]['真峰值dBTP'],info[3]['真峰值dBTP'])<=-1,
        '成片同步混音': abs(encoded['偏移样本'])<=1 and min(encoded['左右相关系数'])>.98,
        '配乐同步原曲': abs(music['偏移样本'])<=2 and min(music['左右相关系数'])>.85
                     and music['重合样本数']>SAMPLES-2400})
    return {'原曲起点样本':START, '分轨与成片':info, '叠加最大误差':error,
            '成片相对混音':encoded, '配乐相对原曲':music, '音效RMS_dBFS':sound.rms_db(fx)}


def main():
    with patch.multiple(video, EDL=EDL, FRAMES=FRAMES):
        layout = video.read_layout()
    keys, original, output, count = ledger(layout)
    with patch.multiple(ref, SHIFT=36, INSERT=INSERT, MOVIE=MOVIE, HITS=HITS):
        stats, sky = ref.compare(layout,original,output)
    checks = {
        '原片一致': digest(ref.SRC)==ORIGINAL,
        '原速回望与走路': np.array_equal(keys[1583:1653],6371+np.arange(70)//2),
        '转身与牵手连续': np.array_equal(keys[104:226],5117+np.arange(122)//2),
        '开场金瞳': np.array_equal(keys[:36],7058+np.arange(36)//2),
        '插入回忆': np.array_equal(keys[1248:1302],5209+np.arange(54)//2),
        '天空补镜时段与变化': np.array_equal(np.flatnonzero(keys<0),np.arange(*INSERT))
                  and min(sky['灰阶差超过4的采样点数'])>0 and sky['最低帧均亮度']>24,
        '来源表及自然动作双显': count>0 and len(output)==stats['核对帧数']+sky['帧数']==FRAMES,
        '逐帧画面比对': stats['最大单帧平均绝对误差']<12 and stats['原片段中点最低灰度相关系数']>=.85}
    visual, audio = pictures(layout,checks), tracks(checks)
    report = {'通过':all(checks.values()),'检查':checks, '文件':MOVIE.name, 'sha256':digest(MOVIE),
              '来源表核对帧数':len(output),'原速双显帧数':count,'分段抽帧':layout,
              '原片逐帧画面比对':stats,'天空补镜':sky,'视频':visual,'音频':audio}
    (OUT/'核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print('逆光', [k for k,v in checks.items() if not v] or '通过', stats, visual['上边下边原角标峰值Y'],
          audio['成片相对混音'],audio['配乐相对原曲'])
    return int(not report['通过'])


if __name__=='__main__':
    raise SystemExit(main())
