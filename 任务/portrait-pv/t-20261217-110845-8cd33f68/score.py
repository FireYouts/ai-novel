"""Original 12-second cue. Run with a fresh WAV destination."""
import sys
import wave
import numpy as np

rate = 48000
t = np.arange(12*rate)/rate
rng = np.random.default_rng(709)
mix = np.zeros_like(t)
tau = np.pi*2


def tone(start, midi, level, attack, decay, harmonics=(1, .28, .13)):
    u = np.maximum(0, t-start)
    env = (1-np.exp(-u/attack))*np.exp(-u/decay)
    phase = tau*440*2**((midi-69)/12)*u
    for k, strength in enumerate(harmonics, 1):
        mix[:] += level*strength*env*np.sin(phase*k + .0015*k*phase*np.exp(-u))


def swell(at):
    u = np.maximum(t-at, 0)
    mix[:] += .36*np.sin(tau*(41*u + 3*(1-np.exp(-u*26))))*np.exp(-5*u)
    wind = np.convolve(rng.normal(size=len(t)), np.ones(44)/44, mode="same")
    mix[:] += wind*.33*np.exp(-abs(t-at)*3)


for at, chord in [(0, (38,45,53,64)), (2.4,(34,41,50,57)), (4.8,(36,43,52,62)),
                  (7.2,(41,48,55,57,64)), (9.6,(41,48,57,60))]:
    for i, note in enumerate(chord):
        tone(at+.038*i, note, .25/(1+.36*i), .14, 1.52, (1,.23))
for at, note in [(0,74),(.9,69),(1.8,72),(2.4,77),(3.6,76),(4.8,72),(5.4,67),
                 (6,69),(6.6,72),(6.9,76),(7.2,81),(8.4,79),(9,76),(9.6,77),(10.2,72)]:
    tone(at, note, .185, .008, .6, (1,.34,.17,.08))
    tone(at+.016, note+12, .04, .012, .35)
for cut in (2.4,4.8,7.2,9.6):
    swell(cut)
stereo = np.stack([mix + .23*np.pad(mix[:-delay], (delay,0)) for delay in (14400,21600)], axis=1)
stereo *= np.minimum(1, (12-t[:,None])/1.45)**2
with open(sys.argv[1], "xb") as file, wave.open(file, "wb") as out:
    out.setparams((2,2,rate,0,"NONE",""))
    out.writeframes((stereo/np.max(abs(stereo))*27000).astype("<i2").tobytes())
