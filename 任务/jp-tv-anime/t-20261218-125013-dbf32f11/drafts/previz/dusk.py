"""《钓一条就走》场四、场五 24 fps 预演。画布 1280 × 540，入出格按工作板。
所有动作在局部坐标中排姿势。现场道具随接触点运动，特写只重画可见局部。
"""
from math import cos, sin, pi, radians

INK = '#5a3d44'
WOOD = '#df9050'
BRASS = '#f7c166'
CREAM = '#fff2dc'
GLOVE = '#eff1fa'
DARK = '#393849'
SKIN = '#ffe2d3'
SHELL = '#ffd39d'
MINT = '#9bd7c3'
SEAL = '#fff0bf'
BLUE = '#c6f8ff'


def u(t, a=0, b=1):
    q = max(0., min(1., (t-a)/(b-a)))
    return q*q*(3-2*q)


def lerp(a, b, t):
    return a + t*(b-a)


def arc(t):
    return sin(pi*t)


def path(p0,p1,p2,n=18):
    return [tuple((1-j/n)**2*a+2*(1-j/n)*(j/n)*b+(j/n)**2*d
                  for a,b,d in zip(p0,p1,p2)) for j in range(n+1)]


def strip(c,ps,color,w,line=INK):
    c.line(ps,line,w+3)
    c.line(ps,color,w)


def beam(c,a,b,w,color=WOOD):
    strip(c,[a,b],color,w)
    for x,y in (a,b):
        c.circle(x,y,w/2,color)


def shadow(c,x,y,w):
    c.ellipse(x,y,w,w*.14,(78,47,70,60))


def plank(c,y,h=380):
    c.rect(-5,y,1285,y+h,'#d89162',INK,2)
    for j in range(6):
        yy=y+h*j/6
        c.line([(0,yy),(1280,yy)],'#945842',2)
        c.line([(0,yy+3),(1280,yy+3)],'#fac285',2)
        for k in range(3):
            x=(413*k+167*j)%1280
            c.poly([(x,yy+16),(x+128,yy+17),(x+45,yy+20)],'#c67c52')
    c.rect(-5,y+h,1285,y+h+34,'#925335',INK)


def lamp(c,x,y,s):
    # 底座落桌，火苗与玻璃反光独立
    for r,a in ((230,18),(165,25),(105,42)):
        c.circle(x,y-125*s,r*s,(255,221,115,a))
    def poly(v,f):
        c.poly([(x+i*s,y+j*s) for i,j in v],f,INK,2)
    shadow(c,x,y+3*s,73*s)
    c.ellipse(x,y-190*s,48*s,65*s,None,INK,5)
    c.ellipse(x,y-190*s,48*s,65*s,None,BRASS,3)
    c.ellipse(x,y-124*s,61*s,65*s,(255,238,176,188),INK)
    poly([(-63,0),(-63,-29),(-35,-44),(-35,-67),(35,-67),(35,-44),(63,-29),(63,0)],BRASS)
    poly([(-41,-181),(-25,-192),(-12,-192),(-10,-203),(10,-203),(12,-192),(25,-192),(41,-181)],BRASS)
    b=4*sin((c.f if c.n!=63 or c.i>=8 else 2736)*.37)
    c.ellipse(x,y-91*s,12*s,16*s,'#ffb127')
    c.poly([(x-12*s,y-91*s),(x+b*s,y-(129+b)*s),(x+12*s,y-91*s)],'#ffb127')
    c.ellipse(x,y-89*s,6*s,10*s,'#fff9ce')
    c.line([(x-33*s,y-160*s),(x-45*s,y-136*s)],'#fffef9',5)
    c.line([(x-62*s,y-11*s),(x+62*s,y-11*s)],'#be723b',3)


def tin(c,x,y,w,angle=0,lit=True):
    """绕盖中心转动。封纸与盒共用投影，转到前面才跨过盖缝。"""
    ca,sa=cos(angle),sin(angle)
    def p(a,b,z=0):
        return x+w*(ca*a-sa*b), y+w*(.50*(sa*a+ca*b)+z)
    r=.06
    ring=[(i*.44+r*cos(k*pi/10),j*.20+r*sin(k*pi/10))
          for i,j,start in ((1,1,0),(-1,1,5),(-1,-1,10),(1,-1,15))
          for k in range(start,start+6)]
    # 只取朝观众的侧壁
    front=[p(a,b) for a,b in ring]
    k=min(range(len(front)),key=lambda i:front[i][0])
    j=max(range(len(front)),key=lambda i:front[i][0])
    wall=front[j:k+1] if k>=j else front[j:]+front[:k+1]
    shadow(c,x+w*.028,y+w*.215,w*.54)
    def lift(v,h):
        return [(a,b+w*h) for a,b in v]
    c.poly(wall+lift(wall[::-1],.19),'#bcaeb0' if lit else '#776f81',INK)
    c.poly(wall+lift(wall[::-1],.056),'#e2d4ca' if lit else '#938c9b',INK)
    c.line(lift(wall,.067),'#927a79',2)
    c.poly(front,'#e3d4ce' if lit else '#938a98',INK)
    c.line([p(.95*a,.88*b) for a,b in ring[:11]],'#fff7f1' if lit else '#b8adbd',max(1,w*.008))
    c.poly([p(-.40,.09),p(-.32,.166),p(-.21,.166)],'#fffaf0' if lit else '#bdb4b6')
    if lit:
        a,b=-.074,.074
        c.poly([p(a,.018),p(b,.018),p(b,.26),p(a,.26)],SEAL,'#a27653',1.5)
        if ca>0:
            c.poly([p(a,.26),p(b,.26),p(b,.26,.19),p(a,.26,.19)],'#f6d7a2','#9c6747',1.5)
            c.line([p(a,.26),p(b,.26)],'#fff8de',2)


