"""Local VoxCPM2 continuation. Avoid allocating a full duplicate CPU model on Windows."""
from pathlib import Path
import random,sys,os,hashlib
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
import torch, soundfile as sf, numpy as np
from voxcpm import VoxCPM
from voxcpm.model.voxcpm2 import VoxCPM2Model
from unittest.mock import patch

HOME=Path('E:/AI/AnimeVoiceLocal/VoxCPM2')
OUT=Path(__file__).resolve().parent
orig_init=VoxCPM2Model.__init__
orig_register=torch.nn.Module.register_parameter
orig_load=VoxCPM2Model.load_state_dict

def empty_parameter(self,name,param):
    if param is not None:
        param=torch.nn.Parameter(torch.empty_like(param,device='meta'),requires_grad=param.requires_grad)
    orig_register(self,name,param)

def memory_efficient_init(self,config,*args,**kwargs):
    config.max_length=512
    with patch.object(torch.nn.Module,'register_parameter',empty_parameter):
        orig_init(self,config,*args,**kwargs)

def assign_weights(self,state_dict,**kw):
    result=orig_load(self,state_dict,assign=True,**kw)
    assert not any(p.is_meta for p in self.parameters())
    assert not result.missing_keys, result.missing_keys
    return result

def run():
    tmp=Path(sys.argv[1])
    ref=tmp/'speaker.wav'
    assert hashlib.sha256(ref.read_bytes()).hexdigest()=='21f88f3a411cfbef2075ef49c0a87d097b94f1d206bef426ad85cc7e1650a2ee'
    torch.set_num_threads(4)
    with patch.object(VoxCPM2Model,'__init__',memory_efficient_init),patch.object(VoxCPM2Model,'load_state_dict',assign_weights):
        model=VoxCPM.from_pretrained(str(HOME/'weights'),load_denoiser=False,local_files_only=True,optimize=False,device='cuda')
    print('loaded',flush=True)
    short=tmp/'c3-voice.wav'
    text='天气真好啊，咱们一起去打牌吧。'
    a='我的眼睛？别担心，没有受伤哦。'
    b='别担心，没有受伤哦。'
    for name,source,words,speaker,seed in [
        ('v1',ref,a,None,1071), ('v2',short,b,ref,12041), ('v3',ref,a,ref,2086)]:
        f=OUT/(name+'.wav')
        if f.exists():continue
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        with torch.inference_mode():
            y=model.generate(text=text,prompt_wav_path=str(source),prompt_text=words,
                reference_wav_path=str(speaker) if speaker else None,cfg_value=2.0,inference_timesteps=12,
                max_len=96,normalize=False,denoise=False,retry_badcase=True)
        assert np.all(np.isfinite(y)) and np.max(abs(y))>.001
        sf.write(f,y,model.tts_model.sample_rate,subtype='FLOAT')
        print(name,len(y)/model.tts_model.sample_rate,flush=True)
if __name__=='__main__':
    run()
