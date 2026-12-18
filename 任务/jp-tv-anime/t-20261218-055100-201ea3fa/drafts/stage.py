"""Photography of Borrow Ten Seconds. FPS is the time base for all animation curves."""
from math import pi, sin, cos, exp
from pathlib import Path
from functools import lru_cache
import subprocess as sp, json, sys
import numpy as np
import skia as sk
from scipy.interpolate import PchipInterpolator
import performance, firefly as fly, watch

LEGACY='v1' in sys.argv
root=Path(__file__).resolve().parents[1]
board=json.loads((root/'drafts/board.json').read_text(encoding='utf8'))
shots=board['shots']
cut=np.cumsum([0]+[s['frames'] for s in shots]).tolist()
plates='- B0 A0 A1 C0 - B2 B3 B1 B0 C1 C2 A2 A3 - C3'.split()
sampler=sk.SamplingOptions(sk.CubicResampler.Mitchell())
@lru_cache(None)
def plate(k):
    return sk.Image.open(str(root/'inputs/art'/(k+'.png')))

def smooth(x):
    x=max(0,min(x,1))
    return x*x*(3-2*x)
def arc(points):
    return PchipInterpolator([r[0] for r in points],[r[1:] for r in points])
# screen projection in each camera. Body lags the wings. Roll changes before the apex.
paths={
6:arc([(0,937,732,595,-6,.07),(31,937,732,595,-6,.07),(37,937,725,610,-5,.12),
       (45,894,605,640,-13,.46),(53,866,473,630,5,.24),(66,1040,196,538,28,-.46)]),
7:arc([(0,665,905,245,27,-.32),(13,899,562,267,33,-.51),(19,1044,504,252,76,-.36),
       (24,1130,549,240,130,-.18),(29,1145,682,235,231,.48),(32,1116,727,232,315,.45),
       (37,1091,645,253,371,.14),(47,1261,355,299,394,-.32)]),
8:arc([(0,-185,802,265,53,-.24),(18,288,583,307,47,-.28),(31,518,492,314,49,.1),
       (44,704,514,290,53,.37),(55,798,433,241,21,.14),(72,672,264,194,-33,-.3)]),
9:arc([(0,1060,700,138,-32,-.34),(12,983,574,153,-9,-.18),
       (21,990,495,176,17,.33),(31,1032,349,159,5,.23),(39,1015,230,143,-19,.05)]),
15:arc([(0,904,1100,182,38,-.14),(13,1102,697,288,21,.38),
        (20,1128,550,272,-11,.22),(32,997,396,211,-23,-.33),(35,974,373,205,-17,-.28)])}
if not LEGACY:
    # The H3 plate lifts its gaze early. Put the moving source on that eyeline
    # before the second blink. Carry its bloom over the cut to the pair.
    paths[8]=arc([(0,-170,634,291,48,.12),(12,251,410,316,61,.15),
                  (22,509,277,295,54,-.26),(36,654,199,238,12,-.02),
                  (44,688,173,256,37,.13),(56,731,156,304,9,.10),
                  (64,713,149,283,-25,-.19),(72,623,117,246,-49,-.5)])
    paths[9]=arc([(0,1060,236,153,-32,-.2),(12,979,371,151,-17,.13),
                  (24,1024,465,187,26,.08),(32,1092,390,154,3,.34),(39,1065,254,155,-21,.22)])
def butterfly(n,i):
    x,y,span,roll,bank=paths[n](i)
    airborne=smooth((i-36)/10) if n==6 else 1.
    t=(cut[n-1]+i-287)/24
    return float(x),float(y+airborne*span*.024*sin(2*pi*2.34*t)),float(span),float(roll),float(bank)

