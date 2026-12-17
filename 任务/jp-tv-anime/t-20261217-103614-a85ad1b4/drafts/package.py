"""Build a standalone player, dry listening reels, and constant-gain level records."""
from pathlib import Path
from io import BytesIO
import json, hashlib, base64, math, sys, subprocess
import soundfile as sf
import numpy as np
import pyloudnorm as pyln
from scipy.signal import resample_poly
from listen_check import ROOT, SCRIPT, EMOTIONS, MODELS, sha, read

SR=48000
DEST=ROOT/'exports'
METER=pyln.Meter(SR)
NAMES=['VoxCPM2','IndexTTS 2.5','CosyVoice 3']
MUSIC=ROOT.parent/'t-20261217-043606-a0316586/drafts'
sys.path.insert(0,str(MUSIC))
from seaside import coast

def encode(x):
    buf=BytesIO()
    sf.write(buf,x,SR,format='WAV',subtype='PCM_16')
    return 'data:audio/wav;base64,'+base64.b64encode(buf.getvalue()).decode('ascii')

def clip(x):
    peaks=[np.max(np.abs(y)) for y in np.array_split(x,45)]
    heights=np.rint(1+15*np.sqrt(np.asarray(peaks)/max(peaks))).astype(int).tolist()
    return dict(url=encode(x),peaks=heights,duration=len(x)/SR)

def bed(seconds):
    x=coast(np.arange(int(SR*(seconds+1)))/SR,seconds*.78)
    x=x*10**((-39-METER.integrated_loudness(x))/20)
    x[:SR//5]*=np.linspace(0,1,SR//5)[:,None]
    return x

def trim(x):
    # Keep breath and phrase-end decay. Only trim excess dead time for comparison.
    pos=np.flatnonzero(abs(x)>=.0025*max(abs(x)))
    first=max(0,int(pos[0]) - round(.095*SR))
    last=min(len(x),int(pos[-1])+round(.13*SR))
    return x[first:last],first,last

def save(name,x):
    assert np.max(np.abs(x))<1
    sf.write(DEST/name,x,SR,subtype='PCM_16')

def main():
    DEST.mkdir(exist_ok=True)
    data=dict(names=NAMES,moods=[e['label'] for e in SCRIPT['emotions']],clips={})
    receipt=json.loads((ROOT/'results/index25.json').read_text(encoding='utf8'))
    prior=ROOT.parent/'t-20261217-051727-bdc02b02/inputs/audio/soft/LICENSE-IndexTTS2.txt'
    data['licenses']='\n\n'.join([receipt['license_zh'],receipt['license_model'],
                                  '参考声源原许可',prior.read_text(encoding='utf-8-sig')])
    src={'ref':ROOT/'inputs/reference.wav'}
    for m,model in enumerate(MODELS):
        for i,key in enumerate(EMOTIONS):
            src[str(m)+str(i)]=ROOT/'originals'/model/(key+'.wav')
    check=json.loads((ROOT/'results/check.json').read_text(encoding='utf8'))
    hashes={check['reference']['file']:check['reference']['sha256']}
    for entry in check['models'].values():
        for item in entry['clips'].values():
            hashes[item['file']]=item['sha256']
    assert len(hashes)==len(src)==16
    tracks={}
    levels={}
    target=-21.0
    for k,p in src.items():
        assert sha(p)==hashes[p.relative_to(ROOT).as_posix()]
        a=read(p,SR)
        x,s,e=trim(a) if k!='ref' else (a,0,len(a))
        loudness=METER.integrated_loudness(x)
        peak=20*np.log10(np.max(abs(resample_poly(x,4,1))))
        target=min(target,float(loudness-peak-1.5))
        levels[k]=dict(file=p.relative_to(ROOT).as_posix(),window_48k=[s,e],input_lufs=round(float(loudness),3))
        tracks[k]=(x,loudness)
    target=math.floor(target*10)/10
    for k,(x,loudness) in tracks.items():
        y=x*10**((target-loudness)/20)
        assert np.all(np.isfinite(y)) and np.max(abs(y))<1
        data['clips'][k]=clip(y)
        tracks[k]=y
        levels[k]['gain_db']=round(float(target-loudness),3)
        levels[k]['output_lufs']=round(float(METER.integrated_loudness(y)),3)
    ambience=bed(max(map(len,tracks.values()))/SR)
    data['bed']=encode(ambience)
    intro=[np.zeros(int(.15*SR)),tracks['ref']]
    cue=[dict(id='ref',seconds=.15)]
    reel=intro.copy()
    gap=np.zeros(round(.54*SR))
    silence=np.zeros(round(1.25*SR))
    for i,e in enumerate(EMOTIONS):
        by_mood=[np.zeros(round(.12*SR))]
        reel.append(silence)
        for m in range(3):
            if m:
                by_mood.append(gap)
                reel.append(gap)
            k=str(m)+str(i)
            cue.append(dict(id=k,model=MODELS[m],mood=data['moods'][i],
                            seconds=round(sum(map(len,reel))/SR,3)))
            reel.append(tracks[k])
            by_mood.append(tracks[k])
        by_mood.append(np.zeros(round(SR*.18)))
        save(e+'.wav',np.concatenate(by_mood))
    reel.append(np.zeros(round(SR*.25)))
    whole=np.concatenate(reel)
    # No additional dynamic compression, only 192 kbit/s MP3 for the portable copy.
    subprocess.run(['ffmpeg','-y','-v','error','-f','f32le','-ac','1','-ar',str(SR),
                    '-i','-','-metadata','title=风从海上来 · 角色试音','-c:a','libmp3lame',
                    '-b:a','192k',DEST/'comparison.mp3'],input=whole.astype('<f4').tobytes(),check=True)
    markup=(ROOT/'drafts/audition.html').read_text(encoding='utf8')
    assert markup.count('/*AUDIO_DATA*/null')==1
    page=markup.replace('/*AUDIO_DATA*/null',json.dumps(data,ensure_ascii=False,separators=(',',':')))
    (DEST/'listen.html').write_text(page,encoding='utf8')
    meta=dict(order=NAMES,rate=SR,matched_lufs=target,clips=levels,chapter_seconds=cue,
              seconds=round(len(whole)/SR,3),file_hashes={p.name:sha(p) for p in sorted(DEST.iterdir()) if p.is_file()})
    (ROOT/'results/reel.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(target,meta['seconds'],[c['seconds'] for c in cue])
if __name__=='__main__':
    main()
