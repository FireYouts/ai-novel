# Python 3.12, skia-python 144.1, numpy, scipy, soundfile, ffmpeg, Windows KaiTi.
from plan import root,cuts
import skia as sk,numpy as np,math,random,re,sys,subprocess
from math import sin,cos,pi
from functools import lru_cache
def ease(a,b,t):
 u=min(1,max(0,(t-a)/(b-a)))
 return u*u*(3-2*u)
def color(s):
 return int(('ff' if len(s)==6 else '')+s,16)
def paint(s,w=0):
 p=sk.Paint(AntiAlias=True)
 if type(s)==tuple:
  a,b,*cc=s;p.setShader(sk.GradientShader.MakeLinear([a,b],[color(k) for k in cc]))
 else:p.setColor(color(s))
 if w:p.setStyle(sk.Paint.kStroke_Style);p.setStrokeWidth(w);p.setStrokeJoin(sk.Paint.kRound_Join);p.setStrokeCap(sk.Paint.kRound_Cap)
 return p
@lru_cache(4000)
def path(s):
 r=sk.Path();z=iter(re.findall(r'[MLQCZ]|-?[\d.]+',s))
 for k in z:
  if k=='Z':r.close();continue
  f,n={'M':(r.moveTo,2),'L':(r.lineTo,2),'Q':(r.quadTo,4),'C':(r.cubicTo,6)}[k]
  f(*[float(next(z)) for _ in range(n)])
 return r
ink='583940';skin='ffe6cb';sh='e9a18c';cream='fff4de'
def d(s,f=None,l=ink,w=1.35):
 r=path(s)
 if f:c.drawPath(r,paint(f))
 if l:c.drawPath(r,paint(l,w))
 return r
def line(s,l=ink,w=1.05):return d(s,None,l,w)
def oval(x,y,a,b,f,l=None,w=1):
 r=sk.Rect.MakeXYWH(x-a,y-b,a*2,b*2)
 if f:c.drawOval(r,paint(f))
 if l:c.drawOval(r,paint(l,w))
def rect(x,y,a,b,f):c.drawRect(sk.Rect.MakeXYWH(x,y,a,b),paint(f))
def push(x=0,y=0,z=1,r=0,flip=1):
 c.save();c.translate(x,y);c.rotate(r);c.scale(z*flip,z)
def pop():c.restore()
def grad(y,h,*s):return ((0,y),(0,h),*s)
def eye(x,y,side,k,gx,gy,o,smile,brow):
 push(x,y,1 if k else .86,0,side)
 # local inside to outside
 h=(15 if k else 9)*o;u=(10 if k else 6)*o; arch=-5*smile*(1-o)+3*(1-smile)*(1-o)
 p=f'M-21 1 Q-4 {-h*1.95+arch*2-2} 21 -3'
 low=f' Q1 {u*1.9+arch*2+1} -21 1'
 if o>.035:
  clip=d(p+low,grad(-h,0,'c8b1b9','fffaf0'),None)
  c.save();c.clipPath(clip,doAntiAlias=True)
  ix=gx*side;iy=gy-1;rr=14 if k else 10
  oval(ix,iy,rr*.9,rr*1.2,grad(iy-rr,iy+rr,'291e32','944634','ffc344') if k else grad(iy-rr,iy+rr,'231e37','345970','6bf3dc'),'402638',1.4)
  oval(ix,iy-1,rr*.43,rr*.76,'342030')
  oval(ix,iy+rr*.78,rr*.38,rr*.14,'fff0ae' if k else 'c0fff9')
  oval(ix-side*rr*.52,iy-rr*.46,rr*.25,rr*.22,'fffef9')
  oval(ix+side*rr*.57,iy+2,1.2,1.2,'ffffff')
  pop()
  line(f'M6 {u-1} Q17 {u-1} 20 -3','935551',.95)
 d(p+f' L27 -7 L23 -2 Q22 1 19 1 Q1 {-h*1.95+arch*2+2} -21 1','372133','372133',.8)
 line('M19 -3 L22 -8','372133',1.3)
 if not k:
  line('M22 0 L28 3 M21 3 L24 6 M-6 9 Q2 13 13 9','b9776b',.9)
 push(0,-22-(6 if k else 0)-brow,1,4*brow if not smile else -3)
 d('M-22 2 Q-2 -7 13 -4 L24 1 Q9 -4 -17 5 Z','7b3d35' if k else '716177',None)
 pop();pop()
