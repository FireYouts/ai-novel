"""Stereo sound for the locked picture of 余晖. Run from any working directory.

The sound stage runs at 48 kHz. One displayed frame is exactly 800 samples.
Only the two local audio sources are decoded. All other layers are synthesized.
"""
import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'exports'
OLD = OUT / '挽昼-余晖-横屏.mp4'
NEW = OUT / '挽昼-余晖-音效版.mp4'
FX = OUT / '余晖-音效.flac'
MUSIC = OUT / '余晖-配乐.flac'
MASTER = OUT / '余晖-混音.flac'
NOTES = ROOT / 'results/余晖声音设计.json'
SOURCE = ROOT / 'inputs/日陨之前.mp4'
SONG = ROOT / 'inputs/FUNK MANDALA.m4a'
SR = 48000
COUNT = 2395 * 800
START = 3178000
F = 349.228
TAU = np.pi*2


def ix(seconds):
    return round(seconds*SR)


def db(gain):
    return 10**(gain*.05)


def clock(d):
    return np.arange(ix(d))/SR


def norm(x):
    return x/max(1.e-12, np.max(np.abs(x)))


def edge(x, attack=.003, release=.012):
    y = x.copy()
    for side, sec in ((y, attack),(y[::-1], release)):
        n = min(len(y), ix(sec))
        if n:
            env = np.sin(np.linspace(0,np.pi/2,n))**2
            side[:n] *= env if x.ndim==1 else env[:,None]
    return y


def band(x, lo, hi, order=2):
    sos = signal.butter(order, [lo,hi], fs=SR, btype='bandpass', output='sos')
    return signal.sosfilt(sos,x,axis=0)


def read(path, start, end):
    graph = f'aresample={SR},atrim=start_sample={start}:end_sample={end}'
    proc = subprocess.run(['ffmpeg','-v','error','-nostdin','-i',path,'-map','0:a:0',
        '-af',graph,'-ac','2','-f','f32le','pipe:1'],capture_output=True,check=True)
    return np.frombuffer(proc.stdout,dtype='<f4').reshape(-1,2).astype(float)


def noise(t,lo,hi):
    a = band(rng.standard_normal(len(t)),lo,hi)
    return a/(np.std(a)+1e-9)


def puff(t,peak,front,back):
    return np.exp(-.5*((t-peak)/np.where(t<peak,front,back))**2)


def slide(t, f0, f1, fall):
    return np.sin(TAU*(f1*t+(f0-f1)*fall*(1-np.exp(-t/fall))))


def metal(d, root, partials, decay, rise=.002):
    t=clock(d)
    y=np.zeros_like(t)
    for ratio,amp in partials:
        freq=root*ratio
        y+=amp*np.sin(TAU*freq*t+0.47*np.sin(13*t+ratio))*np.exp(-t*ratio**.48/decay)
    return edge(y,rise,min(d*.22,.12))


def air(d, peak, size=1, travel=.0):
    # The noise bands reach the listener at different times as fabric moves past.
    t=clock(d)
    y = (.84*noise(t,110/size,510/size)*puff(t,peak+.012,.095*size,.12*size)+
         .62*noise(t,440/size,1260/size)*puff(t,peak,.057*size,.084*size)+
         .27*noise(t,1750/size,5500/size)*puff(t,peak-.01,.033*size,.081*size))
    if travel:
        y+=travel*slide(t,790/size,120/size,peak*.61)*puff(t,peak,.13,.15)
    return edge(y,.016,.06)


def impact(d, scale, weight):
    # A short contact, membrane pitch drop and longer, turbulent air.
    t=clock(d)
    hard=(.87*noise(t,820,3900)*np.exp(-t/.024)+.46*noise(t,2700,9200)*np.exp(-t/.053))
    body=slide(t,381*scale,88*scale,.024)*np.exp(-t/.163)
    body+=.47*slide(t,202*scale,132*scale,.064)*np.exp(-t/.216)
    tail=(.91*noise(t,156,605)+.59*noise(t,615,2700)+.29*noise(t,2450,7500))
    tail*=(1.-np.exp(-t/.015))*np.exp(-t/(d*.267))
    return edge(np.tanh(.85*(hard+weight*body+tail)),.0004,.11)


