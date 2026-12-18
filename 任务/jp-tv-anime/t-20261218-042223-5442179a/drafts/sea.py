"""S01 / S09. Fixed harbour, moving water surface and two buoyant paper hulls.

Coordinates are in 1024 x 576 layout units. Z is depth normalised to the
first boat's starting plane. Only the static distant painting comes from an
image. All moving lights, birds, hulls, wakes and occlusions are drawn here.
"""
from functools import lru_cache
from math import pi, sin, cos, atan2, degrees, sqrt
from pathlib import Path
import random
import numpy as np
import skia as sk
from film import paint, path, grad, ease

ROOT = Path(__file__).resolve().parents[1]
SEA = sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy((ROOT/'inputs/harbour.png').read_bytes()))
KAI = sk.Typeface.MakeFromFile('C:/Windows/Fonts/simkai.ttf')
START = ((403,511,.55), (626,517,.66))
HORIZON, H, LENS = 244., 267., 890.
# amplitude, wavelength, incoming direction, phase, angular speed
SWELLS = ((6.8, 355, .69, .8, 1.82), (3.2, 217, -.87, 1.62, 2.33),
          (1.32, 126, .87, 2.7, 3.13), (.72, 85, -.67, -2.5, 3.85))


def tint(code, alpha=1):
    p = paint(code)
    p.setAlphaf(max(0., min(1., alpha)))
    return p


def draw_boat(canvas, x, y, z, red, angle=0):
    """Same fold and stitches from the table. Caller supplies contact shadow."""
    c = canvas
    c.save()
    c.translate(x,y)
    c.rotate(angle)
    c.scale(z,z)
    def area(s, fill, outline=None, width=1.35):
        c.drawPath(path(s),paint(fill))
        if outline:
            c.drawPath(path(s),paint(outline,width))
    def pen(s, color, width=1):
        c.drawPath(path(s),paint(color,width))
    rim = 'd94832' if red else '1b818b'
    area('M-138 -79 L0 -54 L138 -79 L70 -3 L-69 -3 Z','a68d91','744a4a')
    area('M-83 -40 L0 -134 L83 -40 L0 -3 Z','fffae1','835851')
    area('M0 -134 L8 -44 L76 -40 Z','d7c7b4')
    pen('M-76 -51 L-1 -133 L79 -46','fff7d9',2.3)
    pen('M-70 -49 L-5 -123','e7ab69',.85)
    area('M-6 -126 L-1 -131 L-6 -48 L-20 -52','33ee9663')
    area('M-139 -79 L0 -43 L138 -79 L72 -2 L-69 -2 Z',
         grad(-72,-3,'fffefa','fff2d3','fdd7a5'),'844645',1.4)
    area('M0 -43 L138 -79 L72 -2 L-69 -2 Z','ffefd0','a26751',.9)
    area('M-133 -72 L-127 -65 L-19 -32 L-8 -39 Z',rim)
    area('M129 -71 L122 -62 L-48 -3 L-64 -3 Z',rim)
    pen('M-112 -53 L-46 -32 M96 -38 L46 -21','cc9d77',.85)
    area('M48 -26 L53 -19 L60 -19 L53 -14 L52 -8 L47 -14 L39 -15 L45 -19 Z',rim)
    pen('M-136 -77 L-1 -42 L135 -78','fffdee',2.2)
    pen('M-126 -60 L-74 -7 L-15 -7 M-28 -7 L65 -7 L110 -48','d99a76',.8)
    for j in range(21):
        u,v = -117+5*j, -59+1.36*j
        c.drawLine(u,v,u+2.7,v+.73,paint('a98c5a47',.64))
    for j in range(29):
        u,v = -33+5*j,-4-1.74*j
        c.drawLine(u,v,u+2.7,v-.94,paint('a98c5a47',.65))
    pen('M-142 -78 L-69 -2','ffefa8')
    c.restore()


def phase(x,z,wave):
    amp, wavelength, dx, phase0, rate = wave
    return (x*dx + (z-1)*LENS*sqrt(1-dx*dx))*(2*pi/wavelength) + phase0


def swell(x,z,t):
    return sum(w[0]*sin(phase(x,z,w)+w[-1]*t) for w in SWELLS)