def head(k,o,gx,gy,smile,brow,m,wind):
 hair='aa4535' if k else '827791'; dark='773441' if k else '554d68';bright='f58947' if k else 'ccbed0';tip='ffc06a' if k else 'fff0cc'
 if k:
  d('M-113 -25 Q-110 -125 -7 -131 Q104 -141 110 -40 Q110 38 134 67 L118 60 L130 79 Q87 106 47 96 L-67 96 Q-109 99 -131 72 L-119 66 L-145 65 Q-113 50 -113 -25',grad(-120,80,hair,dark),ink,2)
 else:
  oval(-46,-110,70,49,grad(-158,-88,bright,dark),ink,1.6)
  line('M-112 -104 Q-72 -109 -53 -155 M-102 -96 Q-58 -111 -41 -154 M-84 -86 Q-49 -93 -28 -151',dark,1.1)
  d('M-117 -28 Q-119 -112 -35 -124 C54 -144 103 -82 98 -14 Q94 50 58 66 L-72 78 Q-112 63 -117 -28',dark)
 # ear, jaw
 oval(-90,16,18,23,sh,ink,1.4)
 line('M-100 11 Q-91 1 -85 22 L-92 25','b86a63',2)
 jaw='M-91 -4 Q-92 -112 18 -106 Q99 -102 91 -8 L90 29 Q89 63 32 91 Q18 99 6 95 Q-66 75 -80 33 Z' if k else 'M-88 -6 Q-81 -110 16 -103 Q90 -91 85 -21 L82 18 Q80 42 65 61 L37 90 Q26 103 13 98 L-32 78 Q-71 58 -80 28 Z'
 r=d(jaw,grad(-20,72,'ffcfad',skin,'ffebd3'),'794441',1.55)
 c.save();c.clipPath(r,doAntiAlias=True)
 d('M-112 -80 L95 -94 L103 -35 L70 -29 L45 -56 Q25 -30 4 -26 L12 -39 Q-16 -16 -36 -19 L-51 1 L-61 -11 L-63 29 L-81 41 L-115 -21',sh,None)
 d('M-94 4 Q-66 72 1 103 L-105 95',sh,None)
 for x in [-46,67]:
  oval(x,33,19,7,'32f47769')
  for j in range(4):line(f'M{x+j*5-10} 35 L{x+j*5-7} 30','e99982',.85)
 pop()
 eye(-26,8,-1,k,gx,gy,o,smile,brow);eye(56,6,1,k,gx,gy,o,smile,brow)
 if not k:
  for x in [-25,56]:
   oval(x,23,29,20,'10fffbd6','744340',2.25)
   oval(x,22,29,20,None,'f5c671',1.15)
   line(f'M{x-23} 12 L{x-14} 7','fff5dc',1.5)
  line('M4 21 Q15 13 27 21 M-55 18 L-90 6','844438',2)
  line('M-11 53 Q-15 57 -14 62 M52 51 L54 55 M15 75 L26 75','c17c68',.8)
  oval(-93,38,5.8,5.8,'ffda8e',ink)
  oval(-95,36,2,2,'fffff3')
  d('M-93 43 Q-105 60 -93 61 Q-82 60 -93 43','48bca8',ink)
 d('M22 26 L27 35 L22 37','e6977c',None)
 line('M26 34 L23 36','a65a4b',.9)
 wide=(9+smile*10) if k else 18
 if m>.4:
  push(20,57,1)
  r=d(f'M{-wide} 0 Q0 {smile*6-4} {wide} -1 Q1 {m*1.85} {-wide} 0','793147',ink)
  c.save();c.clipPath(r,doAntiAlias=True);oval(1,m+1,14,m*.53,'fb8c7d');pop();pop()
 else:line(f'M{20-wide} {58-5*smile} Q21 {55+13*smile} {20+wide} {57-6*smile}','8c453f',1.7)
 line('M15 66 L22 66','ffc0a8',1)
 # hair masses and highlight ribbons
 d('M-99 1 C-140 -97 -60 -137 5 -128 Q106 -128 106 -26 L104 11 Q90 -19 59 -51 L61 -30 Q34 -39 23 -68 Q1 -25 -40 -23 L-28 -37 Q-58 -18 -69 -17 Q-82 -5 -81 29 Z',grad(-130,10,bright,hair,hair),ink,1.7)
 d('M-98 -50 Q-80 -116 -9 -124 Q-87 -121 -108 -41 L-100 -49 L-99 -18 L-91 -43',tip,None)
 d('M-72 -74 L-55 -85 L-59 -77 Q-26 -91 5 -87 L-4 -78 L17 -84 L6 -70 L-4 -75 Q-43 -74 -67 -58 L-63 -68 L-80 -57 Z',bright,None)
 d('M33 -85 Q49 -82 75 -68 L72 -75 L90 -58 L84 -48 L61 -63 L66 -56 L42 -69 Z',bright,None)
 line('M20 -100 Q20 -64 -28 -37 M-63 -32 Q-20 -53 -8 -97 M51 -93 Q59 -64 85 -46 M26 -89 Q29 -58 47 -43',dark,1)
 push(-79,-46,1,wind)
 d('M7 -15 Q-20 25 -2 75 L6 66 Q9 92 23 98 Q-12 90 -20 47 L-26 55 Q-36 15 7 -15',hair,ink,1.15)
 line('M-14 16 Q-21 59 4 87',bright,1.7);pop()
 if k:
  d('M-38 -123 Q-34 -160 2 -154 Q-23 -151 -24 -123',hair,ink)
  for j in range(2):
   push(-90,-26+j*13,1,-23);rect(-11,-2.5,32,5,'ffce61');oval(21,0,4,4,'fff1af',ink);pop()
 else:
  line('M-110 -80 Q-92 -126 -26 -130','e2a449',4)
  for i in range(5):
   push(-93,-96,1,72*i);oval(0,8,5,10,'ffbf64',ink,.85);pop()
  oval(-93,-96,5,5,'a4603e',ink)
