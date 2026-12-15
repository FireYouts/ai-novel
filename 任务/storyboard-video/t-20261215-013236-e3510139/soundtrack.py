"""EP001 | speech, studio room tone and timed Foley. All times in seconds."""
import numpy as np
from scipy import signal
from pathlib import Path
import soundfile as sf
root=Path(__file__).resolve().parent
rate=48000
rng=np.random.default_rng(977)
mix=np.zeros((rate*15,2))
def add(t,a,g,pan=0):
    i=round(rate*t)
    a=a[:len(mix)-i]
    mix[i:i+len(a)]+=g*a[:,None]*np.sqrt([1-pan,1+pan])
def noise(d,low,high):
    a=signal.sosfilt(signal.butter(2,[low,high],fs=rate,btype='bandpass',output='sos'),rng.normal(size=round(d*rate)))
    return a/np.std(a)
def rustle(t,d,g,lo,hi,pan=0):
    a=noise(d,lo,hi)
    x=np.linspace(0,1,len(a))
    add(t,a*np.sin(np.pi*x)**2*(.81+.19*np.sin(x*15)),g*.67,pan)
def knock(t,f,g,dec=.04,pan=0):
    x=np.arange(0,dec*7,1/rate)
    a=np.sin(2*np.pi*f*x+1.5*(1-np.exp(-190*x)))*np.exp(-x/dec)
    a+=.38*noise(len(x)/rate,450,5500)*np.exp(-x/(dec*.22))
    add(t,a,g,pan)
def speech():
    for k,t in enumerate([3.46,10.23]):
        a,sr=sf.read(root/f'inputs/line{k}.wav')
        a=signal.resample_poly(a,200,109)
        a=signal.sosfilt(signal.butter(2,90,fs=rate,btype='high',output='sos'),a)
        a=np.tanh(2.45*a)
        yield t,a
for p in (-.75,.75):
    add(0,noise(15,65,420),.0026,p)
    add(0,noise(15,420,4200),.00063,p)
for t,a in speech():
    add(t,a,.68)
    for dt,g,p in [(.023,.048,.5),(.039,.034,-.7),(.073,.022,.3),(.095,.015,-.45)]:
        add(t+dt,signal.sosfilt(signal.butter(1,3900,fs=rate,output='sos'),a),g,p)
# Tally switch, sleeve, chain, glove settling on grip
knock(.29,1100,.068,.011,.55)
knock(.35,680,.05,.016,.55)
rustle(.49,.72,.028,140,1900,-.37)
for t in (1.01,1.055,1.15,2.83,2.92,3.03):
    knock(t,3120+rng.random()*1000,.018,.024,-.25)
rustle(2.56,.58,.023,350,2300)
knock(3.04,240,.065,.035)
rustle(6.6,.63,.022,200,3700)
# Thumb friction, air displacement, and the catch of the rigid board
rustle(7.13,.29,.036,240,3000,-.2)
rustle(7.28,.40,.095,90,850,.08)
rustle(7.37,.24,.035,1300,6200,.2)
knock(7.666,145,.32,.066)
knock(7.672,427,.18,.026,-.15)
knock(7.724,880,.075,.018)
knock(7.82,240,.05,.022)
rustle(9.92,.36,.021,450,3000)
knock(10.208,1540,.037,.022)
# Headset touches the desk twice, cable slides and sleeve retracts
rustle(13,.42,.021,120,2700,.3)
knock(13.25,209,.27,.052,.16)
knock(13.255,645,.105,.022,.19)
knock(13.339,322,.115,.029,.17)
knock(13.42,819,.042,.018)
rustle(13.45,.66,.022,190,2200,.36)
rustle(14.07,.6,.012,380,1650,.1)
mix[:2400]*=np.linspace(0,1,2400)[:,None]
mix[-4800:]*=np.linspace(1,0,4800)[:,None]
if __name__=='__main__':
    sf.write(root/'results'/'mix.wav',mix,rate,subtype='PCM_24')
