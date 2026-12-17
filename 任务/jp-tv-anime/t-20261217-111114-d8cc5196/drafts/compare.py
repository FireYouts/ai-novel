"""Pass the external mono excerpt followed by selected take stems to export."""
import sys
from pathlib import Path
import json
import numpy as np
import soundfile as sf
import pyloudnorm as pyln
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 't-20261217-103614-a85ad1b4/drafts'))
import listen_check as qc

TEXT = "天气真好啊，咱们一起去打牌吧。"
ORDER = sys.argv[2:]
RATE = 48000
SOURCE = '21f88f3a411cfbef2075ef49c0a87d097b94f1d206bef426ad85cc7e1650a2ee'

def main(excerpt):
    assert qc.sha(excerpt) == SOURCE
    qc.SCRIPT['text'] = TEXT
    sv, asr = qc.setup()
    qc.ROOT = excerpt.parent
    v, _ = qc.check(excerpt, sv, asr)
    qc.ROOT = ROOT
    meter = pyln.Meter(RATE)
    report = dict(text=TEXT, reference_sha256=SOURCE, window_s=[1.66,6.12],
                  external_sha256='8e542704498a346c32f7497266434f5238ddee10f23af918d652ed41244590ec',
                  mono='left', speaker_model=qc.VOICE.name, order=ORDER, takes={})
    tracks = {}
    target = -20.0
    for f in sorted((ROOT/'originals').glob('*.wav')) + sorted((ROOT/'revisions/v2').glob('*.wav')):
        engine = f.stem
        u, info = qc.check(f, sv, asr)
        info['vs_reference'] = qc.cosine(v, u)
        info['control'] = {'Index25':'01_surprise','Cosy3':'01_surprise'}.get(
            engine, 'zero_shot' if engine.startswith('c') else 'continuation')
        report['takes'][engine] = info
        print(engine, info['seconds'], info['asr'], info['vs_reference'], 'clipped', info['saturated_samples'],flush=True)
        if engine not in ORDER: continue
        # Only remove isolated pre-roll before the first syllable. Keep internal breaths.
        start = {'v1':.63, 'v2':.72, 'c3':.57}.get(engine,0)
        info['skip_preroll_s'] = start
        x = qc.read(f, RATE)[round(RATE*start):]
        pos = np.flatnonzero(np.abs(x) > .002 * np.max(np.abs(x)))
        x = x[max(0,pos[0]-round(.12*RATE)):pos[-1]+round(.2*RATE)]
        level = float(meter.integrated_loudness(x))
        peak = 20*np.log10(np.max(np.abs(resample_poly(x, 4, 1))))
        target = min(target, level-peak-1.5)
        tracks[engine] = (x,level)
    if not ORDER: return
    out = ROOT / 'exports'
    out.mkdir(exist_ok=True)
    full = []
    target = float(np.floor(10*target)/10)
    report['target_lufs'] = target
    for engine in ORDER:
        x,level = tracks[engine]
        info = report['takes'][engine]
        info['gain_db'] = round(target-level, 3)
        y = x * 10**((target-level)/20)
        y = np.pad(y, (round(.045*RATE), round(.075*RATE)))
        assert np.max(np.abs(y)) < 1 and np.isfinite(y).all()
        sf.write(out / (engine + '.wav'), y, RATE, subtype='PCM_16')
        if full:
            full.append(np.zeros(round(.43*RATE)))
        info['start_s'] = round(sum(map(len,full))/RATE, 3)
        full.append(y)
    sf.write(out / 'compare.wav', np.concatenate(full), RATE, subtype='PCM_16')
    report['exports'] = {p.name: qc.sha(p) for p in sorted(out.glob('*.wav'))}
    (ROOT / 'results/check.json').write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')

if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
