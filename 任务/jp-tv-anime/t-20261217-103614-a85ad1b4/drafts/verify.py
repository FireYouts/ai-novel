"""Verify each exported audition against the generator's receipt and the independent QA pass."""
from pathlib import Path
import json, hashlib, re
import soundfile as sf

root=Path(__file__).resolve().parents[1]
def read(f):
    return json.loads((root/f).read_text(encoding='utf8'))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def chars(s):
    return re.sub('[^一-龥]', '', s)

def main():
    lines=read('inputs/lines.json')
    moods=[t['id'] for t in lines['emotions']]
    ref=sha(root/'inputs/reference.wav')
    assert read('inputs/reference.json')['sha256']==ref
    checks=read('results/check.json')
    reel=read('results/reel.json')
    used=set()
    assert len(set(moods))==5 and len(reel['chapter_seconds'])==16
    for name in ('voxcpm2','index25','cosy3'):
        r=read('results/'+name+'.json')
        assert r['reference_sha256']==ref
        takes=r['samples'] if name=='index25' else r['takes']
        assert [x['id'] for x in takes]==moods
        for x in takes:
            p=root/'originals'/name/(x['id']+'.wav')
            a=checks['models'][name]['clips'][x['id']]
            assert p==root/x['file'] and p==root/a['file']
            assert chars(x.get('spoken',x.get('spoken_text','')))==chars(lines['text'])
            digest=sha(p)
            assert digest==x['sha256']==a['sha256'] and digest not in used
            used.add(digest)
            info=sf.info(p)
            assert info.channels==1 and info.samplerate==x['sample_rate']
            assert abs(info.duration-a['seconds'])<.002
    assert len(used)==15
    assert {k['file'] for k in reel['clips'].values()}=={p.relative_to(root).as_posix() for p in (root/'originals').glob('*/*.wav')}|{'inputs/reference.wav'}
    for k in reel['clips'].values():
        assert abs(k['output_lufs']-reel['matched_lufs'])<.02
    for f,d in reel['file_hashes'].items():
        assert d==sha(root/'exports'/f)
    for i,emo in enumerate(moods):
        rows=reel['chapter_seconds'][1+3*i:4+3*i]
        assert [z['model'] for z in rows]==['voxcpm2','index25','cosy3']
        f=sf.info(root/'exports'/(emo+'.wav'))
        assert f.samplerate==48000 and f.channels==1
        duration=sum((reel['clips'][str(m)+str(i)]['window_48k'][1]-reel['clips'][str(m)+str(i)]['window_48k'][0])/48000 for m in range(3))
        assert abs(f.duration-duration-1.38)<.001
    assert abs(sf.info(root/'exports/comparison.mp3').duration-reel['seconds'])<.06
    for md in root.rglob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)',md.read_text(encoding='utf8')):
            if not link.startswith('https://'):
                assert (md.parent/link.split('#')[0]).exists(), (str(md),link)
    print('Verified 15 distinct takes, same source, same script characters, native audio, matched levels, timings and links.')

if __name__=='__main__':
    main()
