"""Conform the chosen dry takes, automate perspective and write a 48k stereo master."""
from pathlib import Path
import json
import numpy as np
from scipy import signal,ndimage
import soundfile as sf
import pyloudnorm as pyln

ROOT=Path(__file__).resolve().parents[2]
A=ROOT/'inputs'
SR=48000
N=SR*32
meter=pyln.Meter(SR,block_size=.28)
def db(x):return 10.**(x/20)
def wav(path):
    x,s=sf.read(A/path,dtype='float64')
    assert s==SR
    return x
def lev(x):
    return meter.integrated_loudness(x.copy())
rows=json.loads((A/'dialogue/timing.json').read_text(encoding='utf8'))['lines']
dry=np.zeros(N)
voice=np.zeros((N,2))
gainfollow=np.zeros(N)
ledger=[]
for r in rows:
    v=wav(r['path'].removeprefix('inputs/'))
    assert v.ndim==1
    a=round(r['start']*SR)
    cut=slice(a,a+len(v))
    assert not np.any(dry[cut])
    dry[cut]=v
    id=r['id']
    flying=id in ['v3','v4','v5']
    pan=.09 if id.startswith('d') else -.10
    power={'d1':-17.7,'d2':-17.4,'v1':-17.5,'d3':-20,'v2':-17.8,
           'd4':-16.8,'v3':-17.3,'v4':-18.5,'v5':-17.3,'d5':-16.5}[id]
    v=signal.sosfilt(signal.butter(2,75,fs=SR,btype='highpass',output='sos'),v)
    v*=min(db(power-lev(v)),.87/max(abs(v)))
    if flying:
        k=np.linspace(-1,1,len(v))
        pan=.37*np.tanh(1.6*k) if id!='v5' else -.13+.14*k
        v*=db(0.45-2.3*k*k if id!='v5' else 1.1*k)
    voice[cut,0]+=v*np.sqrt((1-pan)/2)
    voice[cut,1]+=v*np.sqrt((1+pan)/2)
    gainfollow[max(0,a-4400):min(a+len(v)+8600,N)]=1
    ledger.append([id,int(a),len(v),round(lev(v),2)])
sf.write(A/'dialogue/dry.wav',dry,SR,subtype='PCM_16')
room=voice.copy()
for ch,t,wet in [(0,.027,-25),(1,.034,-24),(0,.067,-29),(1,.088,-31),(0,.139,-35),(1,.162,-36)]:
    lag=int(t*SR)
    room[lag:,ch]+=voice[:-lag,1-ch]*db(wet)
music=wav('score/music.wav')
foley=wav('score/foley.wav')
assert music.shape==foley.shape==room.shape
duck=ndimage.gaussian_filter1d(gainfollow[::48],55)
duck=np.repeat(duck,48)[:,None]
score=music*db(-2.6-3.1*duck)
fx=foley*db(-.65-1.65*duck)
out=room+score+fx
out*=db(-16.25-lev(out))
out=out/np.power(1+(out/.89)**10,.1)
sf.write(A/'mix.wav',out,SR,subtype='PCM_16')
report={'samples':N,'levels_LUFS':{k:round(lev(x),2) for k,x in zip(['voice','music','foley','master'],[room,score,fx,out])},
        'peak':round(float(20*np.log10(abs(out).max())),2),'takes_id_sample0_count_lufs':ledger}
(ROOT/'results/mix.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print(report)
