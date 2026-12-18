"""The Second Boat / D major 6/8, felt keys, celesta, strings, waves, footfalls."""
import numpy as np, soundfile as sf
from scipy.signal import butter,sosfilt,fftconvolve
from plan import root
sr=48000
rng=np.random.default_rng(180)
def tt(d):return np.arange(int(sr*d))/sr
def noise(t,a,b):
 s=sosfilt(butter(2,[a,b],btype='bandpass',fs=sr,output='sos'),rng.standard_normal(len(t)))
 return s/np.std(s)
def pan(buf,at,x,p=0):
 i=int(at*sr);n=min(len(x),len(buf)-i)
 if n<=0:return
 buf[i:i+n,0]+=x[:n]*np.sqrt((1-p)*.5)
 buf[i:i+n,1]+=x[:n]*np.sqrt((1+p)*.5)
music=np.zeros((sr*30,2));fx=np.zeros_like(music)
def ring(at,n,v=.08,p=0,kind='key',dur=3.5):
 f=440*2**((n-69)/12)
 t=tt(dur)
 if kind=='bow':
  x=sum(np.sin(2*np.pi*(f*t*j+.004*j*np.sin(32*t))+j*j)/j**1.6 for j in range(1,7))
  x=x*np.sin(np.pi*t/dur)**1.5
 else:
  x=0
  for j,a in enumerate([1,.43,.18,.075,.05,.033] if kind=='key' else [1,.21,.065,.02]):
   q=j+1 if kind=='key' else [1,2.003,4.12,5.40][j]
   if kind=='key':q*=np.sqrt(1+.00034*j*j)
   x+=a*(np.sin(2*np.pi*f*q*t)+.44*np.sin(2*np.pi*(f*q+.58)*t))*np.exp(-t*(1.27+j*.86)*(f/440)**.31)
  x+=noise(t,270,2100)*.13*np.exp(-85*t)
  x*=(1-np.exp(-t*400))*np.minimum(1,(dur-t)/.25)
 pan(music,at,x*v,p)
for start,bass,chord in [(0,38,[57,62,66,69]),(2.5,35,[54,57,62,66]),(5,31,[55,59,62,66]),(7.5,33,[52,57,61,64]),(10,35,[54,59,62,66]),(13,31,[55,59,62,69]),(15.5,38,[57,62,66,69]),(18,40,[55,59,64,66]),(20.5,33,[52,57,62,64]),(23,38,[54,57,62,66]),(25.5,31,[55,59,62,69]),(27.25,38,[54,57,62,69])]:
 quiet=.37 if 7.5<=start<=10 else 1
 ring(start+.075,bass,.085*quiet,-.27)
 for i,k in enumerate([0,1,2,3,2]):
  if quiet<1 and i>1:continue
  ring(start+.44+i*.412+rng.uniform(-.02,.02),chord[k],(.046 if i!=3 else .031)*quiet,-.23+k*.12)
 if start>=13 or start<5:
  for i,n in enumerate(chord[:3]):ring(start+.045*i,n-12,.021,-.6+i*.55,'bow',3.65)
for at,n,v in [(.48,69,1),(1.28,74,.8),(1.78,76,.55),(2.6,78,1),(3.85,76,.72),(4.26,74,.69),(5.05,71,.78),(6.25,69,.45),(6.75,64,.65),(8.6,61,.6),(10.2,71,.66),(10.46,69,.44),(11.55,66,.41),(12,62,.5),(13.46,66,.62),(14.28,69,.75),(14.7,71,.66),(15.58,74,.86),(16.84,73,.54),(17.28,74,.64),(18,76,.7),(18.43,78,.76),(19.02,83,.93),(20.1,81,.48),(20.92,76,.79),(21.4,78,.61),(21.8,76,.44),(22.2,73,.51),(23.04,74,1),(23.84,78,.76),(24.28,81,.58),(24.96,83,.92),(25.97,81,.63),(26.38,78,.68),(27.3,74,1),(27.43,81,.48),(27.61,86,.44)]:
 ring(at,n,.077*v,.26,'bell')
for j in range(2):
 q=tt(1.7);ir=rng.normal(size=len(q))*np.exp(-4.5*q)
 ir[:1000]=0;ir=ir/(np.linalg.norm(ir)*3.35)
 music[:,j]+=fftconvolve(music[:,j],ir)[:len(music)]
t=tt(30)
for p in [-.81,.81]:
 env=(.56+.40*np.sin(t*1.76+p*.41)+.13*np.sin(t*3.71))*(1-.8*np.clip((t-2.5)*1.25,0,1)+.8*np.clip((t-25.4)/1.6,0,1))
 pan(fx,0,env*(noise(t,130,770)*.023+noise(t,650,4600)*.013)+.003*noise(t,80,490),p)
for at in [5.68,6.28]:
 t=tt(.43);x=np.sin(2*np.pi*(113*t+2*(1-np.exp(-t*34))))*np.exp(-t*21)+noise(t,99,690)*np.exp(-t*32)*.65
 pan(fx,at,x*.103,.46)
for at,d,p,vol in [(3.23,1.77,-.46,.016),(5,.54,-.3,.009),(14.85,.48,.5,.013),(15.38,.72,.6,.015),(16.77,2.23,.52,.018),(19.04,.68,.3,.01),(24.26,.92,.35,.014),(25.32,.76,-.26,.012)]:
 t=tt(d);env=np.sin(np.pi*t/d)**1.7*(.9+.18*np.sin(29*t)+.15*np.sin(57*t))
 pan(fx,at,vol*.49*env*(noise(t,540,5500)+noise(t,170,650)),p)
for at in [.86,1.43,26.7]:
 t=tt(.58);x=(740+280*np.sin(5.4*t)+21*np.sin(65*t));phase=np.cumsum(x)*2*np.pi/sr
 pan(fx,at,(np.sin(phase)+.38*np.sin(phase*2)+.15*noise(t,990,2400))*.013*np.sin(t/.58*np.pi)**3,-.44)
out=music+fx
t=tt(30);out*=(np.minimum(1,t*4)*np.clip((30-t)/1.25,0,1))[:,None];out*=.77/abs(out).max()
sf.write(root/'inputs/music.wav',out,sr,subtype='PCM_16')
print(np.max(abs(out)),np.std(out))
