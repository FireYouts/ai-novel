"""Physical and cartoon foley for the tea table and three passes. All times in seconds."""
from common import *

rng=np.random.default_rng(39207)
bed=np.zeros((N,2))
wet=np.zeros_like(bed)

def noise(d,lo=None,hi=None,n=2):
    x=fil(rng.standard_normal(ns(d)),lo,hi,n)
    return x/rms(x)

def sig(d,fr,phase=0):
    if np.ndim(fr)==0: return np.sin(TAU*fr*axis(d)+phase)
    return np.sin(TAU/SR*np.cumsum(fr)+phase)

def pan(x,p):
    if np.ndim(p)==0:
        ang=(p+1)*np.pi/4
    else:
        ang=(np.clip(p,-1,1)+1)*np.pi/4
    return np.column_stack((x*np.cos(ang),x*np.sin(ang)))

def emit(at,x,peak,p=0,air=.17,att=.0007,end=.006):
    # Peak convention is before equal-power pan.
    i=ns(at)
    x=fade(x,att,end)
    st=pan(x*db(peak)/pk(x),p)
    bed[i:i+len(st)] += st
    wet[i:i+len(st)] += air*st

def cluster(at,root,amplitudes,d,peak,p,decay,air=.23):
    q=axis(d)
    x=sum(amp*sig(d,hz*root,phase)*np.exp(-q/max(.001,decay*scale))
          for hz,amp,scale,phase in amplitudes)
    emit(at,x,peak,p,air,.00023,min(d/4,.024))

def contour(q,points):
    return np.interp(q,[r[0] for r in points],[r[1] for r in points])

def bump(at,peak,p,f=255,wet=.15):
    d=.105
    q=axis(d)
    a=noise(d,285,3900)*np.exp(-q*150)
    b=sig(d,f*(1+.55*np.exp(-q*113)))*np.exp(-q*50)
    emit(at,.39*a+b,peak,p,wet,.0002)

def porcelain(at,peak,p,f=2284,short=False):
    a=[(1,1,1,.8),(1.011,.56,.83,0),(1.748,.56,.98,0),
       (2.57,.28,.37,.7),(3.37,.14,.27,.13),(4.62,.24,.20,1.8)]
    cluster(at,f,a,.54 if not short else .15,peak,p,.11 if not short else .03)
    bump(at-.001,peak-4,p,720)
    q=axis(.067)
    emit(at,noise(.067,1560,11800)*np.exp(-q*100),peak-5,p)

def cloth(at,d,peak,p=.0,soft=0):
    q=axis(d)
    env=np.sin(q/d*np.pi)**2
    y=(noise(d,165,1130)+.7*noise(d,1030,4900)+.17*noise(d,4000,10200))
    fluff=fil(y,100,2450) if soft else y
    texture=.65+.35*np.abs(noise(d,17,52))
    emit(at,fluff*texture*env,peak,p,.14)

def squeak(at,d,peak,p,pts):
    q=axis(d)
    f=contour(q,pts)*(1+.025*np.sin(135*q))
    y=sig(d,f)+.34*sig(d,f*2.06)+.13*sig(d,f*3.15)
    emit(at,np.sin(q/d*np.pi)**1.37*(y+.14*noise(d,1140,4400)),peak,p)

def bubble(q,t,f):
    # A trapped air cavity rings ever so slightly higher as the bubble contracts.
    return np.sin(TAU*f*(q+t*q*q))*np.exp(-q*(72+f*.015))

