"""EP001 S08–31. Blocking on the 1280×540 safe frame. The stage owns speech and eye blinks."""
from math import pi, sin, cos, radians, exp

WOOD, RIM, CREAM = '#e4a15f', '#755049', '#fff6df'
INK, WHITE, BLACK, GOLD, BLUE = '#47405b', '#fffaf1', '#363449', '#f3b335', '#235fe4'
RED, SILK = '#ce3941', '#fff9f0'
SHADOW = (61, 45, 71, 52)


def focal_plane(c,softness):
    """Optional rack focus. Restore immediately after drawing the current depth plane."""
    if softness<.15:
        c.g.save()
        return
    import skia
    paint=skia.Paint()
    paint.setImageFilter(skia.ImageFilters.Blur(softness,softness))
    c.g.saveLayer(None,paint)


def e(t, a=0, b=1):
    t = max(0, min(1, (t - a) / (b - a)))
    return t * t * (3 - 2*t)


def hump(t, a, b):
    return sin(pi * e(t, a, b))


def bar(c, p, q, w, fill=WOOD, outline=RIM):
    c.line([p, q], outline, w+3)
    c.line([p, q], fill, w)


def chair(c, x, y, w, load=0, blow=0):
    """X legs pivot about the middle. Empty linen rises before the chair slides."""
    seat = y - w*(.76-.044*load)
    top = seat - .82*w
    c.ellipse(x+.09*w, y, .67*w, .066*w, SHADOW)
    c.poly([(x-.45*w, top), (x, top+.042*w), (x+.44*w, top),
            (x+.4*w, seat), (x-.39*w, seat)], '#f5ddbe', RIM)
    for sign in (-1, 1):
        bar(c,(x+sign*.45*w,top-.025*w),(x+sign*.38*w,seat),.047*w)
        bar(c,(x+sign*.38*w,seat),(x-sign*.32*w,y-.06*w),.05*w,'#be7b48')
        bar(c,(x+sign*.49*w,seat),(x-sign*.45*w,y),.06*w)
    c.circle(x, (y+seat)*.5,.038*w, GOLD,RIM)
    c.poly([(x-.41*w,seat-.06*w),(x,seat-w*(.05+.18*blow)),(x+.41*w,seat-.06*w),
            (x+.52*w,seat+.04*w),(x,seat+w*(.064+.06*load-.15*blow)),
            (x-.52*w,seat+.04*w)], CREAM,RIM)
    for side in (-1,1):
        c.circle(x+side*.48*w,seat+.02*w,.036*w,WOOD,RIM)


def table(c,x,y,w):
    for d in (-.39,.39):
        bar(c,(x+w*d,y),(x+w*d,y+.45*w),.055*w)
    c.poly([(x-.5*w,y),(x-.43*w,y-.1*w),(x+.43*w,y-.1*w),(x+.5*w,y)],'#ffd19a',RIM)
    c.rect(x-.5*w,y,x+.5*w,y+.05*w,WOOD,RIM)
    c.line([(x-.47*w,y-.044*w),(x+.47*w,y-.044*w)],'#c68853',2)


def cup(c,x,y,r,wave=0):
    """x,y is the lip, with the black glove on the outside of the handle."""
    c.ellipse(x+r,y+.36*r,.49*r,.38*r,None,RIM,max(4,.19*r))
    c.ellipse(x+r,y+.36*r,.49*r,.38*r,None,CREAM,max(2,.12*r))
    c.ellipse(x,y+1.15*r,.50*r,.12*r,CREAM,RIM)
    c.poly([(x-r,y),(x+r,y),(x+.86*r,y+.67*r),(x+.45*r,y+1.08*r),
            (x,y+1.16*r),(x-.45*r,y+1.08*r),(x-.86*r,y+.67*r)],CREAM,RIM)
    c.poly([(x+.89*r,y+.26*r),(x+.78*r,y+.65*r),(x+.37*r,y+1.03*r),
            (x-.2*r,y+1.1*r),(x+.45*r,y+.8*r)],'#eac9b0')
    c.ellipse(x,y,r,r*.265,WHITE,'#2c8990',max(2,.05*r))
    c.poly([(x+r*.87*cos(i*pi/14),y+r*(.065+.137*sin(i*pi/14)+.13*wave*cos(i*pi/14)))
            for i in range(28)], '#bb612e')
    c.line([(x-.44*r,y+r*(.015-.06*wave)),(x-.19*r,y-r*.012)],'#ffcb7c',max(1,r*.045))


def breeze(c,x,y,w,a):
    for j in range(3):
        c.line([(x+w*k/12,y+j*w*.065+w*.038*sin(k*.45+a+j)) for k in range(13)],
               (250,255,255,202),max(2,w*.012-j))


def reel(c,x,y,r,a):
    for rr,fill in [(147,INK),(141,'#c8e2f4'),(127,'#69889f'),(111,WHITE),(102,'#90afc7'),(51,INK)]:
        c.circle(x,y,r*rr/147,fill)
    for j in range(9):
        b=a+j*2*pi/9
        c.circle(x+r*.544*cos(b),y+r*.544*sin(b),r*.116,INK)
    c.circle(x,y,r*.252,'#bde6ee')
    c.line([(x,y),(x+r*.864*cos(a),y+r*.864*sin(a))],INK,r*.109)
    c.circle(x+r*.864*cos(a),y+r*.864*sin(a),r*.143,'#406b76',INK,r*.041)


def rod(c,x,y,X,Y,r,knot,turn):
    bar(c,(x,y),(X,Y),max(2,r*.31),'#393c68',INK)
    bar(c,(x-(X-x)*.105,y-(Y-y)*.105),(x,y),r*.76,'#edbc87',RIM)
    for j in (.1,.48,.78,1):
        c.circle(x+(X-x)*j, y+(Y-y)*j, r*.22, GOLD,RIM,1)
    c.circle(x-(X-x)*.105,y-(Y-y)*.105,r*.32,knot,INK)
    reel(c,x,y+r*1.18,r,turn)


