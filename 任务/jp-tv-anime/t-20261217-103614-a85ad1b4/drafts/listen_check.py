"""Local QA only, no changes to any audio. Run in AnimeVoiceLocal/QA/.venv."""
from pathlib import Path
import os, sys, json, hashlib, math, re
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
import pyloudnorm as pyln
import sherpa_onnx as so

ROOT=Path(__file__).resolve().parents[1]
QA=Path(os.environ.get('ANIME_VOICE_QA','E:/AI/AnimeVoiceLocal/QA'))
VOICE=QA/'3dspeaker_speech_eres2netv2_sv_zh-cn_16k-common.onnx'
SENSE=QA/'sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09'
MODELS=('voxcpm2','index25','cosy3')
SCRIPT=json.loads((ROOT/'inputs/lines.json').read_text(encoding='utf8'))
EMOTIONS=[e['id'] for e in SCRIPT['emotions']]
def sha(p):
    with open(p,'rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()

def read(p,sr):
    wave,rate=sf.read(p,dtype='float64',always_2d=True)
    x=wave.mean(1)
    assert len(x)>rate and np.isfinite(x).all() and np.max(abs(x))>1e-4, p
    z=math.gcd(sr,rate)
    return resample_poly(x,sr//z,rate//z) if rate!=sr else x

def setup():
    assert sha(VOICE)=='eda0bf86422a9725a3523d5a1d3d75dedf340664e0ba65cfc1c7b2a78b6cf0b5'
    cfg=so.SpeakerEmbeddingExtractorConfig(model=str(VOICE),num_threads=2,debug=False,provider='cpu')
    assert cfg.validate()
    sv=so.SpeakerEmbeddingExtractor(cfg)
    asr=so.OfflineRecognizer.from_sense_voice(model=str(SENSE/'model.int8.onnx'),
         tokens=str(SENSE/'tokens.txt'), language='zh',use_itn=True,debug=False,provider='cpu',num_threads=2)
    return sv,asr

def check(p,sv,asr):
    mono=read(p,16000)
    st=sv.create_stream()
    st.accept_waveform(16000,mono.astype(np.float32))
    st.input_finished()
    assert sv.is_ready(st)
    v=np.asarray(sv.compute(st))
    v=v/np.linalg.norm(v)
    a=asr.create_stream()
    # Padding is only for ASR. It keeps early consonants away from the detector boundary.
    a.accept_waveform(16000,np.pad(mono.astype(np.float32),3200))
    asr.decode_stream(a)
    text=a.result.text.strip()
    real,fs=sf.read(p)
    peak=float(np.max(abs(real)))
    rms=np.sqrt(np.mean(real**2))
    lufs=float(pyln.Meter(fs).integrated_loudness(real))
    active=np.flatnonzero(abs(mono)>abs(mono).max()*.012)
    return v,dict(file=p.relative_to(ROOT).as_posix(),sha256=sha(p),hz=fs,
            seconds=round(len(real)/fs,3), speech_window_s=[round(float(active[0]/16000),3),round(float(active[-1]/16000),3)],
            peak_dbfs=round(float(20*np.log10(peak)),2),rms_dbfs=round(float(20*np.log10(rms)),2),
            saturated_samples=int(np.sum(abs(real)>=.9999)),lufs=round(lufs,2),asr=text,
            matched_text=re.sub(r"[^一-龥]","",text)==re.sub(r"[^一-龥]","",SCRIPT["text"]))

def cosine(v,u):
    return round(float(np.dot(v,u)),4)

def main():
    sv,asr=setup()
    ref,r=check(ROOT/'inputs/reference.wav',sv,asr)
    assert r['sha256']==json.loads((ROOT/'inputs/reference.json').read_text())['sha256']
    print('ref',r['asr'],r['seconds'],r['lufs'],flush=True)
    info=dict(extractor=VOICE.name,extractor_sha256=sha(VOICE),sherpa=so.__version__,asr=SENSE.name,
              reference=r,method="Cosine similarity of one whole-take embedding. Only for within-test comparison. ASR is diagnostic.",
              models={})
    for model in MODELS:
        folder=ROOT/'originals'/model
        if '--partial' in sys.argv and not all((folder/(e+'.wav')).exists() for e in EMOTIONS):
            continue
        items={}
        vectors=[]
        for name in EMOTIONS:
            x,m=check(folder/(name+'.wav'),sv,asr)
            score=cosine(x,ref)
            m['vs_reference']=score
            items[name]=m
            vectors.append(x)
            print(model,name,m['seconds'],m['asr'],score,m['peak_dbfs'],m['lufs'],m['saturated_samples'],flush=True)
        pairs=[cosine(y,x) for i,x in enumerate(vectors) for y in vectors[:i]]
        metrics=dict(avg_to_reference=round(float(np.mean([k['vs_reference'] for k in items.values()])),4),
                     avg_across_emotions=round(float(np.mean(pairs)),4),
                     min_across_emotions=min(pairs),within_matrix=[[cosine(y,x) for y in vectors] for x in vectors])
        info['models'][model]=dict(metrics=metrics,clips=items)
        print(model,metrics['avg_to_reference'],metrics['avg_across_emotions'])
    if '--partial' not in sys.argv:
        (ROOT/'results/check.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n',encoding='utf8')

if __name__=='__main__':
    main()
