"""Original short score for two voices, tea for two, one very fast stool.
Render via python rondo.py path/to/GeneralUser-GS.sf2 (tinysoundfont 0.3.7).
"""
from common import *
import tinysoundfont as tsf
import sys

# Each entry is a (GM instrument, pan, MIDI level).
instruments={
    'pno':(0,70,96), 'cl':(71,78,102), 'cel':(8,47,94), 'bell':(9,71,77),
    'harp':(46,42,82), 'pizz':(45,53,96), 'string':(48,73,88), 'bsn':(70,60,86),
    'bass':(32,64,80), 'jazz':(26,41,70), 'muted':(59,46,88), 'vibe':(11,82,75),
    'kit':(32,64,88), 'kit2':(16,64,86), 'brass':(61,50,91),
    'rock':(30,84,96), 'pick':(34,64,107), 'fiddle':(48,43,125),
}
rng=np.random.default_rng(1602)
bank=Path(sys.argv[1]).read_bytes()

class Band:
    def __init__(self,beat=.46):
        self.b=beat
        self.notes=[]
        self.channels={}
        self.s=tsf.Synth(samplerate=SR)
        self.sid=self.s.sfload(bank)
    def n(self,name,beat,key,ticks=.5,weight=70):
        if type(key) in (tuple,list):
            for j,q in enumerate(key): self.n(name,beat+.014*j,q,ticks,weight-2*j)
            return
        if name not in self.channels:
            ch=len(self.channels)
            self.channels[name]=ch
            preset,pan,amp=instruments[name]
            drum=name.startswith('kit')
            self.s.program_select(ch,self.sid,128 if drum else 0,preset,drum)
            self.s.control_change(ch,10,pan)
            self.s.control_change(ch,7,amp)
        ch=self.channels[name]
        p=max(0,ns(beat*self.b + rng.normal()*.005))
        v=min(max(9,int(weight+rng.normal()*2)),126)
        self.notes.append((p,v,ch,key))
        self.notes.append((p+ns(ticks*self.b),0,ch,key))
    def tune(self,name,notes,base=0,add=0):
        for at,n,length,v in notes: self.n(name,base+at,n+add,length,v)
    def go(self,dur,level,wet=.23,rt=.9):
        y=np.zeros((ns(dur),2))
        start=0
        for i,v,ch,q in sorted(self.notes)+[(len(y),0,0,0)]:
            if i>len(y):continue
            if start<i:
                y[start:i]=np.frombuffer(self.s.generate(i-start),dtype=np.float32).reshape((-1,2))
                start=i
            if v:self.s.noteon(ch,q,v)
            else:self.s.noteoff(ch,q)
        y=room(fil(y,42),wet,rt)
        return y*db(level)/rms(y)

