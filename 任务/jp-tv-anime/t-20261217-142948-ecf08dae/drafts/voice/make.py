"""Reproduce chosen dialogue from the user's local clip. Reference audio stays outside the repo.
1. py -3 -B make.py reference --input <file.mp4>
2. py -3 -B make.py synth  (requires VoxCPM2 local GPU and no competing inference)
3. py -3 -B make.py select  (publish to a new --out directory for a retake)
"""
from pathlib import Path
import argparse, hashlib, json, os, random, subprocess, sys
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, butter, sosfilt, fftconvolve

TASK = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(TASK.parents[2]/'tools'))
import tv_anime_voxcpm as vox
CACHE=Path('E:/AI/AnimeVoiceLocal/QA')/TASK.name
SR=48000
# source file, crop, extension, in, label, reference speaker, read text, seed
CHOICES={
 'd1':('r1/d1',.346,.940,1.,2.2,'薇斯纳。','d','薇斯纳。',1071),
 'd2':('r1/d2',1.092,4.122,1.,3.2,'茶还要泡两分钟。能不能老老实实坐一会儿？','d','茶还要泡两分钟，能不能老老实实坐一会儿？',1071),
 'v1':('r2/ve1',.122,1.28,1.,6.70,'坐在这张凳子上？','vl','坐在这张凳子上？',1536),
 'd3':('r1/d3',.986,1.357,1.,8.1,'嗯。','d','嗯。',1071),
 'v2':('r2/ve2',.307,1.415,1.,8.55,'屁股不离开就行？','vl','屁股不离开就行？',1536),
 'd4':('r2/dd4',.015,.600,1.,11.,'……等一下。','dl','等一下。',1071),
 'v3':('r2/pr5',.338,1.214,1.4,14.,'亲——爱——','vh','亲～爱～的～',990),
 'v4':('r2/de3',.79,1.230,1.82,20.15,'的——','vh','亲爱的——！',1071),
 'v5':('r2/da1',.38,1.245,2.1965,26.85,'达——妮——','vh','达——妮——',1071),
 'd5':('r1/dc5',.906,1.345,1.,30.65,'卡。','d','卡！',122),
}
REFS={
 'd':([(51.78,54.10)],'怎么会呢？我相信你能躲开。'),
 'dl':([(51.78,54.10),(61.38,62.44)],'怎么会呢？我相信你能躲开。到此为止了。'),
 'vl':([(138.86,141.385),(141.74,142.77)],'能从维修厂偷零件组装出这家伙，倒也有点本事。'),
 'vh':([(88.33,91.15)],'怎么说扔就扔啊？你还有基本的良心吗？'),
}


def reference(src):
    os.environ["HF_HUB_OFFLINE"]="1"
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    CACHE.mkdir(parents=True,exist_ok=True)
    subprocess.run(['ffmpeg','-nostdin','-v','error','-n','-i',str(src),'-ac','2','-ar','44100',str(CACHE/'full.wav')],check=True)
    torch.set_num_threads(6)
    torch.manual_seed(2026)
    random.seed(1)
    model=get_model("htdemucs")
    wav,sr=sf.read(CACHE/'full.wav',dtype='float32')
    assert sr==44100
    s=np.zeros(wav.shape[0],dtype=np.float32)
    for a,b in [(46,63),(82,93),(138,152),(4,9)]:
        x=torch.from_numpy(wav[sr*a:sr*b].T)
        ref=x.mean(0)
        y=(x-ref.mean())/ref.std()
        with torch.no_grad():
            z=apply_model(model,y.unsqueeze(0),device='cpu',shifts=1,overlap=.25,progress=False)[0]
        voice=z[model.sources.index("vocals")].mean(0).cpu().numpy()*float(ref.std())
        s[sr*a:sr*b]=voice
    sf.write(CACHE/'common.wav',s,sr,'PCM_16')
    data,sr=sf.read(CACHE/'common.wav')
    for k,(pieces,_) in REFS.items():
        cat=[]
        for begin,end in pieces:
            y=resample_poly(data[round(sr*begin):round(sr*end)],160,147)
            r=np.linspace(0,1,700)
            y[:700]*=r
            y[-700:]*=r[::-1]
            cat+=[np.zeros(3000),y]
        wav=np.concatenate(cat)
        sf.write(CACHE/f'ref_{k}.wav',.90*wav/np.max(abs(wav)),SR,subtype='PCM_16')