def tea():
    d=1.07
    q=axis(d)
    flow=np.clip(np.minimum((q-.06)/.17,(1.015-q)/.18),0,1)
    flow=flow**.62 * (.96+.066*noise(d,5,20))
    stream=(.27*noise(d,190,790)+.56*noise(d,690,2250)+.39*noise(d,1750,7250))
    emit(.0,stream*flow,-22,-.21,.16)
    # Continuous gurgle from many partly overlapping resonant bubbles.
    buf=np.zeros(len(q))
    spots=np.sort(rng.random(210)*.91+.056)
    for t in spots:
        size=rng.uniform(.018,.068)
        pitch=np.exp(rng.uniform(np.log(480),np.log(4820)))*(.78+t*.49)
        note=bubble(axis(size),rng.uniform(1,4),pitch)
        buf[ns(t):ns(t)+len(note)] += note*rng.uniform(.18,.9)
    f=contour(q,[(0,510),(.42,672),(.88,870),(1.05,945)])
    gurgle=buf+sig(d,f)*noise(d,32,163)*.29
    emit(.0,gurgle*flow,-17,-.15,.27)
    for t,pitch in [(1.002,715),(1.085,1072),(1.216,1510)]:
        q=axis(.11)
        emit(t,bubble(q,2.5,pitch),-25-(t-1)*23,-.14,.31)
    porcelain(.186,-27,-.29,2470)
    porcelain(.803,-24,-.17,2453)
    # Skittering sugar and a little slap on the stealing hand.
    cloth(.807,.344,-22,.2)
    cloth(1.178,.171,-18,.1)
    bump(1.350,-8,.14,244)
    q=axis(.073)
    emit(1.3503,noise(.073,1100,11200)*np.exp(-q*115),-13,.17)
    cluster(1.352,1480,[(1,.66,1,0),(2.672,.6,.48,.2),(4.12,.4,.41,.11)],
            .31,-17,.13,.054)
    squeak(1.36,.145,-21,.13,[(0,1220),(.035,1435),(.105,900),(.15,440)])
    cloth(1.412,.262,-20,.3)
    for i,t in enumerate((1.761,1.81,1.92,1.943,2.056)):
        porcelain(t,-27 if i!=1 else -22,-.24+(.14 if i%2 else 0),2583+rng.uniform(-98,128),i!=1)
        bump(t-.002,-27,-.1,720)
    cloth(1.68,.455,-22,-.32)
    # Head lift and sleeves. Gaps belong to the two voices.
    cloth(2.62,.314,-25,-.05)
    squeak(2.729,.178,-25,-.02,[(0,522),(.12,861),(.18,1100)])
    cloth(5.35,.32,-36,.14,1)
    cloth(6.44,.36,-27,-.21,1)
    cloth(7.78,.27,-32,-.18)
    cloth(8.23,.235,-32,-.1,1)
    # Teapot touches polished table, lid wobbles.
    cloth(9.81,.41,-26,.16,1)
    bump(10.119,-14,.24,153)
    cluster(10.12,415,[(1,.87,1,.82),(1.97,.45,.7,0),(3.26,.28,.71,.18)],.206,-24,.24,.045)
    for i,t in enumerate((10.123,10.181,10.248)):
        porcelain(t,-20-i*4,.22,1842+i*14,i>0)
    cloth(10.347,.18,-34,.17)
    # Catch before the burst.
    cloth(11.33,.368,-27,-.29,1)

def gust():
    d=1.28
    q=axis(d)
    # Starting impulse sweeps across the table, whump of cloth settling follows.
    for offset in (-.19,.22):
        shape=contour(q,[(0,0),(.22,.11),(.36,.51),(.405,1),(.53,.73),(.64,.48),(.85,.17),(1.28,0)])
        tex=noise(d,37,176)+.48*noise(d,90,630)+.25*noise(d,650,4700)
        emit(11.605,tex*shape,-10,offset+.58*np.tanh((q-.4)*5),.25)
    f=contour(q,[(0,58),(.26,126),(.39,423),(.57,138),(.66,90),(1.275,48)])
    emit(11.605,(sig(d,f)+sig(d,f*1.06))*np.exp(-((q-.41)/.166)**2),-19,.07,.23)
    for i in range(7):
        cloth(11.909+i*.062,.146,-15-i*.96,-.51+i*.14)
    bump(12.245,-13,.25,163)
    bump(12.326,-20,.22,126)
    porcelain(12.145,-25,-.32,2041,True)
    porcelain(12.201,-23,-.19,2132)
    porcelain(12.316,-29,-.22,2150,True)

def fly(near,pace,panmax,extra,cutoff=None):
    start=near-1.88*pace
    d=(cutoff-start) if cutoff else 3.6*pace
    u=axis(d)
    q=(u-1.88*pace)/pace
    p=panmax*np.tanh(q*2.69)
    dop=1-.24*q/np.sqrt(q*q+.13)
    shape=(.08+1.8*q*q)**(-.47)
    shape=shape*db(-2.7*np.maximum(0,np.abs(q)-1.31)*7)
    # Butterflies, polished wood, slipstream, no motor.
    speed=13.7/pace*(1+.057*np.sin(u*TAU*2.71))*dop
    flutter=.23+.77*((sig(d,speed)+1)/2)**3
    wing=(.78*noise(d,320,1030)+.47*noise(d,1840,5280)+.3*noise(d,5140,10500))
    emit(start,wing*shape*flutter,-18+extra,p,.30,end=.029)
    chord=np.zeros_like(u)
    for j in (0,1,2,3):
        detune=1+(.001+.0006*j)*np.sin(TAU*u*8+j)
        chord += sig(d,dop*(j+2)*93*detune)*(.74**j)
    emit(start,shape*chord*(.7+.2*flutter),-20+extra,p,.31,end=.024)
    for shift in (-.11,.123):
        rush=(noise(d,36,152)+.53*noise(d,145,787)+.21*noise(d,2490,8007))
        emit(start,rush*shape,-16.3+extra,shift+p*.91,.23,end=.024)
    scrape=(noise(d,100,487)+.35*noise(d,682,2981))*(.81+.12*noise(d,18,27))
    emit(start,shape*scrape,-20.35+extra,p,.18,end=.025)
    whistle=contour(q,[(-1.88,410),(-.78,750),(-.29,928),(.18,760),(.49,514),(1.72,340)])
    whistle=whistle*(1+.012*np.sin(49.2*q))
    emit(start,shape*sig(d,whistle)*(.5+flutter*.39),-29.7+extra,p,.24,end=.036)
    # Skipping over floorboard joins.
    for tm in np.arange(-.63,1,.148*pace):
        t=near+tm
        if cutoff and t>cutoff-.10:break
        bump(t,-27+extra-3*abs(tm),panmax*np.tanh(tm*2.69),rng.uniform(170,220))