def winder(c,i):
    # A pin supports the body, leaving room for the hindwing pendants.
    def alloy(dx):
        colors=[0x4e2010,0xc3762c,0xffe7a5,0x8b4318,0xffb951,0xffe9b4,0xb25920,0x663018]
        return sk.GradientShader.MakeLinear([(-dx,0),(dx,0)],[fly._rgba(k) for k in colors],[0,.16,.21,.36,.62,.78,.89,1])
    def ring(x,y,w,h,fill,outline=0x482419):
        r=sk.Rect.MakeLTRB(x-w,y-h,x+w,y+h)
        c.drawOval(r,fly._paint(fill))
        c.drawOval(r,fly._paint(outline,2))
    c.save()
    c.translate(931,960)
    c.save()
    c.scale(269,53)
    fly._glow(c,(0,0),1,0x0a091b,.94)
    c.restore()
    ring(0,0,147,26,alloy(147))
    c.drawRect(sk.Rect.MakeLTRB(-143,-22,143,0),fly._paint(alloy(147)))
    ring(0,-18,146,26,0x925129,0xffda76)
    ring(0,-21,136,21,0x543428)
    ring(0,-20,122,17,0x254451,0xffe5a3)
    ring(0,-21,87,13,alloy(87))
    for a in range(0,360,30):
        r=pi*a/180
        ring(105*cos(r),-20+15*sin(r),3,1.4,0xffde7f)
    ring(0,-27,55,10,alloy(55))
    c.drawRect(sk.Rect.MakeLTRB(-35,-45,35,-28),fly._paint(alloy(35)))
    ring(0,-45,39,7,alloy(39))
    c.drawRect(sk.Rect.MakeLTRB(-14,-130,14,-45),fly._paint(alloy(14)))
    ring(0,-122,24,7,alloy(24))
    for d in (1,-1):
        p=fly._path((d*11,-122),(d*34,-135,d*27,-163),(d*17,-136,0,-136),())
        c.drawPath(p,fly._paint(0xffce6e))
        c.drawPath(p,fly._paint(0x65412a,1.8))
    fly._glow(c,(0,-140),65,0xffde7f,exp(-((i-38)/6)**2)*.9)
    c.restore()

def draw_flight(c,n,i):
    x,y,span,roll,bank=butterfly(n,i)
    t=(cut[n-1]+i-287)/24
    op=None
    if n==6:
        if not LEGACY: winder(c,i)
        # Contact shadow disperses once the lower assembly clears the cradle.
        a=1-smooth((i-35)/17)
        spread=55+140*smooth(i/25)
        c.save()
        c.translate(937,805)
        c.scale(spread,.14*spread+19)
        fly._glow(c,(0,0),1.58,0x190f1d,.93*a)
        c.restore()
        if i<=41:
            op=.07+.9*smooth((i-4)/21)-.31*smooth((i-25)/6)+.34*smooth((i-31)/10)
        fly._glow(c,(943,773),177,0xffb951,.29*a)
    hist=[butterfly(n,k)[:2] for k in range(max(i-23,35 if n==6 else 0),i+1)]
    fly.trail(c,hist,t,.87)
    if n==8: fly._glow(c,(x+90,y),466,0xffc061,.21)
    if n==9 and not LEGACY:
        fly._glow(c,(x,y),1204,0xfff6db,.75*(1-smooth(i/18)))
    fly.draw(c,x,y,span,roll,t,bank=bank,open_amount=op,glow=.90)

def ambience(c,k,f):
    t=f/24
    # Soft snow is behind glass, only in the exposed parts of each plate.
    safe={'B0':(927,1120,0,864),'C3':(813,1262,105,960),'B3':(384,1544,207,841),
          'B2':(453,1573,0,445),'A0':(1610,1919,0,930),'A1':(10,480,0,552),
          'C1':(1427,1920,0,972),'C2':(30,648,0,618),'C0':(1350,1915,0,1079),
          'A2':(1522,1898,5,830),'A3':(6,449,4,723),'B1':(80,795,0,661)}
    l,r,top,b=safe[k]
    for j in range(round((r-l)*(b-top)/10500)):
        d=.5+.5*sin(j*47.6)
        u=(j*.4973+.17*sin(.72*t+j)+.016*t)%1
        v=(j*.71953+(t*(27+30*d))/(b-top))%1
        x=l+(r-l)*u
        y=top+(b-top)*v
        m=min(1,min(u,v,1-u,1-v)*10)
        fly._glow(c,(x,y),6+11*d,0xd4f6ff,m*.67)
        fly._disc(c,(x,y),.8+d*1.5,0xfafcff,.72*m)
    for j in range(21):
        u=(j*.3583+.016*t+.025*sin(j+1.3*t))%1
        v=(j*.6472-t*(.019+.007*sin(j)))%1
        a=(.19+.15*sin(t*2+j))*min(1,min(u,v,1-u,1-v)*10)
        fly._glow(c,(u*1920,v*1080),7+16*(.5+.5*sin(j*4.8)),0xffda7c,a)

def camera(c,n,i):
    zoom,xc,yc=1,960,540
    if n==2: zoom,xc,yc=1+.052*smooth((i-19)/39),1123,682
    if n==7: zoom,yc=1.135,1040-1010*smooth(i/39)
    if n==12: zoom,xc,yc=1.105,1044,561
    c.translate(xc,yc)
    c.scale(zoom,zoom)
    c.translate(-xc,-yc)