def actor(k,x,y,z,angle,o,gx,gy,smile,brow,m,t):
 push(x,y,z,0,1 if k else -1)
 coat='bd4d35' if k else '183c4b'; light='eb7941' if k else '296475'
 d('M-160 350 L-152 212 Q-146 152 -117 145 L-45 115 L-28 60 L43 72 L54 116 L119 147 Q143 157 149 216 L161 350',grad(110,310,light,coat),ink,1.7)
 d('M-103 153 Q-141 183 -132 272 L-111 210 L-115 344 L-167 344 L-149 174','331c2239',None)
 d('M-36 44 L-36 116 L16 163 L53 120 L38 53',sh,ink)
 if k:
  d('M-79 99 Q-37 122 72 103 L92 129 L67 174 Q-12 201 -90 149 Z','ffd184')
  d('M-89 135 Q-21 180 80 136 L66 170 Q-10 207 -91 149','d97d38',None)
  for i in range(-6,6):line(f'M{i*11} {120-abs(i)} L{i*11-2} {137-abs(i)}','e4a55a',1.5)
  d('M-68 162 L-11 175 L-48 279 L-95 261 Z','ffcb6b')
 else:
  d('M-120 145 L-87 134 L-58 214 L69 214 L89 133 L123 148 L110 332 L-115 332 Z',grad(133,281,'fff5e4','ded1c7'))
  d('M-49 90 L14 139 L53 96 L77 125 L42 187 L13 147 L-18 188 L-73 122 Z',cream)
  d('M17 144 L-17 218 L17 200 L40 217 Z','295263')
  oval(14,145,13,17,'facc77',ink);oval(14,144,8,11,'3d9a95',ink);oval(11,139,3,4,'ffedbb')
 for h in [-1,1]:line(f'M{h*98} 186 L{h*112} 240 L{h*107} 222 L{h*118} 279',coat,1.25)
 push(0,80,1,angle);c.translate(0,-80)
 head(k,o,gx,gy,smile,brow,m,3*sin(t*3)+angle*.3)
 pop();pop()
