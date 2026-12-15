from pathlib import Path
import numpy as np, soundfile as sf,json,cv2 as cv,os,collections
def cut(suffix=''):
 return json.loads(Path(f'results/cut{suffix}.json').read_text('utf8'))
a,b=cut(),cut('-v2')
assert a['shots']==b['shots'] and len(b['cues'])==len(a['cues'])==49
print(collections.Counter(c['role'] for c in b['cues']))
for i,(u,v) in enumerate(zip(a['cues'],b['cues'])):
 assert all(u[k]==v[k] for k in ('id','role','text','start'))
 audio=sf.info('inputs/voice-v2/%02d.wav'%(i+1))
 assert audio.samplerate==24000 and audio.frames<=1000*(v['end']-v['start'])
 assert v['end']+2<=(b['cues'][i+1]['start'] if i+1<49 else 3600)
assert Path('inputs/voice-v2/05.wav').read_bytes()==Path('inputs/voice-v2/46.wav').read_bytes()
items=[]
for i in [14,15,30,1,3,6,45,2,28,32,49]:
 x,sr=sf.read('inputs/voice-v2/%02d.wav'%i)
 items.extend([x,np.zeros(15840 if i in [30,45] else 7680)])
sf.write('exports/voices-v2.wav',np.concatenate(items),24000)
cap=cv.VideoCapture('exports/EP001-v2.mp4')
out=np.zeros((720,1280,3),np.uint8)
for i,t in enumerate([2.8,3.72,4.49,5,8.3,9.8,12.9,13.9,42.7,43.85,44.63,45.93,117.73,118.71,146.99,149.7]):
 cap.set(cv.CAP_PROP_POS_FRAMES,round(t*24));ok,x=cap.read();assert ok
 out[i//4*180:i//4*180+180,i%4*320:i%4*320+320]=cv.resize(x,(320,180),interpolation=cv.INTER_AREA)
cv.imwrite(str(Path(os.environ['TEMP'])/'v2film.jpg'),out)
print('49 dialogue slots verified')