def mesh(c,x,y,r,d):
    """Landing net hinged at the belt; positive angle from straight down."""
    u,v=sin(d),cos(d)
    X,Y=x+2.9*r*u,y+2.9*r*v
    bar(c,(x,y),(X-r*u,Y-r*v),r*.24,'#ab6c41')
    for k in (0,1.9):
        c.circle(x+k*r*u,y+k*r*v,.19*r,GOLD,RIM)
    c.circle(X,Y,r,(205,231,255,105),'#76657b',max(3,r*.09))
    for z in (-.75,-.5,-.25,0,.25,.5,.75):
        a=(1-z*z)**.5
        for s in (-1,1):
            c.line([(X+r*(z-a)*.707,Y+s*r*(z+a)*.707),(X+r*(z+a)*.707,Y+s*r*(z-a)*.707)],'#afaac7',1)


def water(c,t,late=False):
    c.bg('lake' if late else 'pier', 4 if late else 8,.57,.965)
    tint = (85,126,156,198) if late else (83,181,205,229)
    c.rect(0,0,1280,540,tint)
    for j in range(44):
        x=(43+223*j)%1360-65+18*sin(t*2+j)
        y=(53*j)%538+3*sin(t*3+j)
        col=(255,226,173,142) if late and x<550 else (225,253,255,101)
        c.line([(x,y),(x+23,y-3),(x+72+j%5*12,y)],col,1+j%3)


def float_tip(c,x,y,h=1):
    c.line([(x,y-63*h),(x,y+8*h)],INK,4*h)
    c.ellipse(x,y-18*h,13*h,32*h,WHITE,INK)
    c.poly([(x-h*12,y-19*h),(x-10*h,y-38*h),(x,y-53*h),(x+10*h,y-38*h),
            (x+12*h,y-19*h)], '#f14d42')
    c.circle(x,y-55*h,4*h,GOLD)
    c.ellipse(x,y+4*h,19*h,5*h,'#8cd3de')
    c.ellipse(x,y+3*h,30*h,6*h,None,(245,255,255,182),2)


def cast(c,t):
    # First spindle stays at x=853 until the pull-out reveals the pier.
    pull=e(t,0,.64)
    z=1+13.7*(1-pull)**2
    c.bg('pier',z,.459-.058*pull,.48)
    def P(x,y):
        return 853-185*pull+z*(x-668),270-51*pull+z*(y-219)
    for j in (0,1):
        x=380+272*j
        chair(c,*P(x,364),99*z)
        a=e(t,.31-j*.12,.82-j*.12)
        swing=pi*(-.78+.91*a) if j else pi*(-.76-.40*a)
        X,Y=x+16+23*sin(pi*a),207+14*a-52*sin(pi*a)
        h=283+7*j
        c.person('d' if j else 'v',*P(x+10*sin(pi*a),364-h*.88),h*z,face=0,
                 L=P(X,Y), R=P(x-32,228),tilt=4*sin(pi*a),gaze=(.15,.5),net='' if j else 'R')
        tip=(X+236*cos(swing),Y+236*sin(swing))
        knot=BLUE if j else GOLD
        rod(c,*P(X,Y),*P(*tip),10*z,knot,a*11)
        a2=e(t,.40-j*.11,1.08-j*.1)
        kx=tip[0]+(43 if j else -10)*a2
        ky=tip[1]+48+(106+31*j)*a2
        c.line([P(*tip),P(kx+23*sin(pi*a2),ky-31),P(kx,ky)],'#fcfbf2',2)
        c.circle(*P(kx,ky),5*z,knot,INK)
    table(c,*P(822,284),134*z)
    cup(c,*P(844,261),11*z)


def splash(c,t):
    water(c,t)
    for i in (0,1):
        x=425+i*416
        a=e(t,0,.49-i*.29)
        q=e(t,.49-i*.29,1)
        y=282-(1-a)*(180-115*i)
        c.line([(x-135,-15),(x,y)],'#e0ffff',2)
        if a<1:
            c.circle(x,y,9,BLUE if i else GOLD,INK)
            c.line([(x,y+7),(x,y+33),(x+5,y+38),(x+13,y+34),(x+14,y+28)],INK,3)
        else:
            for off in (0,32):
                r=14+q*(241+17*i)-off
                if r>0: c.ellipse(x,y,r,.51*r,None,(244,255,255,185),3)
            for j in range(6):
                b=hump(q,0,.62)
                if b>.02:
                    c.ellipse(x+(j-2.5)*b*34,y-b*(35+22*(j%3)),4*b,8*b,WHITE)
        if a>.7:
            float_tip(c,x,y-55*(1-a)+7*sin(3*pi*q)*(1-q))


def settle(c,t):
    c.bg('pier',1.55,.318,.49)
    u=e(t,.24,.79)
    v=e(t,.71,1)
    for j,x in enumerate((405,826)):
        a=v*.43 if j else u
        chair(c,x,625,188,a)
        y=67+124*a
        drop=e(t,.43-.43*j,.74-.56*j)
        hand=(x+44,311+30*drop)
        X,Y=977-52*v,332-155*v
        lift=e(t,.29,.76)
        turn=e(c.f,338,358)
        look=e(c.f,332,341)-e(c.f,369,375)
        L=(hand[0]+(X+35-hand[0])*lift,hand[1]+(Y+10-hand[1])*lift) if j else hand
        c.person('d' if j else 'v',x,y,645,face=-turn if j else e(t,.52,.87),
                 gaze=(.27-1.18*look,.82-.69*look+.24*u*look) if j else (.7*u,.74-u),
                 L=L,R=(x-85,328+a*99),expr='neutral' if j else 'smile',
                 knees=[(x+69,475),(x-60,468)],feet=[(x+80,625),(x-73,625)],net='' if j else 'R')
        rod(c,*hand,x+(-145 if not j else 104),425+150*drop,17,BLUE if j else GOLD,drop*2)
    table(c,1024,400,340)
    c.ellipse(977,373,61,11,CREAM,'#388582')
    cup(c,X,Y,32)


