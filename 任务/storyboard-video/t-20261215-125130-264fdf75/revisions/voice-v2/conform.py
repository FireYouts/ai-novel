"""Prepare new takes with short handles and pitch-preserving timing. Run at the task root."""
import numpy as np,soundfile as sf,json,os,subprocess,sys
from pathlib import Path
from reference import snips
s=24000
root=Path(os.environ['VOICE_CACHE'])
cues=json.loads(Path('results/cut.json').read_text('utf8'))['cues']
choice={4:4,25:4,26:4,27:4,31:4,37:4,38:4,39:4,43:4,48:4,1:1,2:0,3:0,5:2,6:2,7:0,9:0,11:1,13:0,14:0,15:1,16:2,17:1,19:0,22:0,23:1,24:1,28:1,29:1,30:0,32:2,33:1,36:0,40:0,41:1,42:0,44:1,45:1,47:0,49:2}
def trim(x):
 # Detect the voice onsets at 10 ms; retain breaths and unvoiced consonants.
 a=x[:len(x)//240*240].reshape(-1,240)
 rms=np.sqrt(np.mean(a*a,axis=1))
 mask=np.flatnonzero(rms>max(.0015,rms.max()*.019))
 return x[max(0,mask[0]*240-1280):mask[-1]*240+2380].copy()
def tempo(x,v):
 y=subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar','24000','-ac','1','-i','-','-af',f'atempo={v:.5f}','-f','f32le','-'],input=x.astype('f').tobytes(),stdout=subprocess.PIPE,check=True)
 return np.frombuffer(y.stdout,dtype='f').copy()
log=[]
for c in cues:

 i=c['id'];j=5 if i==46 else i
 dur=(c['end']-c['start'])/24
 candidates=sorted(root.glob(f'{j:02}-*.wav'))
 if 'test' in sys.argv:
    print(i,c['role'],c['text'],dur.__round__(2),[round(len(trim(sf.read(p)[0]))/s,2) for p in candidates]);continue
 n=choice.get(j,2)
 x,sr=sf.read(root/f'{j:02}-{n}.wav');assert sr==s
 x=trim(x);src=len(x)/s
 if i in (9,11):
    # Qingyi puts on an older voice on the call.
    from scipy.signal import resample_poly
    x=resample_poly(x,109,100)
 src=len(x)/s
 limit=min(dur+.12, (cues[i]['start']-c['start']-4)/24 if i<len(cues) else 1.57)
 v=max(.89 if i in (1,6,7,9,11,16,28,36,41,42) else .93,src/dur) if src<dur*.85 else max(1,src/limit)
 if abs(v-1)>.02:x=tempo(x,v)
 x[:150]*=np.linspace(0,1,150);x[-500:]*=np.linspace(1,0,500)
 x*=min(.92/max(abs(x)),.078/np.sqrt(np.mean(x*x)))
 sf.write('inputs/voice-v2/%02d.wav'%i,x,s)
 log.append(dict(id=i,role=c['role'],text=c['text'],take=n,source_seconds=round(src,3),tempo=round(v,3),seconds=round(len(x)/s,3)))
if log:Path('results/voice-v2.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
