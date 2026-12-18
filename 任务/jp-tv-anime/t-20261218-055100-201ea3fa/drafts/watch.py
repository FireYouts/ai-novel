"""《借我十秒》原画及摄影，逻辑画幅 1920 x 1080，CPU / Skia。
render(canvas, t, click=False) 输入镜内秒。ffmpeg 仅在本脚本单独运行时调用。
"""
from functools import lru_cache
from math import cos, sin, pi, floor
from pathlib import Path
import random
import re
import skia as sk

INK, EDGE, TAN, SHADE = '341c25', 'fff7c6','ffc05a','7a3f20'
BLACK, WARM, COOL = '12111e','ffc685','95c8fc'
BRASS = '723022 ce711d fcd663 fff6bd ffe38a ea981c aa5216 723022 502334 dd7833 fcc165 fffcd9 ffdf68 c56f21 723022'
CAP = '63201b cc7325 ffd467 fffed1 ffa808 bb581d 6a2321 391c25 ce6427'
V = 2 * pi

def col(code):
    return int(('ff' if len(code)==6 else '') + code,16) if isinstance(code,str) else code

def linear(x,y,u,v,palette,pos=None):
    return sk.GradientShader.MakeLinear([(x,y),(u,v)],[col(c) for c in palette.split()],pos)

def rad(x,y,r,palette):
    return sk.GradientShader.MakeRadial((x,y),r,[col(c) for c in palette.split()])

def metal(x=0,y=0,rev=False):
    seq=BRASS.split()
    if rev:
        seq=seq[4:]+seq[1:5]
    return sk.GradientShader.MakeSweep(x,y,[col(c) for c in seq])

def paint(m, w=0, blur=0):
    p=sk.Paint(AntiAlias=True)
    if isinstance(m,sk.Shader): p.setShader(m)
    else: p.setColor(col(m))
    if w:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(w)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        p.setStrokeJoin(sk.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.kNormal_BlurStyle,blur))
    return p

def circle(c,x,y,r,m,w=0,blur=0):
    c.drawCircle(x,y,r,paint(m,w,blur))

def oval(c,x,y,rx,ry,m,w=0,blur=0):
    c.drawOval(sk.Rect.MakeLTRB(x-rx,y-ry,x+rx,y+ry),paint(m,w,blur))

def box(c,x,y,u,v,r,m,w=0):
    c.drawRoundRect(sk.Rect.MakeLTRB(x,y,u,v),r,r,paint(m,w))

def line(c,x,y,u,v,m,w=1):
    c.drawLine(x,y,u,v,paint(m,w))

def path(c,d,m,w=None,k=0,blur=0):
    a=iter(re.findall(r'[a-zA-Z]|-?\d+(?:\.\d+)?',d))
    p=sk.Path()
    for cmd in a:
        fn,n={'M':(p.moveTo,2),'C':(p.cubicTo,6),'Q':(p.quadTo,4),'L':(p.lineTo,2),'Z':(p.close,0)}[cmd]
        fn(*(float(next(a)) for i in range(n)))
    if m: c.drawPath(p,paint(m,blur=blur))
    if w: c.drawPath(p,paint(w,k,blur))
    return p

def light(c,x,y,r,color='ffcd65',weight=105):
    alpha=lambda a:f'{min(255,round(a*weight)):02x}'+color
    circle(c,x,y,r,rad(x,y,r,' '.join(alpha(a) for a in (1,.40,.116,.022,0))))

def sparkle(c,x,y,size,tint='ffed9d'):
    light(c,x,y,size*1.7,tint,155)
    c.save()
    c.translate(x,y)
    c.rotate(-18)
    c.scale(size/90,size/90)
    for i in range(4):
        path(c,'M0 -88 Q3 -4 8 -3 L4 3 L-4 3 Q-3 -4 0 -88 Z','e8fffde4')
        c.rotate(90)
    circle(c,0,0,6,'ffffff')
    c.restore()

