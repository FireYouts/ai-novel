"""48 kHz post mix for the selected shots only. Frame zero is the first picture."""
from pathlib import Path
import sys, json, hashlib, subprocess
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"drafts/takes"))
from sync import timed_field
SR, F, END = 48000, 2000, 3375
N = END*F
OUTPUT = ROOT/"inputs/audio/v003"
OUTPUT.mkdir(exist_ok=True)
read = lambda file: json.loads((ROOT/file).read_text(encoding="utf-8-sig"))
def save(file,data):
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")

def gain(db):
    return 10**(db/20)

def trim(bus,a,z):
    n = min(2500,(z-a)*F//3)
    ramp = np.linspace(1,0,n)[:,None]
    bus[a*F-n:a*F] *= ramp
    bus[a*F:z*F] = 0
    if z < END:
        bus[z*F:z*F+n] *= ramp[::-1]

# Re-seat full lines only, no syllable retiming or change of voice.
voice, rate = sf.read(ROOT/"inputs/audio/v001/dialogue.wav",frames=N,dtype="float32")
assert rate == SR and voice.shape == (N,)
dx = np.zeros((N,2),np.float32)
acting = read("drafts/acting.json")
lines = []
for cue in acting["speech"]+acting["reactions"]:
    a,z = cue["range"]
    if a>=END:
        continue
    key = cue["id"]
    delay = {"D02":12,"D11":8}.get(key,0)
    db = {"D04":1,"D13":1,"D12":.6,"D17":-1.25,"D05":-.7,"D21":1,"L1":1.8,"L1b":1.4}.get(key,0)
    clip = voice[a*F:z*F].copy()
    voice[a*F:z*F] = 0
    slot = dx[(a+delay)*F:(z+delay)*F]
    assert not slot.any() and len(slot)==len(clip)
    slot[:] = clip[:,None]*gain(db)
    lines.append(dict(id=key,shot=cue.get("shot"),text=cue.get("text",""),original=[a,z],
                      frames=[a+delay,z+delay],gain_db=db))
assert not voice.any() and len(lines)==25
bed,fx,old = timed_field(stems=True)
bed,fx=bed[:N].copy(),fx[:N].copy()
cues = []
def move(bus,a,z,dst):
    part=bus[a*F:z*F].copy()
    bus[a*F:z*F] = 0
    bus[dst*F:(dst+z-a)*F]+=part

# Three identical whistles, aligned to the onset of the chair / anchor slide.
for orig,dst in [(416,418),(1893,1900),(3353,3348)]:
    move(fx,orig,orig+9,dst)
    cues.append([dst,"同一声抽走支点",orig])
trim(fx,228,240)
trim(bed,238,240)
trim(fx,1613,1622)
trim(fx,1949,1952)
trim(fx,2411,2456)
trim(fx,2559,2561)
trim(fx,2633,2691)
trim(fx,3362,3375)
bed*=1.24
fx*=1.19
foley = np.zeros_like(dx)
music = np.zeros_like(dx)
rng=np.random.default_rng(31874)
def synth(f,duration,amp,low,high,hz=0,tail=0,pan=0,label="",bus=foley,bend=0,tonal=.7):
    n=int(SR*duration)
    t=np.arange(n)/SR
    u=t/duration
    noise=sosfilt(butter(2,[low,high],fs=SR,btype="bandpass",output="sos"),rng.normal(size=n))
    noise/=max(.0001,noise.std())
    if hz:
        ph=2*np.pi*t*(hz+.5*bend*u)
        s=np.sin(ph)+.29*np.sin(ph*2.017)+.12*np.sin(ph*3.05)
        noise=noise*(1-tonal)+tonal*s
    env=(1-np.exp(-1950*t))*np.exp(-tail*u)*np.minimum(1,(1-u)*30) if tail else np.sin(np.pi*u)**1.32
    a=round(f*F); z=min(N,a+n)
    bus[a:z]+=np.outer((env*amp*noise)[:z-a],[np.sqrt(1-pan),np.sqrt(1+pan)])
    if label:cues.append([f,label])

# Underwater tension, reel pawl, the two casts, small material impacts.
synth(28,.62,.018,120,430,184,0,.23,"鱼线轻颤",bend=45)
for f in [229,230.4,231.8,233.1,234.4,235.6,236.7]:
    synth(f,.043,.115,1300,7000,1710,5,.1,"线轮棘爪",bend=-505,tonal=.47)
for f,p in [(247,.36),(266,-.4),(1680,-.35),(1683,.35)]:
    synth(f,.55,.027,680,3900,900,0,p,"放线",bend=-610,tonal=.36)
for f,h,p in [(417,197,.1),(445,159,.27),(702,162,.28),(972,145,-.3),
              (1340,126,-.46),(1352,164,.43),(1682,151,-.35),(1696,123,.29),
              (1744,95,-.29),(1749,104,.3),(2036,140,.35),(2144,342,.05),
              (2193,198,.54),(2198,251,.55),(2740,472,-.27),(3121,180,-.23),(3361,182,.25)]:
    synth(f,.235,.075 if f not in (1744,1749,2036) else .14,190,2200,h,6.5,p,"触木、脚步或压膝",bend=-h*.32)
for f,p in [(418,.27),(3349,-.17)]:
    synth(f,.47,.031,260,2100,344,0,p,"椅脚擦过",bend=-174,tonal=.39)
for f in [455,465,311,322,1389,1394,1460,1464,2741,3273,3300]:
    synth(f,.12,.035,320,2900,660,5,.05,"水点",bend=500)
for f,d,p in [(698,.33,.06),(735,.46,-.16),(857,.1,-.3),(912,.28,-.32),(946,.57,.4),
              (1360,.54,-.44),(1371,.38,.3),(1540,.47,0),(1900,.34,.32),(2088,.22,-.3),
              (2092,.24,.35),(2148,.29,.1),(2300,.46,.08),(2332,.59,-.34),(2474,.65,.4),
              (2752,.41,-.17),(2868,.39,.14),(2890,.34,-.18),(2952,.64,.06),
              (2994,.53,-.36),(3010,.34,.1),(3301,.56,.3)]:
    synth(f,d,.016,290,3400,0,0,p,"衣料、篷面或索具摩擦")
synth(1567,1.55,.035,47,240,96,0,-.1,"鱼眼睁开，水压下沉",bend=-54)
synth(1594,.78,.054,120,1400,0,0,.1,"吸水，出水前骤停")
synth(1623,.185,.105,950,6600,2511,5,-.35,"左铃")
synth(1629,.236,.11,1050,5900,2190,5,.37,"右铃")
for f in [1623,1709,1752,1914,1996,2082]:
    synth(f,.83,.037,60,890,0,0,.07,"浪头低频")
synth(2440,.38,.175,60,850,122,6,.05,"布兜受力",bend=-62)
synth(2443,.21,.072,420,3400,358,6,.44,"绳索绷紧",bend=370)
synth(2495,.78,.033,520,3200,670,0,.37,"回掷收索",bend=387)
synth(2536,.89,.24,58,540,91,6,0,"鱼身落水",bend=-43,tonal=.46)
synth(2536,.92,.047,430,5200,0,0,.1,"水花散开")
synth(3020,.14,.014,720,2200,932,6,.25,"铁盒触木")
synth(3312,.15,.026,230,2100,360,5,.3,"按住桶扣")
# A short, original action cue. Clear space for both punchlines and the rings.
for start,stop in [(1622,1942),(1996,2334)]:
    for j,f in enumerate(range(start,stop,6)):
        fade=min(1,(stop-f)/38)
        if f>=stop-6:break
        if j%4 in (0,3):
            synth(f,.212,.115*fade if j%4==0 else .064*fade,75,1600,132,6,0,"鼓点",music,-99,.82)
        if j%4==2:
            synth(f,.175,.032*fade,430,4900,195,6,.14,"小鼓",music,-68,.44)
        if j%8 in (0,3,4,6):
            hz=[146.83,174.61,220,196,146.83,261.63,293.66,220][(j//8*2+j%8)%8]
            synth(f,.244,.047*fade,420,2700,hz,5,-.21,"短拨弦",music,0,.95)
        if j%2:
            synth(f,.086,.012*fade,3800,9700,0,5,.36,"",music)
# Keep room for speech. The quiet before the name and after the reel is intentional.
duck = np.ones(N,np.float32)
for line in lines:
    if line["text"]:
        a,z=[i*F for i in line["frames"]]
        for start,end,i,j in ((a-4*F,a,1,.54),(a,z,.54,.54),(z,z+6*F,.54,1)):
            duck[start:end]=np.minimum(duck[start:end],np.linspace(i,j,end-start))
for bus in [fx,foley,music]:
    bus*=duck[:,None]
for bus in [bed,fx,foley,music]:
    bus[-8*F:]*=np.cos(np.linspace(0,np.pi/2,8*F))[:,None]**2
files={}
master=np.zeros_like(dx)
def export(name,samples):
    assert samples.shape==(N,2) and np.max(abs(samples)) < 1
    file=OUTPUT/name
    sf.write(file,samples,SR,subtype="PCM_24")
    files[name]=hashlib.sha256(file.read_bytes()).hexdigest()
for name,pcm in [("dialogue",dx),("ambience",bed),("effects",fx),("foley",foley),("score",music)]:
    export(name+".flac",pcm)
    master+=pcm
# 1:1 below the ceiling knee, smooth soft limiting only on peaks.
master*=gain(1.35)
active=np.abs(master)>.69
master[active]=np.sign(master[active])*(.69+.12*np.tanh((abs(master[active])-.69)/.12))
export("mix.wav",master)
save(OUTPUT/"mix.json",dict(rate=SR,samples=N,through="S74",lines=lines,
    source_fx="drafts/takes/sync.py · timed_field(stems=True)，见 mix.py 中按整片格调整的声源",
    old_cues=[v for v in old if v[0]<END],cues=sorted(cues),files=files,
    bus="分轨已做对白避让，合计后增益 1.35 dB，0.69 以上软限幅，公式见 mix.py"))
print(OUTPUT,files["mix.wav"])