def hand(c,x,y,s=1,color=GLOVE,d=1,opening=0,root=None):
    """腕部从左（d=1）或右伸入，定位点为食指最前端。"""
    def q(a,b):
        return (x+s*d*a,y+s*b)
    def poly(v,f):
        c.poly([q(a,b) for a,b in v],f,INK,1.8)
    if root is None:
        root=(-115 if d>0 else 1395, y+75*s)
    a,b=q(-131,32)
    e,f=root
    if color==SKIN:
        sleeve='#303a59'
    else:
        sleeve='#504255' if color==DARK else MINT
    w=29*s
    c.poly([(a,b-w),(e,f-w*1.31),(e-4*d,f+1.52*w),(a,b+w)],sleeve,INK,2)
    c.poly([(a,b+w*.65),(e-2*d,f+w*.37),(e-4*d,f+1.48*w),(a,b+w*.94)],(69,43,76,53))
    if 0<e<1280:
        # 毯边压住袖口，避免圆头袖子浮在桌面。
        sign=-d
        c.poly([(e+sign*64*s,f-52*s),(e+sign*10*s,f-49*s),(e-sign*36*s,f+9*s),
                (e+sign*3*s,f+50*s),(e+sign*72*s,f+46*s)],
               '#eac496','#935c4d',1.85)
        c.line([(e+sign*20*s,f-49*s),(e-sign*23*s,f+7*s),(e+sign*12*s,f+45*s)],CREAM,4)
    poly([(-147,10),(-107,1),(-74,45),(-133,62)],color)
    for k in range(3,-1,-1):
        xx=-k*(12-4*opening)
        yy=k*(10+opening)
        strip(c,[q(-91,yy+14),q(-51,yy+4),q(xx-8,yy)],color,13*s)
        c.circle(*q(xx-7,yy),6.5*s,color)
    poly([(-127,9),(-69,-2),(-54,11),(-57,33),(-92,54),(-115,52)],color)
    strip(c,[q(-106,14),q(-74,-9-19*opening),q(-56,-12-24*opening)],color,16*s)
    c.circle(*q(-56,-12-24*opening),8*s,color)
    if color==SKIN:
        poly([(-180,-1),(-138,0),(-124,60),(-172,81)],'#343d61')
        c.circle(*q(-152,28),9*s,BRASS,INK)
    else:
        poly([(-176,0),(-147,2),(-131,68),(-163,80)],GLOVE)
        poly([(-149,3),(-132,2),(-115,60),(-132,71)],'#3c3545' if color==DARK else BRASS)


def loop(c,x,y,a,b):
    c.ellipse(x,y,a,b,None,'#65413f',5.5)
    c.ellipse(x,y,a,b,None,'#fff3cf',2.1)


def knot(c,x,y,s,spread,loose=0):
    # 黑手套拉成两个圈，底端仍连着线头
    rx=lerp(18,42,spread)*s
    dx=lerp(7,45,spread)*s
    for i in (-1,1):
        loop(c,x+i*dx,y,rx,(38+8*i*(1-spread)+loose)*s)
    loop(c,x,y+18*s,10*s,7*s)


def blanket(c,x,y,w):
    # 一侧毯沿从画左压住盒子
    c.poly([(-20,y-380),(x-80*w,y-295*w),(x-16*w,y-110*w),(x,y-30*w),(x-12*w,y+32*w),
            (x-68*w,y+35*w),(-20,y+93*w)],SHELL,INK,3)
    c.poly([(x-153*w,y-230*w),(x-52*w,y+12*w),(x-164*w,y+34*w)],'#dba474')
    c.line([(-20,y+76*w),(x-42*w,y+21*w),(x-7*w,y+12*w)],'#935741',5)