def backdrop(c):
    rng=random.Random(37289)
    c.drawPaint(paint(linear(0,0,140,1080,'10162d 203774 86bae8 946253 2b1935')))
    # The windows and light from the wood panelling sit well beyond the focus plane.
    for x in (-570, 98, 733, 1400):
        c.save()
        c.translate(x,-100)
        c.rotate(-8)
        for w,m in [(122,'c00b0d28'),(45,'c8352a47'),(20,'85eed197')]:
            path(c,'M0 1050 L0 520 Q0 128 313 -22 Q625 130 625 520 L625 1050',None,m,w,24)
        path(c,'M224 -20 L224 890 M426 -20 L426 890 M-24 629 L660 629',None,'c0101340',38,16)
        path(c,'M-60 870 L730 870',None,'5d678d',84,20)
        path(c,'M-10 820 L670 820',None,'ffca84',26,17)
        c.restore()
    light(c,339,430,480,'64c8ff',82)
    light(c,227,893,620,'ff933d',92)
    light(c,1603,162,525,'ffeaba',89)
    for i in range(230):
        x,y,r=rng.uniform(-70,1980),rng.uniform(-70,1130),rng.uniform(5,49)
        tint=rng.choice(['f1edff','84baff','f5eeba','ffe9d9','ffc87f','ffd588'])
        op=rng.randrange(38,211 if y>350 else 168)
        circle(c,x,y,r,f'{op:02x}'+tint,0,rng.uniform(.19,.68)*r)
        if op>141:
            circle(c,x,y,r,'46fff7cc',6,6)
            light(c,x,y,3*r,tint,48)
    for x,y,r in [(123,273,42),(360,763,59),(315,382,20),(95,736,34),(1679,59,40)]:
        circle(c,x,y,r,'effff4cf',blur=10)
        light(c,x,y,r*4,'ffdb8f',122)

def hand_behind(c):
    # Thumb metacarpal and thenar pad curve around the rear of the case.
    outline='M-425 469 Q-552 328 -544 104 L-558 -179 Q-580 -278 -488 -346 C-440 -377 -331 -401 -285 -446 Q-235 -488 -205 -466 Q-151 -437 -91 -329 L338 -309 Q426 -325 540 -386 Q671 -468 774 -319 Q934 -74 1220 18 L1290 680 L-157 715 Z'
    path(c,outline,linear(0,-460,90,350,'494054 211e31 110f1a 2b2738'),BLACK,6)
    path(c,'M-563 -206 Q-560 -304 -486 -344 C-437 -377 -331 -399 -281 -443 Q-223 -493 -188 -445 Q-224 -470 -278 -427 C-323 -391 -481 -342 -503 -317 Q-548 -288 -563 -206','ffdb99')
    path(c,'M332 -306 Q397 -309 528 -381 Q440 -311 366 -292 L341 -287 Z','f5d5b1')
    path(c,'M382 -273 Q453 -338 541 -384 Q409 -266 441 -129 Q432 -195 449 -249 Q415 -207 398 -138 Z','130f1e')
    path(c,'M-320 -368 Q-306 -322 -290 -306 Q-316 -341 -320 -368','211824')