class Stage:
    def __init__(self):
        self.dry=np.zeros((COUNT,2))
        self.rooms=[np.zeros((COUNT,2)) for _ in range(2)]
        self.gain=np.zeros(COUNT)
        self.log=[]

    def spot(self,name,time,note):
        self.log.append(dict(动作=name,同步秒=round(time,6),同步帧=round(time*60),说明=note,声部=[]))

    def put(self,start,wave,level,pan=0.,room=0,send=.17,ref='合成'):
        # Control the mid image without inverting phase. Positive x is screen right.
        x=norm(edge(wave,.0003,.005))*db(level)
        if isinstance(pan,tuple):
            t=np.linspace(0.,1.,len(x))
            p=pan[0]+(pan[1]-pan[0])*(t*t*(3.-2.*t))
        else:
            p=np.full(len(x),pan)
        if x.ndim==1:
            x=x[:,None]
        stereo=x*np.column_stack((np.sqrt(1-p),np.sqrt(1+p)))
        k=ix(start)
        stop=min(COUNT,k+len(x))
        stereo=stereo[:stop-k]
        self.dry[k:stop]+=stereo
        self.rooms[room][k:stop]+=stereo*send
        self.log[-1]['声部'].append(dict(起秒=round(start,6),止秒=round(stop/SR,6),
            平移前峰值dB=level,声像=pan,来源=ref))

    def clip(self,start,a,b,level,pan,lo,hi,fade=(.008,.041),speed=1.,send=.17,room=0):
        wave=read(SOURCE,ix(a),ix(b))
        if speed!=1:
            wave=signal.resample(edge(wave),round(len(wave)/speed))
        self.put(start,edge(band(wave,lo,hi),*fade),level,pan,room,send,
                 f'日陨之前 {a:.4f}–{b:.4f}s ×{speed:.3f}')

    def space(self,at,amount,before,after):
        # Keep the song continuously running. Only the louder cues need a small pocket.
        start=max(0,ix(at-before*4))
        stop=min(COUNT,ix(at+after*4))
        self.gain[start:stop]-=amount*puff(np.arange(start,stop)/SR,at,before,after)

    def render(self):
        # Two decorrelated stereo return paths for nearby stone and the open square.
        y=self.dry.copy()
        for j,(bus,dur) in enumerate(zip(self.rooms,(.62,1.89))):
            t=clock(dur)
            for c in range(2):
                ir=(.76*noise(t,230,4800)+.29*noise(t,150,1540)) * np.exp(-6*t/dur)
                ir*=np.clip((t-.012-.018*j)/(.028+.025*j),0.,1.)
                ir*=.60/np.linalg.norm(ir)
                for i,g in enumerate([.46,-.29,.23,-.16,.14]):
                    ir[ix((.011+.012*i+.004*c)*(1+j)+rng.uniform(0,.003))]+=g
                feed=.74*bus[:,c]+.26*bus[:,1-c]
                y[:,c]+=signal.oaconvolve(feed,ir)[:COUNT]
        return edge(band(y,38,15800),.018,.18)


def breeze(d):
    t=clock(d)
    channels=[]
    shared=noise(t,108,372)
    for p in (0.,1.27):
        low=.35*shared+.51*noise(t,198,564)
        mid=.33*noise(t,578,1710)+.15*noise(t,2900,7300)
        lfo=.67+.19*np.cos(3.1*t+p)+.12*np.sin(5.5*t+.6*p)
        waves=(.68+.29*np.sin(1.88*t+p))*low+mid*lfo
        channels.append(waves)
    return np.column_stack(channels)


def feather(scale):
    # Asymmetric wing stroke. A short feather rustle precedes the broad push of air.
    t=clock(.245*scale)/scale
    rustle=noise(t,1680,6340)
    grain=sum(puff(t,.021+.007*i+rng.uniform(0,.002),.0013,.0044) for i in range(7))
    airfoil=.60*noise(t,380/scale,1240/scale)+.88*noise(t,134/scale,475/scale)
    beat=(airfoil+.31*slide(t,404/scale,122/scale,.051))*puff(t,.064,.021,.042)
    # A softer return and a few dry feather-tip transients after the downstroke.
    lift=puff(t,.139,.016,.031)+.42*puff(t,.177,.005,.008)
    brush=noise(t,770,3150)*(.62+.30*np.sin(t*1650+scale)) * lift
    return edge(.69*rustle*grain+beat+.15*rustle*lift+.35*brush)


