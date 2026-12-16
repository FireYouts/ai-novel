"""Summer platform: original procedural stereo sound design, frame cues at 24 fps.

The dry voice is kept independent of the mix. No synthesis engine, network or
model is required to rebuild the Foley, ambience and final mix from that WAV.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile


SR = 48000
SPF = SR // 24
TAU = 2 * np.pi


def scale(x, db):
    rms = np.sqrt(np.mean(x*x))
    if not np.isfinite(rms) or rms < 1e-9:
        raise ValueError("silent or invalid source")
    return x * (10**(db/20) / rms)


def band(x, lo, hi):
    return signal.sosfilt(signal.butter(3, [lo, hi], btype="bandpass", fs=SR, output="sos"), x)


def pan(samples, position):
    angle = (position + 1) * (np.pi/4)
    return np.column_stack((samples*np.cos(angle), samples*np.sin(angle)))


def env(t, start, rise, hold, fall):
    """Smooth attack and release without clicks even on very short Foley hits."""
    x = np.minimum((t-start) / rise, (start+rise+hold+fall-t) / fall)
    return np.sin(np.clip(x, 0, 1) * np.pi/2)**2


def ambience(t, rng):
    n = len(t)
    # Distant, broad wind with slow surges under a stationary platform roof.
    room = np.zeros((n, 2))
    for p in (-.90, .70):
        breeze = (scale(band(rng.normal(size=n), 110, 620), -40)
                  + scale(band(rng.normal(size=n), 510, 3100), -51))
        room += pan(breeze*(.79+.22*np.sin(1.8*t+1.7*p)+.11*np.sin(3.2*t)), p)
    # Several independent insects: chirp packets, individually drifting pitches
    # and a low level of broad-band buzz rather than a sustained high whistle.
    for p, frequency, phase in [(-.75, 4260, .2), (.2, 3540, 2.7), (.81, 5120, 5.1)]:
        buzz = band(rng.normal(size=n), frequency-450, frequency+300)
        hz = frequency + 115*np.sin(5.8*t+phase) + 44*np.sin(12.4*t)
        carrier = np.sin(np.cumsum(hz)*TAU/SR)
        packets = (.5+.5*np.cos(TAU*(58+5*p)*t + 2.8*np.sin(20*t+phase)))**2
        wave = .51 + .36*np.sin((2.2+p)*t+phase) + .11*np.sin(14*t+phase)
        swarm = (.33+.67*packets) * wave * (.41*buzz + .021*carrier)
        room += pan(scale(swarm, -53), p)
    # Low distant rolling noise crossing the perspective plus double rail joints.
    progress = t / (n/SR)
    swell = .14+.86*np.sin(np.pi*progress)**2
    side = .38 - progress*.86
    train = scale(band(rng.normal(size=n), 52, 165), -37)
    train += scale(band(rng.normal(size=n), 270, 1270), -48)
    train += .0028*np.sin(TAU*(182*t-4*t*progress))
    room += pan(train*swell, side)
    for contact in np.arange(.17, t[-1], .81):
        for onset in [contact, contact+.119]:
            i = round(onset*SR)
            if i >= n:
                break
            dt = np.arange(min(n-i, SR//5))/SR
            impact = (np.sin(162*TAU*dt) + .4*np.sin(427*TAU*dt)
                      + rng.normal(size=len(dt))*.052) * np.exp(-34*dt)
            room[i:i+len(dt)] += pan(impact*.009*swell[i], side[i])
    return room*1.3


def foley(length, cues, rng):
    track = np.zeros((length, 2))

    def brush(event, offset, span, db, pos, end, low, high):
        start = round(cues[event]*SPF + offset*SR)
        t = np.arange(round(span*SR))/SR
        grain = band(rng.normal(size=len(t)), low, high)
        breath = band(rng.normal(size=len(t)), 12, 80)
        amplitude = env(t, 0, span*.36, 0, span*.64)
        shape = scale(grain*(1 + .28*scale(breath, 0)), db)*amplitude
        part = pan(shape, np.linspace(pos, end, len(t)))
        a, b = max(0, start), min(length, start+len(t))
        track[a:b] += part[a-start:b-start]

    brush("turn", -.09, .38, -34, -.2, -.05, 750, 4300)
    brush("turn", .09, .27, -39, -.08, .01, 220, 950)
    if "reach" not in cues:
        return track
    brush("reach", -.11, .43, -31, -.25, .14, 260, 1420)
    brush("reach", .06, .25, -36, -.16, .2, 1560, 4990)
    brush("handoff", -.12, .21, -29, .18, .32, 470, 2750)
    brush("handoff", -.016, .045, -30, .32, .32, 980, 5700)
    brush("handoff", .06, .135, -35, .32, .42, 350, 1560)
    brush("returning", -.04, .37, -35, .22, -.14, 320, 1850)
    return track


def dry_voice(path):
    rate, x = wavfile.read(path)
    if x.ndim != 1 or rate < 16000 or not len(x):
        raise ValueError("D01 requires a mono WAV at 16kHz or higher")
    if np.ptp(x.astype(float)) == 0:
        raise ValueError("empty speech")
    d = math.gcd(SR, rate)
    x = signal.resample_poly(x.astype(float), SR//d, rate//d)
    x = band(x, 98, 8400)
    # Preserve the quiet initial consonant and the tail before applying fades.
    active = np.flatnonzero(np.abs(x) > .008 * np.max(np.abs(x)))
    if not len(active):
        raise ValueError("empty speech")
    x = scale(x[max(0, active[0]-1200):active[-1]+3600], -15.3)
    t = np.arange(len(x))/SR
    return np.tanh(1.22*x)*env(t, 0, .003, max(0, len(t)/SR-.018), .015)


def voice_space(length, frame, dry, rng):
    start = frame*SPF
    end = start+len(dry)
    if end > length:
        raise ValueError("D01 would be cut off")
    track = np.zeros((length, 2))
    track[start:end] = pan(dry, .26)
    # Early reflections from the canopy and opposite platform, then a short tail.
    for ear, offset in enumerate((.021, .015)):
        t = np.arange(round(.52*SR))/SR
        ir = band(rng.normal(size=len(t)), 280, 5100) * np.exp(-12*t)
        ir *= .125 / np.linalg.norm(ir)
        ir[round(.011*SR)] += .103
        ir[round(.051*SR)] += .083
        diffuse = signal.fftconvolve(dry, ir)
        i = start + round(SR*offset)
        n = min(len(diffuse), length-i)
        track[i:i+n, ear] += diffuse[:n]
    return track


def mix(root, frames, cues, *, seed=731, voice="D01.wav", folder="mix"):
    root = Path(root)
    keys = ("call", "turn", "reach", "handoff", "returning")
    if set(cues) not in (set(keys[:2]), set(keys)):
        raise ValueError("give call + turn, with optional reach + handoff + returning as a group")
    points = [cues[k] for k in keys if k in cues]
    if (type(frames) is not int or not 24 <= frames <= 24*120
            or not all(type(k) is int and 0 <= k < frames for k in points)
            or points != sorted(set(points))):
        raise ValueError("expected ordered 24 fps cues within a 1–120 second cut")
    source = root / voice
    out = root / folder
    if source.parent != root or out.parent != root or out.name in ("", ".."):
        raise ValueError("use simple filenames inside audio directory")
    if out.exists():
        raise FileExistsError(out)
    rng = np.random.default_rng(seed)
    n = frames*SPF
    dry = dry_voice(source)
    speech = voice_space(n, cues["call"], dry, rng)
    effects = foley(n, cues, rng)
    t = np.arange(n) / SR
    room = ambience(t, rng)
    duck = env(t, cues["call"]/24-.13, .13, len(dry)/SR, .24)
    room *= (1-.36*duck[:, None])*env(t, 0, .075, n/SR-.42, .345)[:, None]
    total = speech+effects+room
    gain = min(1.35, .81 / max(np.abs(x).max() for x in (total, speech, effects, room)))
    info = dict(fps=24, frames=frames, sample_rate=SR, seed=seed, cues=cues, source=voice,
                source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                dry_frames=math.ceil(len(dry)/SPF), gain=float(gain), tracks={})
    out.mkdir()
    for key, samples in [("station", room), ("foley", effects), ("voice", speech), ("mix", total)]:
        x = gain*samples
        wavfile.write(out / (key+".wav"), SR, np.rint(x*32767).astype("<i2"))
        info["tracks"][key] = dict(peak=float(np.abs(x).max()), rms=float(np.sqrt(np.mean(x*x))))
    (out / "cues.json").write_text(json.dumps(info, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    m = commands.add_parser("mix")
    m.add_argument("root", type=Path)
    m.add_argument("--frames", type=int, required=True)
    for key in ("call", "turn", "reach", "handoff", "returning"):
        m.add_argument("--"+key, type=int, required=key in ("call", "turn"))
    m.add_argument("--voice", default="D01.wav")
    m.add_argument("--folder", default="mix")
    m.add_argument("--seed", type=int, default=731)
    args = vars(parser.parse_args())
    args.pop("command")
    cues = {k: args.pop(k) for k in ("call", "turn", "reach", "handoff", "returning")}
    print(json.dumps(mix(cues={k: v for k, v in cues.items() if v is not None}, **args),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as err:
        sys.exit(str(err))
