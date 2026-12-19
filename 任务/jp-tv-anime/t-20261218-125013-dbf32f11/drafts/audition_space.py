"""给试演准备轻量定位声。按分镜定位，不代替剪辑时的音乐与拟音制作。"""
import numpy as np
from scipy.signal import butter,sosfilt

SR=48000
SPF=2000
def field(*, sync=None, stems=False):
    rng=np.random.default_rng(10721)
    track=np.zeros((3840*SPF,2),np.float32)
    cues=[]
    def noise(n,lo,hi):
        z=sosfilt(butter(2,[lo,hi],fs=SR,btype='bandpass',output='sos'),rng.standard_normal(n))
        return z/max(.00001,np.sqrt(np.mean(z*z)))
    def add(f,x,pan=0):
        pos=round(f*SPF)
        e=min(len(track),pos+len(x))
        track[pos:e]+=np.outer(x[:e-pos],[np.sqrt(1-pan),np.sqrt(1+pan)])
    def bed(a,b,kind,vol,lo,hi):
        cues.append([a,b,kind])
        n=(b-a)*SPF
        t=np.arange(n)/SR
        env=np.minimum(1,np.minimum(t,t[-1]-t)*9)
        env*=.81+.13*np.sin(1.86*t)+.1*np.sin(4.6*t)
        for p in [-.74,.74]:
            x=noise(n,lo,hi)*vol*env
            if kind in ('湖岸','晚风','喷泉','隔篱'):
                count=int((b-a)/24*(18 if kind=='喷泉' else 3))
                for _ in range(count):
                    at=rng.integers(n)
                    dur=min(rng.integers(1300,5700),n-at)
                    y=np.arange(dur)/SR
                    hz=rng.uniform(370,1500)
                    x[at:at+dur]+=env[at:at+dur]*vol*1.5*np.sin(2*np.pi*hz*y*(1+1.7*y))*np.exp(-y*45)
            add(a,x,p)
    for a,b,name,vol,lo,hi in [
      (0,238,'水下',.0034,72,430),(241,1116,'湖岸',.0035,290,4300),
      (1116,1416,'晚风',.003,190,2600),(1416,1482,'水下',.004,75,420),
      (1490,1613,'水下',.0043,70,330),(1622,1942,'浪与风',.006,175,2700),
      (1996,2240,'阵风',.0046,180,2300),(2240,2337,'掠桌风',.0025,230,1600),
      (2458,2559,'回掷',.003,170,2400),(2691,3168,'晚风',.0036,200,3150),
      (3168,3678,'喷泉',.005,420,6400),(3678,3836,'隔篱',.003,190,1400)]:
        bed(a,b,name,vol,lo,hi)
    if stems:
        ambience=track
        track=np.zeros_like(ambience)
    def note(f,hz,amp,duration,pan=.0,kind='轻碰',bend=0,over=2.23):
        t=np.arange(int(duration*SR))/SR
        ph=2*np.pi*hz*t*(1+.5*bend*t/duration)
        env=(1-np.exp(-t*1200))*np.exp(-6*t/duration)
        x=(np.sin(ph)+.33*np.sin(ph*over)+.13*np.sin(ph*3.8))*env
        x=amp*x
        if sync is not None:
            f,x=sync(f,kind,x)
        add(f,x,pan);cues.append([f,kind])
    def brush(f,dur,lo,hi,amp,pan=.0,kind='拂动'):
        n=int(SR*dur)
        x=noise(n,lo,hi)*np.sin(np.linspace(0,np.pi,n))**1.6*amp
        if sync is not None:
            f,x=sync(f,kind,x)
        add(f,x,pan)
        cues.append([f,kind])
    # 同一纸声与三次短风。片尾纸声戛止在半揭。
    u=np.linspace(0,1,round(SR*.42))
    rip=(noise(len(u),1450,6900)*.036+noise(len(u),500,1300)*.019)
    rip*=np.sin(np.pi*u)**.34*(.65+.34*np.sin(2*np.pi*(13*u+15*u*u)))
    add(65,rip,.1);add(3757,rip[:12000],.1)
    cues.extend([[65,'整撕'],[3757,'同一声纸响截半']])
    t=np.arange(16800)/SR
    env=np.sin(np.pi*t/.35)**1.35
    whoosh=env*(.035*np.sin(2*np.pi*(970*t-870*t*t))+.019*noise(len(t),500,2650))
    for f in (416,1893,3353):
        add(f,whoosh);cues.append([f,'抽走支点'])
    for f in (48,55,334,376,443,672,704,972,1340,1352,1388,1392,1682,1696,1744,1749,2036,2144,2189,2196,2423,2516,2740,2895,3028,3049,3121,3299,3451,3485):
        note(f,174 if f%2 else 251,.058,.19,(-1)**f*.32)
    for f in [81,89,141,200,205,209,213,220,225,230,311,323,1422,1427,1435,1443,1446,1455,1460,1467,1472,1476,3272]:
        note(f,rng.uniform(490,950),.033,.115,rng.uniform(-.52,.52),'气泡或水点',.75)
    for f,hz in [(85,392),(97,494),(181,587),(1956,587),(1962,740),(1971,880)]:
        note(f,hz,.049,.75,.08,'拨弦',over=2.01)
    note(1996,385,.093,.26,.04,'断弦',-.92)
    for f in [540,591,918,941,1623,1629,2162,2225,2340,2345,2350,2355,2361,2374,2378,2382,2386,2390,2394,2398,2402,2406]:
        note(f,1450+f%7*54,.037,.34,.14 if f<2340 else .6-(f-2340)/65,'扣或环')
    for f,d in [(772,.16),(791,.16),(815,.44)]:
        brush(f,d,360,2700,.022,.06,'吹流苏')
    for f in (250,280,389,686,740,861,902,951,1092,1357,1368,1543,1662,1758,1813,2091,2170,2328,2413,2492,2758,2891,3005,3259,3304,3362,3710):
        brush(f,.28,280,3800,.011)
    for f in (1586,1626,1716,1785,1915,1996,2514):
        brush(f,1.12,140,4500,.022,.08,'浪涌')
    for f in (2562,2563,2566,2568,2571,2573,2577,2579,2583,2586,2590,2595,2601,2608,2619,2629):
        note(f,rng.uniform(480,850),rng.uniform(.026,.059),.13,rng.uniform(-.65,.65),'水滴敲篷',.21)
        brush(f,.04,640,3400,.012)
    for f in (3380,3386,3555,3564,3572,3579,3585,3590,3595,3599,3603,3607,3611,3615,3619):
        brush(f,.12,230,1600,.008,-.4,'薄翼')
    for f,h in [(1132,1690),(1137,1940)]:
        note(f,h,.012,.17,-.64,'暮鸟',.26)
    return (ambience,track,sorted(cues,key=lambda x:x[0])) if stems else (track,sorted(cues,key=lambda x:x[0]))