def dusk(c,n,t):
    i=c.i
    if n==63:
        c.bg('reverse',zoom=1.45,cx=.42,cy=.60)
        plank(c,225,212)
        for j in range(2):
            beam(c,(431,198+19*j),(1210,171+21*j),8,'#5e4551')
            c.circle(1110,176+j*21,12,'#5aaacc' if j else BRASS,INK)
        lamp(c,1040,260,1)
        tug=u(i,15,29)-.66*u(i,31,40)
        x,y=764,327-27*tug
        for d,g in ((1,GLOVE),(-1,DARK)):
            a=x-d*(93+93*tug)
            hand(c,a,y,1.05,g,d)
            strip(c,[(a-d*15,y),(x,y+2)],CREAM,1)
        knot(c,x,y-8,1.15-.62*tug,.15)
        # 用明度分出焦点。水珠 F8 离开。
        c.rect(0,0,1280,540,(255,223,189,round(86*(1-u(i,8,18)))))
        c.poly([(-12,-16),(648,-16),(426,274),(310,201),(-14,112)],SHELL,INK,3)
        c.poly([(306,191),(395,211),(416,193),(478,184),(451,236),(426,271)],'#be825b')
        c.line([(642,-17),(424,263),(312,193),(0,103)],'#a5674d',7)
        z=282+320*max(0,(i-7)/12)**2
        if z<575:
            c.poly([(426,z-12),(416,z+13),(436,z+13)],BLUE)
            c.circle(426,z+13,10,BLUE,'#4d9fb8')
            c.circle(422,z+10,3,'#ffffff')
    elif n==64:
        c.bg('reverse',zoom=1.3,cx=.44,cy=.48)
        spread=u(i,13,33)
        eyes=u(i,27,31)-u(i,43,47)
        x,y=635,382-36*u(t,.06,.48)
        c.person('v',391,170-8*eyes,1010,tilt=9,warm=True,expr='tired',
                 gaze=(.56+.35*eyes,.9-.98*eyes))
        c.person('d',870,145,1040,face=-1,tilt=-7,warm=True,expr='closed' if 14<=i<17 else 'neutral',
                 gaze=(-.52,.96))
        plank(c,434,94)
        lamp(c,1125,470,1.05)
        hand(c,541,y+12,.79,root=(368,426))
        hand(c,711,y+14,.87,DARK,-1,root=(924,425))
        off=8+37*spread
        for a in (x-off,x+off):
            beam(c,(739,y+15),(a,y-30),12,DARK)
        knot(c,x,y,1,spread)
        strip(c,[(512,y+13),(x,y+22),(706,y+23)],CREAM,1)
    elif n==65:
        move=u(i,34,57)
        c.bg('reverse',zoom=1.48,cx=.40+.08*move,cy=.48)
        off=-122*move
        ask=u(i,34,49)
        handx=512+301*ask+off
        handy=358+47*ask-56*arc(ask)
        box=1080-144*u(i,43,58)+off
        c.person('v',340+off,145-11*ask,1130,tilt=6,warm=True,expr='smile',
                 gaze=(.4+.54*ask,.76-.52*ask))
        c.person('d',1020+off,143,1100,face=-1,tilt=-4,warm=True,
                 gaze=(-.68,.63))
        plank(c,381,121)
        drop=u(i,12,22)
        knot(c,641+off,345+93*drop,1-.26*drop,1)
        if i<26:
            strip(c,[(handx-17,handy+4),(576+off,362+80*drop),(686+off,365+80*drop)],CREAM,1.8)
        hand(c,handx,handy,1.13,GLOVE,1,u(i,15,28),root=(354+off,350+11*ask))
        hand(c,box+123,397,.83,DARK,-1,root=(1357+off,378))
        tin(c,box,402,248,pi,False)
    elif n==66:
        c.bg('reverse',zoom=1.55,cy=.7)
        plank(c,-62,665)
        a=u(i,1,23)
        x,y=724-72*a,239-8*arc(a)
        tin(c,x,y,672,pi*(1-a),True)
        p=u(i,13,28)
        # 拇指沿纸边停在盖缝前方，封条中线留空
        # 虎口与拇指连成一条外轮廓，其余四指从盒沿下承重。
        a=x-238+177*p
        b=y+47+79*p
        for j in range(4):
            xx=a-83-14*j
            yy=y+153+19*j
            strip(c,[(119,y+198),(xx-72,yy+12),(xx,yy)],GLOVE,27)
        c.poly([(-12,y+149),(a-324,y+111),(a-228,y+93),(a-143,b-48),
                (a-30,b-32,a+1,b-16),(a+24,b+3,a,b+17),(a-84,b+21),
                (a-164,y+230),(a-271,y+242),(-12,y+325)],GLOVE,INK,3)
        c.line([(a-83,b+21),(a-131,b+18),(a-167,b+33)],'#bdb2c6',3)
        c.poly([(-4,y+108),(70,y+133),(113,y+305),(-4,561)],MINT,INK)
        c.line([(70,y+133),(113,y+305)],BRASS,8)
    elif n==67:
        c.bg('reverse',zoom=1.86,cx=.53,cy=.5)
        openp=u(i,6,16)
        shrink=u(i,23,38)
        c.person('d',856,185,1460,face=-1,gaze=(-.87,.07+shrink*.54),warm=True)
        hand(c,666-113*openp,445-45*openp,1.46,DARK,-1,openp,root=(893,493))
        hand(c,449-274*shrink,450+59*shrink,1.3)
        c.person('v',85,265-79*u(i,0,14)+123*shrink,1600,back=True,warm=True,tilt=8)
    elif n==68:
        c.bg('reverse',zoom=1.55,cy=.67)
        plank(c,-65,680)
        a=.54*u(i,5,17)+.46*u(i,21,32)
        x=45+355*a
        tin(c,854,229,438)
        tin(c,x,241,438,-.048)
        hand(c,x+75-317*u(i,29,37),256,1.24,GLOVE)
        blanket(c,388+23*arc(a)-185*u(i,23,37),411,1.4)
    elif n==69:
        a=u(i,7,31)
        c.bg('reverse',zoom=1.56,cx=.48,cy=.64-.17*a)
        pinch=u(i,2,10)
        dive=u(i,26,44)
        laugh=7*(arc(u(i,15,21))+arc(u(i,21,27)))
        h=1130
        yd=14+124*a+11*dive
        vy=90+a*101+112*dive-laugh
        c.person('d',805,yd,h,face=-1,gaze=(-.57,.83-.23*dive),warm=True,
                 tilt=-3*dive)
        c.person('v',344+260*dive,vy,h*.97,face=1,warm=True,tilt=9+17*dive,
                 expr='laugh' if i>=18 else 'tired',gaze=(.35,.86))
        y=229+207*a
        plank(c,y-43,382)
        lamp(c,1019,y+88,.8)
        tin(c,553+7*pinch,y+28-12*pinch,174,-.048*(1-pinch))
        tin(c,737,y+16,174)
        hand(c,532+7*pinch+153*u(i,11,24),y-2-12*pinch-60*u(i,11,23),.83,DARK,-1,root=(844,y-43))
    else:  # S70 先松开右肩，走过椅背，落到左肩
        pull=u(i,6,40)
        c.bg('reverse',zoom=1.38-.22*pull,cx=.483,cy=.5)
        free=u(i,8,17)
        walk=u(i,17,53)
        sit=u(i,47,63)
        lean=u(i,59,71)
        h=859-161*pull
        yd=148+45*pull+9*(1-free)
        vx=640+h*(-.19-.15*free+.68*walk-.15*sit)
        vy=yd+h*(.147-.065*free-.225*u(i,15,26)+.28*sit)+5*sin(i*.62)*arc(walk)
        vy-=4*sin(i*.93)*max(1-free,lean)
        def v():
            c.person('v',vx,vy,h*(.99-.155*arc(walk)),face=1 if walk<.5 else -1,warm=True,
                     tilt=22*(1-free)-18*sit,back=25<=i<46,
                     expr='laugh' if i<4 or i>=59 else 'smile',
                     gaze=(.48-.84*walk,.9 if i<15 or i>52 else -.09))
        if 18<=i<52:
            v()
        for x in (640-h*.32,640):
            chair(c,x,yd+h*.67,h*.273)
        look=u(i,14,28)
        c.person('d',640+7*lean,yd,h,face=0,warm=True,nod=8*lean,expr='smile' if i>=61 else 'neutral',
                 gaze=(-.83+1.64*walk,.73-.99*look+.83*sit))
        if not 18<=i<52:
            v()
        y=449-14*pull
        plank(c,y,150)
        for j in (-1,1):
            tin(c,640+j*74,y+30,141)
        lamp(c,374,y+51,.64)