def hand_front(c):
    # The proximal and distal creases are drawn independently of the rim.
    path(c,'M-430 595 Q-490 442 -548 344 Q-625 208 -570 135 C-545 100 -477 86 -426 106 C-401 116 -357 122 -313 120 Q-175 126 -154 238 Q-140 340 -255 350 Q-171 378 -139 440 L-83 563 Z',linear(-455,83,-380,352,'443947 322c3a 282335 1e1c2c'),BLACK,5)
    path(c,'M-559 306 Q-618 191 -558 128 Q-516 79 -431 111 C-591 87 -597 235 -559 306','fbc9a0')
    path(c,'M-208 165 Q-127 235 -171 303 Q-203 352 -266 345 Q-451 333 -472 338 L-425 364 Q-437 334 -411 333 Q-168 361 -208 165','171420')
    path(c,'M-470 145 Q-495 181 -498 215 Q-497 185 -511 169 Q-523 221 -503 261 Q-508 217 -470 145 M-457 324 Q-523 307 -532 259 Q-522 318 -471 337 L-284 362 Z','181724')
    path(c,'M-323 130 Q-281 136 -252 145 Q-271 137 -308 129','a08270')
    path(c,'M-558 -179 Q-580 -278 -488 -346 Q-431 -375 -365 -381 Q-331 -377 -339 -358 C-367 -334 -376 -262 -398 -226 C-417 -188 -423 -160 -408 -137 L-340 -35 C-294 35 -312 129 -366 156 C-407 178 -446 170 -472 146 Q-496 126 -533 73 C-599 -12 -610 -81 -558 -179 Z',linear(-580,-166,-261,155,'57495c 393344 3a303d 251e30'))
    path(c,'M-339 -358 Q-382 -291 -398 -227 Q-434 -133 -341 -32 C-296 37 -311 131 -366 155 Q-397 173 -431 161 Q-369 148 -370 71 Q-374 9 -418 -60 Q-461 -126 -433 -209 Q-367 -341 -339 -358','1e1926')
    path(c,'M-557 -180 Q-580 -275 -488 -344 Q-437 -374 -338 -395 Q-468 -346 -523 -282 Q-552 -241 -545 -180 Q-617 -66 -537 62 Q-638 -64 -557 -180','ffdfa4')
    path(c,'M-558 -179 Q-580 -278 -488 -346 Q-468 -358 -433 -371 M-337 -359 C-367 -334 -376 -262 -398 -226 C-417 -188 -423 -160 -408 -137 L-340 -35 C-294 35 -312 129 -366 156 C-407 178 -446 170 -472 146 Q-496 126 -533 73 C-599 -12 -610 -81 -558 -179',None,BLACK,5)
    path(c,'M-433 -352 Q-365 -366 -344 -307 Q-366 -359 -423 -342 M-377 -367 Q-355 -367 -341 -339 Q-354 -354 -377 -367','211a2c')
    path(c,'M-503 -186 Q-453 -180 -419 -132 Q-467 -175 -503 -186 M-494 -201 Q-456 -186 -428 -158 Q-468 -187 -494 -201 M-516 -94 Q-457 -83 -432 -52 Q-471 -80 -516 -94 M-376 146 Q-325 55 -386 -43 Q-314 56 -376 146','171322')
    path(c,'M-396 -217 Q-405 -265 -390 -312 Q-415 -274 -396 -217','26212e')
    path(c,'M-575 -118 Q-589 -29 -536 40 Q-579 -30 -575 -118','d2ab8a')
    light(c,-519,-259,171,'ffa350',49)

def ease(t,a,b):
    f=max(0,min(1,(t-a)/(b-a)))
    return f*f*(3-2*f)

def action(t,click):
    # 24 fps: anticipation at 7, first touch at 15, full press at 19, release at 28.
    if click:
        touch=ease(t,.30,.62)-ease(t,1.13,1.52)
        pre=10*(ease(t,0,.22)-ease(t,.22,.52))
        compression=ease(t,.62,.78)-ease(t,.96,1.13)
        hover=(1-touch)*(58+pre+3*sin(4*t)+9*ease(t,1.18,1.56))
    else:
        hover=58+31*(1-ease(t,.08,.96))+4*sin(3*t)
        compression=0
    return hover,compression