# Only omit frames in the quiet hold or the slow smile. Preserve all frames of the nod.
takes82=[i for i in range(73) if i not in {26,30,47,51,54,56,59}]
def dialogue82(c,i):
    j=takes82[i]
    if j>34:return
    # Track the lip centre in the actual 1344 x 768 take, not the layout sheet.
    yy=[512,514,514,514,526,525,526,523,515,511,499,499,494,493,491,491]
    y=yy[j] if j<len(yy) else (489 if j<22 else 488)
    x=742 if j<9 else 748 if j<22 else 750
    col=0xffcdc3 if j<10 else 0xfec8bf
    c.save()
    c.translate(0,-8.57)
    c.scale(1920/1344,1920/1344)
    c.translate(x,y)
    c.rotate(-32)
    p=fly._paint(col)
    p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle,2.6))
    c.drawOval(sk.Rect.MakeLTRB(-31,-18,31,20),p)
    c.drawPath(fly._path((-13,1),(-3,-3,7,-1,13,1)),fly._paint(0x813d36,1.6,.88))
    c.restore()
    if 6<=i<=25:
        c.save()
        c.translate(0,-8.57)
        c.scale(1920/1344,1920/1344)
        performance.lips(c,2,'C1',i+32,at=(x,y,-32,20,col,1.4,19))
        c.restore()

def render(c,n,i,source=None):
    f=cut[n-1]+i
    if n in (5,14):
        watch.render(c,i/24,click=n==14)
        return
    key=plates[n]
    c.save()
    camera(c,n,i)
    if source is None:
        c.save()
        c.translate(-4.12,0)
        c.scale(1080/466,1080/466)
        c.drawImage(plate(key),0,0,sampler)
        performance.pose(c,key,n,f)
        c.restore()
    else:
        c.drawImageRect(source,sk.Rect.MakeXYWH(0,-8.57,1920,1097.14),sampler)
    if n==2 and source is not None:
        dialogue82(c,i)
        key='C1'
    ambience(c,key,f)
    c.restore()
    if n in paths:draw_flight(c,n,i)
    if n==15 and i>=31 and not LEGACY:
        c.drawColor(sk.ColorSetARGB(round(230*smooth((i-31)/5)),5,11,28))
    if n==1 and i<8:
        c.drawColor(sk.ColorSetARGB(round(161*(1-smooth(i/8))),7,17,39))

def movie(n,preview=False):
    s=shots[n-1]
    w,h=(896,504) if preview else tuple(board['canvas'])
    surface=sk.Surface(w,h)
    c=surface.getCanvas()
    decoder=None
    frame_number=-1
    if n in (2,8) and not LEGACY:
        src=root/('results/S81/v001/take.mp4' if n==8 else 'results/S82/v001/take.mp4')
        assert src.exists()
        decoder=sp.Popen(['ffmpeg','-loglevel','error','-i',str(src),'-an','-f','rawvideo',
                          '-pix_fmt','bgra','-'],stdout=sp.PIPE)
    file=root/((f'drafts/S{n:02d}.mp4' if LEGACY else s['animatic']['file']) if preview else s['source'])
    args=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgra','-s',f'{w}x{h}',
          '-r','24','-i','-','-an','-c:v','libx264','-threads','5','-preset','fast',
          '-crf','17' if preview else '13','-pix_fmt','yuv420p','-movflags','+faststart',str(file)]
    with sp.Popen(args,stdin=sp.PIPE) as proc:
        for i in range(s['frames']):
            c.save()
            c.scale(w/1920,w/1920)
            source=None
            if decoder:
                target=takes82[i] if n==2 else i
                while frame_number<target:
                    buf=decoder.stdout.read(1344*768*4)
                    frame_number+=1
                source=sk.Image.fromarray(np.frombuffer(buf,np.uint8).reshape(768,1344,4),colorType=sk.ColorType.kBGRA_8888_ColorType)
            render(c,n,i,source)
            c.restore()
            pixels=surface.makeImageSnapshot().toarray(colorType=sk.ColorType.kBGRA_8888_ColorType)
            proc.stdin.write(pixels.tobytes())
    assert proc.returncode==0
    if decoder:assert decoder.wait()==0
    print(file.name,flush=True)
if __name__=='__main__':
    for n in ([int(a) for a in sys.argv[2:] if a.isdigit()] or range(1,16)):
        movie(n,sys.argv[1]=='preview')
