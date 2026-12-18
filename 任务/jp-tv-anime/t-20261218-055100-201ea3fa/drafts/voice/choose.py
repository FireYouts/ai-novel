"""复听后运行 py -3 choose.py 写入逐句干声与 timing.json。原始试读在本地 QA。"""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf
from make import TASK, CACHE, LINES, REFS, vox

SR = 48000
FILM_LENGTH = 30.0
# 逐条听审后的种子及裁点，单位为秒。
CHOICES = {
    'v1': (1536, .150, 2.340),
    'd1': (1071, .905, 2.880),
    'v2': (1071, .025, 1.015),
    'v3': (122, .170, .990),
    'd2': (122, .955, 1.530),
    'v4': (1071, .145, .585),
    'd3': (1071, 1.080, 1.930)
}


def regions(x, threshold=.018, gap=.055):
    block = 240  # 5 ms
    energy = np.sqrt(np.mean(np.square(x[:len(x)//block*block].reshape(-1,block)), axis=1))
    t = np.flatnonzero(energy >= threshold)
    if not len(t):
        return []
    return [[b[0].item()/200,(b[-1].item()+1)/200] for b in np.split(t, np.where(np.diff(t)>round(200*gap))[0]+1)]


def preview():
    for path in sorted(CACHE.glob('*/*.wav')):
        x, sr = sf.read(path)
        assert sr == SR
        print(path.stem, round(len(x)/sr,3), regions(x,threshold=.009,gap=.075))


def clean(x, key):
    # 保留气口与轻辅音，去掉低频隆隆声。只调电平，保留音高、句内气口和速度。
    x=sosfilt(butter(2,76,btype='highpass',fs=SR,output='sos'),x)
    env=np.sqrt(np.convolve(x*x,np.full(480,1/480),'same'))
    # 这两句的开头带有声样中的底噪。在安静处缓慢压低，不切掉弱读的末字。
    if key in ('d1','d3'):
        x*=.30+.70*np.clip((env-.003)/.008,0,1)
    if key=='d1':
        x*=np.interp(np.arange(len(x))/SR,[.70,.80,1.04,1.11],[1.,.115,.115,1.])
    rms=np.sqrt(np.mean(x[env>.022]**2))
    x*=min(10**(-18/20)/rms,.745/np.max(np.abs(x)))
    x[:240]*=np.linspace(0,1,240)
    x[-720:]*=np.linspace(1,0,720)
    return x


def choose(out):
    out.mkdir(parents=True,exist_ok=True)
    if (out/'timing.json').exists() or any((out/f'{k}.wav').exists() for k in LINES):
        raise FileExistsError('请使用 --out 指定一个新目录')
    lines=[]
    assert list(CHOICES)==list(LINES)
    for key, (start, text) in LINES.items():
        seed,a,b = CHOICES[key]
        role = 'vl' if key.startswith('v') else 'd'
        src=CACHE/role/f'{key}_{seed}.wav'
        meta=json.loads(src.with_suffix('.source.json').read_text(encoding='utf-8'))
        assert meta['output']['sha256']==vox.audio_info(src)['sha256']
        x,sr=sf.read(src)
        assert sr==SR and x.ndim==1 and 0<=a<b<=len(x)/sr
        data=clean(x[round(a*SR):round(b*SR)],key)
        dest=out/f'{key}.wav'
        sf.write(dest,data,SR,subtype='PCM_16')
        info=vox.audio_info(dest)
        start=round(start,5)
        end=round(start+info['seconds'],5)
        assert (not lines or lines[-1]['end']<=start) and end<=FILM_LENGTH
        voice=dict(engine=meta['engine'],mode=meta['mode'],seed=seed,prompt_key=role,
                   read=meta['request']['text'],crop=[a,b],stretch=1.,take_sha256=meta['output']['sha256'])
        lines.append(dict(id=key,speaker=REFS[role][0],text=text,path='inputs/dialogue/'+dest.name,
                          start=start,end=end,duration=info['seconds'],samples=info['samples'],
                          sha256=info['sha256'],voice=voice))
        record=dict(raw=meta,edit=voice,output=info)
        dest.with_suffix('.source.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(key,start,end,info['seconds'],regions(data),round(np.max(np.abs(data)),3))
    (out/'timing.json').write_text(json.dumps(dict(sample_rate=SR,duration=FILM_LENGTH,lines=lines),
                                            ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=TASK/'inputs/dialogue')
    p.add_argument('--preview',action='store_true')
    args=p.parse_args()
    if args.preview: preview()
    else: choose(args.out)