def thumb(c,hover,press):
    # Compute the IP trajectory on a constant-length arc around the MCP.
    # The pad follows the top of the moving button during the whole downstroke.
    delta = 27*press-hover
    px = (425**2-(-245+.76*delta)**2)**.5
    j=568-px
    tip=(j-220)*.78
    y=-585+delta
    c.save()
    c.translate(tip,y)
    distal= f'M-68 -87 C-41 -116 61 -147 111 -181 C222 -256 238 -345 342 -300 C483 -231 {655-tip} {-660-y} {723-tip} {-537-y} C{827-tip} {-328-y} {886-tip} {-166-y} {1229-tip} {20-y} L{1232-tip} {579-y} Q{764-tip} {497-y} {602-tip} {387-y} C{495-tip} {295-y} {435-tip} {39-y} {463-tip} {-128-y} Q{389-tip} {-274-y} {445-tip} {-347-y} C{392-tip} {-406-y} 330 -34 302 -59 Q265 -73 243 -108 C223 -59 160 -22 108 -10 C74 -2 22 0 -13 0 Q-86 -4 -87 -57 Q-87 -74 -68 -87 Z'
    form=path(c,distal,linear(74,-218,330,248,'4e4556 362f41 30293a 282437'),BLACK,5)
    c.save()
    c.clipPath(form,doAntiAlias=True)
    path(c,'M-92 -57 Q-58 -18 14 -22 C127 -23 192 -74 235 -185 Q232 -128 248 -117 L243 10 L-94 24 Z','1b1723')
    path(c,f'M243 -165 Q303 -72 {467-tip} {-361-y} L{503-tip} {-254-y} Q325 -12 248 -103 Z','211c29')
    path(c,f'M{445-tip} {-349-y} Q{466-tip} {-151-y} {547-tip} {165-y} Q{457-tip} {9-y} {477-tip} {-166-y} L{449-tip} {131-y} L{407-tip} {128-y} Z','1e1927')
    path(c,f'M{467-tip} {-371-y} Q{447-tip} {-333-y} {440-tip} {-249-y} Q{476-tip} {-294-y} {424-tip} {-301-y} Q{486-tip} {-300-y} {467-tip} {-371-y}','151321')
    path(c,f'M{558-tip} {-384-y} Q{513-tip} {-359-y} {495-tip} {-307-y} Q{531-tip} {-337-y} {558-tip} {-384-y} M{550-tip} {-332-y} Q{524-tip} {-278-y} {525-tip} {-226-y} Q{531-tip} {-293-y} {550-tip} {-332-y}','181421')
    path(c,'M-96 -80 L191 -276 L249 -271 Q216 -242 169 -198 Q112 -145 -11 -104 Q-73 -85 -81 -50 L-90 -70 Z','ffd39e')
    path(c,'M-70 -78 Q25 -93 90 -149 Q47 -92 -70 -78','b28571')
    path(c,f'M125 -193 C222 -256 238 -345 342 -300 C483 -231 {655-tip} {-660-y} {723-tip} {-537-y} C{827-tip} {-328-y} {886-tip} {-166-y} {1229-tip} {20-y} L{1213-tip} {45-y} C{848-tip} {-149-y} {807-tip} {-319-y} {699-tip} {-515-y} C{628-tip} {-602-y} 455 -205 331 -278 Q265 -301 179 -208 L143 -182 Z','ffd39e')
    path(c,f'M{543-tip} {-520-y} Q{658-tip} {-586-y} {727-tip} {-424-y} Q{644-tip} {-559-y} {543-tip} {-520-y}','9c7a79')
    path(c,'M231 -185 Q230 -123 251 -119 Q239 -139 231 -185 M247 -177 Q241 -124 263 -101 Q249 -128 247 -177 M242 -141 Q241 -107 223 -89 Q226 -111 242 -141','13101d')
    path(c,'M-71 -40 Q-55 -12 51 -12 Q-49 -1 -71 -40','815858')
    c.restore()
    if press>.02:
        light(c,0,3,98,'ffb856',int(37*press))
    c.restore()

def bow(c):
    # Pivoted handle and fixed stem.
    for m,w in [(INK,32),(metal(0,-457),25),('fab84b',15),('ffefb2',3)]:
        oval(c,0,-457,165,82,m,w)
    path(c,'M-152 -477 Q-111 -520 -52 -527 M95 -516 Q151 -492 154 -460',None,'fff8c5',4)
    for sign in (-1,1):
        c.save()
        c.scale(sign,1)
        c.translate(127,-397)
        c.rotate(-32)
        box(c,-25,-48,25,39,9,linear(-25,0,25,0,CAP),0)
        box(c,-25,-48,25,39,9,INK,4)
        for yy in (-45,-21,14):
            box(c,-33,yy,33,yy+12,6,linear(-33,0,33,0,CAP))
            box(c,-33,yy,33,yy+12,6,INK,3)
        c.restore()
    for w,y,h in [(43,-494,106),(55,-495,19),(62,-432,28)]:
        box(c,-w,y,w,y+h,6,linear(-w,0,w,0,CAP))
        box(c,-w,y,w,y+h,6,INK,4)
        line(c,-w+6,y+2,w-6,y+2,'c7fff7bb',3)
    line(c,-42,-472,37,-472,SHADE,3)