def prologue(s):
    s.spot('睁眼',.20,'取原片睁眼时的一口吸气，切去首尾对白。')
    s.clip(.058,167.195,167.83,-14.8,-.06,205,9600,(.015,.083),send=.11)
    s.spot('牵手',2.60,'衣料拉动从画面右边带向左边。')
    t=clock(.57)
    cloth=noise(t,1240,6540)*(.52+.23*np.sin(t*117)+.15*np.sin(t*226))
    s.put(2.374,cloth*(puff(t,.14,.045,.041)+puff(t,.249,.051,.061)),-21.4,(.42,-.55))
    s.put(2.4,air(.55,.217,.76),-21.,(.34,-.43),send=.09)
    s.spot('门开向广场',4.10,'抬起短小的门体滑动声，带出较宽的风声。')
    s.clip(3.497,174.772,175.46,-15.6,0,250,7600,(.044,.05),send=.27,room=1)
    s.put(3.637,air(.85,.425,1.47),-19.,0,1,.29)
    t=clock(5.37)
    city=edge(breeze(5.37)*(.71+.29*np.cos(t*1.3))[:,None],.17,.52)
    s.put(3.876,city,-32.5,send=.03)
    s.put(4.093,metal(1.38,F,[(1,.82),(1.499,.51),(3.01,.24),(5.16,.049)],.37,.08),
          -34.,.23,1,.46)
    s.space(4.04,.58,.117,.175)
    s.spot('近景掠过',10.12,'右至左，留一缕发梢的尾音。')
    s.put(9.833,air(.664,.285,1.33,.36),-12.6,(.91,-.95),send=.12)
    s.put(10.104,air(.486,.236,.59),-20.7,(.08,-.88),send=.21)
    s.space(10.13,.87,.086,.172)
    s.spot('塔顶和飞鸟',772/60,'两只远鸟先行，近鸟四次下拍，滑翔处留空。')
    s.put(11.759,edge(breeze(3.89),.99,.70),-24.8,(-.22,.11),1,.18)
    for at,pan,level,factor in [(13.04,.32,-26,.74),(13.12,.47,-27.5,.68),(13.97,-.39,-27,.68),
                                (13.15,.82,-16.6,1.05),(13.50,.50,-13.8,1.12),
                                (14.20,-.18,-14.6,1.01),(14.55,-.49,-18.7,.93)]:
        s.put(at-.062*factor,feather(factor),level,(pan+.075,pan-.15),1,.21)
    s.space(13.51,1.12,.24,.17)
    s.space(14.22,.95,.13,.19)


def approach(s):
    s.spot('红影',15.80,'下沉的暗部、背后掠过的气流和短促回声。')
    t=clock(2.14)
    vs=slide(t,157,62,.325)+.29*slide(t,322,130,.52)+.52*noise(t,72,216)
    s.put(15.36,vs*puff(t,.502,.19,.523),-17.,0,1,.17)
    s.put(15.98,air(.91,.312,1.85,.38),-19.,(.62,-.49),1,.15)
    s.spot('眼中反光',1042/60,'从 F 音的上方泛音引到脚步。')
    s.put(1042/60,metal(.86,F*4,[(1,1),(1.009,.48),(1.501,.31),(2.019,.25),(2.99,.095)],.17),
          -23.9,-.16,1,.49)
    s.put(17.233,air(.31,.123,.42),-23.1,(.46,-.31),1,.2)
    t=clock(.674)
    gather=(noise(t,417,1650)+.45*noise(t,2400,6600)+.46*slide(t,2774,367,.22))
    s.put(17.9,edge(gather[::-1]*np.linspace(.0,1.,len(t))**2.3,.042,.035),-18.8,(.28,-.07))
    s.spot('鞋底触地',18.60,'前掌与鞋跟短促相接，低音留给下一拍。')
    s.clip(18.575,1.125,1.347,-8.4,-.19,140,6840,(.009,.079),send=.16)
    s.clip(18.609,.107,.351,-13.5,-.22,290,8450,(.006,.095),speed=1.14,send=.18)
    t=clock(.293)
    heel=(.59*slide(t,432,151,.012)*np.exp(-t/.064)+.36*noise(t,740,2530)*np.exp(-t/.021)
          +.25*noise(t,1820,8400)*np.exp(-t/.005))
    s.put(18.60,edge(heel,.00045,.025),-8.1,-.19,0,.26)
    s.put(18.602,metal(.13,974,[(1,.43),(1.88,1),(3.28,.84),(5.51,.39)],.021,.00035),
          -11.1,-.20,0,.28)
    s.space(18.605,2.58,.064,.054)