def little_finger(c,t):
    c.bg('pier',2,.316,.43)
    focus=e(t,.18,.52)
    focal_plane(c,focus*2.7)
    chair(c,1020,692,335,0,e(t,.81,1))
    c.person('v',282,107,1120,face=1,gaze=(1,-.7),expr='smug',R=(391,465),nod=3*sin(pi*t))
    c.person('d',962,-15,1020,face=-1,gaze=(-.25,.95),L=(1017,168),nod=6*e(t,.03,.47))
    cup(c,955,144,56)
    c.g.restore()
    table(c,606,337,951)
    # Under the table, draw the separate finger links around the metacarpal.
    a=e(t,.46,.88)
    focal_plane(c,3.2*(1-focus))
    bar(c,(200,551),(400,458),80,'#b5e6e0',INK)
    c.poly([(334,440),(366,415),(422,423),(431,503),(402,528),(377,507)],'#e8fafa',INK,3)
    bar(c,(398,421),(424,504),10,GOLD,INK)
    c.poly([(404,429),(459,401,476,395,505,398),(569,408),(593,437),
            (561,496),(503,509),(424,490)],WHITE,INK,3)
    for i in range(3):
        bar(c,(510+i*4,413+24*i),(583-i*4,420+23*i),22,WHITE,INK)
        c.circle(583-i*4,420+23*i,11,WHITE,INK,2)
    c.line([(422,489),(515,503),(548,480)],'#c2c4d8',6)
    tip=(586+28*a,490-20*a)
    k=(tip[0]+48*cos(1.3*a),tip[1]-48*sin(1.3*a))
    last=(k[0]+36*cos(2.21*a),k[1]-36*sin(2.21*a))
    line=[(517,487),(tip[0],tip[1],k[0],k[1]),last]
    c.line(line,INK,27)
    c.line(line,WHITE,22)
    c.g.restore()
    if t>.66: breeze(c,682,412,454*e(t,.66,.99),t*6)


def legs(c,t):
    c.bg('pier',2.3,.34,.65)
    c.rect(0,206,1280,540,'#eab075')
    for y in (227,283,354,450,532): c.line([(0,y),(1280,y)],'#af734f',3)
    a=e(t,.08,.84)
    chair(c,276,451,351,1)
    chair(c,796+595*a,451,351,0,hump(t,0,.73))
    for x in (189,337,733,889):
        dark=x>500
        toe=x-(38 if dark else 0)
        knee=x-77*e(t,.32,.99) if dark else x
        c.ellipse(x,465,79,15,SHADOW)
        bar(c,(x-15,-35),(knee,123),78,CREAM,INK)
        bar(c,(knee,123),(x,410),61,'#fcfaf4' if dark else '#beebdf',INK)
        c.circle(knee,123,38,WHITE if dark else '#beebdf')
        if dark:
            c.poly([(x-40,391),(x+31,369),(x+36,459),(x+18,459),(x+10,424),(toe-4,461),(toe-65,461),(toe-68,444)],BLACK,INK)
        else:
            c.ellipse(x+10,431,52,32,CREAM,RIM)
            bar(c,(x-33,408),(x+31,400),11,GOLD)
    if .05<t<.94: breeze(c,643+379*a,192,540,10*t)


def lap(c,t):
    c.bg('pier',1.74,.305,.5)
    fall=e(t,.02,.62)
    bounce=hump(t,.55,.85)
    chair(c,438,671,228,1+.65*bounce)
    # One supporting chair. Danika plants her right foot before the side sit.
    y=152+14*bounce
    c.person('v',410,y,695,face=1,gaze=(.9,-.35),expr='smug' if t<.47 else 'shock',
             tilt=-4*fall,R=(301,431+13*bounce),L=(641,417),
             knees=[(552,481+17*bounce),(428,487+16*bounce)],feet=[(565,672),(437,672)])
    mesh(c,349,407+14*bounce,30,1.42)
    x=877-309*fall
    y=43+78*fall+16*bounce
    cx=x+125+27*fall
    cy=y+122-20*fall
    c.person('d',x,y,695,face=.69*fall,gaze=(.76-1.5*e(t,.63,.95),.7),tilt=-8+13*fall,
             L=(cx+40,cy+12),R=(x-96,y+265),nod=-5*fall,
             knees=[(x+98+104*fall,448+8*bounce),(x-43+167*fall,437+10*bounce)],
             feet=[(924,658),(770,659)])
    # Her draped overskirt follows the thighs, with the knees side by side at the right.
    if fall>.035:
        u=(x-64+98*fall,y+278)
        X=x+89+101*fall
        c.poly([(u[0]-67,u[1]),(x+40,u[1]-22),(X,423,X+15,455),
                (X-5,472),(x-44,463),(u[0]-77,u[1]+38)],'#474158',INK)
        for j in range(4):
            a=u[0]-54+j*29
            c.poly([(a,u[1]+7),(a+21,u[1]+8),(X-89+27*j,456),
                    (X-108+27*j,454)],'#51c3c1','#73526b',1)
    cup(c,cx,cy,38,hump(t,.42,.64)-hump(t,.64,.9)*.48)


