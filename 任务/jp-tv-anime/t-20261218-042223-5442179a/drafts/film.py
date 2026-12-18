"""Shared drawing primitives adapted from the original production."""
import skia as sk, random, re
from math import sin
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
def dust(t):
 rng=random.Random(5)
 for j in range(63):
  x=(rng.uniform(0,1030)+t*10)%1030;y=(rng.uniform(0,580)-t*6+sin(t+x)*8)%580
  a=rng.uniform(.6,3);oval(x,y,a,a,'76fff7cc')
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
