"""The Second Boat / S02 + S06. 2-D drawn cels on a jointed fingertip rig.

Work in the 1024 x 576 camera. x increases from cuff to fingertips. The
index is behind a fold, and the thumb passes in front of it. Contact is a
parent constraint until release, after which wrist lift and flex separate.
"""
from math import sin, cos, radians, atan2
import json
import skia as sk
import film as art
from film import d, line, grad, paint, oval, push, pop, ease
from plan import root, cuts

plate = sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy((root/'inputs/table.png').read_bytes()))
ink = '894441'
seam = 'ba6b5b'
sun = 'fff3c8'

def armature(s, f):
    old = s == 6
    stop = 60 if old else 48
    drive = ease(6 if old else 5, stop, f)
    x = 1210 - 528 * drive if old else -151 + 494 * drive
    y = 457 if old else 445
    z = 1.17 if old else .98
    flip = -1 if old else 1
    size = 1.06 if old else .92
    t = f-stop
    free = ease(1, 10, t)
    lift = ease(4, 15, t)
    pull = ease(8, 32 if old else 29, t)
    curl = ease(8, 26, t)
    lean = ease(stop-22, stop-1, f)
    # The last part of the push brings the palm over the edge. A little
    # follow-through at the wrist survives after the boat has settled.
    pitch = (2.3 if old else -1.4) + (1-lean)*6 - 2*ease(-2,5,t) - lift*9 + pull*8
    px = x - flip * (110*z + 490*pull + 13*lift)
    py = y - 66*z - 82*lift - 78*pull
    return dict(x=x, y=y, z=z, old=old, flip=flip, px=px, py=py, pitch=pitch,
                size=size, release=free, lift=lift, pull=pull, curl=curl,
                pressure=ease(-15,-1,t)*(1-free), t=t)

def limb(p, length, angle):
    a = radians(angle)
    return p + length*complex(cos(a), sin(a))

def pathpoint(p):
    return f'{p.real:.4f} {p.imag:.4f}'

def profile(pts):
    return ' '.join(pathpoint(x) if isinstance(x,complex) else x for x in pts)

def chain(base,lengths,angles):
    joints=[base]
    for L,a in zip(lengths,angles):
        joints.append(limb(joints[-1],L,a))
    return joints

def joints(p):
    t=p['t']
    release, curl, load = p['release'], p['curl'], p['pressure']
    # Index PIP, DIP and pad. Behind the fabric while pinching.
    a=chain(-77-83j,(51,33,33),
        (18-14*release+5*curl, 49-16*release+16*curl, 77-12*release+14*curl))
    # Thumb MCP, IP and nail. The metacarpal stays inside the thenar mound.
    b=chain(-120-36j,(47,42,35),
        (27+12*release-16*curl, 25-4*load+14*release-26*curl,
         12-5*load+8*release-8*curl))
    other=[]
    for j in range(3):
        lag=ease(3+2*j,14+2*j,t)
        follow=ease(9+2*j,24+2*j,t)
        bend=9*follow-12*lag+load*3+(2 if p['old'] else 0)
        other.append(chain(complex(-88-13*j,-68+6*j),
                            (48-(0,5,14)[j],32-(0,1,8)[j],25-3*j),
                            (41+5*j+bend,97+5*j+bend*1.5,148+5*j+bend*1.4)))
    return [a,b,*other]

def pose(s,f):
    """Screen-space anchors for staging, preview and contact inspection."""
    p=armature(s,f)
    def project(q):
        q=complex(q.real*p['flip'],q.imag)*p['size']*limb(0j,1,p['pitch']*p['flip'])
        return [round(p['px']+q.real,3),round(p['py']+q.imag,3)]
    jp=dict(zip(('index','thumb','middle','ring','little'),
                [[project(q) for q in arr] for arr in joints(p)]))
    return {**p, 'joints':jp}

