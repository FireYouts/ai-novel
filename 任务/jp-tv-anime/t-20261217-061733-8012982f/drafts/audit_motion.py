"""Read-only timing, soundtrack and exposure checks for the five 248-frame cuts.

py -3 -X utf8 audit_motion.py [--versions AB]
Only JSON goes to stdout. Missing media and decode errors are fatal.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys

import numpy as np


TASK = Path(__file__).resolve().parents[1]
SCENE = TASK.parent
ORIG = SCENE / 't-20261217-051727-bdc02b02'
WIND = SCENE / 't-20261217-043606-a0316586'
FILES = {
    'A': ORIG / 'exports/v001/film.mp4',
    'B': SCENE / 't-20261217-055533-6a71f87b/results/artemis.mp4',
    **{key: TASK / f'exports/{key}.mp4' for key in 'CDE'},
}
ORIGINAL_SHA = '559764ce1d40a31e5182659669d5df68071aa306f02139502f651e83f9393a34'
FRAMES, FPS = 248, 24
# All regions and frame positions are in A coordinates, exclusive right and bottom.
SHOTS = {
    'S01': (0, 54, 'turn', (296, 76, 664, 300)),
    'S02': (54, 177, 'eyes', (332, 108, 796, 260)),
    'S03': (177, 248, 'scarf', (388, 288, 764, 576)),
}
CUTS = [54, 177]
DETAILS = {19: (290, 134, 490, 254), 27: (336, 130, 536, 250),
           124: (360, 144, 560, 264), 201: (215, 189, 415, 309)}
FF = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-threads', '2']


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def exposure_pairs():
    turn = read(ORIG / 'inputs/turn-v2.json')['exposures']
    shot = read(WIND / 'drafts/board.json')['shots'][2]
    if len(turn) != 54 or shot['id'] != 'S03' or shot['use'] != [0, 71]:
        raise ValueError('Unexpected source edit')
    wind = list(range(shot['frames']))
    for window in shot['correction']['windows']:
        a, b = window['range']
        keys = [frame for frame, count in window['cells'] for _ in range(count)]
        if len(keys) != b - a:
            raise ValueError('Bad S03 exposure window')
        wind[a:b] = keys
    result = {}
    for sid, keys in [('S01', turn), ('S03', wind[:71])]:
        start = SHOTS[sid][0]
        result[sid] = [start+i for i in range(1, len(keys)) if keys[i] == keys[i-1]]
    return result


def metadata(path, key):
    fields = ('stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,'
              'pix_fmt,color_space,color_range,sample_rate,channels,start_time,duration,'
              'time_base,nb_frames:frame=media_type,best_effort_timestamp_time')
    doc = json.loads(sp.check_output(['ffprobe', '-v', 'error', '-threads', '2',
                                      '-show_entries', fields, '-of', 'json', path]))
    streams = doc['streams']
    if sorted(x['codec_type'] for x in streams) != ['audio', 'video']:
        raise ValueError(f'{key}: expected one video and one audio stream')
    info = {s['codec_type']: s for s in streams}
    v, a = info['video'], info['audio']
    size = (1024, 576) if key == 'A' else (2048, 1152)
    if (v['width'], v['height']) != size:
        raise ValueError(f'{key}: expected {size} pixels')
    pts = [float(r['best_effort_timestamp_time']) for r in doc['frames']
           if r['media_type'] == 'video']
    if len(pts) != FRAMES:
        raise ValueError(f'{key}: expected {FRAMES} decoded frames')
    err = max(abs(t-i/FPS) for i, t in enumerate(pts))
    if err > .00001 or Fraction(v['avg_frame_rate']) != FPS:
        raise ValueError(f'{key}: expected a zero-based constant 24 fps timeline')
    for stream in [a, v]:
        if abs(float(stream['start_time'])) > .00001 or abs(float(stream['duration'])-FRAMES/FPS) > .001:
            raise ValueError(f'{key}: timing mismatch in {stream["codec_type"]}')
    if (a['codec_name'], a['sample_rate'], a['channels']) != ('aac', '48000', 2):
        raise ValueError(f'{key}: expected stereo 48 kHz AAC')
    sound = sp.check_output([*FF, '-i', path, '-map', '0:a:0', '-c:a', 'copy', '-f', 'adts', '-'])
    with path.open('rb') as src:
        digest = hashlib.file_digest(src, 'sha256').hexdigest()
    return dict(path=path.relative_to(SCENE).as_posix(), sha256=digest,
                aac_sha256=hashlib.sha256(sound).hexdigest(),
                decoded_frames=len(pts), max_pts_error_seconds=round(err, 8), **info)


def crop(image, rect, scale):
    x0, y0, x1, y1 = [n*scale for n in rect]
    return image[y0:y1, x0:x1]


def local_edge(y, rect, scale):
    # Same central-difference support in scene space, even when the pixel grid doubles.
    p = crop(y, rect, scale).astype(np.float32)
    k = scale
    dx = p[k:-k, 2*k:] - p[k:-k, :-2*k]
    dy = p[2*k:, k:-k] - p[:-2*k, k:-k]
    return round(float(np.percentile(np.hypot(dx, dy)/2, 98)), 3)


def decode(path, pairs, scale):
    w, h = 1024*scale, 576*scale
    small = np.empty((FRAMES, 144, 256), np.float32)
    held = {sid: [] for sid in pairs}
    regions = {i: (sid, SHOTS[sid][3]) for sid, ns in pairs.items() for i in ns}
    edges = {}
    cmd = [*FF, '-i', path, '-map', '0:v:0', '-vf', 'extractplanes=y',
           '-fps_mode', 'passthrough', '-pix_fmt', 'gray', '-f', 'rawvideo', '-']
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        previous = None
        for i in range(FRAMES):
            data = proc.stdout.read(w*h)
            if len(data) != w*h:
                raise ValueError(f'{path.name}: incomplete frame {i}')
            y = np.frombuffer(data, np.uint8).reshape(h, w)
            small[i] = y.reshape(144, 4*scale, 256, 4*scale).mean((1, 3), dtype=np.float32)
            if i in regions:
                sid, rect = regions[i]
                delta = crop(y, rect, scale).astype(np.int16) - crop(previous, rect, scale)
                held[sid].append(float(np.abs(delta).mean()))
            if i in DETAILS:
                edges[i] = local_edge(y, DETAILS[i], scale)
            previous = y
        if proc.stdout.read(1) or proc.wait():
            raise ValueError(f'{path.name}: decode or frame count mismatch')
    stats = {sid: dict(pairs=len(ds), mean=round(float(np.mean(ds)), 5),
                       peak=round(max(ds), 5), worst_second_frame=pairs[sid][int(np.argmax(ds))])
             for sid, ds in held.items()}
    return small, stats, edges


def correlation(a, b):
    if np.std(a) == 0 or np.std(b) == 0:
        return None
    return round(float(np.corrcoef(a, b)[0, 1]), 7)


def motion(images, ref):
    diff = np.abs(np.diff(images, axis=0))
    base = diff if ref is images else np.abs(np.diff(ref, axis=0))
    full = diff.mean((1, 2))
    peaks = (np.argsort(-full)[:3]+1).tolist()
    rows = {}
    for sid, (start, stop, label, rect) in SHOTS.items():
        # Difference index j corresponds to the transition from j to j+1.
        before, after = base[start:stop-1], diff[start:stop-1]
        x, y, x1, y1 = [v//4 for v in rect]
        series = [d.mean((1, 2)) for d in (before, after)]
        roi = [d[:, y:y1, x:x1].mean((1, 2)) for d in (before, after)]
        rows[sid] = dict(pairs=len(series[0]), r_A=correlation(*series),
                         region=label, region_r_A=correlation(*roi),
                         region_peak_second_frame=start+1+int(np.argmax(roi[1])))
    return dict(top3_second_frames=peaks, top2_match_expected_cuts=sorted(peaks[:2]) == CUTS,
                shots=rows)


def audit(keys):
    pairs = exposure_pairs()
    rows = {}
    for key in keys:
        path = FILES[key]
        info = metadata(path, key)
        if key == 'A' and info['sha256'] != ORIGINAL_SHA:
            raise ValueError('Source A changed')
        if key == 'B' and info['sha256'] != read(path.with_suffix('.json'))['sha256']:
            raise ValueError('Source B changed')
        images, held, edge = decode(path, pairs, 1 if key == 'A' else 2)
        if key == 'A':
            reference = images
            sound = info['aac_sha256']
        rows[key] = dict(**info, same_aac_as_A=info['aac_sha256'] == sound,
                         motion=motion(images, reference), held=held, local_edge_p98=edge)
    return dict(
        convention='帧号从零起，区间右端不含。相邻帧对记录后一帧。区域按 A 像素左上右下坐标。',
        methods=dict(
            audio='仅复制 AAC 到 ADTS 后计算 SHA-256。另校验音视频起点和时长及全部视频显示时间。',
            motion='解码 Y 平面按面积均值缩至 256×144。以相邻帧平均绝对亮度差找全片最大三次变化。各镜去除切点后，将全幅与区域两条差值序列分别和 A 求皮尔逊相关。不能据此判断姿势或细节是否正确。',
            held='按 S01 的 turn-v2 和 S03 的原摄影表找同源帧对。各版原尺寸区域内逐对取 Y 码值差的绝对均值，再列均值和峰值，含编码波动。S02 无对应曝光表。',
            edge='局部亮度梯度模的第 98 百分位。按 A 坐标两侧各 1 像素作中心差分。它随对比度和噪点变化，不能给清晰度排名。'),
        expected_cuts=CUTS, regions=SHOTS, held_second_frames=pairs, local_edge_boxes=DETAILS,
        versions=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--versions', default='ABCDE')
    args = parser.parse_args()
    keys = args.versions.upper()
    if not keys.startswith('A') or len(set(keys)) != len(keys) or set(keys)-FILES.keys():
        parser.error('Specify A first, e.g. AB or ABCDE')
    sys.stdout.reconfigure(encoding='utf-8')
    result = audit(keys)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    if not all(r['same_aac_as_A'] and r['motion']['top2_match_expected_cuts']
               for r in result['versions'].values()):
        sys.exit(1)