sea=sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy((root/'inputs/harbour.png').read_bytes()))
fontface=sk.Typeface.MakeFromFile('C:/Windows/Fonts/simkai.ttf')
def sparkle(x,y,size):
 push(x,y,size);d('M0 -11 Q0 0 8 0 Q0 0 0 11 Q0 0 -8 0 Q0 0 0 -11','ffffef',None);pop()
def exterior(t,room,cam):
 rect(0,0,1024,576,'ffe8b9')
 push(512,288,cam);c.translate(-512,-288)
 p=sk.Paint()
 if room:p.setImageFilter(sk.ImageFilters.Blur(5,5))
 c.drawImageRect(sea,sk.Rect.MakeXYWH(-8,-8,1040,592),sk.SamplingOptions(sk.FilterMode.kLinear),p)
 rng=random.Random(73)
 for j in range(230 if not room else 50):
  x=rng.gauss(292,90);y=rng.uniform(259,558)
  a=sin(t*rng.uniform(2,6)+j*9)
  if a>.4:
   oval(x,y,(a-.4)*rng.uniform(2,18),a*.92,'abfff4c9')
   if j%6==0 and not room:sparkle(x,y,(a-.4)*1.5)
 for i in range(4):
  x=(-40+108*t-i*84)%1450-46;y=148-51*sin(x/221)-i*23
  push(x,y,1.6-i*.23,4*sin(t*5+i))
  h=12*sin(t*6+i*3)
  d(f'M-18 {h} Q-4 {h-5} 0 0 Q6 {h-6} 22 {h-1} Q6 {h-1} 0 4 Q-5 {h} -18 {h}','5f5360',None);pop()
 pop()
 if not room:return
 rect(0,0,1024,576,'38fff2ca')
 for x in [45,310,761,961]:
  rect(x-16,0,32,576,'60373b')
  rect(x-13,0,20,576,grad(20,500,'955546','d08153','7f4843'))
  rect(x+6,0,4,576,'ffd990')
  rect(x-20,0,3,576,'ffe7ac')
 for y in [64,472]:
  rect(0,y,1024,22,grad(y,y+22,'ffd398','7e443c','ab6150','673a38'))
 for side in [1,-1]:
  push(0 if side==1 else 1024,0,1,0,side)
  d('M0 0 L210 0 Q192 166 45 344 L78 576 L0 576','95403c',None)
  d('M0 0 L191 0 Q170 173 31 342 L55 576 L0 576',grad(100,324,'e58455','bb5544'),None)
  for i in [0,38,75,115]:d(f'M{i} 0 Q{i+6} 127 24 331 Q{i+49} 120 {i+22} 0','3c662337',None)
  line('M204 0 Q180 175 43 339','ffd794',3)
  line('M-2 330 L54 350 L62 340','ffd794',8)
  pop()
def dust(t):
 rng=random.Random(5)
 for j in range(63):
  x=(rng.uniform(0,1030)+t*10)%1030;y=(rng.uniform(0,580)-t*6+sin(t+x)*8)%580
  a=rng.uniform(.6,3);oval(x,y,a,a,'76fff7cc')
def table(y):
 rect(0,y,1024,576-y,grad(y,576,'fff0c5','cf7846','834242'))
 rect(0,y+4,1024,2,'aa6446')
 for i in range(19):
  x=(i-9)*82
  line(f'M{512+x} {y} L{512+1.6*x} 590','36572530',1)
  line(f'M{515+x} {y} L{515+1.6*x} 590','76ffd089',1)
 for i in range(23):
  x=(61*i)%1024;yy=y+((i*19)%161)
  oval(x,yy,12+i*1.3,.85,'50ffdda2')