def button(c,press):
    c.save()
    c.clipRect(sk.Rect.MakeLTRB(-90,-590,90,-495),doAntiAlias=True)
    c.translate(0,-585+27*press)
    box(c,-32,34,32,108,9,linear(-32,0,32,0,CAP))
    box(c,-32,34,32,108,9,INK,4)
    path(c,'M-60 26 Q-57 1 -36 0 L36 0 Q57 1 60 26 L60 55 L-60 55 Z',linear(-60,0,60,0,CAP),INK,4)
    oval(c,0,58,75,10,linear(-75,0,75,0,CAP))
    oval(c,0,58,75,10,INK,4)
    box(c,-75,23,75,34,3,EDGE)
    box(c,-76,22,76,36,8,linear(-76,0,76,0,CAP))
    box(c,-76,22,76,36,8,INK,3)
    box(c,-76,28,76,57,8,linear(-76,0,76,0,CAP))
    box(c,-76,28,76,57,8,INK,4)
    for k in range(-10,11):
        x=75*sin(k*pi/22)
        line(c,x,29,x-3,54,'c05c2821',2.8)
        line(c,x+2,30,x,42,'b5fff6b3',2)
    path(c,'M-53 15 Q-48 3 -16 3',None,'ffffd5',4)
    c.restore()

def blossom(c,small=False):
    # A repeating, chased foliate pattern on the brass bezel.
    for sign in (-1,1):
        c.save()
        c.scale(sign,1)
        leaf='M0 3 Q17 -11 28 -8 Q38 -5 30 1 Q24 4 27 -1 Q17 -4 0 3 M3 3 Q23 -3 37 6 Q14 12 3 3'
        path(c,leaf,linear(0,-10,0,7,'fff1ab d2812e 934522 ffdb70'),'833c1d',1)
        path(c,'M0 3 Q16 -9 26 -6 M8 3 Q26 2 34 6',None,EDGE,1.8)
        c.restore()
    path(c,'M0 -13 L6 -1 L0 10 L-6 -1 Z','fff4ab',SHADE,1.4)
    if small: circle(c,0,-1,3.5,'22808d')

def small_gear(c,x,y,r,n,phase):
    c.save()
    c.translate(x,y)
    c.rotate(phase)
    for j in range(n):
        c.rotate(360/n)
        box(c,-r*.98/n,-r,r*.98/n,-.78*r,1,TAN)
    circle(c,0,0,.81*r,metal(),r*.18)
    for j in range(6):
        c.rotate(60)
        line(c,0,0,0,-.77*r,'f6aa3b',r*.1)
        line(c,-1,0,-1,-.77*r,EDGE,1)
    circle(c,0,0,r*.24,metal(rev=True))
    circle(c,0,0,r*.1,INK)
    c.restore()