def synth():
    # Single chosen variants, same continuation options as in the full auditions.
    for take,_,_,_,_,_,key,read,seed in CHOICES.values():
        dest=CACHE/(take+'.wav')
        if dest.exists():
            continue
        vox.run(prompt_wav=CACHE/f'ref_{key}.wav',prompt_text=REFS[key][1],out=dest,
                takes=[dict(text=read,seed=seed)],source="用户提供的《锚刃旋游》预告角色声样")


# Waveform-similarity overlap-add. Extend sustained calls without changing nominal pitch.
def stretch(x,rate,step=.012):
    w=int(step*48000)
    ov=int(.009*48000)
    sr=int(.0033*48000)
    target_len=round(len(x)*rate)
    out=np.zeros(target_len+2*w+ov)
    out[:w+ov]=x[:w+ov]
    gain=.5-.5*np.cos(np.linspace(0,np.pi,ov))
    off=w
    while off < target_len:
        center=round(off/rate)
        start=max(0,center-sr)
        end=min(len(x)-ov,center+sr)
        if end<=start: break
        ref=out[off:off+ov]
        part=x[start:end+ov]
        dot=np.correlate(part,ref,'valid')
        e=np.cumsum(np.r_[0,part**2])
        corr=2*dot/(e[ov:]-e[:-ov]+np.dot(ref,ref)+1e-9)
        pos=start+int(np.argmax(corr-.05*np.square((np.arange(len(corr))+start-center)/sr)))
        n=min(len(x)-pos-ov,w)
        out[off:off+ov]=ref*(1-gain)+x[pos:pos+ov]*gain
        out[off+ov:off+n+ov]=x[pos+ov:pos+n+ov]
        off+=w
    return out[:target_len]


def finish(x, name):
    x=sosfilt(butter(2,85,btype='highpass',output='sos',fs=SR),x)
    # Very gentle expansion only near pauses and outside clear consonants.
    envelope=np.sqrt(np.maximum(0.,fftconvolve(x*x,np.ones(960)/960,'same')))
    x*=.25+.75*np.clip((envelope-.002)/.010,0,1)
    if name=='d2':
        # The separated prompt left a faint hiss in the half-second pause.
        gap=np.array([2.22,2.28,2.645,2.699])-CHOICES[name][1]
        x*=np.interp(np.arange(len(x))/SR,gap,[1,.018,.018,1])
    # Keep voiced RMS near -18 dBFS. Leave at least 2.5 dB headroom.
    voiced=envelope>.022
    rms=np.sqrt(np.mean(x[voiced]**2))
    target=-18 if name not in ('v3','v4','v5') else -17.5
    x*=min(10**(target/20)/rms,.74/np.max(abs(x)))
    x[:336]*=np.linspace(0,1,336)
    last=384 if name=='v5' else 1200
    x[-last:]*=np.linspace(1,0,last)
    return x


def select(out):
    out.mkdir(parents=True,exist_ok=False)
    lines=[]
    for name,(take,a,b,ratio,start,label,key,read,seed) in CHOICES.items():
        src=CACHE/(take+'.wav')
        y,sr=sf.read(src)
        assert sr==SR and y.ndim==1 and len(y)>=round(b*sr)
        z=y[round(a*sr):round(b*sr)]
        if ratio!=1: z=stretch(z,ratio)
        z=finish(z,name)
        dest=out/(name+'.wav')
        sf.write(dest,z,sr,'PCM_16')
        details=vox.audio_info(dest)
        dur=details['seconds']
        end=round(start+dur,8)
        if lines: assert lines[-1]['end']<=start
        lines.append(dict(id=name,speaker='达妮卡' if name.startswith('d') else '薇斯纳',
                          text=label,path='inputs/dialogue/'+dest.name,start=start,end=end,duration=dur,
                          samples=details['samples'],sha256=details['sha256'],
                          voice=dict(engine='VoxCPM2',mode='continuation',seed=seed,prompt_key=key,
                                     read=read,crop=[a,b],stretch=ratio,
                                     take_sha256=hashlib.sha256(src.read_bytes()).hexdigest())))
        print(name,start,end)
    data=dict(sample_rate=SR,duration=32.0,lines=lines)
    (out/'timing.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage',choices=['reference','synth','select'])
    ap.add_argument('--input',type=Path)
    ap.add_argument('--out',type=Path,default=TASK/'inputs/dialogue')
    args=ap.parse_args()
    if args.stage=='reference':
        if not args.input: ap.error('reference requires --input')
        reference(args.input)
    elif args.stage=='synth':
        synth()
    else:
        select(args.out)
