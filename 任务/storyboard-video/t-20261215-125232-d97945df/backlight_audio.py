"""Re-spot the original sound effects directly at source, before the room returns."""
import json

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

from backlight import DEST, FRAMES, MASTER, OFFSET, OUT
import afterglow_sound as fx

# Original cues are timed relative to the event anchors in the 39.92 second edit.
# Pin the contact and attack separately. The passing figure now starts 10 source
# frames later within the original shot, so its audible crossing moves earlier.
CUES = {
    '睁眼':48, '牵手':192, '近景掠过':251, '塔顶和飞鸟':316,
    '红影':422, '眼中反光':516, '鞋底触地':590, '蓝光':598, '白星破开':879,
    '红潮突围':1160, '光尖落地':1318, '终场反相':1442, '碎片':1462, '暖光':1583, '回望':1705
}


class NewStage(fx.Stage):
    delta=0.
    skip=False

    def spot(self,name,time,note):
        self.skip=name=='门开向广场'
        if self.skip:
            return
        anchor=CUES.get(name)
        self.delta=0. if anchor is None else anchor/60-time
        super().spot(name,time+self.delta,note)

    def put(self,start,*args,**kwargs):
        if not self.skip:
            super().put(start+self.delta,*args,**kwargs)

    def space(self,at,*args,**kwargs):
        if not self.skip:
            super().space(at+self.delta,*args,**kwargs)


def details(s):
    s.spot('金瞳预示',0,'一阵短促的气流迎面收紧，高音在蓝眼睁开时消退。')
    s.put(0.,fx.air(.55,.129,.91,.55),-15.8,(.4,-.25),0,.1)
    s.put(.07,fx.metal(.7,fx.F*3,[(1,.81),(1.502,.24),(2.004,.13)],.139,.025),
          -22.5,-.04,1,.26)
    s.put(.28,fx.air(.42,.162,.75)[::-1],-21.,(-.14,.09),0,.12)
    s.space(.8,1.25,.088,.105)

    s.spot('停步',4.7,'前景穿过时留下广场风声，与鸟翼的空气声相接。')
    s.put(3.71,fx.edge(fx.breeze(2.35),.21,.64),-30.2,(.31,-.17),1,.09)
    s.spot('光里的同伴',20.8,'以门开声预示暖光，短暂收窄配乐高频，音符留到片尾再现。')
    s.clip(20.714,174.772,175.46,-17.,0,250,7600,(.055,.09),send=.18,room=1)
    s.put(20.513,fx.air(.95,.269,1.33),-19.2,(-.11,.13),1,.24)
    s.put(20.81,fx.metal(1.44,fx.F,[(1,.82),(1.499,.51),(3.01,.24)],.373,.08),
          -27.,.21,1,.38)
    s.space(21.10,1.45,.216,.369)
    s.spot('竖光落下',21.7,'高频随竖直笔触返回，给落光主音让出空间。')
    s.put(21.428,fx.air(.468,.296,.67,.42),-16.,(.07,-.045),0,.12)


def mix():
    n=FRAMES*800
    start=round(OFFSET*fx.SR)
    fx.COUNT=n
    fx.rng=np.random.default_rng(48763)
    s=NewStage()
    for section in (fx.prologue,fx.approach,fx.clash,fx.coda,details):
        section(s)
    effects=s.render()
    music=fx.read(fx.SONG,start,start+n)
    music=np.pad(music,((0,n-len(music)),(0,0)))
    # Very brief change of perspective inside the flashback, with no speed change.
    a,b=fx.ix(20.69),fx.ix(21.74)
    warm=signal.sosfiltfilt(signal.butter(2,4600,fs=fx.SR,output='sos'),music[a:b],axis=0)
    weight=fx.edge(np.ones(b-a),.18,.215)[:,None]*.69
    music[a:b]+=(warm-music[a:b])*weight
    music=fx.edge(music,.005,.076)*fx.db(-4.75+s.gain)[:,None]
    peak=ndimage.maximum_filter1d(abs(music+effects).max(axis=1),fx.ix(.006))
    trim=ndimage.uniform_filter1d(np.maximum(0.,20*np.log10(np.maximum(peak,1.e-8))+2.35),fx.ix(.004))
    gain=fx.db(-trim)[:,None]
    for dest,wave in [(MASTER,effects+music),(DEST/'逆光-配乐.flac',music),(DEST/'逆光-音效.flac',effects)]:
        sf.write(dest,wave*gain,fx.SR,subtype='PCM_24')
    cues=sorted(s.log,key=lambda q:q['同步帧'])
    data=dict(采样率=fx.SR,每声道样本数=n,原曲起始样本=start,基础配乐增益dB=-4.75,
              回忆段='20.69–21.74 秒渐入渐出 4.6 kHz 低通音色，最大混合量 69%',
              最大让位dB=round(float(-s.gain.min()),4),峰值控制最大衰减dB=round(float(trim.max()),4),
              拟音事件数=len(cues),声音设计=cues)
    (OUT/'声音设计.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(cues),'cues, peak reduction',round(trim.max(),3),'dB',flush=True)


if __name__=='__main__':
    mix()