def dial(c):
    circle(c,0,1,419,INK)
    circle(c,0,0,414,metal(rev=True))
    circle(c,0,0,407,'eeaa3f',6)
    circle(c,0,0,401,INK,3)
    circle(c,0,0,393,metal(),13)
    circle(c,0,0,385,EDGE,2)
    circle(c,0,0,369,linear(-120,-350,290,319,'f7b346 d87b1e 8c491e ffc441 90411e'),29)
    circle(c,0,0,367,metal(),26)
    for i in range(30):
        c.save()
        c.rotate(i*12)
        c.translate(0,-370)
        blossom(c,i%5==0)
        c.restore()
    for rr,wd,m in [(355,4,EDGE),(352,3,'a45323'),(345,10,metal(rev=True)),(339,4,EDGE),(335,5,SHADE),(332,4,INK)]:
        circle(c,0,0,rr,m,wd)
    circle(c,0,0,331,rad(14,61,417,'fff8df fde9c8 f8e3c3 f5dbb6 cb9261'))
    circle(c,0,0,318,'876145',1.5)
    circle(c,0,0,311,'836350',1)
    circle(c,0,0,228,'d0a36c',1.6)
    for sign in (-1,1):
        c.save()
        c.scale(sign,1)
        path(c,'M10 -128 Q47 -153 67 -152 Q70 -165 78 -173 Q79 -150 98 -143 Q69 -145 62 -122 Q52 -143 10 -128 Z',metal(68,-142),SHADE,1.5)
        path(c,'M24 -102 Q41 -102 65 -118 Q48 -97 24 -102 M59 -104 Q74 -122 91 -133 Q81 -114 59 -104','cb8131')
        circle(c,69,-145,5,'248197')
        c.restore()
    circle(c,0,0,214,'cf9252',1)
    # 5 Hz enamel scale: 300 teeth per minute.
    for i in range(300):
        a=V*i/300
        x,y=sin(a),-cos(a)
        width,size=(4.2,26) if i%25==0 else (2.8,17) if i%5==0 else (1.6,6.5)
        line(c,x*317,y*317,x*(317-size),y*(317-size),'432538',width)
    font=sk.Font(sk.FontMgr.RefDefault().matchFamilyStyle('Georgia',sk.FontStyle.Normal()),46)
    font.setSubpixel(True)
    font.setHinting(sk.FontHinting.kNone)
    for i in range(12):
        x,y=261*sin(V*i/12),-261*cos(V*i/12)
        n=str(i*5) if i else '6 0'
        c.drawString(n,x-font.measureText(n)/2,y+13,font,paint('672833' if not i else '3e2535'))
        c.save()
        c.rotate(30*i)
        for sign in (-1,1):
            c.save()
            c.scale(sign,1)
            path(c,'M0 -204 C22 -193 25 -205 43 -199 C18 -200 21 -183 0 -187 Z',linear(0,-206,0,-188,'c07426 f0b663 c88431'))
            path(c,'M0 -226 L6 -216 L0 -203 Z',TAN,SHADE,1)
            c.restore()
        c.restore()
    for sign in (-1,1):
        c.save()
        c.scale(sign,1)
        for sign_y in (-1,1):
            c.save()
            c.scale(1,sign_y)
            path(c,'M91 0 Q52 -32 80 -59 C126 -114 158 -70 128 -64 Q110 -62 120 -73 Q102 -80 84 -52 Q68 -25 102 -12 C133 -4 146 -29 141 -41 Q178 -4 122 0 Z',metal(103,-25),'ce8943',1.6)
            path(c,'M96 -10 C65 -35 85 -58 101 -62 C74 -34 156 -80 116 -23 Q120 -47 92 -36 Q86 -27 102 -17 Z','cc873c')
            path(c,'M99 0 Q122 -6 127 -14 Q138 -41 187 0 Z','f9c569','bc6c30',2)
            path(c,'M109 0 Q128 -3 137 -11 Q144 -20 162 -6 L171 0 Z','9b5127')
            c.restore()
        path(c,'M51 0 L88 -6 L215 0 L88 6 Z','e6ae4d','a9502a',1.8)
        circle(c,90,0,11,'ffd589')
        circle(c,90,0,7,'366778')
        circle(c,87,-3,2,'f3ffff')
        c.restore()
    # Balance visible through the lower aperture.
    for x,y,r in [(0,122,68)]:
        circle(c,x,y,r+4,SHADE)
        circle(c,x,y,r,metal(x,y))
        circle(c,x,y,r-6,'28162a' if y>0 else 'ffe5bb')
        circle(c,x,y,r-7,SHADE,1)
    circle(c,0,-171,5,'e5a943')

def mechanism(c,running,seconds):
    c.save()
    c.translate(0,122)
    c.clipPath(sk.Path.Circle(0,0,62),doAntiAlias=True)
    small_gear(c,-39,-34,28,17,-12-seconds*42)
    small_gear(c,22,30,49,26,6+seconds*27)
    small_gear(c,38,-31,21,11,5-seconds*65)
    c.save()
    c.rotate(32+48*sin(5*pi*seconds))
    circle(c,0,0,44,metal(),6)
    for i in range(3):
        c.rotate(120)
        path(c,'M0 4 Q15 -10 4 -44 L-4 -44 Q8 -13 -4 -2 Z','ffdb72',INK,1.5)
        circle(c,0,-44,3,EDGE)
    c.restore()
    line(c,-61,0,61,0,'ffcc7c',10)
    circle(c,0,0,16,metal())
    circle(c,0,0,10,'195470')
    circle(c,-3,-3,5,'47d7f2')
    circle(c,-4,-3,2,'fffce9')
    c.restore()
    # A 5 Hz escapement, with finite rise and slight resilient return.
    tooth=5*seconds
    phase=tooth-floor(tooth)
    angle=1.2*(floor(tooth)+1.06*ease(phase,.58,.94)-.06*ease(phase,.94,1))
    c.save()
    c.rotate(angle)
    path(c,'M3 -304 L10 -50 Q15 -40 8 -23 L9 63 Q24 73 10 88 L3 108 L-3 88 Q-18 72 -1 63 L-1 -30 Z','55412c35',blur=2)
    path(c,'M0 -312 L4 -80 L10 -65 L6 -50 L7 57 L14 75 L0 107 L-14 75 L-7 57 L-6 -50 L-10 -65 L-4 -80 Z',linear(-9,0,9,0,'793023 ea922c fff5b3 db8a23 73331e'),INK,2)
    path(c,'M0 -312 L2 -101 L0 -80 L-2 -101 Z','60233b')
    path(c,'M0 58 L7 76 L0 93 L-7 76 Z','365368',INK,2)
    circle(c,0,0,22,metal(),0)
    circle(c,0,0,22,INK,3)
    circle(c,0,0,13,'ffcf64')
    circle(c,0,0,10,rad(-3,-4,15,'9ef7ff 2b9fb3 083049'))
    circle(c,-3,-5,3,'ffffff')
    c.restore()