def trade(c,t,n):
    # Nod to the net, free the clasp, pass behind the belt, reveal the other side.
    down=e(t,.42,.96) if n==14 else 1-e(t,.36,.94)
    c.bg('pier',2.1,.31,.485+.13*down)
    look=e(t,.21,.72) if n==14 else 1-e(t,.39,.71)
    shift=0 if n==14 else e(t,.1,.64)
    lean=0 if n==14 else e(t,.54,.9)
    rise=e(t,.06,.47) if n==14 else 1-e(t,.38,.75)
    offset=180-230*down
    h=975
    bx=405+69*lean
    ax=696
    ay=offset-56-39*rise
    cup_up=0 if n==14 else e(t,.52,1)
    cx=ax+151-167*cup_up
    cy=ay+190-128*cup_up
    # The grip travels behind the spine. Mesh and left glove are occluded during the exchange.
    netx=321-107*hump(shift,0,.54)+217*shift
    nety=offset+365-55*sin(shift*pi)
    if shift>.23:
        mesh(c,netx,nety,46,1.41-1.31*shift)
    meet=e(t,.65,1) if n==14 else 1
    c.person('v',bx,offset, h,face=1,tilt=10*lean,nod=8*look-6*lean,
             expr='shock' if n==14 else 'angry',gaze=(.82-1.45*look,-.32+1.23*look),
             L=(547-140*hump(shift,.28,.97),offset+366-39*shift),
             R=(258+(netx-258)*meet*(1-e(shift,.52,.88)),nety+57*(1-meet)))
    point=e(t,.1,.49) if n==14 else 1-e(t,.01,.42)
    finger=(ax-110-126*point,ay+321+88*point+10*sin(t*24)*point)
    c.person('d',ax,ay,h,face=-1,tilt=7*rise,nod=-4*look,gaze=(-.54,.2+.64*look),
             L=(cx+53,cy+18),R=finger)
    if shift<=.23:
        mesh(c,netx,nety,46,1.41-1.31*shift)
    if point>.34:
        bar(c,finger,(finger[0]-20,finger[1]+44),14,BLACK,INK)
    if shift>.82:
        c.circle(529,offset+355,11,GOLD,RIM)
    cup(c,cx,cy,48)


def swallow(c,t):
    c.bg('pier',2.55,.329,.39)
    leave=e(t,.17,.48)
    wait=hump(t,.34,.53)
    brow=e(t,.46,.92)
    c.person('v',380,218-22*brow,1550,face=1,tilt=10,gaze=(1,.41-.6*leave),
             nod=7-11*brow,expr='smile' if t<.55 else 'shock')
    x,y=865+109*leave,267+173*leave
    c.person('d',865,165,1610,face=-1,gaze=(-.41-.28*leave,.64-.75*leave),
             nod=4*hump(t,.01,.4),expr='closed' if .14<t<.29 else 'neutral',
             L=(x+75,y+23))
    if wait>.01:
        c.line([(832,357-13*wait),(846,359-13*wait),(858,356-13*wait)],'#c47c73',3)
    cup(c,x,y,74,.3*hump(t,.1,.35))


def protest(c,t):
    c.bg('pier',3,.274,.417)
    jut=e(t,.01,.31)-1.34*e(t,.65,.92)+.28*e(t,.91,1)
    c.person('v',571+79*jut,240+28*jut,1955,face=1,tilt=6+6*jut,nod=7*jut,
             expr='shock' if c.i<2 else 'angry',gaze=(1,-.1))
    c.person('d',1408,126,1800,face=-1,gaze=(-.57,.2),nod=-2*e(t,.51,.9))


def return_seat(c,t):
    c.bg('pier',1.09,.315,.49)
    lift=hump(t,.01,.79)
    slide=e(t,.13,.74)
    chair(c,416,404,127,1)
    chair(c,1077-281*e(t,.03,.75),404,127,e(t,.65,.81))
    c.person('v',384,133,397,face=1-2*e(c.f,708,721),expr='angry' if c.f<706 else 'shock',
             gaze=(.87-1.8*e(c.f,705,708),-.15),nod=-7*e(t,.76,.91),
             knees=[(489,302),(383,307)],feet=[(499,409),(403,409)],net='L')
    x=499+298*slide
    y=111+21*slide-62*lift+8*hump(t,.7,.91)
    c.person('d',x,y,400,face=.51-.65*e(t,.41,.88),gaze=(.75,.69),L=(x+105,y+78),
             R=(x-74,y+130),knees=[(x+80,299-20*lift),(x-33+68*(1-slide),299-22*lift)],
             feet=[(663+189*e(t,.04,.56),408-36*hump(t,.05,.53)),(585+164*e(t,.28,.72),409-34*hump(t,.29,.72))])
    cup(c,x+82,y+69,20)
    if t>.51:
        k=hump(t,.51,1)
        c.poly([(-30,375),(40+120*k,315-88*k),(104+89*k,245-85*k),(74,271-54*k),
                (0,264),(-40,315)],'#fffaf6','#9d899c')


def fox(c,x,y,z,phase):
    def P(u,v): return x+u*z,y+v*z
    def curve(points,fill): c.poly([P(a,b) for a,b in points],fill,'#876b86',2)
    cream='#fff8f7'
    tail=19*sin(2*pi*phase)
    curve([(155,23),(236,-20),(291,-16+tail),(359,-75+tail),(394,-62+tail),
           (358,-61+tail),(377,-49+tail),(335,1+tail),(307,4+tail),(323,11+tail),
           (255,27+tail),(203,16),(171,38)],cream)
    for i in range(4):
        u=(55,68,148,163)[i]
        k=(-1 if i<2 else 1)*cos(phase*2*pi+(i%2)*1.2)
        c.line([P(u,35),P(u+18*k,59),P(u+54*k,77-22*abs(k)),P(u+54*k-15,77-22*abs(k))],'#816883',13*z)
        c.line([P(u,35),P(u+18*k,59),P(u+54*k,77-22*abs(k)),P(u+54*k-15,77-22*abs(k))],cream if i%2 else '#decddd',10*z)
    curve([(9,17),(17,-16),(27,-6),(44,-23),(46,1),(89,4),(127,-9),(164,-7),
           (189,12),(186,41),(167,53),(143,46),(120,31),(84,49),(78,58),(54,49),
           (47,56),(35,44),(8,43),(-15,34)],cream)
    c.poly([P(12,32),P(39,36),P(43,43),P(15,40)],'#e1cfdc')
    c.circle(*P(-12,34),3.7*z,INK)
    c.ellipse(*P(18,21),4.2*z,3*z,'#cf883b',INK)
    c.poly([P(32,-3),P(43,-17),P(40,2)],'#bb97aa')


