"""Check A, E, F and both playback comparisons. Write results/check.json."""
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys

sys.dont_write_bytecode = True
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'drafts'))
import compare_local as reel
sys.path.insert(0, str(reel.E.parents[1] / 'drafts'))
import audit_motion as audit


# A pixels, right and bottom exclusive. Regions include nearby moving features.
BOXES = {
    'S01': {'face': (288, 76, 644, 352), 'hair': (664, 168, 832, 352)},
    'S02': {'eyes': (332, 108, 796, 260), 'mouth': (492, 332, 708, 464)},
    'S03': {'face': (204, 148, 404, 324), 'hair_left': (140, 200, 232, 352),
            'hair_right': (396, 176, 480, 320), 'scarf': (420, 328, 764, 576)},
}


def compare_series(series, start):
    f = series['F']
    result = dict(peak_frame={key: start + 1 + int(row.argmax()) for key, row in series.items()})
    for key in 'AE':
        ref = series[key]
        # A positive lag means F moves later. Use the same interior frames at every lag.
        lags = {n: audit.correlation(ref[3:-3], f[3+n:len(f)-3+n]) for n in range(-3, 4)}
        valid = {k: v for k, v in lags.items() if v is not None}
        result['vs_' + key] = dict(r=audit.correlation(ref, f),
                                    best_lag_frames=max(valid, key=valid.get) if valid else None,
                                    near_stop_frames=(start+1+np.flatnonzero((ref > 1) & (f < .1))).tolist(),
                                    unexpected_change_frames=(start+1+np.flatnonzero((ref < .3) & (f > 1))).tolist())
    return result


def motion(paths):
    pairs = audit.exposure_pairs()
    versions, series = {}, {}
    for key, path in paths.items():
        info = audit.metadata(path, key)
        if key == 'A' and info['sha256'] != audit.ORIGINAL_SHA:
            raise ValueError('A differs from the original film')
        if key == 'E' and info['sha256'] != audit.read(reel.E.parents[1]/'results/E.json')['render']['sha256']:
            raise ValueError('Unexpected E source')
        frames, held, _ = audit.decode(path, pairs, 1 if key == 'A' else 2)
        delta = np.abs(np.diff(frames, axis=0))
        peaks = (np.argsort(-delta.mean((1, 2)))[:3]+1).tolist()
        versions[key] = dict(**info, held=held, strongest_transitions=peaks,
                             cuts_ok=sorted(peaks[:2]) == audit.CUTS)
        for sid, boxes in BOXES.items():
            a, b = audit.SHOTS[sid][:2]
            for label, rect in {'full': (0, 0, 1024, 576), **boxes}.items():
                x, y, x1, y1 = [n//4 for n in rect]
                row = delta[a:b-1, y:y1, x:x1].mean((1, 2))
                series.setdefault((sid, label), {})[key] = row
        del frames, delta
    stats = {sid: {} for sid in BOXES}
    for (sid, label), rows in series.items():
        stats[sid][label] = compare_series(rows, audit.SHOTS[sid][0])
    return dict(versions=versions, same_aac=len({v['aac_sha256'] for v in versions.values()}) == 1,
                held_second_frames=pairs, held_boxes={s: audit.SHOTS[s][3] for s in pairs},
                boxes=BOXES, motion=stats)


def stereo(path):
    raw = sp.check_output([*audit.FF, '-i', path, '-map', '0:a:0', '-ar', '48000',
                           '-ac', '2', '-f', 'f32le', '-'])
    return np.frombuffer(raw, '<f4').reshape(-1, 2)


def check_comparison(path, w, h, edit):
    total=sum(stop-start for start,stop in edit)
    reel.check(path, w, h, total)
    sp.run([*audit.FF, '-i', path, '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'], check=True)
    source, actual = stereo(reel.E), stereo(path)
    if len(source) < 248*2000 or len(actual) < total*2000:
        raise ValueError('Incomplete decoded audio')
    segments, pos = [], 0
    for start, stop in edit:
        ref = source[start*2000:stop*2000]
        got = actual[pos:pos+len(ref)]
        r = [audit.correlation(ref[:, i], got[:, i]) for i in range(2)]
        segments.append(dict(source_frames=[start, stop], output_start=pos//2000, stereo_r=r))
        pos += len(ref)
    with path.open('rb') as src:
        sha = hashlib.file_digest(src, 'sha256').hexdigest()
    return dict(sha256=sha, frames=total, decoded=True, segments=segments,
                audio_ok=all(r is not None and r > .99 for s in segments for r in s['stereo_r']))


def main():
    result = motion({'A': audit.FILES['A'], 'E': reel.E, 'F': reel.F})
    result['comparison'] = check_comparison(reel.OUTPUT,1920,960,[(0, 248),(0, 33),(177, 248)])
    result['mosaic'] = check_comparison(ROOT/'exports/models.mp4',1624,1072,[(0,54),(177,248)])
    result['method'] = (
        '零基帧号，右端不含。区域按 1024×576 坐标。各镜独立将 Y 面积均值缩至 256×144，'
        '逐对取帧差绝对均值，记录后一帧。以皮尔逊相关核对 F 相对 A 和 E 的变化时序。'
        '±3 帧搜索中正值表示 F 较晚。参考变化大于 1 而 F 小于 0.1 或参考小于 0.3 而 F 大于 1 的帧列供复看。'
        '摄影表停留另在各版原始尺寸上取同源帧对。口部区域含邻近皮肤，时序相关不证明音节准确。'
        '正片比较 AAC 的 ADTS 散列。对照片按每帧 2000 个采样点分段与 E 逐声道比较。')
    result['technical_ok'] = (result['same_aac'] and result['comparison']['audio_ok'] and result['mosaic']['audio_ok']
                              and all(v['cuts_ok'] for v in result['versions'].values()))
    target = ROOT/'results/check.json'
    with target.open('x', encoding='utf8') as report:
        json.dump(result, report, ensure_ascii=False, indent=2, allow_nan=False)
        report.write('\n')
    print('AAC', result['same_aac'], 'cuts', result['versions']['F']['strongest_transitions'],
          'compare', [s['stereo_r'] for s in result['comparison']['segments']])
    for sid, rows in result['motion'].items():
        print(sid, 'r(A,E)', {k: (v['vs_A']['r'], v['vs_E']['r']) for k, v in rows.items()})
    if not result['technical_ok']:
        raise SystemExit('Check failed. See results/check.json')


if __name__ == '__main__':
    main()