def crystal(c,t):
    c.save()
    c.clipPath(sk.Path.Circle(0,0,329),doAntiAlias=True)
    c.rotate(-29+1.2*sin(2*t))
    box(c,-500,-380,500,-232,2,linear(-293,-340,160,-237,'89fafcff 4bfefdff 47fff9ef'))
    box(c,-500,-217,500,-196,2,'37fffdf6')
    box(c,125,-427,300,440,0,linear(127,-300,220,170,'21fff9ff 04ffffff'))
    c.restore()

@lru_cache(maxsize=1)
def plates():
    # Record in orthogonal coordinates so the caller can choose the output size.
    bg=sk.Surface(1920,1080)
    backdrop(bg.getCanvas())
    layers=[]
    for functions in ((hand_behind,bow,dial),(hand_front,)):
        rec=sk.PictureRecorder()
        cc=rec.beginRecording(sk.Rect.MakeLTRB(-1200,-1024,1500,830))
        for f in functions:
            f(cc)
        layers.append(rec.finishRecordingAsPicture())
    return bg.makeImageSnapshot(),*layers

def render(canvas,t,click=False):
    """Draw one silent insert frame. A fresh canvas or a scaled parent canvas is accepted."""
    c=canvas
    bg,base,front=plates()
    hover,press=action(t,click)
    c.save()
    c.drawImage(bg,0,0)
    for i in range(38):
        x=44+(i*748)%1860+14*sin(1.9*t+i*43.5)
        y=(i*143-t*(21+i%24))%1140-24
        circle(c,x,y,1.5+i%5,'8affeac2',blur=1+i%3)
    seconds=max(t-.78,0) if click else 0
    recoil=ease(t,.61,.78)-ease(t,.78,1.19) if click else 0
    c.translate(887+3*sin(2*t),818+3*sin(2.4*t+.7)+6*recoil)
    c.scale(.9,.9)
    c.rotate(6+.24*sin(1.9*t)+.18*recoil)
    c.drawPicture(base)
    mechanism(c,seconds>0,seconds)
    crystal(c,t)
    c.drawPicture(front)
    button(c,press)
    thumb(c,hover,press)
    light(c,-300,-311,244,'ffa753',63)
    light(c,290,-283,177,'ffb867',33)
    theta=-.68+.035*sin(t*2.3)
    sparkle(c,398*sin(theta),-398*cos(theta),36+17*sin(5*t))
    sparkle(c,330,-238,24+7*sin(t*5))
    if click:
        hit=max(0,1-abs(t-.80)/.25)
        if hit>.01: sparkle(c,-59,-555,68*hit)
    light(c,-751,253,594,'ffb06b',38)
    light(c,788,-501,688,'5b8fdc',23)
    c.restore()

if __name__=='__main__':
    import sys,subprocess
    out=Path(__file__).resolve().parents[1]/'revisions/watch'
    out.mkdir(parents=True,exist_ok=True)
    def frame(t,click):
        sf=sk.Surface(1920,1080)
        render(sf.getCanvas(),t,click)
        return sf.makeImageSnapshot()
    for f,name in [(0,'hover'),(19,'contact'),(66,'running')]:
        frame(f/24,f!=0).save(str(out/f'{name}.png'),sk.kPNG)
    if '--test' not in sys.argv:
        proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgra','-s','1920x1080','-r','24','-i','-','-an','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-movflags','faststart',str(out/'watch.mp4')],stdin=subprocess.PIPE)
        for click,n in [(False,43),(True,72)]:
            for f in range(n):
                proc.stdin.write(frame(f/24,click).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('ffmpeg')