def clash(s):
    s.spot('蓝光',1124/60,'接地后八帧，空气从中央向两侧散开。')
    s.put(1124/60,impact(1.07,1.22,1.2),-11.9,0,1,.28)
    for p in (1,-1):
        s.put(18.788,air(.79,.169+.02*p,1.5),-17.,(.06*p,.94*p),1,.28)
    s.space(18.795,.96,.032,.24)
    s.spot('白星破开',1405/60,'光先出现在左侧，焰尾向右掠出。')
    t=clock(.7)
    star=noise(t,1250,6850)*np.exp(-t/.091)+.6*slide(t,3500,731,.052)*np.exp(-t/.087)
    s.put(1405/60,edge(star,.0006,.015),-12.4,-.57,1,.35)
    s.put(23.402,air(.89,.318,1.43,.21),-14.3,(-.79,.86),1,.24)
    t=clock(1.035)
    sparks=noise(t,1490,8390)*(.55+.36*np.sin(200*t+.7*np.sin(250*t)))
    s.put(23.719,edge(sparks*puff(t,.14,.043,.30),.035,.15),-21.,(-.24,.82),1,.26)
    s.space(23.436,.82,.077,.156)
    s.spot('红潮突围',28.10,'从右侧进入画面，过中心后收住。')
    s.put(27.672,air(.93,.383,1.53,.53),-12.9,(.94,-.74),1,.19)
    s.put(28.099,impact(.67,1.93,.54),-14.9,-.1,0,.24)
    s.space(28.071,.92,.082,.123)
    s.spot('光尖落地',1844/60,'极短的接触声，接右侧蔓延的裂纹。')
    t=clock(.36)
    pin=metal(.36,F*1.5,[(1,.14),(2.7,.4),(4.3,.6),(4.38,.36),(8.17,.28)],.082)
    pin+=edge(.92*noise(t,1210,7440)*np.exp(-t/.024)+.62*slide(t,2090,354,.017)*np.exp(-t/.031),
              .0005,.015)
    s.put(1844/60,pin,-13.7,0,0,.27)
    s.clip(31.431,242.842,243.516,-18.6,(.78,-.69),1940,8900,(.042,.13),speed=.914,send=.15)
    s.spot('终场反相',32.80,'用一次主冲击，之后只留下散开的碎片。')
    s.put(32.464,air(.485,.289,1.09,.24),-16.8,(.27,0.),send=.11)
    s.put(32.80,impact(1.58,.98,1.35),-10.8,0,1,.36)
    s.space(32.829,1.24,.087,.20)
    s.spot('碎片',1988/60,'原片碎裂声截去台词，两侧分布短小的反射。')
    s.clip(33.112,242.345,244.33,-12.8,0,1550,10500,(.026,.53),speed=.907,send=.23,room=1)
    for j in range(24):
        u=(j/24)**1.43
        p=rng.choice([-1,1])*rng.uniform(.24,.93)
        hz=rng.choice([F*3,F*4,F*6,F*8])*rng.uniform(.965,1.035)
        s.put(33.134+u*1.86,metal(.28,hz,[(1,1),(1.47,.61),(2.87,.27)],rng.uniform(.021,.063)),
              -24.-u*11,p,1,.38)
    s.space(33.34,.81,.146,.303)


def coda(s):
    s.spot('暖光',35.15,'由碎片尾声过渡回广场的风。')
    wind=edge(breeze(3.12),.45,1.33)
    s.put(34.827,wind,-25.4,(.23,-.16),1,.14)
    s.spot('回望',2231/60,'片名印记浮现时回到开门的和声，尾音自然消退。')
    for p,r,v in [(-.28,2.,-33.),(.18,3.,-36.)]:
        s.put(37.325,metal(2.15,F*r,[(1,1),(1.501,.23),(2.007,.08)],.378,.116),
              v,p,1,.45)


def mix():
    global rng
    rng=np.random.default_rng(48763)
    stage=Stage()
    for section in (prologue,approach,clash,coda):
        section(stage)
    effects=stage.render()
    music=read(SONG,START,START+COUNT)
    music=np.pad(music,((0,COUNT-len(music)),(0,0)))
    music=edge(music,.006,.07)*db(-4.75+stage.gain)[:,None]
    # Stereo-linked transparent lookahead. Reduce only short peaks near the ceiling.
    rough=music+effects
    peak=ndimage.maximum_filter1d(abs(rough).max(axis=1),ix(.006))
    required=np.maximum(0.,20*np.log10(np.maximum(peak,1.e-8))+2.35)
    trim=ndimage.uniform_filter1d(required,ix(.004))
    gain=db(-trim)[:,None]
    master=rough*gain
    sf.write(MASTER,master,SR,subtype='PCM_24')
    sf.write(FX,effects*gain,SR,subtype='PCM_24')
    sf.write(MUSIC,music*gain,SR,subtype='PCM_24')
    settings=dict(采样率=SR,每声道样本数=COUNT,原曲起始样本=START,基准配乐增益dB=-4.75,
                  最大音乐让位dB=round(float(-stage.gain.min()),3),
                  最大峰值衰减dB=round(float(trim.max()),3),
                  拟音事件数=len(stage.log),声像说明='负值偏左，正值偏右。成对数值表示起止声像。',
                  声音设计=stage.log)
    NOTES.write_text(json.dumps(settings,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('events',len(stage.log),'max FX',abs(effects).max(),'max gain reduction',trim.max(),
          'over 0.1dB',round(float(np.mean(trim>.1))*100,2),'%')
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',OLD,'-i',MASTER,
        '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','320k',
        '-metadata','title=挽昼 × FUNK MANDALA · 余晖（音效版）',
        '-metadata:s:a:0','title=FUNK MANDALA · 立体声混音','-movflags','+faststart',NEW],check=True)


if __name__=='__main__':
    mix()