def chase(c,t):
    c.bg('pier',1.22,.305-.095*e(t,.16,.74),.50)
    u=e(t,.15,.85)
    chair(c,792+130*u,403,116,1-e(t,0,.32))
    c.person('v',800-1022*u,155-139*u+13*sin(4*pi*t),352,face=-1,
             gaze=(-1,.32),expr='smile',tilt=-15-28*u,wing=.32+.66*abs(sin(pi*t*3)),
             L=(866-916*u,255-41*u),R=(725-1070*u,251-140*u),
             knees=[(854-841*u,314-94*u),(766-859*u,310-148*u)],
             feet=[(892-832*u,408-131*u),(764-828*u,408-182*u)],net='L')
    fox(c,261-1074*e(t,0,.87),365-42*abs(sin(pi*2*t)),1.57+1.6*t,t*1.9)
    # A near tuft follows the tail as it crosses the lens; the next cut picks up its curl.
    p=e(t,.73,1)
    if p>0:
        c.poly([(-25,617),(-25,572-827*p),(302,581-765*p,443,580-999*p),
                (487,580-809*p,670,617-839*p),(1442,624-655*p),(1465,733)],'#fff9f4')
        for j in range(5):
            c.line([(140+j*221,716-572*p),(372+j*221,625-457*p,501+j*221,578-527*p)],'#e7d9d7',5)


def checked(c,x0,x1,y,h,sag,cols=9,rows=3,bias=0):
    """Curved woven checks share vertices across folds. sag controls the broad sling."""
    def point(i,j):
        u=i/cols
        v=j/rows
        return x0+u*(x1-x0)+bias*v, y+v*h+sag*(.62+.38*v)*sin(pi*u)
    for j in range(rows):
        for i in range(cols):
            pts=[point(i,j),point(i+1,j),point(i+1,j+1),point(i,j+1)]
            fill=RED if (i+j)%2==0 else CREAM
            c.poly(pts,fill,fill,1.25)
    c.line([point(i,rows) for i in range(cols+1)],'#903746',4)
    c.line([point(i,0) for i in range(cols+1)],'#873545',3)
    for i in range(0,cols+1,2):
        u,v=point(i,rows)
        c.circle(u,v,10,GOLD,RIM,2)
        c.circle(u,v,5,INK)


def ladder(c,x,y,w):
    for dx in (-.51,.51):
        bar(c,(x+dx*w,y),(x+.73*dx*w,y-1.22*w),w*.071)
    for d in (.32,.62,.92,1.22):
        bar(c,(x-(.51-.11*d)*w,y-d*w),(x+(.51-.11*d)*w,y-d*w),w*.103,'#f8c88d')


def silk(c,x,y,length,arc,split=0):
    """Strands bend about the same ferrule. Split curls cross between both gloves."""
    c.circle(x,y,14,CREAM,RIM)
    for j in range(-5,6):
        dx=2*j
        side=-1 if j<0 else 1
        pts=[(x+dx*.68,y+6)]
        for i in range(1,13):
            a=i/12
            pts.append((x+dx*(1+.87*a)+length*(arc*a*a*.55+side*split*a*(1.8-2.2*a)),
                       y+length*a*(1-arc*a*a*.62)))
        c.line(pts,'#af888d',6)
        c.line(pts,SILK if j%3 else '#edd5cf',4)
    c.ellipse(x,y+13,12,5,'#fae1d5',RIM,1)
    return pts[-1]


def cord(c,x,y,tox,toy):
    c.circle(x,y,13,GOLD,RIM)
    c.circle(x,y,8,INK)
    c.line([(x,y),((x+tox)*.5-14,(y+toy)*.5,tox,toy),(tox+5,toy+46)],'#8c2934',9)
    c.line([(x+2,y),((x+tox)*.5-12,(y+toy)*.5,tox+2,toy),(tox+7,toy+46)],'#f04446',5)
    c.circle(tox+6,toy+36,8,RED,RIM)
    c.poly([(tox+1,toy+39),(tox-2,toy+56),(tox+16,toy+56),(tox+11,toy+39)],RED,RIM)


def pie(c,x,y,r):
    c.poly([(x-r,y+r*.43),(x-r*.32,y-.53*r),(x+.19*r,y-.75*r),
            (x+.95*r,y+.41*r),(x+.33*r,y+.22*r),(x+.35*r,y+.49*r)],
           '#f4a637','#a95926')
    c.line([(x-.82*r,y+.32*r),(x-.21*r,y+.12*r),(x+.31*r,y+.39*r)],'#ffd976',4)
    c.line([(x-.6*r,y),(x-.12*r,y-.43*r),(x+.36*r,y-.19*r)],'#fbe198',3)


