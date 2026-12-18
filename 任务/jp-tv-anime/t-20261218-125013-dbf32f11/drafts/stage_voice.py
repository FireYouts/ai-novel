"""原速选音与全片配音试演。py -3 -B stage_voice.py [--publish]
默认只在本机 QA 目录试排。正式重建优先读 inputs/audio/v001/raw，留存的选中录音不依赖模型再推理。"""
import json,hashlib,shutil,sys,math
import numpy as np,soundfile as sf
from scipy.signal import butter,sosfilt,fftconvolve
from voice_reads import task,cache,story,directions,refs
from audition_space import field,SR,SPF
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,t):p.write_text(json.dumps(t,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
FOLDER='inputs/audio/v001'
PUBLISH=task/FOLDER
plan=read(task/'drafts/选音.json')
done='--publish' in sys.argv
out=PUBLISH if done else cache/'listen'
out.mkdir(exist_ok=True,parents=True)
if done and (out/'timing.json').exists():raise FileExistsError('当前版本已发布，返修另存')
def source(key):
    f=PUBLISH/'raw'/(key+'.wav')
    if f.exists():return f
    old=cache/(key+'.wav')
    if not done:return old
    f.parent.mkdir(parents=True,exist_ok=True)
    for suffix in ('.wav','.source.json'):shutil.copyfile(old.with_suffix(suffix),f.with_suffix(suffix))
    return f
def cut(name,key,begin,end,start,gain_db=-18,muted=None):
    p=source(key)
    info=read(p.with_suffix('.source.json'))
    if hashlib.sha256(p.read_bytes()).hexdigest()!=info['output']['sha256']:raise ValueError(key)
    wav,sr=sf.read(p)
    assert sr==SR and wav.ndim==1
    first,last=round(begin*sr),round(end*sr)
    assert 0<=first<last<=len(wav),(key,last,len(wav))
    x=sosfilt(butter(2,80,fs=sr,btype='highpass',output='sos'),wav[first:last])
    # 只压低停顿里的残余底噪，保留发声速度、音高与换气。
    e=np.sqrt(np.maximum(0,fftconvolve(x*x,np.ones(720)/720,'same')))
    x*=.19+.81*np.clip((e-.002)/.009,0,1)
    if muted:
        a,b=muted
        x*=np.interp(np.arange(len(x))/sr+begin,[a-.035,a,b,b+.035],[1,.03,.03,1])
    rms=np.mean(x[e>.024]**2)**.5
    g=min(.77/abs(x).max(),10**(gain_db/20)/rms)
    x*=g
    x[:260]*=np.linspace(0,1,260)
    x[-520:]*=np.linspace(1,0,520)
    n=math.ceil(len(x)/SPF);span=[start,start+n]
    track[start*SPF:start*SPF+len(x)]+=x
    if done:
        dest=out/'clips'/(name+'.wav')
        dest.parent.mkdir(exist_ok=True)
        sf.write(dest,x,sr,'PCM_16')
    row=dict(id=name,range=span,file=FOLDER+'/clips/'+name+'.wav',source=FOLDER+'/raw/'+key+'.wav',
        crop_samples=[first,last],output_samples=[start*SPF,start*SPF+len(x)],prompt=key.split('/')[0].rstrip('2'),
        take=info['request'],gain_db=round(20*np.log10(g),3),gap_attenuation_seconds=muted,
        peak_dbfs=round(20*np.log10(max(abs(x))),2))
    timing.append(row)
    return span,x
track=np.zeros(SPF*3840)
timing=[];speech=[];dub=[];quick=[]
byid={q['id']:q for q in story['shots']}
assert len(plan['dialogue'])==len(story['speech'])==27
for i,((key,begin,end,start,note,mouth),line) in enumerate(zip(plan['dialogue'],story['speech']),1):
    name=f'D{i:02d}'
    assert refs[key.split('/')[0].rstrip('2')][0]==line['speaker']
    span,x=cut(name,key,begin,end,start, -16.8 if i in [5,11,14,16,17,27] else -19 if i in [4,10,13,21] else -18,plan.get('gate',{}).get(name))
    quick+=[x,np.zeros(12000)]
    s=byid[line['shot']]
    assert s['start']<=span[0]<span[1]<=s['end'],(name,span,s['end'])
    dub.append(dict(**line,frames=span))
    beats=[dict(frame=int(a),cue=b) for a,b in (s.split(' ',1) for s in plan['beats'][i-1].split('|'))]
    assert all(span[0]<=r["frame"]<span[1] for r in beats)
    speech.append(dict(**line,id=name,range=span,intent=directions[i-1],note=note,mouth=mouth,beats=beats))
for n,key,a,b,f,g,why in plan['reaction']:
    span,_=cut(n,key,a,b,f,g)
    timing[-1].update(intent=why,speaker='薇斯纳')
assert [speech[i-1]['range'] for i in [16,17,18,27]]==[[2270,2288],[2291,2327],[2671,2685],[3779,3836]]
assert np.array_equal(track[637*SPF:649*SPF],track[1969*SPF:1981*SPF])
assert max(abs(track))<.98
sf.write(out/'dialogue.wav',track,SR,'PCM_16')
space,spots=field()
mix=space+track[:,None]
assert np.max(np.abs(mix))<.99 and not mix[3836*SPF:].any()
sf.write(out/'preview.wav',mix,SR,'PCM_16')
sf.write(task/'results/对白连听.wav' if done else out/'quick.wav',np.concatenate(quick),SR,'PCM_16')
save(out/'timing.json',dict(rate=SR,frames=3840,frame_samples=SPF,origin='VoxCPM2 原声续读。取样范围按预告秒数，裁切范围按生成文件单声道采样。',references=refs,clips=timing,dub=dub))
save(out/'ambience.json',dict(usage='试演定位声。不是最终混音。每行首项为全片格，环境底另记出格。',spots=spots))
eyes=read(task/'drafts/eyes-turns.json')
acting=dict(dialogue=FOLDER+'/dialogue.wav',preview=FOLDER+'/preview.wav',speech=speech,
     reactions=[dict(id=r['id'],range=r['range'],intent=r['intent']) for r in timing[27:]],**eyes)
save((task/'drafts' if done else out)/'acting.json',acting)
print('peak',np.abs(mix).max(),'track',len(track),'out',out)
