"""Rebuild the 31.15 s V2 mix from the local song, original Foley and procedural returns."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parents[1] / "storyboard-video/t-20261215-073430-5d31b3e7"
sys.path.insert(0, str(OLD))
import afterglow_sound as fx


RATE = fx.SR
SAMPLES = 1869 * 800
START = 3598800  # 74.975 s, counted after resampling to 48 kHz
DEST = ROOT / "exports"
SYNCS = {
    "睁眼": 50, "牵手": 186, "近景掠过": 266, "塔顶和飞鸟": 316,
    "红影": 458, "眼中反光": 522, "鞋底触地": 590, "蓝光": 598, "白星破开": 879,
    "红潮突围": 1160, "光尖落地": 1318, "终场反相": 1442, "碎片": 1462,
    "暖光": 1583, "回望": 1705,
}


class Stage(fx.Stage):
    """Re-spot individual dry cues before generating reflections."""

    def spot(self, name, time, note):
        self.name = name
        self.skip = name == "门开向广场"
        self.delta = SYNCS[name] / 60 - time if name in SYNCS else 0
        if not self.skip:
            super().spot(name, time + self.delta, note)

    def put(self, start, wave, level, *args, **kwargs):
        if self.skip:
            return
        # The eye glint moved later. The last swell still ends before the sole hits.
        if self.name == "眼中反光" and start == 17.9:
            start -= .10
        # Let the original contact read a little more clearly than the synthetic heel.
        if self.name == "鞋底触地":
            level -= 2.6 if start >= 18.60 else .9
        level += {"牵手": 2.2, "近景掠过": -1.5, "红影": -2.0, "蓝光": -1.4,
                  "睁眼": .8, "终场反相": -1.3, "碎片": -1.4, "回望": 2.5}.get(self.name, 0)
        super().put(start + self.delta, wave, level, *args, **kwargs)

    def space(self, at, amount, before, after):
        if not self.skip:
            super().space(at + self.delta, amount * (.78 if self.name == "鞋底触地" else 1),
                          before, after)


def perspective(stage):
    # A dry, close gesture returns briefly in a more distant acoustic.
    t = fx.clock(.39)
    cuff = fx.noise(t, 1240, 7480) * (fx.puff(t, .089, .019, .038) +
                                      .77 * fx.puff(t, .154, .024, .052))
    cuff *= .84 + .15 * np.sin(t * 490) + .22 * np.sin(731 * t)
    clasp = fx.edge(fx.noise(t, 335, 1490) * np.exp(-t/.022), .001, .08)
    for frame, balance, gain, space in [(186, (.26, -.45), 0, 0), (720, (.17, -.34), 1.5, 1)]:
        at = frame / 60
        stage.spot("手套擦过", at, "")
        stage.put(at - .097, cuff, -18 + gain, balance, space, .21 + space * .08)
        stage.put(at + .016, clasp, -19 + gain, -.12, space, .16)
        stage.space(at, 1.1, .041, .079)
    # Repeated thin glass overtone for the two appearances of the red silhouettes.
    for frame in (0, 1090):
        at = frame / 60
        stage.spot("红眼", at, "")
        chime = fx.metal(.48, fx.F * 3, [(1, .68), (1.014, .44), (2.016, .29)], .116, .026)
        stage.put(at, chime, -21.8, (.16, -.06), 1, .36)
        stage.put(at, fx.air(.43, .071, .93, .31), -17.7, (-.11, .24), 0, .10)
    stage.spot("回身", .3, "")
    stage.put(.203, fx.air(.56, .225, 1.06, .44), -16.3, (.66, -.46), 0, .13)
    stage.space(.825, 1.28, .094, .123)
    stage.spot("停步与风", 290/60, "")
    stage.put(3.382, fx.edge(fx.breeze(2.62), .23, .65), -27.2, (.43, -.25), 1, .16)
    stage.put(3.325, fx.air(.62, .18, 1.36), -20.7, (.36, -.56), 1, .28)
    # The two memory cuts have different spatial widths. Do not hit the horn stabs.
    stage.spot("第二次牵手", 706/60, "")
    stage.put(11.42, fx.air(.50, .21, .79)[::-1], -18.4, (-.51, .04), 0, .12)
    stage.put(11.99, fx.air(.56, .26, .71), -20.1, (.06, -.82), 1, .27)
    stage.spot("光里的人", 986/60, "")
    stage.put(16.174, fx.edge(fx.breeze(.96), .24, .29), -22., (.39, -.24), 1, .26)
    stage.put(16.519, fx.metal(.81, fx.F*2, [(1, 1), (1.499, .23)], .245, .068),
              -24., (-.31, .3), 1, .41)
    stage.space(16.707, .78, .105, .14)
    stage.spot("光里的同伴", 20.8, "")
    stage.clip(20.714, 174.772, 175.46, -16., 0, 315, 7600, (.055, .09), send=.22, room=1)
    stage.put(20.513, fx.air(.95, .269, 1.33), -19.7, (-.11, .13), 1, .24)
    stage.put(20.81, fx.metal(1.44, fx.F, [(1, .82), (1.499, .51), (3.01, .24)], .373, .08),
              -25.3, .21, 1, .38)
    stage.space(21.10, 1.45, .216, .369)
    stage.spot("竖光落下", 21.7, "")
    stage.put(21.428, fx.air(.468, .296, .67, .42), -17.8, (.07, -.045), 0, .12)


def mix():
    fx.COUNT = SAMPLES
    fx.rng = np.random.default_rng(48763)
    stage = Stage()
    for block in (fx.prologue, fx.approach, fx.clash, fx.coda, perspective):
        block(stage)
    effects = stage.render()
    music = fx.read(fx.SONG, START, START + SAMPLES)
    music = np.pad(music, ((0, SAMPLES - len(music)), (0, 0)))
    for start, stop, amount, cutoff in [
        (11.828, 12.309, .43, 3800),
        (16.492, 16.994, .59, 3370),
        (20.69, 21.74, .66, 4600),
    ]:
        excerpt = music[fx.ix(start):fx.ix(stop)]
        sos = signal.butter(2, cutoff, fs=RATE, output="sos")
        low = signal.sosfiltfilt(sos, excerpt, axis=0)
        excerpt += (low - excerpt) * fx.edge(np.ones(len(excerpt)), .086, .116)[:, None] * amount
    music = fx.edge(music, .005, .076) * fx.db(-4.75 + stage.gain)[:, None]
    peak = ndimage.maximum_filter1d(abs(music + effects).max(axis=1), fx.ix(.006))
    trim = ndimage.uniform_filter1d(np.maximum(0., 20*np.log10(np.maximum(peak, 1.e-8)) + 2.35),
                                    fx.ix(.004))
    gain = fx.db(-trim)[:, None]
    DEST.mkdir(exist_ok=True)
    for label, stem in (("配乐", music), ("音效", effects), ("混音", music + effects)):
        target = DEST / f"逆光V2-{label}.flac"
        audio = stem * gain
        if target.exists():
            old, rate = sf.read(target)
            if rate != RATE or old.shape != audio.shape or abs(audio - old).max() > 2**-22:
                raise FileExistsError(f"已有不同分轨 {target}，请另存新版本")
        else:
            sf.write(target, audio, RATE, subtype="PCM_24")
        print(label, len(audio), "peak dBFS", round(float(20*np.log10(abs(audio).max())), 3))
    print("peak trim dB", round(float(trim.max()), 3))


if __name__ == "__main__":
    mix()