def blow_kiss():
    d=.25
    q=axis(d)
    # Two coupled mouth formants slide into the lip-release.
    f=contour(q,[(0,528),(.045,730),(.096,1434),(.13,1167),(.15,673),(.24,385)])
    env=np.exp(-((q-.083)/.044)**2)
    x=(sig(d,f)+.31*sig(d,2.415*f)+.27*noise(d,748,3940))*env
    emit(21.302,x,-19,.40,.22)
    y=noise(.118,1473,7444)*np.exp(-axis(.118)*121)
    emit(21.416,y,-18,.45)
    emit(21.419,bubble(axis(.085),4.95,891),-21,.42,.18)
    for t,f,v in ((21.441,1920,-25),(21.491,2560,-27),(21.57,3840,-29)):
        cluster(t,f,[(1,1,1,0),(2,.2,.57,.35)],.34,v,.4,.076,.33)

def watch():
    cloth(22.465,.465,-26,.19,1)
    for n,t in enumerate((22.882,22.927,23.20,23.259,23.47,23.72,23.97,24.22)):
        peak=(-20,-26,-13,-19,-29,-31,-32,-36)[n]
        q=axis(.063)
        emit(t,(noise(.063,1340,6120)*.5+sig(.063,3868)*.31)*np.exp(-q*218),peak,.21)
        cluster(t+.0018,811 if n%2 else 1467,[(1,1,1,0),(2.72,.75,1,.86)],.08,peak-3,.21,.016,.13)

def yaw():
    # Low gliding chair-foot sweep and second layered shriek on the sharp turn.
    for t,d,root,pk0,side in [(24.06,.87,260,-24,-.57),(25.05,.56,349,-22,-.50),
                              (25.64,.42,411,-23,-.37),(26.04,.84,365,-20,-.26),
                              (27.95,.68,423,-17,.32)]:
        q=axis(d)
        grit=noise(d,138,560)+.5*noise(d,900,2860)
        f=root*contour(q/d,[(0,.45),(.39,1.37),(.53,1.30),(.82,.82),(1,.51)])*(1+.035*noise(d,5,62))
        x=grit*.63+sig(d,f)*.73+sig(d,f*2.04)*.36+sig(d,f*2.61)*.2
        emit(t,x*np.sin(np.pi*q/d),pk0,side,.19)
    for t in (24.08,24.189,25.18,25.32,26.552):
        bump(t,-19,-.49,155)
    d=.48
    q=axis(d)
    f=(923-655*q/d)*(1+.025*np.sin(88*q))
    emit(28.265,(sig(d,f)*.69+.41*noise(d,490,5710))*np.sin(np.pi*q/d),-18,.32,.18)
    cloth(28.53,.21,-13,.28)

def stop():
    # Palm contacts cheek. The resonant body drops in pitch and returns slowly.
    t=28.75
    q=axis(.105)
    emit(t,noise(.105,1470,8730)*np.exp(-q*121),-11,.17,.21)
    bump(t,-7,.23,155)
    bump(t+.012,-13,.21,76)
    bump(t+.047,-16,.28,210)
    q=axis(.49)
    ff=contour(q,[(0,368),(.045,136),(.11,390),(.196,212),(.26,285),(.42,205),(.49,194)])
    emit(t+.012,(sig(.49,ff)+.27*sig(.49,ff*2)+.16*sig(.49,ff*3))*np.exp(-q*7.5),-12,.16,.13)
    squeak(28.812,.201,-17,.2,[(0,940),(.06,1540),(.19,431)])
    cloth(28.86,.258,-21,.31)
    # Small, diminishing textile flaps left of frozen face, then a clean gap for the last line.
    for j,t in enumerate((29.164,29.292,29.398,29.5,29.603,29.72,29.853,30.03,30.244)):
        cloth(t,.104,-20-(j*.35),-.14-(.26 if j%2 else 0))
        bump(t+.04,-23-j*.43,-.22,298 if j%2 else 369)
    squeak(29.326,.165,-23,-.26,[(0,643),(.094,1069),(.168,770)])
    squeak(29.752,.125,-25,-.3,[(0,578),(.07,853),(.118,521)])
    # Last, tiny piece of metal settles.
    porcelain(31.46,-30,.19,2485,True)

if __name__=='__main__':
    tea()
    gust()
    fly(14.55,1,.82,.0)
    cloth(16.10,.61,-19,.34)
    cloth(16.55,.57,-24,.14)
    cloth(17.24,.36,-22,.08)
    fly(20.7,.91,.81,.49)
    blow_kiss()
    watch()
    yaw()
    fly(27.65,1.1,.62,1.94,28.747)
    stop()
    for ch in (0,1):
        bed[:,ch]+=noise(32,114,622,1)*db(-53.5)+noise(32,41,138,2)*db(-53.8)
    x=fil(bed+room(wet,1,1.1,4004)-wet,34)
    export(.94*np.tanh(x/.94),'foley.wav')