def tea():
    # Eb. Three waltz beats with an implied fourth when the expression freezes.
    a=Band(.464)
    n=a.n
    harmony=[
        (39,[55,62,65,70]),(38,[55,58,62,65]),(36,[55,58,63,67]),(41,[57,63,67,72]),
        (41,[56,60,63,67]),(34,[56,62,65,72]),(39,[55,60,65,70]),(35,[56,62,65,71])]
    for i,(root,chord) in enumerate(harmony):
        k=i*3
        n('pizz',k,root+12,.8,75 if i<7 else 63)
        n('pno',k+.012,root,1.55,67)
        if i%2==0:
            for j,q in enumerate(chord):
                n('harp',k+.13*j,q,.95,56-j)
        if i==7:break
        n('pizz',k+.99,chord[:-1],.31,68)
        n('pizz',k+2,chord[:2],.34,60)
        if i in (1,2,4,5):
            n('pno',k+1.55,chord[-1],.57,56)
            n('harp',k+2.5,chord[-2],.29,58)
    # The fragment Bb-C-Eb returns in the lap and victory figures.
    a.tune('cel',[(.08,82,.66,77),(.85,84,.36,64),(1.35,87,.68,78),(2.58,86,.36,73),
                  (3.05,82,1.3,72),(4.56,79,.32,63),(5.02,74,.65,66),
                  (6,75,.4,70),(7,79,.66,68),(7.54,82,.49,60),(8,84,.85,61),
                  (12,84,.8,61),(13.55,80,.34,55),(14,79,.49,61),
                  (16,77,.5,60),(16.58,74,.36,56),(17.06,75,.65,59),
                  (18.01,77,.71,64),(19.66,79,.27,55),(20.15,80,.24,68),(21,83,1.15,67)])
    a.tune('cl',[(.052,70,.64,66),(.78,72,.35,61),(1.3,75,1.06,70),(2.54,74,.36,65),
               (3,70,.79,72),(4,67,.45,59),(5.44,65,.37,55),(6,63,1.32,60),
               (8.5,67,.4,63),(9,69,.62,67),(10,72,.42,72),(10.5,70,.34,61),(11.07,69,.54,65),
               (12,68,1.56,61),(14.48,67,.4,62),(15,65,.45,65),(16.03,62,.28,65),
               (16.5,63,.42,64),(17,65,.61,65),(18,63,1.43,67)])
    a.tune('bsn',[(4,55,.4,58),(5,50,.45,49),(9,53,.75,51),(10.7,55,.19,53),(11,57,.34,50),
                  (18,51,.74,52),(20.5,50,.24,56),(21,47,.66,68)])
    n('pno',21.03,[62,68,71],.65,60)
    x=a.go(11.3,-26,.28,1.22)
    return fade(gain(x,[(0,.89),(1.7,.98),(2.14,.74),(9.6,.87),(9.88,.88),(10.7,.74)]),.025,.35)

def gallop():
    # 8 bars, swung eighths. First line celeste, next line answered by reeds.
    a=Band((24-12.65)/32)
    n=a.n
    walking=[[39,43,46,48],[41,43,44,45],[46,41,38,40],[39,43,46,47],
             [48,43,39,37],[36,40,43,42],[41,43,44,45],[46,44,41,38]]
    jazz=[[55,60,65,70],[56,60,63,67],[56,62,67,72],[55,60,65,70],
          [55,58,63,67],[52,58,62,67],[56,60,63,67],[56,62,65,72]]
    for i,(bar,chord) in enumerate(zip(walking,jazz)):
        k=i*4
        for j,bass in enumerate(bar):
            n('bass',k+j,bass,.845,86 if j%2==0 else 81)
            if j in (0,2):n('pizz',k+j,bass+12,.45,64)
            n('kit',k+j,51,.48,92 if j%2==1 else 76)
            if j%2:
                n('kit',k+j+.63,51,.22,68)
                n('kit',k+j,44,.3,91)
                n('kit',k+j+.015,38,.27,74 if i<6 else 79)
            else:
                n('kit',k+j,36,.36,60)
            if (j+i)%3==1:n('kit',k+j+.64,38,.19,42)
        for j in (1,3):
            n('jazz',k+j+.034,chord[:3],.21,66)
            n('pizz',k+j,chord[1:],.25,83)
        for j in ([0,1.65,2.65] if i in (0,3,4,7) else [.65,2,3.63]):
            n('pno',k+j,chord,.38 if j!=2 else .62,80 if j<2.5 else 69)
        n('harp',k+.63,chord[-1],.25,50)
    a.tune('cl',[
        (0,70,.39,89),(.63,72,.3,90),(1,75,.54,94),(1.64,79,.35,87),(2.02,77,.62,88),
        (3,75,.47,80),(3.62,72,.28,72),(4,68,.51,81),(6,67,.3,69),(6.61,68,.27,69),
        (7,72,.47,81),(8,74,1.12,84),(9.62,77,.25,70),(10,79,.5,74),(10.62,77,.34,73),
        (11,74,.59,86),(11.61,70,.3,82),(12,75,.72,90),(13,72,.45,77),(14,70,.42,82),
        (16,67,.41,72),(16.61,70,.27,72),(17,72,.49,77),(17.63,75,.22,78),
        (18,79,.69,80),(19,75,.38,71),(19.63,72,.26,71),(20,76,1.1,84),
        (21.63,72,.41,79),(22,70,.99,72),(24,68,.42,74),(25,72,.3,80),(26,75,.43,78),
        (27.64,74,.3,76),(28,77,.94,76),(29.66,74,.36,72),(30,70,.34,80),(30.64,68,.28,77),(31,67,.5,76)])
    for j,p in ((0,82),(.62,84),(1,87),(2,89),(4,80),(5,79),(6.65,80),(8,86),
                (10.64,89),(12,87),(12.65,84),(14,82),(16,79),(17,84),(18,87),(20,88),
                (24.02,80),(27,84),(28,86),(29.66,82),(30,80),(31,79)):
        n('cel',j,p,.45,72)
    for k,p,d,v in [(5,60,.53,78),(5.64,63,.31,70),(6,65,.5,73),(8,65,.5,84),
                    (13.64,63,.34,80),(14,67,.5,89),(14.6,70,.4,88),(15,72,.43,86),
                    (22,64,.51,80),(23,60,.39,72),(23.62,58,.36,70),(24,56,.55,78),
                    (26,60,.54,77),(27,63,.56,77),(28,65,.55,78),(29.69,68,.36,84),(30,70,.58,85)]:
        n('muted',k,p,d,v)
    for j in (0,8,16,24):
        n('kit',j,49,.84,49 if j else 66)
    for j,p in enumerate((38,38,45,43,41)):
        n('kit',30.75+j*.25,p,.22,62+j*6)
    x=a.go(11.4,-22,.226,.84)
    return fade(gain(x,[(0,1.11),(1.13,1.07),(1.39,.76),(2.43,.76),(2.82,1),
        (7.18,1),(7.45,.74),(8.54,.74),(8.98,1),(11.3,1.1)]),.004,.05)