def ship(i,t):
    x0,y0,k = START[i]
    z0 = H / (y0-HORIZON)
    # Equal travel vectors in world space, fixed baseline. The two dimensional
    # centres move towards the same vanishing point as distance increases.
    xw = (x0-512)*z0 + 20*t
    z = z0 + .124*t
    inv = z0/z
    u = 512+xw/z
    half = 63*k*z0
    # Two contact points support a rigid keel. A short damping delay prevents
    # the hull from copying every small wavelet. Exact match cut at t = 0.
    engage = ease(0,.39,t)
    points = [swell(xw+p,z,t-.065)*engage for p in (-half,0,half)]
    h = (points[0]+2*points[1]+points[2])/4
    roll = degrees(atan2(points[0]-points[2],2*half))*.78
    return dict(x=u, y=HORIZON+(H-h)/z, scale=k*inv, roll=roll, water_height=h,
                world_x=xw, depth=z, red=i==0, support=points)


@lru_cache(maxsize=2)
def water_grid(width):
    # A small mesh in camera coordinates drives the lighting pass only.
    n = min(width,1440)
    u = np.arange(n,dtype='float32')[None,:]*(1024/n)
    v = np.arange(round(315*n/1024),dtype='float32')[:,None]*(1024/n) + 261
    z = H / (v-HORIZON)
    x = (u-512)*z
    growth = np.minimum((v-261)/125,1)
    glint = np.exp(-((u-290)/(43+(v-261)*.26))**2)
    return [phase(x,z,w) for w in SWELLS], growth, glint


def light_water(c,t,width):
    phases, growth, glint = water_grid(width)
    # Projected travelling crests and troughs. No image remapping.
    a,b,d,e = [np.sin(p+w[-1]*t) for p,w in zip(phases,SWELLS)]
    big = .55*a+.31*b+.14*d
    crest = .48*d+.52*e
    energy = np.maximum(0, .48*big+.52*crest-.31)**2
    shine = (energy*370+np.maximum(0,big)*19)*(1+.95*glint)
    shade = np.maximum(0,-big-.08)*46
    rgba = np.empty((*big.shape,4),dtype='uint8')
    hot = shine>shade
    for k,day,dusk in [(0,152+103*glint,0),(1,239+12*glint,55),(2,250-68*glint,84)]:
        rgba[:,:,k] = np.where(hot,day,dusk)
    # Opposing highlights and shadows meet continuously at neutral grey.
    rgba[:,:,3] = np.clip(np.abs(shine-shade)*growth,0,144)
    wash = sk.Image.fromarray(rgba,colorType=sk.kRGBA_8888_ColorType,
                              alphaType=sk.kUnpremul_AlphaType)
    c.drawImageRect(wash,sk.Rect.MakeXYWH(0,261,1024,315),sk.SamplingOptions(sk.FilterMode.kLinear))


def breakers(c,t):
    """Short cel-painted broken crests follow travelling waves in world space."""
    rng = random.Random(615)
    white = sk.Paint(AntiAlias=True)
    for j in range(97):
        w = SWELLS[2+j%2]
        x = rng.uniform(-1,1)
        z0 = H/(rng.uniform(314,600)-HORIZON)
        xw = x*500*z0
        span = rng.uniform(14,55)
        # Follow a constant phase, with a smooth crest moving toward shore.
        phi = phase(xw,z0,w)
        cycle = round((phi-pi*.5)/(2*pi))
        rate = w[1]/(2*pi*LENS*sqrt(1-w[2]**2))
        z = z0+(cycle*2*pi+.5*pi-phi-w[-1]*t)*rate
        if z < .75:
            continue
        y = HORIZON+(H-swell(xw,z,t))/z
        u = 512+xw/z
        if y>594 or not -65<u<1089:
            continue
        gain = (.55+.45*sin(2.37*t+j*6.617))*ease(304,419,y)
        warm = abs(u-290)<78
        for a in range(3):
            s = (a-1)*span*.58
            wid = (.23+.11*sin(4*t+j+a))*span
            left,right = xw+s-wid,xw+s+wid
            r0 = sk.Path()
            thick = (.85+.38*sin(j*2.1+a))/(z*z)
            for n in range(13):
                m = n if n<=6 else 12-n
                xx = left+(right-left)*m/6
                zz = z-rate*(phase(xx,z,w)-phase(xw,z,w))
                sx = 512+xx/zz
                sy = HORIZON+(H-swell(xx,zz,t))/zz + .44*sin(5*t+m*1.2+j)
                sy += (-1 if n<=6 else 1)*thick*sin(pi*m/6)
                if n==0:
                    r0.moveTo(sx,sy)
                else:
                    r0.lineTo(sx,sy)
            white.setColor(0xfffff6ce if warm else 0xffc9f5eb)
            white.setAlphaf(gain*(.64 if a==1 else .43))
            c.drawPath(r0.close(),white)