def chair(c,x,b,w,side=0,load=0):
    """座面空载中心在地面上方 0.83 倍椅宽。side=1 为椅背在画左。"""
    def p(a,d):
        return x+w*a,b-w*d
    def rod(a,d,e,f,z=.06):
        beam(c,p(a,d),p(e,f),w*z)
    shadow(c,x,b,w*.61)
    rod(-.44,0,.40,.87)
    rod(.43,0,-.4,.87)
    mid=-.055 if not side else -.56
    for j in (-1,1):
        rod(-.4+j*.04 if side else .4*j,.83,mid+j*(.055 if side else .5),1.67,.07)
    c.circle(*p(0,.45),w*.029,BRASS,INK)
    if not side:
        c.poly([p(-.52,1.64),p(0,1.59),p(.42,1.64),p(.4,.895),p(-.43,.895)],CREAM,INK)
        c.line([p(-.43,.985),p(0,.963),p(.40,.985)],'#cd9162',2)
    else:
        c.poly([p(-.59,1.63),p(-.50,1.62),p(-.35,.86),p(-.44,.86)],CREAM,INK)
    y=.85-.026*load
    c.poly([p(-.46,.919),p(.43,.919),p(.46,.84),p(.17,y-.02),p(-.17,y-.02),p(-.46,.84)],CREAM,INK)
    c.line([p(-.46,.84),p(0,y-.034),p(.46,.84)],'#cc935d',max(1,w*.021))
    for j in (-1,1):
        c.circle(*p(j*.438,.874),.046*w,WOOD,INK)
        c.circle(*p(j*.438,.874),.019*w,BRASS)


def rod(c,x,y,angle,length,load=0):
    a=radians(angle)
    def p(d,b):
        return x+length*(d*cos(a)-b*sin(a)), y+length*(d*sin(a)+b*cos(a))
    tip=p(1,load)
    strip(c,path(p(0,0),p(.57,-load*.28),tip),'#487589',4)
    beam(c,p(-.15,0),p(.19,0),10,'#744543')
    c.line([p(.08,0),p(.08,.049)],INK,5)
    c.circle(*p(.08,.044),.043*length,'#345369',INK)
    c.circle(*p(.08,.049),.024*length,'#8de2f6')
    return tip


def ripples(c,x,y,w,a):
    for j in range(3):
        b=(a+j/3)%1
        c.ellipse(x,y,1+w*b,1+w*b*.094,None,(241,255,253,round(200*(1-b))),2.2)


