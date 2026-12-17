"""Rebuild only the voice stem, using the identical V3.0 ambience and cues."""
from pathlib import Path
import numpy as np
import subprocess as sp
import sys
import json
from scipy.signal import butter, sosfilt
from scipy.io import wavfile
ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent/'t-20261217-043606-a0316586'
sys.path.insert(0,str(OLD/'drafts'))
import seaside
SR = 48000
N = 248*2000
def load(path):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(path),'-vn',
                                         '-ac','1','-ar','48000','-f','f32le','-']),'<f4').astype(float)

def gain(db):
    return 10**(db/20.)

def save(name,samples):
    if np.max(abs(samples))>=1: raise ValueError(f'peak in {name}')
    with (ROOT/'inputs/audio'/name).open('xb') as handle:
        wavfile.write(handle,SR,np.rint(samples*32767.).astype(np.int16))

def mix(label,cues):
    dry=np.zeros(N)
    marks=[]
    for path,part,at,db in cues:
        take=load(ROOT/'inputs/audio'/path)
        i,j=part
        segment=take[i*2000:j*2000].copy()
        fade=min(len(segment)//4,520)
        envelope=np.sin(np.linspace(0,np.pi/2,fade))**2
        segment[:fade]*=envelope
        segment[-fade:]*=envelope[::-1]
        # Line dynamics are retained. Only change the level of each phrase.
        segment *= gain(db)/np.max(abs(segment))
        a=2000*at
        dry[a:a+len(segment)] += segment
        marks.append(dict(file=path,source=part,at=at,samples=len(segment),peak=db))
    dry=sosfilt(butter(2,92,'highpass',fs=SR,output='sos'),dry)
    save(label+'-dialogue.wav',dry)
    sea=seaside.render(248,29/24.,208/24.,1)
    pos=np.arange(N)/2000
    vol=np.interp(pos,[0,46,62,156,186,248],[0.,0.,-4.,-4.,.5,.5])
    out=sea*gain(vol[:,None])
    air=load(OLD/'results/S02/v002/take.mp4')[36*2000:50*2000]
    air*=np.hanning(len(air))**.66
    air*=.082/max(abs(air))
    out[42*2000:56*2000]+=air[:,None]
    echo=sosfilt(butter(2,3800,'lowpass',fs=SR,output='sos'),dry)
    for ch,ms in [(0,28),(1,35)]:
        out[:,ch]+=dry*gain(1.6)
        out[ms*48:,ch]+=echo[:-ms*48]*gain(-20)
    out*=gain(1.)
    save(label+'-mix.wav',out)
    print(label, 'peak',20*np.log10(abs(out).max()),'RMS',10*np.log10((out*out).mean()))
    (ROOT/'inputs/audio'/(label+'.json')).write_text(json.dumps(marks,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':
    mix('gentle',[('soft/soft1.wav',(0,22),67,-7.6),('soft/soft2.wav',(0,48),104,-7.0)])
    mix('breath',[('lift/la4.wav',(0,24),66,-7.3),('soft/hush.wav',(0,23),103,-9.0),
                  ('soft/hush.wav',(23,42),135,-7.6)])
    mix('surprise',[('soft/smile.wav',(0,19),68,-6.8),('audition/confess-a.wav',(0,22),103,-8.4),
                    ('audition/confess-a.wav',(22,41),134,-7.0)])