def shade(x,y,w,h,blur,col):
    p=paint(col)
    p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle,blur))
    art.c.drawOval(sk.Rect.MakeXYWH(x-w,y-h,2*w,2*h),p)

def boat(x,y,z,red):
    push(x,y,z)
    shade(38,4,140,13,5,'744d1e2a')
    shade(10,0,87,4,2,'ad6e362f')
    d('M-70 3 L72 3 L119 44 L-117 42 Z',grad(2,43,'6affe8c1','00ffefba'),None)
    art.boat(0,0,1,red)
    line('M-74 -51 L0 -132 L80 -46','fff9df',2.3)
    line('M-71 -49 L-5 -122','e7ab69',.86)
    d('M-6 -126 L-1 -131 L-6 -48 L-20 -52','33ee9663',None)
    line('M-136 -77 L-1 -42 L135 -78','fffdee',2.2)
    line('M-126 -60 L-74 -7 L-15 -7 M-28 -7 L65 -7 L110 -48','d99a76',.8)
    line('M-139 -79 L-120 -58','fffef7',2.4)
    for i in range(21):
        xx=-117+5*i
        yy=-59+1.36*i
        line(f'M{xx} {yy} L{xx+2.7} {yy+.73}','a98c5a47',.64)
    for i in range(29):
        xx=-33+5*i
        yy=-4-1.74*i
        line(f'M{xx} {yy} L{xx+2.7} {yy-.94}','a98c5a47',.65)
    line('M-142 -78 L-69 -2','ffefa8',1.1)
    pop()

def finger(arr, widths, basecol, edge, top):
    a,b,c,e=arr
    # Outward normals along each phalanx. The two joint bisectors keep
    # the finger thickness nearly constant as the knuckles rotate.
    def n(q):
        return -1j*q/abs(q)
    n1,n2,n3=n(b-a),n(c-b),n(e-c)
    u=n1*widths[0]
    v=n(c-a)*widths[1]
    w=n(e-b)*widths[2]
    z=n3*widths[3]
    path=profile(['M',a+u,'L',b*.85+a*.15+v,
        'Q',b+v*1.16,b*.82+c*.18+v,
        'L',c*.86+b*.14+w,'Q',c+w*1.1,c*.82+e*.18+w,
        'Q',e*.7+c*.3+z*1.07,e+z,
        'C',e+z+1.2j*z,e-z+1.45j*z,e-z,
        'Q',(c+e)*.5-z*1.2,c-w*.95,
        'Q',(c+b)*.5-w*1.04,b-v,
        'Q',(b+a)*.5-u,a-u])
    shape=d(path,basecol,edge,1.3)
    art.c.save()
    art.c.clipPath(shape,doAntiAlias=True)
    d(profile(['M',a-u*.1,'L',b-v*.34,'L',c-w*.51,'L',e-z*.34,'L',e-z*2,
         'L',c-w*2,'L',b-v*2,'L',a-u*2,'Z']), '50ba5453',None)
    art.c.restore()
    line(profile(['M',b-v*.56,'L',b-v*.17,'M',c-w*.74,'L',c-w*.34]),seam,.82)
    if top:
        line(profile(['M',a+u*.84,'L',b+v*.85]),sun,2.5)
    return shape