def garden(c,n,t):
    i=c.i
    if n==71:
        pan=u(i,5,31)
        c.bg('hedge',zoom=1.11,cx=.45,cy=.62-.16*pan)
        y=-357+440*pan
        for x in (433,848):
            chair(c,x,y+311,112)
        v=u(i,34,53)
        scan=u(i,30,61)
        c.person('v',423,y,351,face=v,wing=.23,expr='smug',tilt=-3+9*v,
                 L=(480+67*u(i,18,32),y+144),gaze=(.2+.77*v,.94-.81*v))
        b=(886,y+100)
        c.person('d',835,y-5,357,face=-1,gaze=(-.8+1.15*arc(scan),.9),nod=-7*arc(u(i,66,75)),L=b)
        rod(c,*b,-28,327)
        # 池底浅色石缝与椅背倒影随上摇退出。
        water=y+338
        c.rect(0,water-19,1280,water,CREAM,'#b59774')
        c.rect(0,water,1280,687,'#8dcac8')
        for j in range(6):
            c.line([(j*260,water),(j*260-235+j*70,650)],'#70aaad',3)
            c.line([(0,water+32+j*j*19),(1280,water+32+j*j*19)],'#75b2b0',2)
        for x in (431,845):
            for a in range(18):
                dy=water+29+9*a
                ofs=x+8*sin(c.f*.22+a*.75)
                c.line([(ofs-50,dy),(ofs+46,dy+4)],(252,219,177,75),6)
        ripples(c,595,water+154,294,t*1.8)
        for j in range(15):
            x=(j*139)%1280
            dy=water+43+(j*41)%384+6*sin(t*6+j)
            c.ellipse(x,dy,26+16*cos(j+t*8),2,'#d6fff4')
    elif n==72:
        pan=u(i,23,45)
        c.bg('hedge',zoom=1.43,cx=.42+.30*pan,cy=.4+.25*pan)
        dx=-681*pan
        swing=u(i,7,23)
        lower=u(i,19,32)
        b=(809+dx+109*swing,274+61*lower-55*arc(swing))
        c.person('v',285+dx,133,745,face=1,expr='smile',gaze=(.98,0),wing=.2)
        c.person('d',748+dx,125+12*lower,757,face=0,expr='smile',gaze=(.3+.64*swing,.2+.5*lower),
                 L=b,R=(665+dx,424))
        beam(c,(918+dx,338),(918+dx,472),9,'#6f6561')
        c.line([(906+dx,323),(913+dx,344,927+dx,344,932+dx,323)],'#593b3b',6)
        tip=rod(c,*b,-68+49*swing+25*lower,464,.16*arc(swing)+.05*sin(i*1.1)*arc(u(i,26,41)))
        c.rect(0,472,1280,552,'#78cacb')
        tx=tip[0]+312*u(i,16,39)
        ty=tip[1]+46+93*u(i,15,39)-155*arc(swing)
        ty=lerp(ty,483+5*sin(i*.81),u(i,28,38))
        c.line(path(tip,((tx+tip[0])/2,ty-48), (tx,ty)),'#ffffeb',1.8)
        c.circle(tx,ty,6,'#3090c7',INK)
        if i>=36:
            ripples(c,tx,484,85,u(i,36,50))
        if i>31:
            for k in range(9):
                x=932+50*cos(k)+12*sin(i*1.11)*arc(u(i,34,47))
                yy=77+25*sin(k)-19*u(i,37,45)
                c.poly([(x-18,yy+1),(x+2,yy-12),(x+21,yy-8),(x+8,yy+4)],
                       ['#4c7844','#5d9044','#6d9844'][k%3])
    elif n==74:
        c.bg('hedge',zoom=2.0,cy=.564)
        a=u(i,5,23)
        fall=u(i,0,44)
        x,b=398+414*a,463+28*a
        chair(c,1080,446,228,load=1)
        c.person('d',1119,-268+67*u(i,0,13),1150,face=-1,R=(x+108,b-375),L=(1299,44),
                 feet=[(1139,451),(973,452)],knees=[(996,173),(888,197)])
        chair(c,x,b,255,load=0)
        # 镜前椅背会挡住掌心，手指翻过木框在前缘受力。
        gx,gy=x+104,b-376
        c.poly([(gx-29,gy-10),(gx+21,gy-24),(gx+24,gy+8),(gx-21,gy+18)],DARK,INK)
        for k in range(4):
            strip(c,[(gx+12,gy-15+11*k),(gx-7,gy-18+11*k),(gx-22,gy-12+11*k)],DARK,9)
        c.person('v',353,-492+213*fall,1140,tilt=-5,wing=.24,
                 feet=[(590,461),(370,462)],knees=[(541,180+98*fall),(343,182+98*fall)])
        if .05<a<.91:
            for j in range(3):
                c.line([(x-338,b-68*j-16),(x-157,b-68*j-11)],'#fff3cd',3)
    elif n==76:
        pan=u(i,19,38)
        c.bg('hedge',zoom=1.81,cx=.54,cy=.40+.16*pan)
        h=742
        b=615-141*pan
        sit=b-188
        chair(c,905,b,217,load=1)
        a=u(i,5,26)
        d=u(i,20,42)
        load=u(i,40,45)
        chair(c,485,b,222,1,load)
        def foot(q,off):
            return (811+off-316*q,b-1-(189-5*load)*q-120*arc(q))
        c.person('d',914+18*a,sit-.41*h+9*a,h,face=-1,tilt=6*a,expr='neutral',gaze=(-.8,.78),
                 knees=[(734-40*a,sit-15-48*a-61*arc(a)),(667-40*d,sit-21-48*d-61*arc(d))],
                 feet=[foot(a,17),foot(d,-36)],L=(994,sit-8),R=(739,sit-63))
    elif n in (75,77):
        quiet=n==77
        ease=1 if quiet else u(i,0,20)
        c.bg('palace',zoom=1.09-.09*ease,cx=.5,cy=.5)
        # 同一条石缝为水平参照，空椅深度比右椅略靠前
        h=550-48*ease
        b=474+26*(1-ease)
        left=302-32*(1-ease)
        right=997+32*(1-ease)
        seat=b-h*.224
        f=1 if quiet else u(i,2,14)
        q=1 if quiet else u(i,23,53)
        tired=u(i,30,49) if quiet else 0
        shadow(c,left,b,100)
        chair(c,right,b,.264*h,load=1)
        chair(c,right-177,b+19,.283*h,1,1 if quiet else 0)
        c.person('d',right,seat-.41*h,h,face=-1,tilt=3 if quiet else 0,
                 gaze=(-.42,.7 if not quiet else .1),L=(right+65,seat-3),R=(right-95,seat-30),
                 knees=[(right-54,seat-30),(right-100,seat-32)] if quiet else [(right+39,seat),(right-62,seat)],
                 feet=[(right-152,seat+12),(right-190,seat+12)] if quiet else [(right+35,b),(right-46,b)])
        lift=-30*(1-f)+13*arc(f)
        cy=seat-.41*h+lift
        wing=.38+.13*sin(i*.66) if quiet else (1-f)*.96+f*(.42+.29*sin(i*.58))
        c.person('v',left,cy,h,face=1,tilt=-4,wing=wing,nod=-9*q,expr='smug' if not quiet or i<33 else 'smile',
                 gaze=((.18+.81*u(i,32,42)) if quiet else .97,.92*(1-q)-.28*q+.55*tired),
                 L=(left+76,seat-52),R=(left-80,seat-26),
                 knees=[(left+36,seat-8),(left-28+103*q,seat-17-22*q)],
                 feet=[(left+41,b-31-8*q),(left-21+163*q,b-42-66*q-37*arc(q)+25*tired)])
        if quiet:
            pulse=.5-.5*cos(4*pi*t)
            for sign in (-1,1):
                points=path((641+sign*19,180),(639+sign*78,107-pulse*73),(644+sign*111,365),32)
                c.line(points,(213,250,255,160),5)
                c.line(points,'#f3ffff',1.6)
                for k in range(4):
                    j=int(((2*t+k/4)%1)*32)
                    c.circle(*points[j],3.5,'#efffff')
                ripples(c,640+sign*119,367,59,t*2)
    elif n==78:
        drop=u(i,49,64)
        c.bg('palace',zoom=1.82,cx=.34,cy=.42+drop*.03)
        vy=168+24*drop+4*sin(9*t)-7*arc(u(i,29,36))
        flap=.5+.44*cos(2*pi*(4*t+4*t*t))
        c.person('v',537,vy,1125,face=1,tilt=-5,wing=flap,nod=-8+10*u(i,23,42),expr='smile',
                 gaze=(.36+.6*u(i,19,35),.02-.21*drop),L=(775,491),R=(399,521),
                 knees=[(723,560),(857,504-39*u(i,23,37)+18*drop)],feet=[(775,740),(1034,653)])
    elif n==79:
        c.bg('palace',zoom=2.1,cx=.68,cy=.53)
        glance=u(i,10,15)-u(i,24,30)
        chair(c,820,1114,474,load=1)
        c.person('d',794,191,1407,face=-1,nod=-4,gaze=(-.79+.54*glance,.15+.7*glance),
                 expr='neutral')
        # 答完只弯下眼睑，不能把笑画在嘴角。
        lift=u(i,46,52)
        if lift>0:
            c.g.save()
            c.g.translate(794,191)
            c.g.rotate(-4)
            c.g.scale(1.407,1.407)
            for eye in (-58,18):
                y=29-5*lift
                c.poly([(eye-13,29),(eye,y-3*lift,eye+16,29),(eye+15,33),(eye-13,33)],'#ffebde')
                c.line([(eye-11,29),(eye,y-3*lift,eye+14,29)],'#b26a67',1.5*lift)
            c.g.restore()
        for x,y in ((340,491),(506,475)):
            c.ellipse(x,y+76,82,89,'#333642',INK,3)
            c.poly([(x-18,y+38),(x,y+13),(x+21,y+38),(x,y+51)],'#afc7cf',INK)

