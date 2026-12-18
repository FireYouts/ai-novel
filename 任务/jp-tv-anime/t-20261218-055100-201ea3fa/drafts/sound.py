"""《借我十秒》原创总谱、拟音与混音。直接运行，默认将成品写入 inputs/mix.wav。
测试可指定 --out，--bank 可选择本机已有的 GeneralUser GS 音色库。全程 CPU。
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

TASK = Path(__file__).resolve().parents[1]
QA = Path('E:/AI/AnimeVoiceLocal/QA')
LIB = QA/'t-20261217-142948-ecf08dae/score'
sys.path.extend([str(LIB/'lib'), str(QA/'.venv/Lib/site-packages')])
import tinysoundfont as tsf
import pyloudnorm as pyln

SR = 48000
FPS = 24
N = SR*30
rng = np.random.default_rng(20261218)
TAU = np.pi*2
meter = pyln.Meter(SR)
def at(t): return round(t*SR)
def tick(f): return f/FPS
def db(v): return 10.**(v/20.)
def loud(x): return meter.integrated_loudness(x)
def stereo(): return np.zeros((N,2),np.float64)
def curve(t, pts): return np.interp(t,*zip(*pts))
def gain(pts): return curve(np.arange(N)/SR,pts)[:,None]
def filt(x,low,high):
    return signal.sosfilt(signal.butter(2,[low,high],btype='bandpass',fs=SR,output='sos'),x,axis=0)

def place(track,start,x,pan,level):
    i=at(start)
    x=x[:N-i]
    x=x*db(level)/max(np.max(np.abs(x)),1e-9)
    track[i:i+len(x),0]+=x*np.sqrt((1-pan)/2)
    track[i:i+len(x),1]+=x*np.sqrt((1+pan)/2)

def air(x, rt, wet, high):
    """Small left/right differences in a band-limited diffuse tail."""
    y=x.copy()
    t=np.arange(at(rt))/SR
    for ch in range(2):
        ir=filt(rng.normal(size=len(t)),172,high)*np.exp(-6.8*t/rt)*np.minimum(1,t/.03)
        ir*=db(wet)/np.linalg.norm(ir)
        off=at(.019+.004*ch)
        y[off:,ch]+=signal.oaconvolve(x[:,ch]*.74+x[:,1-ch]*.26,ir)[:N-off]
    return y

class Desk:
    """A separately balanced section of the ensemble. All note times are seconds."""
    def __init__(self,patches):
        self.patches=patches
        self.events=[]

    def note(self,t,p,d=.5,v=66,ch=0):
        if isinstance(p,(list,tuple)):
            for i,key in enumerate(p):
                self.note(t+.012*i,key,d,max(32,v-i*2),ch)
            return
        a=max(0,at(t+rng.normal()*.003))
        self.events.extend([(a,v,p,ch),(a+at(d),0,p,ch)])

    def render(self,bank,level):
        player=tsf.Synth(samplerate=SR)
        sfid=player.sfload(bank)
        for ch,(gm,pan,vol) in enumerate(self.patches):
            player.program_select(ch,sfid,0,gm)
            player.control_change(ch,10,pan)
            player.control_change(ch,7,vol)
        y=stereo()
        j=0
        for i,vol,key,ch in sorted(self.events)+[(N,0,0,0)]:
            if i>N: continue
            if i>j:
                y[j:i]=np.frombuffer(player.generate(i-j),dtype=np.float32).reshape(-1,2)
                j=i
            if vol: player.noteon(ch,key,vol)
            else: player.noteoff(ch,key)
        player.sfunload(sfid)
        y=filt(y,42,12600)
        return y*db(level-loud(y))

def music(bank):
    keys=Desk([(0,59,94),(46,76,97)])        # piano, harp
    toy=Desk([(10,67,93),(8,53,94)])         # two octaves of a winding toy
    pluck=Desk([(45,54,95)])
    bows=Desk([(49,74,88),(48,48,81)])
    k=keys.note
    def charm(t,p,v=69,d=.56):
        toy.note(t,p,d,v)
        toy.note(t+.016,p-12,d*.92,v-8,1)
    def arpeggio(t,notes,step,v=62):
        for j,p in enumerate(notes):
            k(t+j*step,p,.82,v-2*j,1)
    def sustain(t,notes,d,v=66):
        for i,p in enumerate(notes):
            bows.note(t+.013*i,p,d-.013*i,v-(6 if i>=2 else 0),int(i>=2))
    # The first three notes A-D-F# are answered by E. The last phrase resolves E to D.
    k(.04,(38,57,66),1.42,67)
    k(.47,62,.8,57)
    arpeggio(.24,[57,62,66,69],.137,54)
    for t,p,v in [(.105,81,73),(.395,86,65),(.72,90,70),(1.215,88,55)]:
        charm(t,p,v)
    for t,b,inner,p in [(1.65,43,[59,62,69],50),(3.18,42,[57,62,66],49),
                         (4.75,40,[55,59,66],47),(6.30,45,[55,62,64],52)]:
        k(t,b,.86,53)
        pluck.note(t,b+12,.34,72)
        pluck.note(t+.54,inner,.31,58)
        pluck.note(t+1.036,p+12,.22,59)
        k(t+.79,inner[-1],.32,48)
    for t,p,v in [(2.32,78,58),(3.84,76,67),(4.10,74,64),(5.21,71,55),
                  (6.57,69,69),(6.89,74,70),(7.15,78,57)]:
        toy.note(t,p,.28,v,1)
    # The gloved thumb stops short. Leave a physical silence before the key unwinds.
    arpeggio(10.37,[50,57,62,66,69],.176,60)
    for t,p,v in [(10.44,81,53),(10.84,86,59),(11.37,90,61)]:
        charm(t,p,v,.62)
    sustain(10.48,[50,57,66],1.39,55)
    # Lift-off in compound time. The beat disappears as the wings stall.
    for i,(t,b,mid,top) in enumerate([(11.79,43,[55,62,66],71),(12.93,42,[57,62,66],69)]):
        k(t,b,1.10,72)
        k(t+.372,mid,.70,60)
        pluck.note(t,b+12,.45,83)
        pluck.note(t+.59,mid,.32,71)
        arpeggio(t+.05,[mid[0],mid[1],mid[2],top],.183,60)
        sustain(t-.032,mid+[top],1.01,65)
    for t,p,v in [(11.8,83,74),(12.16,86,62),(12.37,90,67),(12.75,93,72),
                  (12.94,90,61),(13.31,88,67),(13.52,86,59),(13.76,85,49)]:
        charm(t,p,v,.39)
    pluck.note(13.95,[47,59],.23,65)
    pluck.note(14.52,[52,59,64],.28,58)
    arpeggio(14.53,[52,59,62,66,69,71],.087,66)
    # She opens her eyes. A string chord in first inversion carries the turn.
    for t,b,h,d,v in [(14.84,43,[55,62,66,71],1.17,69),(16.03,42,[54,57,62,69],1.04,71),
                       (17.08,40,[52,59,62,67],1.04,66),(18.12,45,[55,59,62,64],.86,71),
                       (18.98,45,[52,57,61,66],1.02,62)]:
        k(t+.08,b,d,72)
        k(t+.33,h[1:],d*.78,59)
        arpeggio(t+.12,[b+12,h[1],h[2],h[3]],.126,59)
        sustain(t,h,d,v)
    for t,p,d,v in [(15.02,71,.40,69),(15.40,74,.27,69),(15.68,78,.38,70),(16.10,76,.58,68),
                    (16.72,74,.33,60),(17.16,71,.46,62),(17.64,69,.31,53),(18.13,71,.25,67),
                    (18.39,74,.44,64),(19.08,73,.76,55)]:
        k(t,p,d,v)
    for t,p,v in [(15.05,83,63),(15.69,90,58),(16.14,88,60),(17.28,83,53),
                  (18.40,93,68),(18.74,90,62),(19.13,88,54)]:
        charm(t,p,v,.62)
    # No accompaniment over the punch line. The same motif returns at the click.
    k(27.50,(45,57,64),1.14,59)
    arpeggio(27.61,[57,64,69,74],.141,57)
    sustain(27.60,[52,57,62,69],.98,56)
    for t,p,v in [(27.554,81,60),(27.80,86,63),(28.12,90,66),(28.46,88,66),(28.86,86,73)]:
        charm(t,p,v,.75)
    k(28.82,(38,50,57,66,74),1.36,67)
    arpeggio(28.88,[62,66,69,76],.088,58)
    sustain(28.69,[50,57,66,69],1.25,65)
    pluck.note(28.85,50,.44,69)
    score=keys.render(bank,-27)+toy.render(bank,-28)+pluck.render(bank,-31)+bows.render(bank,-27)
    score=air(score,1.94,-6,6750)
    score*=gain([(0,.97),(1.2,1),(1.6,.8),(7.96,.94),(8.33,.42),(8.68,0),
                 (10.22,0),(10.46,.78),(11.74,1),(13.76,.93),(14.19,.22),(14.51,.48),
                 (15.10,1.11),(18.8,1.03),(19.69,.85),(20.08,.33),(20.91,0),
                 (27.495,0),(27.50,.58),(27.80,.95),(28.66,1.12),(29.15,1.02),(29.38,.78),(29.69,.39),(29.89,.105),(29.988,0)])
    return score

def effects():
    fx=stereo()
    def rust(t,d,pan,level,band=(400,3900),grain=.23):
        # Soft airflow through cloth, or the short whisper of a wing edge.
        n=at(d)
        u=np.linspace(0.,1.,n)
        x=filt(rng.standard_normal(n),*band)
        rough=curve(u,zip(np.linspace(0.,1.,11),rng.uniform(-1,1,11)))
        place(fx,t,x*np.sin(np.pi*u)**1.27*(1+rough*grain),pan,level)
    def pin(t,pan,level,root,decay=.027,body=.43):
        # Each impulse strikes multiple inharmonic modes plus a damped spring.
        u=np.arange(at(7*decay))/SR
        z=filt(rng.standard_normal(len(u)),750,12900)*np.exp(-u/.0022)
        x=1.65*z
        for multiple,weight,hold in [(1,body,1),(2.16,.62,.54),(3.73,.34,.25),(5.2,.26,.22)]:
            f=root*multiple
            if f<18000:
                x+=weight*np.sin(TAU*f*u)*np.exp(-u/(decay*hold))
        x[:11]*=np.linspace(0,1,11)
        place(fx,t,x,pan,level)
    def leather(t,pan,v,d):
        rust(t,d,pan,v,(155,2040),.51)
        rust(t+d*.22,d*.7,pan,v-6,(790,5200),.41)
        u=np.arange(at(.12))/SR
        chirp=signal.chirp(u,570,.12,328)+.32*signal.chirp(u,1198,.12,631)
        place(fx,t+d*.28,chirp*np.sin(np.pi*u/.12)**2,pan,v-15)
    # Behind glass, with a broad low component shared between both walls.
    w=gain([(0,1.26),(1.41,1),(3.61,.74),(7.8,.66),(9.4,.94),(13.1,1.21),
            (15.17,.7),(19.92,.94),(21.8,.66),(23.1,.93),(24.85,.74),
            (26.64,.51),(27.38,.55),(28.64,1.17),(30,.97)])[:,0]
    shared=filt(rng.normal(size=N),82,460)
    for ch in (0,1):
        wind=filt(rng.normal(size=N),140,670)+shared*.82
        wind+=.16*filt(rng.normal(size=N),500,2020)
        wave=curve(np.arange(N),zip(np.linspace(0,N,62),rng.uniform(.69,1.11,62)))
        fx[:,ch]+=wind*wave*w*db(-45.1)/np.std(wind)
    rust(.10,1.18,-.27,-37,(540,1150))
    rust(1.29,.26,-.17,-35,(710,5390))
    rust(4.12,.26,.32,-38,(690,3560))
    rust(6.83,.44,-.26,-35,(270,1630))
    leather(8.80,.11,-29,.37)
    leather(9.24,.05,-29,.29)
    rust(9.59,.18,.17,-36,(330,1210))
    # The butterfly's spring is entirely separate from the watch escapement.
    pin(tick(242),-.17,-17,843,.023)
    pin(tick(242)+.043,-.15,-25,1740,.018)
    rust(tick(246),.69,-.22,-30,(410,2850))
    for i,frame in enumerate([246,248,251,255,261,264,271,276]):
        pin(tick(frame),-.23,-30+(i%3),780+i*79,.012)
    rust(11.24,.43,-.18,-31,(370,3320))
    pin(tick(283),-.15,-20,618,.017,.67)
    pin(tick(283)+.032,-.12,-26,1202,.023)
    rust(tick(283)-.029,.25,-.14,-26,(260,1290))
    # Closing and opening sweeps of the hinged fore- and hind-wings.
    # Match the .8 Hz drift of the 2.34 Hz flap in firefly.py.
    def wing(a,b,pans,levels):
        tt=np.arange(a,b,1/SR)
        phase=TAU*2.34*tt+.21*np.sin(TAU*.8*tt)-.26
        points=np.flatnonzero(np.diff(np.floor((phase+np.pi/2)/np.pi))>0)
        for i,j in enumerate(points):
            t=tt[j]
            pan=curve(t,pans)
            weight=curve(t,levels)-(4 if i%2 else 0)+rng.uniform(-1,1)
            rust(t-.045,.115,pan,weight-2,(210,1640),.48)
            rust(t-.014,.043,pan,weight-5,(1010,9850),.57)
            pin(t+.031,pan,weight+1,rng.uniform(1560,2040),.009,.31)
    wing(11.87,13.92,[(11.87,-.16),(12.64,.20),(13.67,.37)],[(11.87,-26),(12.82,-30),(13.8,-28)])
    # Offbeat stutter before the little brass weight bottoms out.
    for i,f in enumerate([335,337,340,344]):
        rust(tick(f),.087,.29,-25-i,(1260,7990))
        if i<3: pin(tick(f)+.047,.29,-27-i,1367-i*171,.017)
    pin(tick(345),.24,-16.8,473,.016,.79)
    pin(tick(345)+.022,.22,-24,1422,.028)
    rust(tick(346),.26,.13,-26,(340,3130))
    wing(14.56,19.77,[(14.56,.12),(15.03,-.32),(15.37,-.62),(16.57,-.46),
                     (17.33,-.29),(18.05,-.17),(18.95,.15),(19.77,.02)],
                     [(14.56,-26),(15.48,-22),(16.75,-25),(17.95,-22),(18.44,-25),(19.77,-37)])
    rust(15.32,.48,-.47,-29,(290,1490))
    rust(18.19,.67,-.07,-29,(390,3080))
    rust(21.72,.36,.26,-41,(215,1500))
    rust(23.53,.16,-.26,-40,(560,3560))
    # Thumb pressure, a short hard latch, then a lighter key release.
    leather(26.90,.08,-28,.39)
    rust(tick(656)-.014,.085,.04,-27,(118,998))
    pin(tick(656),.045,-29,315,.009,.53)
    pin(tick(660),.03,-10.6,538,.015,.58)
    pin(tick(660)+.010,.05,-14.5,1763,.013)
    pin(tick(660)+.027,.015,-17.8,349,.010,.79)
    pin(tick(668),.045,-15,1051,.014)
    pin(tick(668)+.017,.07,-21,2078,.011)
    # 5 Hz. The initial switch sounds once, all ticks come after it.
    for j in range(1,13):
        t=tick(660)+j/5
        pin(t,.09,-18.0 if j<=5 else -21.2,(1494,1170)[j%2],.009,.52)
        pin(t+.007,.08,-25,(1760,1450)[j%2],.010)
    wing(28.51,29.91,[(28.5,-.48),(29.4,-.03),(30,.23)],[(28.5,-31),(29.30,-25),(30,-31)])
    return air(fx,.66,-14,5980)

def dialogue():
    timing=json.loads((TASK/'inputs/dialogue/timing.json').read_text(encoding='utf8'))
    v=stereo()
    duck=np.zeros(N//48)
    for line in timing['lines']:
        path=TASK/line['path']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==line['sha256']
        x,sr=sf.read(path)
        assert sr==SR and x.ndim==1 and len(x)==line['samples']
        name=line['id']
        pan=-.087 if name.startswith('v') else .078
        target=dict(v1=-17.5,d1=-17.6,v2=-17.5,v3=-17.6,d2=-18.2,v4=-18,d3=-17.9)[name]
        if name=='d3':
            x*=db(curve(np.arange(len(x))/SR,[(0,0),(.36,0),(.52,2.2),(.58,6.1),(.73,6.1),(.8,0)]))
        x*=db(target-loud(x))
        a=at(line['start'])
        b=a+len(x)
        v[a:b,0]=x*np.sqrt((1-pan)/2)
        v[a:b,1]=x*np.sqrt((1+pan)/2)
        duck[(a//48-58):(b//48+141)]=1
    duck=ndimage.gaussian_filter1d(duck,67)
    return air(v,.54,-20.5,4850),np.repeat(duck,48)[:,None]

def main(bank,out,diagnostics):
    board=json.loads((TASK/'drafts/board.json').read_text(encoding='utf8'))
    cuts=np.cumsum([s['frames'] for s in board['shots']])
    if list(cuts)!=[32,98,164,208,246,313,361,434,474,526,561,595,641,684,720]:
        raise ValueError('镜头切点已变，须重核事件时间')
    score=music(bank.read_bytes())
    fx=effects()
    voices,duck=dialogue()
    score*=db(-1.55-3.8*duck)
    fx*=db(-1.4*duck)
    y=voices+score+fx
    y*=db(-16.9-loud(y))
    y=y/(1+(y/.83)**10)**.1
    y*=gain([(0,0),(.031,1),(29.57,1),(29.77,.90),(29.92,.38),(29.999,0)])
    assert np.isfinite(y).all() and y.shape==(1440000,2)
    sf.write(out,y,SR,subtype='PCM_16')
    master,sr=sf.read(out)
    assert sr==SR and not np.any(master[[0,-1],:])
    for name,x in [('voices',voices),('music',score),('effects',fx),('master',master)]:
        print(name,'LUFS %.2f, peak %.2f dBFS'%(loud(x),20*np.log10(np.max(np.abs(x)))))
        if diagnostics and name not in ('voices','master'):
            sf.write(out.with_name(name+'.wav'),x,SR,subtype='PCM_24')
    print('L/R correlation %.3f'%np.corrcoef(master.T)[0,1])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=TASK/'inputs/mix.wav')
    p.add_argument('--bank',type=Path,default=LIB/'gus.sf2')
    p.add_argument('--diagnostics',action='store_true',help='在测试目录另存音乐与拟音供试听')
    args=p.parse_args()
    main(args.bank,args.out,args.diagnostics)
