"""Offline production of 32 s stereo score and effects for 坐好，薇斯纳！"""
from pathlib import Path
import numpy as np
from scipy import signal
import soundfile as sf

SR = 48000
N = 32*SR
TAU = np.pi*2
DEST = Path(__file__).resolve().parents[2]/'inputs'/'score'
DEST.mkdir(exist_ok=True,parents=True)

def ns(t):
    return round(t * SR)

def axis(d):
    return np.arange(ns(d)) / SR

def db(d):
    return 10**(d/20)

def dbfs(x):
    return np.round(20*np.log10(np.maximum(1e-9,x)),2)

def pk(x):
    return np.max(np.abs(x))

def rms(x):
    return np.sqrt(np.mean(x*x))

def fil(x, lo=None, hi=None, order=2):
    if lo and hi:
        spec, band = (lo, hi), 'bandpass'
    elif lo:
        spec, band = lo, 'highpass'
    else:
        spec, band = hi, 'lowpass'
    return signal.sosfilt(signal.butter(order,spec,band,fs=SR,output='sos'),x,axis=0)

def fade(x, a=.002, b=.012):
    i,j=ns(a),ns(b)
    k=tuple([slice(None)]+[None]*(x.ndim-1))
    if i: x[:i] *= (.5-.5*np.cos(np.linspace(0,np.pi,i)))[k]
    if j: x[-j:] *= (.5+.5*np.cos(np.linspace(0,np.pi,j)))[k]
    return x

def gain(x, points):
    g=np.interp(np.arange(len(x)), [ns(p[0]) for p in points], [p[1] for p in points])
    return x*(g[:,None] if x.ndim==2 else g)

def room(x, wet=.20, rt=.78, seed=438):
    """Synthetic stereo room with soft, high-frequency damped tails."""
    rng=np.random.default_rng(seed)
    mono=fil(x.mean(axis=1),180,8800)
    q=axis(rt)
    summed=x.copy()
    for ch in range(2):
        ir=rng.normal(size=len(q))
        p=fil(ir,100,5500)*np.exp(-11*q/rt) + 1.8*fil(ir,150,1900)*np.exp(-6*q/rt)
        p *= np.clip((q-.024)/.029,0,1)
        p *= .79/np.linalg.norm(p)
        for t,g in ((.015,.3),(.022,-.28),(.031,.23),(.045,.2),(.063,.16),(.076,-.1)):
            p[ns(t+rng.uniform(-.004,.004))] += g
        summed[:,ch] += wet*signal.oaconvolve(mono,p)[:len(x)]
    return summed

def export(x,name):
    x=fade(x,.005,.05)
    print('stem',name,'peak',dbfs(pk(x)),'rms',dbfs(rms(x)))
    print('per second dBFS ',dbfs(np.sqrt((x.reshape(32,-1)**2).mean(axis=1))).tolist())
    if pk(x)>.955: raise ValueError('headroom')
    sf.write(str(DEST/name),x,SR,subtype='PCM_24')
