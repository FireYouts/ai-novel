"""《逆光》V2.2. Rebuild 48 kHz / 24-bit stems with the original song timeline."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "storyboard-video/t-20261215-073430-5d31b3e7"))
import afterglow_sound as fx

FPS, RATE, START = 60, fx.SR, 3598800
N = 1869 * (RATE // FPS)
DEST = ROOT / "exports"
SONG_GAIN = -4.75


def opening(s):
    # One thin, sustained interval under the diagonal split. No movement before the eye opens.
    s.spot("对视", 0, "")
    for ratio, pan, level in [(3, -.36, -25), (4, .34, -28)]:
        s.put(0, fx.metal(.50, fx.F * ratio, [(1, 1), (1.007, .29), (2, .13)], .135, .021),
              level, pan, 1, .20)
    s.spot("睁眼", 36/FPS, "")
    s.clip(.526, 167.195, 167.787, -12.5, -.04, 270, 9600, (.012, .095), send=.083)
    s.space(.72, 1.22, .094, .16)

    # One cuff, on the first pull only.
    t = fx.clock(.36)
    grain = fx.noise(t, 1300, 7480) * (.85 + .17*np.sin(491*t) + .19*np.sin(739*t))
    cuff = grain * (fx.puff(t, .09, .031, .027) + .73*fx.puff(t, .162, .021, .056))
    grip = fx.noise(t, 428, 1890)*np.exp(-t/.026) + .47*fx.noise(t, 2390, 5620)*np.exp(-t/.012)
    for frame, pan, level, room in [(182, (.35, -.49), -12.9, 0)]:
        at = frame/FPS
        s.spot("手套收紧", at, "")
        s.put(at-.113, cuff, level, pan, room, .12 + room*.18)
        s.put(at, fx.edge(grip, .0018, .014), level-.7, -.08, room, .11 + room*.17)
        s.space(at, 1.21, .050, .078)
    s.spot("拉离画面", 190/FPS, "")
    s.put(182/FPS-.021, fx.air(.49, .145, .87), -19.8, (.17, -.67), send=.13)

    s.spot("广场与高塔", 304/FPS, "")
    s.put(3.51, fx.edge(fx.breeze(3.95), .85, .71), -28.5, (.14, -.29), 1, .16)
    s.put(304/FPS-.295, fx.air(.64, .295, 1.21, .18), -14.2, (.96, -.95), send=.13)
    s.put(5.09, fx.air(.41, .148, .62), -21, (-.25, -.84), send=.24)
    s.space(304/FPS, .91, .072, .146)
    s.put(6.03, fx.metal(1.23, fx.F*2, [(1, 1), (1.5, .38), (2.01, .11)], .31, .09),
          -30, .13, 1, .41)

    s.spot("红影", 458/FPS, "")
    t = fx.clock(1.43)
    shade = fx.slide(t, 228, 112, .32) + .65*fx.noise(t, 116, 314)
    s.put(7.31, shade*fx.puff(t, .365, .164, .358), -20.2, .16, 1, .15)
    s.put(7.56, fx.air(.74, .29, 1.67, .24), -19.7, (.65, -.49), 1, .15)
    s.spot("瞳光", 522/FPS, "")
    s.put(8.70, fx.metal(.83, fx.F*4, [(1, 1), (1.009, .44), (1.5, .25), (2.01, .21)], .17),
          -22.5, -.16, 1, .35)


# The foot contact, the red current and the shatter keep their V2.1 timing.
sys.path.insert(0,str(ROOT.parent/'t-20261216-113602-2d904798'))
from mix21 import sole, sweep, shatter, call


def reveal(s):
    # Follow the luminous brush across the freeze in the rhythm, then cut to near silence.
    s.spot("蓝白笔触掠过", 678/FPS, "")
    s.put(10.915,fx.air(.79,.347,1.12,.18),-19.2,(-.73,.69),1,.18)
    s.spot("肩膀撤回，衣袖展开",739/FPS,"")
    s.put(12.25,fx.air(.405,.102,.81,.22),-20.9,(.51,-.62),0,.12)
    s.spot("门隙收光",1302/FPS,"")
    s.put(21.625,fx.air(.352,.17,1.29,.18),-21.6,(-.04,.04),0,.08)


def birds(s):
    s.spot("掠过高塔", 1548/FPS, "")
    s.put(25.49, fx.edge(fx.breeze(4.83), .34, 1.54), -26.5, (.21, -.23), 1, .19)
    for frame, pan, level, scale in [(1548, .81, -16.2, 1.04), (1567, .48, -13.3, 1.1),
                                     (1598, -.26, -21, .77)]:
        s.put(frame/FPS-.062*scale, fx.feather(scale), level, (pan+.12, pan-.22), 1, .22)
    s.put(1572/FPS, call(.153, 2025), -25.6, (.04, -.17), 1, .61)
    s.put(1628/FPS, call(.127, 1864), -28.0, -.42, 1, .61)
    s.space(26.14, 1.16, .166, .148)
    s.spot("题字", 1714/FPS, "")
    for p, r, v in [(-.31, 2, -33), (.16, 3, -35)]:
        s.put(28.54, fx.metal(2.12, fx.F*r, [(1, 1), (1.501, .21), (2, .09)], .414, .115),
              v, p, 1, .46)


def render():
    fx.COUNT = N
    fx.rng = np.random.default_rng(482106)
    stage = fx.Stage()
    for part in (opening, sole, sweep, shatter, birds, reveal):
        part(stage)
    import json
    (ROOT/'results/拟音定位.json').write_text(json.dumps(stage.log,ensure_ascii=False,indent=2)+chr(10),encoding='utf8')
    effects = stage.render()
    effects = signal.sosfiltfilt(signal.butter(2, 98, "highpass", fs=RATE, output="sos"), effects, axis=0)
    music = fx.read(fx.SONG, START, START+N)
    if not 0 <= N-len(music) <= 800:
        raise ValueError("请检查配乐的采样率与长度")
    print("padding", N-len(music))
    music = np.pad(music, ((0, N-len(music)), (0, 0)))
    for first, stop, amount, cutoff in [(1240, 1302, .4, 4270)]:
        portion = music[first*800:stop*800]
        low = signal.sosfiltfilt(signal.butter(2, cutoff, fs=RATE, output="sos"), portion, axis=0)
        portion += (low-portion) * fx.edge(np.ones(len(portion)), .119, .133)[:, None] * amount
    music = fx.edge(music, .005, .076)*fx.db(SONG_GAIN + stage.gain)[:, None]

    # Four-fold intersample analysis. A single gain envelope preserves stereo and stem summing.
    peak = np.zeros(N)
    for channel in (music+effects).T:
        oversampled = signal.resample_poly(channel, 4, 1, window=("kaiser", 8.6))
        peak = np.maximum(peak, abs(oversampled.reshape(N, 4)).max(axis=1))
    peak = ndimage.maximum_filter1d(peak, fx.ix(.007))
    trim = ndimage.uniform_filter1d(np.maximum(0, 20*np.log10(np.maximum(peak, 1.e-8))+2.3), fx.ix(.005))
    print("max trim dB", round(trim.max(), 3), "above .1 dB %", round(100*np.mean(trim>.1), 3))
    gain = fx.db(-trim)[:, None]
    a, b = [np.rint(x*gain*2**23).astype(np.int32) for x in (music, effects)]
    return {"配乐": a, "音效": b, "混音": a+b}


def mix():
    DEST.mkdir(exist_ok=True)
    for label, stem in render().items():
        path = DEST / f"逆光V2.2-{label}.flac"
        if np.max(abs(stem)) >= 2**23:
            raise ValueError("电平越界")
        audio = stem << 8
        if path.exists():
            old, rate = sf.read(path, dtype="int32")
            if rate != RATE or not np.array_equal(old, audio):
                raise FileExistsError(f"已有其他版本，请另存 {path}")
        else:
            sf.write(path, audio, RATE, subtype="PCM_24")
        print(label, len(stem), "peak dBFS", round(20*np.log10(abs(stem).max()/2**23), 3))


if __name__ == "__main__":
    mix()
