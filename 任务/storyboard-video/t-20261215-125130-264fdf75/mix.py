"""Dialogue, custom score and synced Foley. One frame is 1000 samples."""
import numpy as np,soundfile as sf
from scipy.signal import butter,sosfilt,resample_poly
from timeline import *
r=24000
rng=np.random.default_rng(618)
mix=np.zeros((150*r,2))
def put(t,x,vol=1,pan=0):
 s=round(t*r); n=min(len(x),len(mix)-s)
 if n<=0:return
 mix[s:s+n]+=x[:n,None]*vol*[1-pan,1+pan]
def filt(x,f):return sosfilt(butter(3,f,fs=r,btype='bandpass',output='sos'),x)
def tt(d):return np.arange(int(d*r))/r
def noise(d,f):
 x=filt(rng.normal(size=int(r*d)),f);return x/np.std(x)
def instrument(t,n,d,vol,kind,pan=0):
 u=tt(d);f=440*2**((n-69)/12);p=2*np.pi*f*u
 if kind=='bass': a=(np.sin(p+.12*np.sin(p))*1.3+.39*np.sin(2*p)+.18*np.sin(3*p))*np.exp(-u*6)
 elif kind=='bell':a=(np.sin(p)+.3*np.sin(2.01*p)+.19*np.sin(p*4.07))*np.exp(-u*4.2)
 elif kind=='reed': a=(np.sin(p+.04*np.sin(32*u))-.21*np.sin(3*p)-.11*np.sin(5*p))*np.sin(np.pi*u/d)**.55
 else:
    a=sum((np.sin(k*p+0.65*k*np.exp(-55*u))*.8**k*np.exp(-(7+3*k)*u)) for k in range(1,6))
    a+=.04*noise(d,[350,5300])*np.exp(-100*u)
 a*=np.minimum(1,u*370)*np.minimum(1,(d-u)*65)
 put(t,a,vol,pan);put(t+.068,a,vol*.14,-pan)
def foley(t,tp,vol=.10,pan=0):
 u=tt(.58)
 if tp=='hit':a=(np.sin(2*np.pi*(61*u-0.68*np.exp(-67*u)))+.5*noise(.58,[100,6300])*np.exp(-40*u))*np.exp(-14*u)
 elif tp=='wood':a=(noise(.58,[240,2300])*.47+np.sin(1319*u)+.5*np.sin(2143*u))*np.exp(-32*u)
 elif tp=='snap':a=(noise(.58,[730,9400])+.6*noise(.58,[290,1370]))*np.exp(-53*u)
 elif tp=='paper':a=noise(.58,[2300,8400])*np.sin(86*u)**2*np.exp(-10*u)
 elif tp=='pop':a=np.sin(2*np.pi*(290*u+1690*u*u))*np.exp(-23*u)
 elif tp=='zoom':a=noise(.58,[220,1840])*np.exp(-((u-.14)/.078)**2)
 elif tp=='gold':a=sum(np.sin(2*np.pi*k*u)*np.exp(-u*17) for k in (1860,2793,4689))*.4+noise(.58,[5200,9900])*.27*np.exp(-u*48)
 put(t,a,vol,pan)
