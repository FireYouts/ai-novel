"""Offline Chinese dialogue recording for EP001. Run from this folder."""
from pathlib import Path
import os,re,sys
import soundfile as sf
import numpy as np
script=Path('../../../任务/manju/t-20261201-134625-be334703/results/特别行动组禁止说实话-漫剧剧本/ep-01.md')
lines=[('','','')]+re.findall(r'^([一-鿿]+)(?:\((.*?)\))?：([^【\n]+)',script.read_text(encoding='utf-8'),re.M)
actors={'赛斯':(61,1.00),'朱鸢':(35,1.01),'青衣':(44,.97),'宣传科人员':(20,1.06),'电话男声':(76,1.0),'取款人':(85,1.0)}
if __name__=='__main__':
 import sherpa_onnx as so
 root=Path.cwd()
 os.chdir(os.environ.get('KOKORO_ZH','E:/tmp/novel_ep1_15s/kokoro-int8-multi-lang-v1_1'))
 import tempfile
 custom=Path(tempfile.gettempdir())/'ep1-zh-dict.txt'
 custom.write_text(Path('lexicon-zh.txt').read_text('utf8').replace('逮 ㄉ ㄞ 3','逮 ㄉ ㄟ 3'),encoding='utf8')
 model=so.OfflineTtsKokoroModelConfig(model='model.int8.onnx',voices='voices.bin',tokens='tokens.txt',lexicon=str(custom),data_dir='espeak-ng-data',lang='zh')
 engine=so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kokoro=model,num_threads=4)))
 for j,(role,kind,txt) in enumerate(lines[1:],1):
    dest=root/f'inputs/voice/{j:02}.wav'
    if len(sys.argv)>1 and str(j) not in sys.argv[1:] and dest.exists(): continue
    sid,v=actors[role]
    if j in (9,11): sid,v=24,.93
    if j in (3,17,24,25,43,45,47): v+=.065
    if len(txt)<5:v-=.14
    raw=txt.replace('……','，').lstrip('，').replace('钱得','钱得').replace('咋','咋')
    # Read short cues in context and extract the first phrase at its pause.
    raw={6:'还逮骗三十天啊？',8:'钱，逮转进安全账户。',3:'别给！ 治安官，不收钱！',24:'别给！ 治安官，不收钱！',11:'门口三盆番茄，我咋认人呀？',45:'少了仨字，扮演者！'}.get(j,raw)
    pair=j in [2,13,21,22,26,29,31,33,36,48]
    if pair: raw=raw.rstrip('！？。')+'，再来一次。'
    if j in (29,36,48): raw={29:'我！ 你们听好了。',36:'去搬一盆。 她在等。',48:'好，补上。'}[j]; pair=j!=48; v=1.01
    a=engine.generate(raw,sid=sid,speed=v)
    x=np.array(a.samples);mask=np.flatnonzero(abs(x)>0.015)
    if pair:
        splits=np.where(np.diff(mask)>1500)[0]
        if len(splits):
            i=splits[np.argmin(abs(mask[splits]/len(x)-{2:.36,13:.46,21:.67,22:.42,26:.21,29:.21,31:.38,33:.49,36:.49,48:.44}[j]))]
            mask=mask[:i+1]
    if j==29:mask=mask[mask<4900]
    if j==36:mask=mask[mask<25100]
    if len(mask):x=x[max(0,mask[0]-950):mask[-1]+1800]
    x[-900:]*=np.linspace(1,0,min(len(x),900))
    print(j,role,sid,round(len(x)/24000,2),txt,flush=True)
    sf.write(str(dest),x,24000)