def blow(c,t):
    # Camera retreats around the white knot on the left third, stopping on the third puff.
    pull=.91*e(t,0,.265)+.09*e(t,.29,.87)
    z=1+2.5*(1-pull)
    c.bg('cafe',1.42*z,.678,.41)
    f=c.f
    # Three releases: short, shorter and long. Fingers leave before each impulse.
    bend=(.82*(1-e(f,762,778))+.74*(e(f,783,792)-e(f,798,805))+
          .85*(e(f,808,814)-e(f,818,829))+1.13*e(f,836,850))
    finger=(e(f,759,778)-e(f,788,798)+e(f,798,805)-e(f,809,817)+e(f,818,831))
    release=e(f,778,785)-e(f,791,798)+e(f,805,809)-e(f,811,817)+e(f,831,836)
    pulse=hump(f,783,794)+hump(f,808,816)+hump(f,835,854)
    c.g.save()
    c.g.translate(427,218)
    c.g.scale(z,z)
    c.g.translate(-452+22*pull,-122-51*pull)
    # The post stays behind the actors, the cord and the silk are independent.
    c.rect(240,-170,279,585,'#eaa663',RIM)
    checked(c,265,1412,-99,127,18,14,2)
    ladder(c,636,539,185)
    cord(c,336,43,340,276)
    c.person('v',340,318-14*pulse,357,face=1,tilt=6,nod=-15+5*finger,
             gaze=(.66,-.78+.21*finger),expr='smug' if f>=848 else 'neutral',
             L=(426,383),R=(380,384))
    pie(c,404,379,24)
    # Follow the bent strand itself until the hand clears its tip.
    touch=.36+.62*finger
    X=442+91*bend*touch*touch+67*release
    Y=52+166*touch*(1-.62*bend*touch*touch)-17*release
    c.person('d',585,81,385,face=-1,gaze=(-.91,.17+.48*finger-.4*bend),
             nod=-7+5*bend,R=(X,Y),L=(682,210),
             expr='closed' if 843<=f<845 else 'neutral',
             knees=[(651,257),(587,252)],feet=[(668,313),(598,313)])
    silk(c,432,52,166,bend)
    if release<.83:
        bar(c,(X,Y),(X-9,Y+9),7,BLACK,INK)
    if pulse>.1:
        c.line([(377,317-10*pulse),(414,283,430+26*pulse,225)],(250,255,255,158),3)
        c.line([(383,322-10*pulse),(438,288,445+28*pulse,224)],(250,255,255,123),2)
    c.g.restore()


def last_bite(c,t):
    c.bg('cafe',2.02,.65,.332)
    eat=e(t,.04,.39)
    release=e(t,.42,.85)
    see=e(c.f,876,882)
    x=485-116*eat
    y=421-105*eat+145*release
    cord(c,664,-40,695,315)
    silk(c,546,-58,207,.73)
    focal_plane(c,2.5*e(t,.25,.59))
    c.person('v',350,258,974,face=1,expr='closed' if .36<t<.52 else 'neutral',
             L=(x+27,y+13),R=(x-35,y+10),nod=4*hump(t,.19,.58)-9*see,
             gaze=(.32+.44*see,.9-1.82*see))
    if eat<.99: pie(c,x,y,46*(1-.62*eat))
    if .2<t<.76:
        for j in (0,1,2):
            c.circle(x+27-13*j,358+153*e(t,.28+j*.054,.83),4-j,'#efaa51')
    c.g.restore()
    focal_plane(c,2.6*(1-e(t,.25,.59)))
    c.person('d',918,115,1020,face=-1,gaze=(-.78+.39*see,.46+.39*see),
             R=(755,334),nod=-5)
    c.g.restore()


def reach(c,t):
    a=e(t,.06,.75)
    tie=e(t,.66,.98)
    c.bg('cafe',1.63,.624,.53-.18*a)
    y=-34+141*a
    checked(c,210,1330,y-129,109,7,12,2)
    ladder(c,958,y+746,177)
    cord(c,689,y-12,818,y+182)
    silk(c,467,y,152,.74*(1-a),tie)
    c.person('d',937,y+81,517,face=-1,gaze=(-.86,.04),R=(858-40*tie,y+182),
             L=(1040,y+240))
    x=425-42*a
    hy=383-184*a
    c.person('v',x,hy,451,face=1,tilt=-6*a,nod=-12+17*a,wing=.45+.53*abs(sin(pi*t*3.6)),
             gaze=(.47,-.94+1.6*a),expr='smile',net='L',
             L=(x+96+11*tie,hy+75-8*tie),R=(x-44+125*a,hy+116-61*a),
             knees=[(x+100,hy+265-53*a),(x+4,hy+264-38*a)],
             feet=[(x+36,hy+394-107*a),(x-46,hy+394-76*a)])
    if a>.63: silk(c,467,y,152,.74*(1-a),tie)


def flip(c,t):
    c.bg('cafe',1.44,.658,.45)
    yank=e(t,.04,.33)
    scoop=e(t,.24,.55)
    rotate=e(t,.32,.82)
    impact=hump(t,.64,.87)
    ladder(c,1000,546,165)
    checked(c,177,1351,-93,115,9,15,2)
    cord(c,805,25,870,118+145*yank)
    c.person('d',986,78,346,face=-1,gaze=(-.97,.43),tilt=6*yank,
             R=(870,118+145*yank),L=(1037,219),feet=[(1030,344),(946,344)],
             knees=[(1022,280),(961,279)])
    # Keep the hips in the sling and rotate limbs with them, tucking both knees.
    angle=-180*rotate-10*impact+4*hump(t,.18,.46)
    a=radians(angle)
    x,y=463+84*scoop,278-72*scoop+25*impact
    h=352
    def local(p,q):
        return x+p*cos(a)-q*sin(a),y+q*cos(a)+p*sin(a)
    release=e(t,.31,.49)
    lunge=sin(pi*rotate)
    if t<.49: silk(c,538,41,135,0,1)
    c.person('v',*local(0,-.41*h),h,face=1-2*rotate,tilt=angle,wing=.84*(1-scoop),net='L',
             expr='shock' if t>.34 else 'smile',gaze=(.65,.33),
             L=local(84+26*release,-100+178*release),R=local(60-169*release,-104+204*release),
             knees=[local(50+46*lunge,51),local(-39+30*lunge,56)],
             feet=[local(54,116+56*rotate-36*lunge),local(-17,117+47*rotate-40*lunge)])
    if scoop>0:
        # A loop rises from beneath the back. Upper rims tighten before the belly rebounds.
        left=478-206*scoop
        right=526+234*scoop
        c.poly([(263,21),(left,203),(left+44,246),(right-93,231),(right,184),(756,24)],
               (159,57,62,63))
        checked(c,left,right,301-226*scoop,15+72*scoop,49*scoop+30*impact,10,3,17)
        c.line([(265,32),(left,301-226*scoop)],RED,6)
        c.line([(756,31),(right,301-226*scoop)],RED,6)