def leaves(c):
    for sign in (1,-1):
        for j in range(7):
            x=648+sign*(578+50*cos(j*1.66))
            y=67*j+42
            d=sign*(145+55*sin(5*j))
            c.poly([(x,y),(x-d*.68,y+24,x-d,y-71),(x-d*.34,y-82,x,y)],
                   ['#346644','#447744','#608749'][j%3],'#365f3c')
            c.line([(x,y),(x-.73*d,y-48)],'#87a361',1.6)


def fin(c,x,y,s=1,sticker=True):
    g=c.g
    g.save()
    g.translate(x,y)
    g.scale(s,s)
    edge='#49516c'
    c.poly([(-105,-120),(-45,-92,0,-69),(61,-99,99,-123),(83,-38,37,36,38,64),
            (40,122,102,206,91,303),(-93,303),(-98,142,-40,122,-39,65),(-42,27,-85,-26,-105,-120)],
           '#b6c8df',edge,2.3)
    c.poly([(-93,-102),(-37,-60,15,-60),(-22,41,17,81),(-3,145,-19,254),(-91,274),
            (-94,139,-33,104,-34,66)],'#859bb9')
    c.poly([(-6,70),(34,66),(66,196,62,279),(7,286)],'#d7deea')
    for j in range(-5,6):
        a,b=j*18,-68-abs(j)*8
        c.line([(a,b),(j*9,1,j*5.6,57)],'#647b96',1.16)
        c.line([(a+2,b+2),(j*9+2,1,j*5.6+2,57)],'#f2f7fa',.68)
    for j in range(3):
        a,b=-64+j*56,-40+j*31
        c.ellipse(a,b,3.1,5.8,(185,225,239,197),'#5685a3',.65)
        c.circle(a-.6,b-2.3,1.5,'#ffffff')
    c.line([(-103,-117),(-52,-90,-3,-68),(54,-95,98,-121)],'#fffde8',2.6)
    if sticker:
        c.rect(-46,-20,46,23,'#ffe590','#a46e3c',1.6)
    g.restore()


