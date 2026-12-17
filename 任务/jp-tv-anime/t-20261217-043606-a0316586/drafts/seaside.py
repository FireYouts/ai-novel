"""Procedural sea, footsteps on a jetty, and cloth. No samples or voice.

py -3 seaside.py --frames 282 --turn 32 --gust 224
All cues are zero-based frames at 24 fps. Use --name for alternate cuts.
"""
import argparse
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile


SR = 48000
FPS = 24
ROOT = Path(__file__).resolve().parents[1]


def rms(x):
    return np.sqrt(np.mean(x * x))


def noise(rng, n, lo, hi):
    sos = signal.butter(3, (lo, hi), 'bandpass', output='sos', fs=SR)
    x = signal.sosfilt(sos, rng.standard_normal(n))
    return x / rms(x)


def pulse(t, at, rise, decay):
    # Different widths on either side of the crest.
    return np.exp(-((t - at) / np.where(t < at, rise, decay))**2)


def pan(x, pos):
    angle = (1 + pos) * (np.pi / 4)
    return np.column_stack((x * np.cos(angle), x * np.sin(angle)))


def coast(t, gust):
    rng = np.random.default_rng(77160)
    out = np.zeros((len(t), 2))
    # A wave runs along the shore. The broken edge reaches the other ear
    # slightly later. Lower surge precedes the foam and its quieter return.
    for side in (-.87, .08, .84):
        n = len(t)
        pressure = noise(rng, n, 78, 338)
        air = noise(rng, n, 275, 1320)
        fizz = noise(rng, n, 1000, 5750)
        chop = np.clip(1 + .14 * noise(rng, n, 3, 16), .38, 1.66)
        wind = pulse(t, gust - .09 + side*.13, .62, .91)
        draft = (.74 + .16 * noise(rng, n, .3, 1.9) + .69 * wind)
        bed = draft * (.38 * pressure + .32 * air + .046 * fizz)
        for at, size, velocity in [(-.3, .6, .21), (2.03, .92, -.2),
                                   (5.84, .66, .24), (9.52, .82, .18),
                                   (13.47, .62, -.23)]:
            crest = at + velocity * side + rng.uniform(-.08, .08)
            swell = pulse(t, crest - .35, .81, .76)
            wash = pulse(t, crest, .24, .87)
            wash += .44 * pulse(t, crest + .4, .17, .64)
            wash += .22 * pulse(t, crest + 1.12, .41, .67)
            bed += size * (.46 * pressure * swell
                           + chop * wash * (.53 * air + .36 * fizz))
        out += pan(bed, side)
    return out / rms(out)


def plank(rng, pitch):
    """A heel, then a quieter toe, each exciting the same short-lived modes."""
    x = np.zeros(round(.46 * SR))
    for delay, strength in [(0, 1), (.064 + rng.uniform(-.009, .009), .39)]:
        start = round(delay * SR)
        t = np.arange(len(x) - start) / SR
        y = np.zeros_like(t)
        for hz, gain, life in [(108, 1.0, .061), (168, .62, .044),
                               (248, .64, .042), (421, .36, .031),
                               (673, .25, .023), (1060, .24, .018)]:
            y += gain * np.sin(2*np.pi*hz*pitch*t) * np.exp(-t/life)
        y += noise(rng, len(t), 123, 820) * np.exp(-t/.027)
        y += .58 * noise(rng, len(t), 703, 3120) * np.exp(-t/.015)
        x[start:] += strength * y * (1 - np.exp(-t/.0018))
    t = np.arange(len(x))/SR
    x += .17 * noise(rng, len(t), 730, 3900) * pulse(t, .087, .032, .046)
    return x / rms(x[:int(.11 * SR)])


def render(frames, turn, gust, side):
    t = np.arange(frames * (SR // FPS)) / SR
    out = coast(t, gust)
    rng = np.random.default_rng(28331)

    def place(at, buf):
        a = round(at * SR)
        i, j = max(0, a), min(len(out), a+len(buf))
        if j > i:
            out[i:j] += buf[i-a:j-a]

    for at, pitch, amp, azimuth in [(.55, 1, 2.45, .52), (.90, .933, 3.14, .36)]:
        step = plank(rng, pitch) * amp
        place(at, pan(step, side * azimuth))
        place(at + .018, pan(step*.13, -side*.39))
        place(at + .057, pan(step*.064, side*.13))

    # Near cloth swishes, with irregular folds and a softer second beat.
    for at, span, amp, pos in [(turn, .42, 1.66, -.18), (turn+.19, .31, .85, .02),
                               (gust, .58, 1.12, .17), (gust+.38, .35, .83, -.23),
                               (gust+.71, .25, .43, -.16)]:
        n = round(span*SR)
        dt = np.arange(n)/SR
        env = np.sin(dt*np.pi/span)**2
        corrugation = np.clip(1 + .26 * noise(rng, n, 14, 74), .12, 1.9)
        grain = .81 * noise(rng, n, 340, 1350) + .47 * noise(rng, n, 1440, 4550)
        place(at-.45*span, pan(amp*env*corrugation*grain, pos))
    fade = np.clip(np.minimum(t/.14, (t[-1]-t)/.36), 0, 1)
    out *= np.sin(fade[:, None]*np.pi/2)**2
    return out * (10**(-32/20) / rms(out))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--frames', type=int, default=282)
    p.add_argument('--turn', type=int, default=32)
    p.add_argument('--gust', type=int, default=224)
    p.add_argument('--steps-from', choices=['left', 'right'], default='right')
    p.add_argument('--name', default='seaside')
    a = p.parse_args()
    if not (24 <= a.frames and 0 <= a.turn < a.frames and 0 <= a.gust < a.frames):
        p.error('At least 24 frames required. Turn and gust must fall inside the cut.')
    if not a.name or Path(a.name).name != a.name:
        p.error('Use a simple file stem.')
    dest = ROOT / 'inputs' / 'sea' / (a.name + '.wav')
    dest.parent.mkdir(exist_ok=True, parents=True)
    audio = render(a.frames, a.turn / FPS, a.gust / FPS, 1 if a.steps_from == 'right' else -1)
    peak = np.max(np.abs(audio))
    if not 0 < peak < 1:
        raise ValueError('Unsafe peak')
    with dest.open('xb') as f:
        wavfile.write(f, SR, np.rint(32767*audio).astype('int16'))
    print(dest, len(audio), f'RMS {20*np.log10(rms(audio)):.2f}, peak {20*np.log10(peak):.2f} dBFS')


if __name__ == '__main__':
    main()
