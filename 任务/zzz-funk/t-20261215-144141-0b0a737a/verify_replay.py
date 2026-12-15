"""Recheck the archived 31.15 s edit against the new offline assembly."""
from pathlib import Path
import csv
import json
import subprocess

import numpy as np


HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1] / 'storyboard-video' / 't-20261215-125232-d97945df'
VERSION = HERE/'drafts/v001'


def read_csv(file):
    with file.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))[1:]


def luma(file):
    raw = subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', file, '-an',
        '-vf', 'scale=192:108:flags=area,format=gray', '-f', 'rawvideo', '-'])
    return np.frombuffer(raw, np.uint8).reshape(1869, 108, 192)[:, 13:95, :].astype('int16')


def main():
    old = read_csv(ORIGINAL/'results/逐帧来源.csv')
    new = read_csv(VERSION/'frames.csv')
    if len(old) != len(new) or len(old) != 1869:
        raise ValueError("总帧数不符")
    for n, (a, b) in enumerate(zip(old, new)):
        if 316 <= n < 422 and a[3] == '余晖天空.png':
            a[3] = '飞鸟-旧版合成.mkv'
        if a != b:
            raise ValueError(f"来源错位 {n} {a} {b}")
    a = luma(ORIGINAL/'exports/挽昼-逆光-高燃反差版.mp4')
    b = luma(VERSION/'preview.mp4')
    distance = np.abs(a-b).mean(axis=(1, 2))
    change = np.abs(np.diff(b, axis=0)).mean(axis=(1, 2))
    edit = json.loads((VERSION/'edit.json').read_text(encoding='utf8'))
    landmarks = []
    for beat in edit['beats']:
        n = beat['frame']
        peak = n - 3 + int(change[n-4:n+3].argmax())
        landmarks.append(dict(**beat, peak_frame=peak, delta=peak-n))
    data = dict(frames=len(old), original_source_frames=1763, composite_frames=106,
                matched_ledger_rows=len(new), median_luma_mae=round(float(np.median(distance)), 3),
                landmarks=landmarks, luma_mae_by_shot=[])
    cut = json.loads((VERSION/'cut.json').read_text(encoding='utf8'))
    for s in cut['shots']:
        d = distance[s['start']:s['end']]
        data['luma_mae_by_shot'].append(dict(id=s['id'], title=s['title'],
                                          mean=round(float(d.mean()), 3), max=round(float(d.max()), 3)))
    (HERE/'results/replay.json').write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print('matched', len(new), 'median luma MAE', data['median_luma_mae'], 'deltas', [p['delta'] for p in landmarks])
    print('largest mean differences', sorted(data['luma_mae_by_shot'], key=lambda s:s['mean'])[-4:])


if __name__ == '__main__':
    main()