def back(p, bones):
    for k in (2,1,0):
        r=(1-.078*k)*(1 if p['old'] else 1.05)
        finger(bones[k+2],[13*r,12*r,10*r,8*r],
               ('f8bea2','eba083','d98974')[k],ink,False)
    # Inner recess and index. The visible outside arc runs into the palm.
    a,b,c,e=bones[0]
    finger(bones[0],[17,14.5,12,10.5],grad(-90,-10,'ffefd2','ffceb0'),ink,True)
    palm=profile(['M -350 -177 L -211 -114 Q -188 -106 -170 -106',
        'C -145 -107 -131 -115 -107 -107',
        'Q -95 -101 -84 -101 Q -72 -101',a*.7+b*.3-16.3j*(b-a)/abs(b-a),
        'L', a*.6+b*.4+15j,'Q -69 -67 -73 -52 L -67 -13',
        'Q -96 -4 -122 -22 Q -152 -31 -169 -32',
        'Q -193 -35 -229 -44 L -363 -70 Z'])
    d(palm,grad(-117,-10,'fff6dc','ffe6c8','ffcca9'),None)
    d('M-238 -101 L-177 -74 L-182 -60 Q-165 -47 -124 -39 L-88 -43 L-76 -52 L-67 -13 Q-96 -4 -122 -22 Q-152 -31 -169 -32 Q-193 -35 -229 -44 L-290 -60 Z','eea28a',None)
    line(profile(['M -350 -177 L -211 -114 Q -188 -106 -170 -106 C -145 -107 -131 -115 -107 -107 Q -95 -101 -84 -101 Q -72 -101',a*.7+b*.3-16.3j*(b-a)/abs(b-a)]),ink,1.4)
    line('M-69 -59 Q-72 -53 -67 -41 M-169 -32 Q-193 -35 -229 -44 L-363 -70',ink,1.3)
    line('M-168 -103 Q-128 -110 -117 -107 M-106 -103 L-95 -99',sun,3)
    if p['old']:
        line('M-146 -94 Q-124 -102 -112 -96 M-100 -96 L-94 -91 M-84 -94 L-78 -90 M-135 -84 L-125 -84',seam,.8)

def cuff(p):
    dark=p['old']
    d('M-570 -272 L-255 -160 Q-225 -153 -199 -129 L-208 -22 Q-257 -13 -289 -35 L-590 -63 Z',grad(-200,-25,'7d9a64','355132','243933') if dark else grad(-200,-25,'fff3cd','fff2de','db9972'),ink,1.2)
    d('M-340 -139 Q-302 -140 -254 -68 L-280 -114 L-220 -42 L-229 -22 Q-298 -30 -326 -59 L-380 -83 Z','54322126',None)
    d('M-308 -97 Q-279 -61 -258 -60 L-265 -68 L-215 -40 L-229 -22 Q-294 -29 -307 -52 Z','76331b24',None)
    d('M-241 -141 Q-221 -151 -166 -128 Q-157 -77 -185 -12 L-254 -21 Q-231 -76 -241 -141 Z',grad(-143,-12,'fffce7','fff3d6','ebb384'),ink,1.4)
    line('M-174 -128 Q-165 -77 -193 -12 M-235 -132 Q-225 -73 -247 -22','c48960',1.45)
    line('M-233 -137 Q-196 -135 -178 -126','fffbd1',3)
    if dark:
        d('M-236 -142 Q-216 -148 -204 -140 Q-199 -59 -220 -17 L-252 -22 Q-233 -74 -236 -142 Z',grad(-142,-17,'829266','335236','1f3629'),'694432',1.1)
        line('M-211 -138 Q-208 -74 -225 -20','dbb966',1.8)
    d('M-243 -59 Q-221 -42 -195 -44 L-188 -54 L-176 -51 L-185 -13 L-253 -21 Z','558b4231',None)
    for i in range(6):
        yy=-118+i*16
        xx=-184-.055*(i*9)**1.5
        line(f'M{xx} {yy} L{xx-.6} {yy+6}','bd946f',.84)
    push(8 if dark else 0,0)
    oval(-201,-70,8,8,'b75e37','813e36')
    oval(-201,-71,7.5,7.2,'f5b14b','aa6332')
    oval(-203,-74,4,2.8,'fff6c8')
    pop()

