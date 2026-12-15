"""48 kHz master and post-gain stems for the 1307-frame edit."""
import json

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

from spark import START, JOIN, SKIP, FADE, COUNT, EX, MASTER, OUT
import afterglow_sound as fx
import backlight_audio as base

# The anchors are at visual contact. Non-visual tails and room returns span the edits.
ANCHOR = {'金瞳预示':0,'睁眼':48,'牵手':146,'红影':176,'眼中反光':239,'鞋底触地':309,
          '蓝光':317,'白星破开':458,'红潮突围':598,'光里的同伴':686,'竖光落下':740,
          '光尖落地':756,'终场反相':879,'碎片':899,'暖光':1021,'回望':1143}


class Stage(base.NewStage):
    def spot(self,name,time,note):
        self.skip=name not in ANCHOR
        if self.skip:
            return
        target=ANCHOR[name]/60
        self.delta=target-time
        fx.Stage.spot(self,name,target,note)


def splice(n):
    x=fx.read(fx.SONG, START, START+n+SKIP)
    pad=n+SKIP-len(x)
    x=np.pad(x,((0,pad),(0,0)))
    a,b=JOIN-FADE//2,JOIN+FADE//2
    left,right=x[a:b],x[a+SKIP:b+SKIP]
    t=np.sin(np.linspace(0,np.pi/2,FADE))[:,None]**2
    song=np.concatenate((x[:a],left*(1.-t)+right*t,x[b+SKIP:]))
    assert len(song)==n
    return song,pad,float(np.corrcoef(left.ravel(),right.ravel())[0,1])


def mix():
    n=COUNT*800
    fx.rng=np.random.default_rng(48763)
    fx.COUNT=n
    s=Stage()
    for section in (fx.prologue,fx.approach,fx.clash,fx.coda,base.details):
        section(s)
    effects=s.render()
    music,pad,match=splice(n)
    # Give the door flashback a brief change of perspective. No time stretching.
    a,b=fx.ix(20.69)-562*800,fx.ix(21.74)-562*800
    warm=signal.sosfiltfilt(signal.butter(2,4600,fs=fx.SR,output='sos'),music[a:b],axis=0)
    music[a:b]+=(warm-music[a:b])*fx.edge(np.ones(b-a),.18,.215)[:,None]*.69
    music=fx.edge(music,.005,.076)*fx.db(-4.75+s.gain)[:,None]
    peak=ndimage.maximum_filter1d(abs(music+effects).max(axis=1),fx.ix(.006))
    trim=ndimage.uniform_filter1d(np.maximum(0.,20*np.log10(np.maximum(peak,1.e-8))+2.35),fx.ix(.004))
    gain=fx.db(-trim)[:,None]
    for dest,x in [(MASTER,effects+music),(EX/'逆光短剪-配乐.flac',music),(EX/'逆光短剪-音效.flac',effects)]:
        sf.write(dest,x*gain,fx.SR,subtype='PCM_24')
    cues=sorted(s.log,key=lambda q:q['同步帧'])
    assert [q['同步帧'] for q in cues]==list(ANCHOR.values())
    data=dict(采样率=fx.SR,每声道样本数=n,原曲起始样本=START,原曲跳切样本=[START+JOIN,START+JOIN+SKIP],
              交叉淡变长度=FADE,接缝两侧相关系数=round(match,6),配乐尾部补零样本=pad,配乐增益dB=-4.75,
              回忆段='推门转场逐渐混入 4.6 kHz 低通声再恢复',最大让位dB=round(float(-s.gain.min()),4),
              峰值控制最大衰减dB=round(float(trim.max()),4),拟音事件数=len(cues),声音设计=cues)
    (OUT/'声音设计.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(cues),'cues, splice correlation',match,'peak trim',trim.max(),flush=True)


if __name__=='__main__':
    mix()
