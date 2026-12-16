"""《逆光》V2.1. Rebuild 48 kHz / 24-bit stems with the original song timeline."""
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

    # The same textured cuff passes twice. The repeat is narrower, placed further away.
    t = fx.clock(.36)
    grain = fx.noise(t, 1300, 7480) * (.85 + .17*np.sin(491*t) + .19*np.sin(739*t))
    cuff = grain * (fx.puff(t, .09, .031, .027) + .73*fx.puff(t, .162, .021, .056))
    grip = fx.noise(t, 428, 1890)*np.exp(-t/.026) + .47*fx.noise(t, 2390, 5620)*np.exp(-t/.012)
    for frame, pan, level, room in [(182, (.35, -.49), -12.9, 0), (732, (.18, -.26), -15.1, 1)]:
        at = frame/FPS
        s.spot("手套收紧", at, "")
        s.put(at-.113, cuff, level, pan, room, .12 + room*.18)
        s.put(at, fx.edge(grip, .0018, .014), level-.7, -.08, room, .11 + room*.17)
        s.space(at, 1.21, .050, .078)
    s.spot("拉离画面", 190/FPS, "")
    s.put(182/FPS-.021, fx.air(.49, .145, .87), -19.8, (.17, -.67), send=.13)

    s.spot("广场与高塔", 316/FPS, "")
    s.put(3.51, fx.edge(fx.breeze(3.95), .85, .71), -28.5, (.14, -.29), 1, .16)
    s.put(316/FPS-.295, fx.air(.64, .295, 1.21, .18), -12.3, (.96, -.95), send=.13)
    s.put(5.28, fx.air(.41, .148, .62), -21, (-.25, -.84), send=.24)
    s.space(316/FPS, .91, .072, .146)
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


def sole(s):
    # The front edge of the source sample peaks 18.5 ms after its cut.
    at = 590/FPS
    s.spot("抬脚与触地", at, "")
    s.put(at-.52, fx.air(.465, .159, .76)[::-1], -19, (.28, -.15), send=.09)
    s.clip(at-.0185, 1.125, 1.268, -7.4, -.15, 160, 7320, (.006, .057), send=.15)
    s.clip(at+.008, .107, .261, -15.2, -.19, 304, 8500, (.005, .060), speed=1.14, send=.12)
    t = fx.clock(.145)
    heel = (.58*fx.slide(t, 458, 174, .012)*np.exp(-t/.048)
            + .38*fx.noise(t, 720, 2700)*np.exp(-t/.018)
            + .28*fx.noise(t, 2110, 8400)*np.exp(-t/.006))
    s.put(at+.005, fx.edge(heel, .00048, .035), -10.3, -.15, 0, .15)
    s.put(at+.004, fx.metal(.12, 974, [(1, .55), (1.88, 1), (3.28, .74)], .017, .0005),
          -11.3, -.17, 0, .21)
    s.space(at+.004, 2.89, .046, .046)

    s.spot("蓝焰", 598/FPS, "")
    s.put(598/FPS, fx.impact(.83, 1.41, .81), -13.2, 0, 1, .24)
    for side in [-1, 1]:
        s.put(10.016, fx.air(.75, .158+.015*side, 1.38), -17.2, (.03*side, .95*side), 1, .26)
    s.space(10.061, .65, .031, .167)


def sweep(s):
    s.spot("白星", 879/FPS, "")
    t = fx.clock(.52)
    star = fx.noise(t, 1530, 7110)*np.exp(-t/.085) + .56*fx.slide(t, 3520, 769, .045)*np.exp(-t/.084)
    s.put(879/FPS, fx.edge(star, .0006, .012), -12.7, -.55, 1, .33)
    s.put(14.69, fx.air(.87, .306, 1.38, .16), -14.5, (-.83, .91), 1, .22)
    s.space(14.67, .76, .048, .158)

    # The instruments stop briefly here. Let the counter-moving air cross the frame,
    # then clear the low midrange as the bass comes back.
    s.spot("两股风", 1000/FPS, "")
    s.put(16.17, fx.air(.67, .287, .94, .32), -15.7, (.83, -.83), 1, .18)
    s.put(16.462, fx.air(.625, .283, .72, .12), -16.8, (-.86, .78), send=.13)
    s.put(16.525, fx.air(.736, .304, 1.53, .39), -15.1, (.87, -.78), 1, .23)
    s.space(16.77, .68, .091, .122)
    s.spot("突围", 1160/FPS, "")
    s.put(18.897, fx.air(.85, .37, 1.46, .43), -13, (.91, -.79), 1, .21)
    s.put(1160/FPS, fx.impact(.55, 1.92, .41), -15.1, -.10, 0, .21)
    s.space(19.288, .88, .074, .101)

    s.spot("门与竖光", 1248/FPS, "")
    s.clip(20.724, 174.772, 175.46, -15, 0, 315, 7560, (.053, .089), send=.24, room=1)
    s.put(20.803, fx.metal(1.31, fx.F, [(1, .79), (1.50, .55), (3, .22)], .36, .074),
          -25, .23, 1, .34)
    s.space(21.068, 1.12, .188, .278)
    s.put(21.53, fx.air(.425, .207, .63, .31), -17.2, (.08, -.06), 0, .13)
    t = fx.clock(.36)
    pin = fx.metal(.36, fx.F*1.5, [(1, .18), (2.7, .41), (4.3, .58), (4.38, .32)], .078)
    pin += fx.edge(.94*fx.noise(t, 1310, 7200)*np.exp(-t/.02), .0005, .014)
    s.put(1318/FPS, pin, -13.5, 0, 0, .27)
    s.clip(22.70, 242.842, 243.439, -19.7, (.73, -.65), 1960, 8950, (.03, .14), send=.22)