def boat(x,y,z,red,r=0,water=False):
 push(x,y,z,r)
 accent='d94832' if red else '1b818b'
 if not water:
  oval(8,-2,148,13,'43651e27');oval(6,-2,108,7,'7a601f2b')
 else:
  oval(0,-1,142,11,'76304759')
  for j in range(4):
   oval(19*sin(y*1.2+j*3),j*9+6,86-9*j,4,'54ffdba2')
 d('M-138 -79 L0 -54 L138 -79 L70 -3 L-69 -3 Z','a68d91','744a4a')
 d('M-83 -40 L0 -134 L83 -40 L0 -3 Z','fffae1','835851')
 d('M0 -134 L8 -44 L76 -40 Z','d7c7b4',None)
 line('M-59 -61 L-2 -125','efc07f',1.7)
 d('M-139 -79 L0 -43 L138 -79 L72 -2 L-69 -2 Z',grad(-72,-3,'fffefa','fff2d3','fdd7a5'),'844645',1.4)
 d('M0 -43 L138 -79 L72 -2 L-69 -2 Z','ffefd0','a26751',.9)
 d('M-133 -72 L-127 -65 L-19 -32 L-8 -39 Z',accent,None)
 d('M129 -71 L122 -62 L-48 -3 L-64 -3 Z',accent,None)
 line('M-112 -53 L-46 -32 M96 -38 L46 -21','cc9d77',.85)
 d('M48 -26 L53 -19 L60 -19 L53 -14 L52 -8 L47 -14 L39 -15 L45 -19 Z',accent,None)
 if water:
  for i in range(5):oval(-95+i*51,-3+sin(y+i)*3,20+i,1.35,'fff2c4')
 pop()
def arm(x,y,z,granny,rot):
 # fingertip is at origin in contact pose
 push(x,y,z,rot,-1 if granny else 1)
 col='286377' if granny else 'be4b39'
 d('M-600 -224 L-196 -120 L-209 -12 L-600 -34 Z',col)
 d('M-259 -145 L-174 -122 L-197 -8 L-279 -21 Z',cream if granny else 'ffcb69')
 d('M-272 -62 L-190 -48 L-197 -8 L-279 -21','c69c88' if granny else 'ed9145',None)
 line('M-236 -134 L-258 -18 M-228 -133 L-249 -20',col,2)
 d('M-185 -105 Q-138 -96 -111 -80 L-14 -28 Q4 -18 0 -9 Q-3 3 -21 -3 L-79 -27 Q-65 -18 -69 -8 Q-71 -1 -92 -5 Q-98 6 -117 1 Q-124 7 -139 4 L-199 -32 Z',grad(-43,2,skin,'f8c298'),'854347',1.6)
 d('M-195 -46 Q-157 -34 -131 -20 L-138 -38 Q-103 -25 -86 -11 L-74 -8 Q-78 -3 -93 -5 Q-100 6 -117 1 Q-124 7 -139 4 L-199 -32',sh,None)
 line('M-144 -38 L-96 -17 Q-89 -14 -92 -5 M-155 -24 L-124 -9 Q-114 -6 -117 1 M-110 -42 Q-91 -34 -79 -27 M-50 -43 L-43 -42','ad6356',1.4)
 d('M-21 -28 Q-8 -22 -7 -16 Q-18 -13 -28 -21 Z','fff4d9','ce8873',.8)
 if granny:
  line('M-145 -86 L-139 -91 M-155 -87 L-158 -77 M-56 -40 L-52 -45','c78067',1)
  oval(-216,-82,9,9,'ecb749',ink);oval(-218,-85,3,3,'fff6cd')
 pop()
def insert(s,t):
 table(337)
 oval(872,394,203,33,'48552738')
 for i in range(4):
  push(930-5*i,395-21*i,1,0)
  d('M-180 -15 L-141 -45 L160 -45 L150 3 L-169 4 Q-189 1 -180 -15',cream)
  d('M-180 -15 L150 -15 L150 4 L-169 4 Q-190 4 -180 -15','c9ac9c',None)
  line('M-160 -6 L80 -6','f6e5c8',2);pop()
 v=ease(.18,1.94,t);w=ease(2.05,2.81,t)
 x=362 if s==6 else -175+537*v
 boat(x,445,1.11,True)
 if s==2:arm(x-143-355*w,370-83*w,1.05,False,8*w)
 else:
  x=1240-543*ease(.3,2.48,t);w=ease(2.55,3.38,t)
  boat(x,457,1.38,False)
  arm(x+178+345*w,363-86*w,1.15,True,-10*w)
def blink(t,*centers):
 return min([1]+[ease(.029,.125,abs(t-b)) for b in centers])