def sparkles(c,t):
    rng = random.Random(241)
    for j in range(245):
        x0 = rng.gauss(291,68)
        y0 = rng.uniform(254,560)
        w = rng.uniform(1.5,13)
        speed = rng.uniform(2.4,5.3)
        z = H/(y0-HORIZON)
        xw = (x0-512)*z
        q = speed*t+j*15.1
        a = ease(.04,1,sin(q))
        if a<.035:
            continue
        x = x0+3.5*cos(q*.57)/z
        y = y0-swell(xw,z,t)*.61/z
        c.drawOval(sk.Rect.MakeXYWH(x-w*a,y,2*w*a,max(.75,2.4/z)),tint('fff8ca',a*.87))
        if j%10 == 2:
            c.save()
            c.translate(x,y)
            c.scale(a/z,a/z)
            c.drawPath(path('M0 -11 Q0 0 8 0 Q0 0 0 11 Q0 0 -8 0 Q0 0 0 -11'),tint('fffde2',a))
            c.restore()


def gulls(c,t):
    # Individual shoulder and wingtip phases, planing between strokes.
    for j in range(4):
        x = -41+136*t-j*68
        y = 152-46*sin(.0054*x)-j*22+4*sin(3*t+j)
        phase = t*(5.4+j*.2)+j*2.3
        h = 8*sin(phase)
        q = 13*sin(phase-.56)
        c.save()
        c.translate(x,y)
        c.rotate(-4+5*sin(phase*.72))
        size = 1.43-.188*j
        c.scale(size,size)
        wing = sk.Path().moveTo(-20,q).quadTo(-11,h-6,0,0).quadTo(11,h-8,22,q-2)
        wing.quadTo(13,h-4,10,h-2).lineTo(11,h-.5).quadTo(6,h-1,2,2)
        wing.lineTo(-2,2).quadTo(-8,h-2,-12,h-1).lineTo(-11,h-2.4).close()
        c.drawPath(wing,paint('664b46'))
        c.drawOval(sk.Rect.MakeXYWH(-4,-1.1,9,4.3),paint('574342'))
        c.drawOval(sk.Rect.MakeXYWH(2,-1.3,3.5,2.7),paint('fed596'))
        c.drawPath(path('M4 -1 L8 0 L4 .8 Z'),paint('995744'))
        c.restore()

def sail(c,i,t):
    b = ship(i,t)
    x,y,k,z = b['x'],b['y'],b['scale'],b['depth']
    c.save()
    c.translate(x,y)
    c.scale(k,k)
    # Surface along the footing. Deep water masks the bottom of the fold.
    def front(u):
        p = b['world_x']+u*k*z
        wave = swell(p,z-.012,t)*ease(0,.39,t)
        return -8.4+(b['water_height']-wave)/(k*z)+1.15*sin(u*.131+6*t)
    c.drawOval(sk.Rect.MakeXYWH(-110,-10,228,21),paint('70035063'))
    # The mirrored hull is interrupted into strokes as it crosses ripples.
    for j in range(15):
        v = 2.8*j-2.5
        drift = sin(1.33*j+6*t+i)*2.6 + 6*cos(2*t+.39*j)
        c.save()
        c.clipRect(sk.Rect.MakeXYWH(-152,v,304,1.4+.61*cos(4*t+j)),doAntiAlias=True)
        c.saveLayerAlpha(sk.Rect.MakeXYWH(-152,v,304,3),round(170*(1-j/15)**1.15))
        c.translate(drift,-3)
        c.scale(1,-.46)
        draw_boat(c,0,0,1,i==0,b['roll'])
        c.restore()
        c.restore()
    # Bow wave and wake begin slightly aft of the visible hull edge.
    for j in range(4):
        u = ((t*1.48+i*.32+j/4)%1)
        life = sin(pi*u)*.63*ease(0,.36,t)
        width = 79+69*u
        crease = sk.Path()
        for n in range(45):
            h = (n/22-1)
            px = width*h-44*u
            py = 1+(1-h*h)*7+u*46 + 1.5*sin(8*h+5*t)
            if n==0:
                crease.moveTo(px,py)
            else:
                crease.lineTo(px,py)
        p = tint('c1fbfa',life)
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(2.15-1.4*u)
        c.drawPath(crease,p)
    bank = sk.Path().moveTo(-177,-176).lineTo(177,-176)
    for u in range(177,-179,-2):
        bank.lineTo(u,front(u))
    c.save()
    c.clipPath(bank.close(),doAntiAlias=True)
    draw_boat(c,0,0,1,i==0,b['roll'])
    c.restore()
    for j in range(11):
        u0 = -95+17*j+4*sin(t*3+j)
        u1 = u0+17+7*cos(t*4+j*2.9)
        v = front(u0)
        c.drawLine(u0,v,u1,front(u1),paint('e6fff6cc' if j<6 else 'cae4fffb',2.7))
        c.drawOval(sk.Rect.MakeXYWH(u0,v+2+1.2*sin(j+t*3),14+6*sin(t*3+j),1.5),paint('9750dfdc'))
    c.restore()