def bucket(c,a,fall):
    """局部原点在桶口，整桶绕卫兵掌根转。"""
    g=c.g
    g.save()
    g.translate(579,459)
    g.rotate(a)
    g.translate(-529,-459)
    c.ellipse(626,239,263,103,'#603c35',INK,4)
    c.ellipse(626,239,248,88,'#885238','#ce9769',8)
    c.ellipse(626,265,211,41,'#53989c')
    for x in (522,729):
        fin(c,x,135+54*fall,.88)
    c.poly([(363,236),(364,351,888,383,889,236),(862,442),
            (838,552,422,548,388,442)],'#aa6c43',INK,3)
    for j in range(1,10):
        u1=(j-5)*.20
        h=1-u1*u1
        c.line([(626+259*u1,239+99*h),(626+234*u1,444+78*h)],'#653f35',2.7)
    c.line([(363,236),(375,374,868,373,889,236)],'#dfa371',8)
    for j in (0,1):
        yy=260+j*145
        d=259-17*j
        pts=[(626+k*d/20,yy+(103-j*18)*(1-(k/20)**2)**.6) for k in range(-20,21)]
        strip(c,pts,'#5c5355',24)
        for x,y in pts[3::6]:
            c.circle(x,y,6,'#999098',INK)
            c.circle(x-2,y-2,2,'#f6d595')
    c.line([(370,269),(370,511,885,527,879,265)],'#41363e',11)
    c.rect(563,441,706,478,'#915734',INK,3)
    c.line([(570,448),(694,448)],'#eea060',3)
    g.restore()


def press(c,x,y,s,d=1):
    g=c.g
    g.save()
    g.translate(x,y)
    g.scale(s*d,s)
    c.poly([(699,-180),(193,-92),(113,-96),(44,-77),(0,-14),(4,4,23,-8),
            (71,-35),(139,-24,173,-39),(688,-83)],SKIN,'#87504b',2)
    for j in range(4):
        a=8+22*j
        strip(c,[(a+43,-62-j*5),(a+12,-39-j*5),(a,-4-j*4)],SKIN,16)
        c.circle(a,-4-j*4,7.7,SKIN)
    c.poly([(188,-102),(241,-110),(252,-36),(199,-29)],GLOVE,INK)
    g.restore()


def pinch(c,x,y,s=1,relax=0):
    """纸角 (x,y) 压在食指和拇指指腹之间，腕和其余指节后收。"""
    c.g.save()
    c.g.translate(x,y)
    c.g.scale(s,s)
    line='#94594d'
    # 中指至小指，收在虎口后方
    for j in range(3,0,-1):
        k=27*j
        strip(c,[(161+k,-98),(96+k,-91),(54+k,-43),(43+k,3)],'#e5ab94',36,line)
    c.poly([(917,-155),(368,-134),(210,-170,123,-153),(80,-147,23,-75),
            (-26,-18,-9,3),(0,11,18,-5),(62,-59,104,-86),(169,-79,182,-6),
            (171,15),(90,11,32,-6),(10,-11,-3,4),(247,133),(366,131),(916,209)],SKIN,line,2.2)
    c.poly([(17,-11),(91,-98,116,-111),(171,-98,182,-6),(169,-79,104,-86),(64,-58,17,-11)],'#eeb09a')
    c.line([(105,-86),(109,-103,113,-114)],line,1.4)
    c.line([(49,-39),(47,-51,37,-64)],line,1.5)
    c.g.translate(0,relax)
    c.poly([(329,50),(192,50,91,-1,29,-8),(-7,-12,-21,11,0,33),
            (61,76,112,78),(230,148,365,131)],SKIN)
    c.line([(198,21),(100,9,45,-19,14,-7),(-10,0,-13,22,0,33),
            (61,76,112,78),(230,148,365,131)],line,2)
    c.poly([(3,8),(16,-6,47,3),(54,14,45,34),(12,36,-1,18)],'#ffece3','#c79182',1.2)
    c.poly([(2,34),(100,69,131,68),(188,108,290,125),(206,128,111,78)],'#edae98')
    c.line([(89,43),(84,56,87,66)],line,1.15)
    c.poly([(330,-133),(386,-154),(410,152),(352,148)],GLOVE,INK)
    c.g.restore()