def shatter(s):
    s.spot("反相与碎光", 1442/FPS, "")
    s.put(23.69, fx.air(.44, .281, 1.03, .21), -17.4, (.25, 0.), send=.12)
    s.put(1442/FPS, fx.impact(1.18, 1.11, .91), -12.5, 0, 1, .32)
    s.space(24.07, 1.04, .078, .143)
    s.clip(1462/FPS-.019, 242.345, 243.776, -13.6, 0, 1650, 9750, (.019, .39), send=.22, room=1)
    for i in range(15):
        u = (i/15)**1.32
        pan = (-1)**i*fx.rng.uniform(.32, .91)
        hz = fx.rng.choice([fx.F*3, fx.F*4, fx.F*6, fx.F*8])*fx.rng.uniform(.985, 1.015)
        s.put(1462/FPS+.015+u*1.31,
              fx.metal(.24, hz, [(1, 1), (1.47, .55), (2.87, .22)], fx.rng.uniform(.021, .061)),
              -24-u*9, pan, 1, .31)
    s.space(24.53, .79, .117, .225)


def call(d, pitch):
    t = fx.clock(d)
    f = np.interp(t/d, [0, .23, .51, .76, 1], [1.04, 1.18, 1.22, 1., .79])
    phase = np.cumsum(pitch*f*(1+.013*np.sin(207*t))) * (2*np.pi/RATE)
    tone = np.sin(phase) + .16*np.sin(phase*2) + .13*fx.noise(t, 1810, 3950)
    return fx.edge(tone*fx.puff(t, d*.39, d*.21, d*.28), .024, .036)


def birds(s):
    s.spot("掠过高塔", 1546/FPS, "")
    s.put(25.49, fx.edge(fx.breeze(4.83), .34, 1.54), -26.5, (.21, -.23), 1, .19)
    for frame, pan, level, scale in [(1547, .81, -14, 1.04), (1566, .48, -11.2, 1.1),
                                     (1597, -.26, -21, .77)]:
        s.put(frame/FPS-.062*scale, fx.feather(scale), level, (pan+.12, pan-.22), 1, .22)
    s.put(1571/FPS, call(.153, 2025), -25.6, (.04, -.17), 1, .61)
    s.put(1628/FPS, call(.127, 1864), -28.0, -.42, 1, .61)
    s.space(26.14, 1.16, .166, .148)
    s.spot("题字", 1705/FPS, "")
    for p, r, v in [(-.31, 2, -33), (.16, 3, -35)]:
        s.put(28.54, fx.metal(2.12, fx.F*r, [(1, 1), (1.501, .21), (2, .09)], .414, .115),
              v, p, 1, .46)


def render():
    fx.COUNT = N
    fx.rng = np.random.default_rng(482106)
    stage = fx.Stage()
    for part in (opening, sole, sweep, shatter, birds):
        part(stage)
    effects = stage.render()
    effects = signal.sosfiltfilt(signal.butter(2, 98, "highpass", fs=RATE, output="sos"), effects, axis=0)
    music = fx.read(fx.SONG, START, START+N)
    if not 0 <= N-len(music) <= 800:
        raise ValueError("请检查配乐的采样率与长度")
    print("padding", N-len(music))
    music = np.pad(music, ((0, N-len(music)), (0, 0)))
    for first, stop, amount, cutoff in [(705, 744, .39, 3870), (1240, 1300, .52, 4270)]:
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
        path = DEST / f"逆光V2.1-{label}.flac"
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