def inverted(c,t):
    swing=exp(-3.9*t)*sin(3.6*pi*t+.43)
    respond=e(c.f,1015,1022)
    c.bg('cafe',2.23,.652+swing*.016,.375)
    x=504+84*swing
    y=294+11*cos(5*t)
    # world-space hair behind the turned head responds to gravity, not neck rotation
    c.poly([(x-111,y-90),(x-229,y+33,x-142,y+157,x-252,616),
            (x-131,507,x-164,451,x-117,403),(x-126,530,x-107,612,x-54,636),
            (x-83,393,x+20,350,x-51,y-58)],'#f4b955','#915537',4)
    c.person('v',x,y,1631,face=-1,tilt=180+7*swing,nod=-9*respond,
             expr='shock' if c.f<1015 else 'smug',gaze=(-.94,-.41))
    checked(c,-55,1115,-224,189,103+14*swing,9,3,21)


def boot_match(c,t):
    up=e(c.f,1092,1115)
    wiggle=hump(t,.61,.95)
    c.bg('cafe',1.72,.653,.545-.26*up)
    dy=510*up
    x=890
    cord(c,715,-323+dy,751,316+dy)
    c.person('d',957,212+dy,1220,face=-1,tilt=1,nod=5+2*hump(t,.10,.58),
             gaze=(-.8,-.59),R=(752,313+dy))
    # Keep toes level on the last frame for the match cut to immobile floats.
    for sign in (-1,1):
        tx=633+sign*(136+37*up)+32*wiggle
        ty=-244+dy-27*up+29*wiggle
        c.poly([(tx-23,ty+263),(tx-39,ty+90),(tx-21,ty+50),
                (tx+27,ty+52),(tx+42,ty+264)],'#fff9f3',INK,3)
        c.poly([(tx-31,ty+85),(tx-29,ty+14),(tx-16,ty-8,tx+51,ty-4),
                (tx+74,ty-3,tx+52,ty+28),(tx+22,ty+49),(tx+36,ty+83)],
               '#98dccc',INK,3)
        c.line([(tx-29,ty+73),(tx+31,ty+72)],GOLD,8)
        c.poly([(tx-24,ty+18),(tx-9,ty-3,tx+56,ty),(tx+72,ty+4,tx+52,ty+13)],'#9d7457',RIM)
    checked(c,-198,1033,-144+dy,146,109-17*wiggle,10,3,-103)


def needle(c,t):
    water(c,t,True)
    for i in range(12):
        x=i*99+28
        c.poly([(x-66,0),(x,90+29*sin(i*4)),(x+30,0)],(55,78,94,62))
    for x in (460,806):
        float_tip(c,x,292,1.16)
    x=619+58*t+11*sin(pi*t)
    y=-15+607*t
    c.line([(x-36,y-14),(x+36,y+14)],'#554f34',4)
    c.line([(x-34,y-13),(x+25,y+11)],'#d7b675',2)
    c.line([(x-33,y-13),(x+21,y+36)],'#525f35',3)


def shoulder(c,t):
    c.bg('pier',1.98,.299,.416)
    c.rect(0,0,1280,540,(255,147,55,57))
    f=c.f
    down=e(f,1174,1179)-e(f,1204,1211)
    turn=e(f,1163,1179)
    rub=(1-e(f,1180,1200))*sin(t*4*pi)
    chair(c,327,995,392,1)
    chair(c,928,995,392,1)
    c.person('v',326+23*down,146+15*down,1010,face=1,nod=7*down,
             expr='tired' if f<1170 else 'shock' if f<1176 else 'sad',
             gaze=(.9,-.08+.87*down))
    if f<1168:
        c.ellipse(346,204,10,11*(1-e(f,1162,1168)),'#8c4145',RIM,1)
    c.person('d',917-22*turn,134+7*turn,1040,face=-turn,
             L=(819+11*rub,299+9*rub),R=(796,538),nod=-4+3*turn,
             gaze=(-.57-.31*turn,.91*(1-e(f,1161,1170))))
    for x,s in ((339,-1),(891,1)):
        rod(c,x,486,x+270*s,541,21,BLUE if s>0 else GOLD,.16)


def answer(c,t):
    c.bg('pier',3.11,.228,.408)
    c.rect(0,0,1280,540,(255,143,45,57))
    f=c.f
    release=e(f,1240,1247)
    lower=e(f,1256,1287)
    eyes=e(f,1247,1252)-e(f,1267,1271)
    c.person('d',804,186,1540,face=-1,gaze=(-.95+eyes*.6,.03+.87*eyes),nod=-3+4*lower,
             L=(651+24*release+226*lower,416+13*release+321*lower),expr='neutral')


def thought(c,t):
    c.bg('pier',3.14,.313,.416)
    c.rect(0,0,1280,540,(255,148,65,56))
    down=e(c.f,1307,1311)-e(c.f,1316,1320)
    c.person('v',455+12*sin(t*pi),211+4*down,1675,face=1,nod=3*down,
             gaze=(.94-.38*down,.02+.9*down),expr='sad' if c.f<1316 else 'neutral')