def paper(c,x,y,s,p,shake=0):
    """折线推进到纸签中点即止，剩下半张始终贴在尾鳍。"""
    c.g.save()
    c.g.translate(x,y)
    c.g.scale(s,s)
    fold=46-46*p
    corner=(46-23*p+shake,-20-43*p+shake)
    c.poly([(-46,-20),(fold-7*p,-20),(fold+8*p,23),(-46,23)],'#ffea92','#99663e',.85)
    c.poly([(fold-7*p,-20),(51-13*p,-16-24*p),(46+2*p,11),(fold+8*p,23)],(71,49,45,79))
    c.poly([(fold-7*p,-20),corner,(48+shake,13-31*p),(fold+8*p,23)],'#ffc966','#935d34',.79)
    c.line([(fold-7*p,-20),corner,(48+shake,13-31*p)],'#fff8df',1.26)
    if p>.36:
        for j in range(8):
            r=j/8
            a=lerp(fold+8*p,48+shake,r)
            b=lerp(23,13-31*p,r)
            c.line([(a,b),(a+1,b+2+sin(j))],'#fff8de',.84)
    c.g.restore()
    return x+s*corner[0],y+s*corner[1]


def ending(c,n,t):
    i=c.i
    if n==73:
        c.bg('hedge',zoom=2.42,cx=.39,cy=.25)
        lean=u(i,1,16)-.82*u(i,19,35)
        angle=10*lean
        shadow(c,619,501,365)
        bucket(c,angle,u(i,19,34))
        hand(c,571,440,1.57,SKIN)

        def rim(x,y):
            a=radians(angle)
            return 579+cos(a)*(x-529)-sin(a)*(y-459),459+sin(a)*(x-529)+cos(a)*(y-459)
        for j,(x,y) in enumerate(((828,289),(626,344))):
            x,y=rim(x,y)
            reach=1-u(i,7+3*j,16+3*j)
            c.g.save()
            c.g.translate(x+562*reach,y-112*reach)
            c.g.rotate(-23 if not j else 18)
            press(c,0,0,.96 if not j else 1.04)
            c.g.restore()
        leaves(c)
    elif n==80:
        a=u(i,0,20)
        c.bg('hedge',zoom=2.8+.08*a,cx=.53+.008*a,cy=.24)
        # 保持后面的另一张价签可见
        c.ellipse(470,471,645,181,'#77503c',INK,5)
        fin(c,179,252,1.67)
        hand(c,101,471,1.45,SKIN)
        c.poly([(-11,350),(50,369),(45,538),(-11,540)],'#2b334a',INK)
        fin(c,609,284,2.05,False)
        p=.12*u(i,13,22)-.11*u(i,24,31)+.13*u(i,33,43)
        x,y=paper(c,609,284,2.05,p)
        grip=u(i,9,21)
        pinch(c,x+345*(1-grip)-10*arc(u(i,24,34)),y+111*(1-grip),1.06,21*arc(u(i,23,39)))
        c.line([(-22,448),(280,579,992,584,1320,400)],'#a16344',45)
        c.line([(-22,426),(280,557,992,562,1320,378)],'#edb57d',6)
        press(c,935,493,1)

    else:
        p=.14+.86*u(i,3,32) if n==81 else 1
        c.bg('hedge',zoom=3.6,cx=.33+.014*p,cy=.24)
        if n==82 and i>=71:
            c.rect(0,0,1280,540,'#000000')
            return
        jolt=0
        if n==82:
            # 画外喊声的起点为 F3779，腕先一颤，余振两次后刹住
            jolt=-3.8*arc(u(i,14,18))+2.15*arc(u(i,18,22))-1.18*arc(u(i,22,27))
        x,y=539-32*p,306+25*p
        fin(c,x,y,4.18,False)
        a,b=paper(c,x,y,4.18,p,jolt)
        pinch(c,a,b,1.59)
        c.ellipse(x-174,y+115,8,13,'#b3e4f5','#6588a1')
        c.circle(x-177,y+111,3,'#ffffff')


def draw(c,n,t):
    if 63<=n<=70:
        dusk(c,n,t)
    elif n in (73,80,81,82):
        ending(c,n,t)
    elif 71<=n<=79:
        garden(c,n,t)
    else:
        raise ValueError(n)