def title(c,t):
    a = ease(.16,.88,t)
    if a<=0:
        return
    c.save()
    c.translate(632,126+(1-a)*8)
    font = sk.Font(KAI,64)
    c.saveLayerAlpha(sk.Rect.MakeXYWH(-188,-92,376,144),round(255*a))
    for j,ch in enumerate('第二艘船'):
        x = 73*(j-1.5)-32
        p = paint('9550383a')
        p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle,2.6))
        c.drawString(ch,x,2.4,font,p)
        c.drawString(ch,x,1.5,font,paint('a7603e'))
        c.drawString(ch,x,0,font,paint('fff8dd'))
    for sign in (-1,1):
        c.save()
        c.scale(sign,1)
        c.drawPath(path('M10 17 L135 16 L12 18 Z'),paint('fff5d5'))
        c.drawPath(path('M0 10 L6 17 L0 24 Z'),paint('fff8dd'))
        c.restore()
    c.restore()
    c.restore()


def render(s:int, f:int, width:int):
    if s not in (1,9) or not 0<=f<72:
        raise ValueError((s,f))
    t = f/24
    surface = sk.Surface(width,width*9//16)
    c = surface.getCanvas()
    c.scale(width/1024,width/1024)
    c.drawImageRect(SEA,sk.Rect.MakeXYWH(0,0,1024,576),sk.SamplingOptions(sk.FilterMode.kLinear))
    light_water(c,t,width)
    breakers(c,t)
    sparkles(c,t)
    if s==1:
        gulls(c,t)
    else:
        for i in (0,1):
            sail(c,i,t)
        title(c,t)
    fade = 1-ease(0,.47,t) if s==1 else ease(2.38,2.92,t)
    if fade:
        c.drawRect(sk.Rect.MakeWH(1024,576),tint('16223a',fade))
    return surface.makeImageSnapshot()


def scan(folder):
    """Reproduce the unencoded, full-resolution measurement in revisions/sea."""
    import cv2
    import json
    mad = {}
    for s in (1,9):
        prev = None
        mad[s] = []
        for f in range(72):
            pixels = render(s,f,2048).toarray()
            small = cv2.resize(pixels,(224,112),interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small,cv2.COLOR_BGRA2GRAY)
            if prev is not None:
                mad[s].append(float(cv2.absdiff(prev,gray).mean()))
            prev = gray
    spacing = lambda k: np.asarray([ship(1,f/24)[k]-ship(0,f/24)[k] for f in range(72)])
    world,screen = spacing('world_x'), spacing('x')
    assert np.ptp(world) < 1e-8
    assert (np.diff(screen)<0).all()
    result = dict(canvas=[2048,1152],fps=24,
                  metric='mean abs luma difference after area resize to 224x112, from previous frame, starts at F1',
                  mad=mad,baseline_world=round(world[0],5),delta_world=float(np.ptp(world)),
                  baseline_projected=[round(x,4) for x in screen])
    (folder/'scan.json').write_text(json.dumps(result,indent=2),encoding='utf8')


if __name__=='__main__':
    import json
    import sys
    folder = ROOT/'revisions/sea'
    folder.mkdir(parents=True,exist_ok=True)
    for s,f in [(1,39),(9,0),(9,14),(9,39),(9,55)]:
        render(s,f,1024).save(str(folder/f'S{s:02d}-{f:02d}.png'),sk.kPNG)
    data = [[ship(i,f/24) for i in range(2)] for f in range(72)]
    (folder/'trajectory.json').write_text(json.dumps(data, indent=2),encoding='utf8')
    if '--scan' in sys.argv:
        scan(folder)