def shops(c,t):
    c.bg('shops')
    for sign in (-1,1):
        blue=sign<0
        step=e(t,.02,.79)
        threshold=247 if blue else 1100
        # Approach from aisle rather than through the counter.
        footx=threshold-sign*237*(1-step)
        x=footx+24*sign*sin(step*pi)
        lift=71*step
        h=278-116*step
        y=445-lift
        a=sin(4*pi*t+.65)
        c.poly([(x-19,y),(x+14,y),(x+118,y+29),(x+38,y+24)],SHADOW)
        if step<.9999:
            c.person('v' if blue else 'd',x,y-.88*h-5*abs(a),h,face=sign,
                     tilt=sign*5,back=True,net='L' if blue else '',wing=.13,
                     knees=[(x+11+15*a,y-.25*h),(x-11-15*a,y-.25*h)],
                     feet=[(x+14+23*a,y-16*max(0,a)),(x-14-23*a,y-16*max(0,-a))],
                     L=(x+22-20*a,y-.41*h),R=(x-22+20*a,y-.41*h))
        open_=hump(t,.43,.85 if blue else .91)
        col='#719695' if blue else '#bf6458'
        r=48
        hem=276 if blue else 329
        for side in (-1,1):
            c.poly([(threshold,221),(threshold+side*r,221),(threshold+side*r,hem),
                    (threshold+side*35*open_,hem-31*open_)],col,RIM,1)
        if step>.8:
            # Entrance shadow occludes the back as they pass behind the curtain.
            c.rect(threshold-67,214,threshold+67,340,(77,49,47,round(232*e(step,.81,1))))
            for side in (-1,1):
                c.poly([(threshold,221),(threshold+side*r,221),(threshold+side*r,hem),
                        (threshold+side*35*open_,hem-31*open_)],col,RIM,1)
        # The near counter overlaps the entrance in perspective.
        c.rect(threshold-70,341,threshold+66,405,'#ab7654',RIM)
        c.rect(threshold-75,334,threshold+71,346,'#edbf85',RIM)


def bass(c,x,y,z,shake,white):
    c.g.save()
    c.g.translate(x,y)
    c.g.scale(-z if white else z,z)
    c.poly([(-105,-32),(-83,-71),(-70,-62),(-63,-82),(-54,-64),(-46,-85),
            (-32,-69),(-16,-85),(4,-64),(32,-77),(66,-71),(85,-34)],'#bfc1ce',INK)
    c.poly([(128,-17),(201,-57+shake),(181,shake),(201,58+shake),(125,16)],
           '#d7d4de',INK,3)
    for j in range(-2,3):
        c.line([(130,j*6),(183,j*19+shake)],'#998999',1.4)
    c.poly([(-195,-5),(-118,-54,5,-67,139,-19),(157,-8,154,16,132,20),
            (0,59,-88,63,-174,24),(-199,9),(-165,8)],'#dbe2ef',INK,3)
    c.poly([(-193,-4),(-115,-55,1,-63,135,-17),(70,-22,17,-22,-47,-13),
            (-153,-5)],'#8295b3')
    c.poly([(-176,17),(-64,41,29,27,129,17),(60,46,-42,72,-176,17)],'#fff9f3')
    c.poly([(-84,18),(-49,6,-36,9,-19,12),(-47,36),(-84,26)],'#d6ccd0',INK)
    c.line([(-124,-26),(-78,-12,-123,27)],'#746376',2)
    for j in (-28,26,79): c.ellipse(j,-29+abs(j)*.07,10,7,'#657895')
    c.circle(-146,-9,11,GOLD,INK)
    c.circle(-146,-9,7,INK)
    c.circle(-149,-12,2.6,WHITE)
    c.poly([(143,-24),(183,-24+shake),(186,1+shake),(146,1)],'#ffeb95','#b7773b')
    sign=1
    glove=WHITE if white else BLACK
    bar(c,(-54+92*sign,-324),(-65,-43),68,'#9be0d0' if white else '#3b384e',INK)
    c.ellipse(-69,-41,43,29,glove,INK)
    c.line([(-100,-85),(-23,-72)],GOLD if white else '#a83550',8)
    for j in range(4):
        u=-101+18*j
        bar(c,(u,-42),(u+4,-22+abs(j-1)*5),14,glove,INK)
        c.circle(u+4,-22+abs(j-1)*5,7.5,glove,INK,1)
    c.g.restore()


def buy(c,t):
    lift=e(t,.05,.665)
    c.bg('shops',1.06,.5,.5-.04*lift)
    c.rect(0,0,1280,540,(82,55,55,103))
    for j,x in enumerate((320,960)):
        y=410+92*lift
        c.rect(x-320,y,x+320,556,'#805144',INK)
        c.rect(x-320,y-26,x+320,y+9,'#b27553',INK)
        c.ellipse(x,y-23,237,19,SHADOW)
        bass(c,x,320-67*lift,1.099,15*hump(t,.24,.45)-8*hump(t,.45,.67),j==0)
    c.rect(636,0,644,540,CREAM,INK)


SHOT = {
    8: cast, 9: splash, 10: settle, 11: little_finger, 12: legs,
    13: lap, 14: lambda c,t:trade(c,t,14), 15: lambda c,t:trade(c,t,15),
    16: swallow, 17: protest, 18: return_seat, 19: chase,
    20: blow, 21: last_bite, 22: reach, 23: flip, 24: inverted,
    25: boot_match, 26: needle, 27: shoulder, 28: answer, 29: thought,
    30: shops, 31: buy,
}


def draw(c,n,t):
    SHOT[n](c,t)