# Low room tone, pizzicato with a swung answer and a two-note question.
put(0,noise(150,[95,800]),.0019)
for begin,stop,bpm,key in [(0,13.7,132,0),(14.25,23.1,128,0),(25,48,149,5),(50,67.52,137,2),(69.2,77,161,0),(80.8,91,155,5),(93.8,97,151,0),(98.4,108,120,2),(110.7,119,147,2),(122,127.9,156,0),(128,144.8,134,5)]:
 beat=60/bpm
 for i,t in enumerate(np.arange(begin,stop,beat)):
    root=[38,43,36,41,38,43,36,33][(i//4)%8]+key
    third=3 if (i//4)%4==0 else 4
    if i%2==0:instrument(t,root+(7 if i%4 else 0),.43,.042,'bass',-.07)
    else:
        for n in (root+12+third,root+22,root+26):instrument(t,n,.26,.020,'pluck',.24)
    foley(t,'snap',.014,-.2)
    if i%8 in (0,3,5,6):instrument(t+.63*beat,root+24+[7,0,0,third,0,10,7,0][i%8],.22,.021,'pluck',-.4)
    if i%16 in (6,7,8):instrument(t,root+24+(7 if i%16==6 else third),beat*.85,.012,'reed',.3)
for t in [1.92,5.58,64.7,69.65,89.69,119.4,129.66]:
 for j in range(4):foley(t+j*.064,'gold',.055)
for t in [0.33,7.42,14.57,26.96,79.69,88.79,90.99,136.21]:foley(t,'snap',.17);foley(t+.016,'wood',.08)
for t in [5.26,7.16,14,18.84,26.7,39.38,54.15,64.12,72.41,74.79,78.12,85.1,90.68,106.92,113.1,116.96,119.95,126.11,132.81,147.52]:foley(t,'zoom',.039)
for t in [5.44,6.15,7.35,18.84,47.38,64.36,71.46,75.09,76.87,80.55,92.98,111.4,117.25,144.86]:foley(t,'paper',.073)
for t in [14.28,20.69,39.65,49,54.39,77.26,78.87,79.65,85.24,91.07,109.1,120.31,122,131.23,133.02,141.97,145.45,147.83]:foley(t,'hit',.15)
for t in [52,52.29,113.88,129.46,135.59,141.38,145.42,147.84]:foley(t,'wood',.12)
for t in [20.75,24.98,42.12,50.22,50.53,50.85,86.45,98.34,108.1,114.45,117.14,136.28,142.23,148.25,148.56,148.87]:foley(t,'pop',.072)
for t in [23.46,24.11,97.28,97.82]:
 for j,n in enumerate([79,84,88]):instrument(t+j*.1,n,.33,.047,'bell')
for t,notes in [(13,[77,72,65]),(67.93,[64,60]),(77,[71,78]),(91.65,[67,66]),(109.29,[65,60]),(119.28,[74,81]),(131.3,[72,71,65]),(142.29,[77,76,71,65]),(147.75,[65,69,72,76,79,81,84])]:
 for j,n in enumerate(notes): instrument(t+.145*j,n,.64,.046,'bell',.18)
for n in [33,45,57,64,69,73]:instrument(149.09,n,.88,.042,'bass' if n<46 else 'pluck')
# Mix recorded cues with narrow-band phone treatment, room reflections, controlled dynamics.
for c in cues:
 i=c['id'];x,sr=sf.read(take(i))
 new_voice=v2 and c['role'] in ('赛斯','朱鸢','青衣')
 if v2:pass
 elif i in (9,11):x=resample_poly(x,106,100)
 elif c['role']=='赛斯':x=resample_poly(x,100,105 if i in (3,5,17,24,29,45,46,47) else 103)
 elif c['role']=='朱鸢':x=resample_poly(x,104,100)
 elif c['role']=='取款人':x=resample_poly(x,103,100)
 phone=i in [8,10,12,34,35,37,38,41,43,46]
 x=filt(x,([215,5900] if new_voice else [340,3650]) if phone else [80,10600]) if v2 else filt(x,[340,3650] if phone else [95,9800])
 if v2:
    blocks=x[:len(x)//480*480].reshape(-1,480)
    rms=np.sqrt(np.mean(blocks**2,axis=1))
    level=np.sqrt(np.mean(rms[rms>.09*np.max(rms)]**2))
    x=.88*np.tanh(x*(.167 if new_voice else .145)/max(.001,level))
 else:x=np.tanh(x*.165/max(.0001,np.sqrt(np.mean(x*x))))
 x[:120]*=np.linspace(0,1,120);x[-240:]*=np.linspace(1,0,240)
 t=c['start']/24
 gain=1.23 if i in (3,5,24,26,29,45) else .83 if i==36 else .99
 put(t,x,gain)
 for j,p in enumerate([-.5,.35,.2,-.4]):put(t+.022+j*.021,x,gain*.057*(.72**j),p)
mix[-4900:]*=np.linspace(1,0,4900)[:,None]
mix=.94*np.tanh(mix*1.43)
sf.write(f'results/mix{suffix}.flac',mix,r)
print('mix',len(mix)/r,'peak',np.max(abs(mix)))
