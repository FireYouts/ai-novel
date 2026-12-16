"""Cross-check decoded exports against the edit list, comparison halves and source audio."""
from collections import defaultdict
import csv
import sys
import hashlib
import json
from pathlib import Path
import subprocess

import av
import numpy as np
from scipy.signal import correlate
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIRST = '--first' in sys.argv
V = HERE/('drafts/v001' if FIRST else 'drafts/v002')
OUT = HERE/'exports'
from compare22 import NEW as MASTER, OLD, OUT as STACK
sys.path.insert(0,str(ROOT))
from tools import funk_media
ACTIVE = (0, 119, 1920, 842)
N = 1869


def luma(frame):
    y = frame.planes[0]
    return np.frombuffer(y, np.uint8).reshape(-1, y.line_size)[:frame.height, :frame.width]


def grid(y, rect):
    x0, y0, w, h = rect
    rows = y0 + ((np.arange(56) + .5) * h / 56).astype(int)
    cols = x0 + ((np.arange(128) + .5) * w / 128).astype(int)
    return y[np.ix_(rows, cols)].astype('float32')


def read_samples():
    needs = defaultdict(lambda: defaultdict(list))
    plan = json.loads((V / 'cut.json').read_text('utf8'))
    with (V / 'frames.csv').open(encoding='utf-8-sig',newline='') as source:
        indices = [int(row['源帧']) for row in csv.DictReader(source)]
    assert len(indices) == N
    for shot in plan['shots']:
        for i in range(shot['start'], shot['end']):
            idx = indices[i]
            rect = ACTIVE if shot['src']!='v1' else shot['rect']
            needs[(shot['path'],shot['source_fps'])][idx].append((i,rect))
    result = {}
    for (path, fps), lookup in needs.items():
        with av.open(str(ROOT / path)) as f:
            f.streams.video[0].thread_type = 'AUTO'
            f.seek(int(max(0, min(lookup)-1) * 1e6 / fps))
            for frame in f.decode(video=0):
                j = round(frame.time * fps)
                if j > max(lookup):
                    break
                for i, rect in lookup.get(j, ()):
                    result[i] = grid(luma(frame), rect)
    assert len(result) == N
    return result


def audit_picture():
    target = read_samples()
    stats = defaultdict(list)
    with av.open(str(MASTER)) as a, av.open(str(OLD)) as b, av.open(str(STACK)) as c:
        for i, (new,old,pair) in enumerate(zip(a.decode(video=0), b.decode(video=0), c.decode(video=0), strict=True)):
            assert all(abs(x.time * 60 - i) < .01 for x in (new,old,pair))
            y = luma(new)
            stats['matte_luma_delta'].append(max(abs(y[:115:4,::8].mean()-16),abs(y[-115::4,::8].mean()-16)))
            new_grid, old_grid = grid(y,ACTIVE), grid(luma(old),ACTIVE)
            for k, m, y0 in [('top_old',old_grid,4),('bottom_new',new_grid,544)]:
                stats[k].append(abs(grid(luma(pair),(354,y0,1210,532))-m).mean())
            if i < 1837:
                keep = slice(48,None) if i >= 1714 else slice(None)
                delta = new_grid[:,keep]-target[i][:,keep]
                stats['source'].append(abs(delta).mean())
            stats['active_y'].append(new_grid.mean())
    assert i + 1 == N
    return {k:{'n':len(v),'mean':round(float(np.mean(v)),3),'max':round(float(max(v)),3),
               'max_frame':int(np.argmax(v))} for k,v in stats.items()}


def audit_audio():
    def stream(video, args):
        return subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',video,'-vn',*args,'-'])
    def digest(video):
        return hashlib.sha256(stream(video,['-c:a','copy','-f','adts'])).hexdigest()
    def read(name):
        data,rate = sf.read(OUT/f'逆光V2.2-{name}.flac')
        assert rate == 48000 and data.shape == (800*N,2)
        return data
    mix = read('混音')
    residual = float(abs(mix-read('配乐')-read('音效')).max())
    assert residual <= 2**-22
    assert digest(MASTER) == digest(STACK)
    aac = np.frombuffer(stream(MASTER,['-ac','2','-f','f32le']),'<f4').reshape(-1,2)[:len(mix)]
    mono = aac.mean(axis=1)
    ref = mix.mean(axis=1)
    def lag(section):
        return int(correlate(mono[section],ref[section],method='fft').argmax())+1-len(ref[section])
    trials={}
    for test in (HERE/'drafts/v001/pilot').glob('*/preview.mp4'):
        key=test.parent.name.rsplit('-',1)[0]
        code=digest(test)
        assert trials.setdefault(key,code)==code
    assert len(trials)==4
    if not FIRST:
        assert digest(OUT/'挽昼-逆光-V2.2.mp4') == digest(MASTER)
    return {'pilot_aac_hash': trials,'flac_sample_pairs' :len(mix),'peak_stem_residual':residual,'aac_adts_sha256_both':digest(MASTER),
            'aac_offset_samples_first_last_10s':[lag(slice(0,480000)),lag(slice(-480000,None))]}


if __name__ == '__main__':
    qc = funk_media.inspect(STACK,width=1920,height=1080,fps=60,frames=N)
    assert not qc['errors'],qc
    qc['sha256']=hashlib.sha256(STACK.read_bytes()).hexdigest()
    doc = {'picture':audit_picture(),'audio':audit_audio(),'comparison':qc}
    report = json.dumps(doc, indent=2, ensure_ascii=False)
    (HERE/'results'/('交叉核验.json' if FIRST else '定剪交叉核验.json')).write_text(report+'\n',encoding='utf8')
    print(report)