def thumb(p,bones):
    a,b,c,e=bones[1]
    def n(v):
        return -1j*v/abs(v)
    u,v,w=n(c-a)*19,n(e-b)*17,n(e-c)*14
    path=profile(['M -118 -59 Q -109 -58',b+u*1.25,
        'Q',(b+c)*.5+v*.95,c+v,
        'Q',.8*e+.2*c+w*1.18,e+w,
        'C',e+w+w*1.28j,e-w+w*1.4j,e-w,
        'Q',.53*c+.47*e-w*1.15,c-v*.9,
        'Q',b-v*1.13,b-u,'C',b-u-22-4j,-140-26j,-170-32j])
    mask=d(path,grad(-73,24,'ffeccd','ffe2c4','ffccab'),None)
    art.c.save()
    art.c.clipPath(mask,doAntiAlias=True)
    d(profile(['M -170 -43 Q -120 -36',b-u*.53,'L',c-v*.45,'L',e-w*.44,
             'L',e+25+4j,'L',e+40+60j,'L',b+60j,'L',-160+25j,'Z']),'eea18a',None)
    art.c.restore()
    line(path,ink,1.34)
    line('M-135 -53 Q-127 -52 -124 -50','ffd5b7',1.35)
    line(profile(['M',b+u*.50,'Q',b+u*.23-1,b+u*.18-2]),'d49072',.8)
    line(profile(['M',c*.68+b*.32+v*.84,'L',c+v*.86]),'fff0c8',1.35)
    if p['old']:
        line(profile(['M',b-v*.55,'L',b-v*.28-2,'M',c-v*.66+4,'L',c-v*.46+3]),seam,.7)

    line(profile(['M',c+v*.66,'Q',c+v*.53-2,c+v*.4,'M',c-v*.69,'L',c-v*.51]),seam,.9)
    push(e.real,e.imag,1,atan2((e-c).imag,(e-c).real)*180/3.14159265)
    d('M-16 -9 Q-6 -12 5 -9 Q8 -6 6 1 Q-4 4 -14 1 Q-19 -1 -16 -9 Z',grad(-10,2,'fff0e0','fbbca4'),'bc765f',.95)
    line('M-13 -7 Q-7 -9 -1 -8','fffbe2',2.1)
    pop()

def render(s,f,width=2048):
    p=armature(s,f)
    bones=joints(p)
    surf=sk.Surface(width,width*9//16)
    art.c=surf.getCanvas()
    art.c.scale(width/1024,width/1024)
    art.c.drawImageRect(plate,sk.Rect.MakeXYWH(-61,-68,1152,648),sk.SamplingOptions(sk.FilterMode.kLinear))
    art.dust((f+cuts[s-1])/24)
    if s==6: boat(343,445,.98,True)
    shade(p['px']-p['flip']*108,454,128,14,12+12*p['lift'],'494c2025')
    def place():
        push(p['px'],p['py'],p['size'],p['pitch']*p['flip'],p['flip'])
    place()
    back(p,bones)
    pop()
    boat(p['x'],p['y'],p['z'],s==2)
    place()
    thumb(p,bones)
    push(23 if p['old'] else 12, 2)
    cuff(p)
    pop()
    pop()
    # Bounce along the grain and a rim on the sunlit side of the sleeve.
    light = .5 + .5*cos((p['x']-322)*.012)
    soft=sk.Paint(AntiAlias=True)
    soft.setShader(sk.GradientShader.MakeRadial(
        (245,343), 420, [int((26+9*light))<<24|0xffc56d,0x00fff5a9], None))
    art.c.drawRect(sk.Rect.MakeWH(1024,576),soft)
    return surf.makeImageSnapshot()

if __name__=='__main__':
    out=root/'revisions/desk'
    out.mkdir(exist_ok=True,parents=True)
    for s,fs in ((2,[32,48,54,59]),(6,[45,60,66,73])):
        for f in fs:
            render(s,f,1280).save(str(out/f'S{s:02}-{f}.png'),sk.kPNG)
    data={f'S{s:02}':[pose(s,f) for f in range(n)] for s,n in ((2,84),(6,108))}
    (out/'joints.json').write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
