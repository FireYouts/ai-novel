"""Compare transcript-conditioned speech against the preset baseline."""
import os, sys, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[2]/'t-20261217-103614-a85ad1b4'/'drafts'))
import cosy3 as setup
home = setup.HOME
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
    MODELSCOPE_CACHE=str(home/'cache/ms'), HF_HOME=str(home/'cache/hf'),
    MPLCONFIGDIR=str(home/'cache/mpl'), NUMBA_CACHE_DIR=str(home/'cache/numba'))
sys.path[:0] = [str(setup.SOURCE), str(setup.SOURCE/'third_party/Matcha-TTS')]
sys.addaudithook(setup.offline)
import torch, numpy as np, soundfile as sf
from cosyvoice.cli.cosyvoice import CosyVoice3
from cosyvoice.utils.common import set_all_random_seed

def run():
    torch.set_num_threads(4)
    ref=Path(sys.argv[1]).resolve()
    assert setup.digest(ref)=='8e542704498a346c32f7497266434f5238ddee10f23af918d652ed41244590ec'
    src,rate=sf.read(ref)
    assert rate==48000 and np.allclose(src[:,0],src[:,1])
    tmp=Path(sys.argv[2]).resolve()
    model=CosyVoice3(str(setup.WEIGHTS),fp16=False,load_trt=False,load_vllm=False)
    phrase="天气真好啊，咱们一起去打牌吧。"
    prefix="You are a helpful assistant.<|endofprompt|>"
    a="我的眼睛？别担心，没有受伤哦。"
    b="别担心，没有受伤哦。"
    tests=[('c1',a,1.66,6.12,12041),('c2',a,1.66,6.12,3208),
           ('c3',b,3.39,6.12,1729),('c4',a,1.66,6.12,8231),
           ('c5',a+'暂时不想回医院呢。',1.66,9.98,5841)]
    for key,words,s,e,seed in tests:
        dest=ROOT/(key+'.wav')
        if dest.exists(): continue
        wave=src[round(rate*s):round(rate*e),0]
        if key=='c5':
            wave=np.concatenate([src[round(rate*s):round(rate*6.12),0],src[round(rate*7.62):round(rate*e),0]])
        p=tmp/(key+'-voice.wav')
        sf.write(p,wave,rate,subtype='PCM_16')
        set_all_random_seed(seed)
        print(key,'begin',flush=True)
        y=torch.cat([o['tts_speech'].flatten().cpu() for o in model.inference_zero_shot(
            phrase,prefix+words,str(p),stream=False,speed=1.0,text_frontend=False)])
        assert torch.all(torch.isfinite(y)) and y.abs().max()>.001
        sf.write(dest,y.numpy(),model.sample_rate,subtype='FLOAT')
        print(key,len(y)/model.sample_rate,flush=True)

if __name__=='__main__':
    run()