def sprint():
    a=Band(4.75/16)
    n=a.n
    for i,(root,triad) in enumerate([(40,[64,67,71]),(36,[60,64,67]),(38,[62,66,69]),(35,[59,63,66])]):
        k=4*i
        for j in range(8):
            at=k+.5*j
            chord=[root+12,root+19]
            n('pick',at,root if j not in (3,7) else root+12,.43,109 if j%2==0 else 97)
            n('rock',at,chord,.39 if j%3==0 else .27,96 if j%2==0 else 89)
            n('kit2',at,42,.27,98 if j%2 else 106)
            if j in (0,3,4,7):n('kit2',at,36,.28,95)
            if j in (2,6):n('kit2',at,38,.41,94)
            n('fiddle',at,triad[[0,2,1,2,0,2,1,2][j]]+12,.49,95 if j%2==0 else 76)
        for j in (0,1.5,3):
            n('brass',k+j,[q for q in triad[:2]],.63 if j else .93,81)
        n('kit2',k,49,2,73)
    a.tune('brass',[(0,71,.38,81),(.5,74,.46,74),(1,76,1.17,81),(2.48,74,.4,79),(3,71,.73,78),
        (4,72,1.25,82),(5.5,76,.97,81),(6.5,79,.35,75),(7,76,.72,76),
        (8,74,.57,72),(9,76,.4,78),(9.5,78,1.45,75),(11,74,.52,74),
        (12,75,.53,82),(13,78,.51,85),(14,81,1.05,84),(15.5,83,.47,88)])
    for j,p in enumerate((38,38,45,47,45,43,41,38)):
        n('kit2',14+j/4,p,.22,70+j*3)
    x=a.go(4.75,-21,.23,.69)
    return fade(gain(x,[(0,1),(2.46,1),(2.85,.77),(3.92,.78),(4.32,.96),(4.73,1)]),.01,.013)

def stinger():
    a=Band(.23)
    n=a.n
    n('pizz',0,[39,51,58],.59,113)
    n('bsn',0,51,.58,86)
    n('cel',.46,82,.71,98)
    n('pizz',.99,[51,67,72,75],.7,94)
    n('cel',1.02,87,1.1,85)
    n('bell',1.02,87,.8,68)
    return fade(a.go(.83,-24,.2,.66),.003,.22)

if __name__=='__main__':
    out=np.zeros((N,2))
    for t,part in ((0,tea),(12.65,gallop),(24,sprint),(31.17,stinger)):
        x=part()
        print(part.__name__, dbfs(pk(x)),dbfs(rms(x)))
        out[ns(t):ns(t)+len(x)] += x
    export(.95*np.tanh(out/.95),'music.wav')