def scene(f,width):
 global c
 s=next(j for j,x in enumerate(cuts) if x>f)
 t=(f-cuts[s-1])/24;T=f/24
 surf=sk.Surface(width,width*9//16);c=surf.getCanvas();c.scale(width/1024,width/1024)
 exterior(T,s not in (1,9),1.05+.017*t if s==1 else 1.05)
 if s in [2,6]:insert(s,t)
 if s in [3,5]:
  a=ease(.65,1.35,t);b=ease(.18,.4,t);v=ease(1.97,3.25,t);g=s==5
  x=581-34*a if not g else 547-41*v
  y=241+39*a if not g else 242+92*v
  actor(False,x,y+3*sin(3*t),1.77+.035*t if not g else 2.02,2+9*a if not g else 11-14*a+19*v,blink(t,.52,2.8) if not g else blink(t,.45)*(1-.97*ease(1.08,1.32,t)+.79*v),(-3+9*b if not g else 6-7*v),4*b if not g else 4-5*a+6*v,a if g else 0,(-2*b if not g else -2+4*a),0,t)
 if s in [4,7]:
  g=s==7;a=ease(.15,.9,t);b=ease(.3,.52,t);v=ease(1.41,2.31,t);e=ease(.93,1.43,t)
  h=238-40*a+292*v if not g else 490-295*a+36*e
  o=blink(t,.2,2.67)*(1-ease(1,1.21,t)+.88*ease(2.2,2.43,t)) if not g else blink(t,1.02)*(1-ease(2.02,2.24,t))
  actor(True,444+30*a,h+5*sin(5*t),1.61 if not g else 1.7,6-17*a+11*v if not g else -12*e+8*sin(t*5)*v,o,4+2*b,4-9*(e if g else b),v if g else .1*(1-a),2.3*a,6*b*(1-v) if not g else 10*a+14*v,t)
  table(536)
 if s==8:
  v=ease(.16,1.64,t);a=ease(.7,1.63,t)
  actor(False,735-60*v,165+54*v,1.14,8+10*v,blink(t,1.08),6,1+4*a,1,1,0,t)
  actor(True,288+38*a,276+18*a+5*sin(6*t),.92,-7+18*a,blink(t,.34),5,-5+10*a,1,2,17-16*a,t)
  table(427);boat(422,492,.63,True);boat(618,497,.79,False)
 if s==9:
  for i in range(2):
   q=3.83*t+pi*i*.46
   x=422+196*i+48*t
   boat(x,492+i*5+6*sin(q)-19*t,(.63+.16*i)*(1-.11*t),i==0,5*cos(q),True)
  a=ease(.2,1.05,t)
  if a>0:
   ft=sk.Font(fontface,62)
   for j,ch in enumerate('第二艘船'):
    for off,co in [(1.9,'9a4933'),(0,'fff6da')]:
     p=paint(co);p.setAlphaf(a);c.drawString(ch,485+j*70,141+off+11*(1-a),ft,p)
 if s not in (1,9):dust(T)
 if s==1:rect(0,0,1024,576,'%02x1a1b35'%round(255*(1-ease(0,.59,t))))
 if s==9:rect(0,0,1024,576,'%02x171c34'%round(255*ease(2.33,2.95,t)))
 return surf.makeImageSnapshot()
def render(j,pre):
 width=640 if pre else 2048
 a,b=cuts[j-1:j+1]
 dest=root/('drafts' if pre else 'inputs')/('S%02d.mp4'%j)
 cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-video_size',f'{width}x{width*9//16}','-pix_fmt','bgra','-r','24','-i','-']
 if not pre:cmd+=['-ss',str(a/24),'-t',str((b-a)/24),'-i',str(root/'inputs/music.wav'),'-c:a','aac','-b:a','256k']
 with subprocess.Popen(cmd+['-c:v','libx264','-crf','19' if pre else '14','-preset','veryfast','-pix_fmt','yuv420p',str(dest)],stdin=subprocess.PIPE) as proc:
  for i in range(a,b):proc.stdin.write(scene(i,width).tobytes())
 if proc.returncode:raise RuntimeError(j)
if __name__=='__main__':
 if sys.argv[1]=='keys':
  for f in [34,33+72,196,267,308,356,439,468,550,571,629,685]:
   scene(f,640).save(str(root/f'drafts/key{f}.png'),sk.kPNG)
 else:
  for s in map(int,sys.argv[2:]):render(s,sys.argv[1]=='pre')
