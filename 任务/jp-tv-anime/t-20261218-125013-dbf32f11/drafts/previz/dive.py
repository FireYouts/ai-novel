"""Opening and return below the surface. Each action is keyed in cut-local frames."""
from math import sin, cos, pi
from stage import path

WHITE, BLACK, INK = "#fff9fb", "#353245", "#252c42"
GOLD, BLUE, PAPER = "#ffbe4b", "#318add", "#ffe392"

def ease(i,a,b):
    t=max(0,min(1,(i-a)/(b-a)))
    return (3-2*t)*t*t

def bob(c,x,y,r):
    c.circle(x,y,r,(180,232,241,61),(197,251,255,194),max(1,r*.038))
    c.line([(x-r*.82,y-r*.21),(x-r*.55,y-r*.85,x-r*.07,y-r*.83)],WHITE,max(1,r*.065))
    c.circle(x+r*.6,y+r*.38,r*.115,WHITE)

def bubbles(c,x,y,events):
    for j,start in enumerate(events):
        age=c.i-start
        if 0<=age<30:
            bob(c,x+sin(age*.25+j)*14,y-age*7-age*age*.27,8+(j*5)%11+age*.18)

def tag(c,x,y,s,angle=0):
    c.g.save()
    c.g.translate(x,y)
    c.g.rotate(angle)
    c.g.scale(s,s)
    c.poly([(-52,-27),(52,-27),(52,8),(34,27),(-52,27)],PAPER,"#805340",2.2)
    c.poly([(52,8),(34,27),(34,10)],"#fffbcd","#a36c44",1.7)
    c.line([(-33,-9),(8,-9)],"#d19a57",2)
    for j in range(6):
        c.line([(-31+j*4,0),(-31+j*4,13)],"#986642",1+(j%2))
    c.g.restore()

def bass(c,x,y,w,flip=1,paper=False,bend=0):
    # mouth pivot; tail, fins and price ticket share the same root
    g=c.g
    g.save()
    g.translate(x,y)
    g.scale(w/340*flip,w/340)
    c.poly([(110,-21),(140,-60),(150,-53),(157,-60),(164,-48),(215,-31),(237,-51),
            (261,-43),(274,-14)],"#ced0d7",INK,2)
    g.save()
    g.translate(263,1)
    g.rotate(bend)
    c.poly([(-16,-6),(78,-50),(57,-4),(80,48),(-16,10)],"#d4cfd3",INK,2)
    for z in range(-30,41,10):
        c.line([(6,0),(58,z)],"#a7a3b2",1.1)
    if paper:
        tag(c,45,-6,.49,-10)
    g.restore()
    c.poly([(0,-6),(95,-72,196,-30,274,-14),(279,-6,279,10,270,13),
            (201,13,60,83,0,9),(20,7)],"#e4e5ef",INK,2)
    c.poly([(2,-5),(95,-69,200,-29,273,-13),(276,2),(140,-6,77,17,2,-5)],"#8d9db6")
    c.poly([(7,12),(64,34,136,21,222,20),(100,55,25,31,7,12)],WHITE)
    c.line([(65,-22),(91,5,52,31)],"#777586",2)
    c.poly([(68,9),(137,-2),(112,26),(87,18)],"#cbc6ce",INK,1.5)
    for j in range(3):
        c.ellipse(113+52*j,-17+3*j,12,8,"#5c6c87")
    c.circle(34,-6,10,"#efce7c",INK,2)
    c.circle(34,-6,7,INK)
    c.circle(31,-9,2.7,WHITE)
    c.line([(16,-7),(30,1),(16,7)],"#77565a",2)
    c.line([(65,-18),(121,-41,177,-28)],WHITE,2)
    g.restore()

def line(c,x,y,col=BLUE,slack=0):
    a=-1 if col==BLUE else 1
    c.line([(x,-90),(x+slack,55,x,y-24)],"#ddf4fb",2.5)
    c.line([(x,y-23),(x,y+1),(x+23*a,y+22,x+16*a,y-3)],INK,6)
    c.line([(x,y-23),(x,y+1),(x+23*a,y+22,x+16*a,y-3)],WHITE,3)
    for k in range(3):
        c.ellipse(x,y-23+k*5,10,4,col,INK,1.2)

def glove(c,x,y,s=1,white=False,angle=0,mode='pinch',gap=0):
    # Tip of extended finger is the local origin.
    c.g.save()
    c.g.translate(x,y)
    c.g.rotate(angle)
    c.g.scale(-s if white else s,s)
    fill=WHITE if white else BLACK
    sh='#c7bad0' if white else '#52495a'
    edge='#75576e' if white else '#19192f'
    c.poly([(191,-56),(800,-121),(820,79),(188,35)],'#8bcec2' if white else '#504155',edge,3)
    c.poly([(168,-51),(208,-91),(233,-87),(246,-46),(242,63),(219,72),(179,39)],
           WHITE,edge,3)
    for j in range(3):
        c.line([(180,-25+j*19),(231,-75+j*62)],'#a39fbe',2)
    c.rect(159,-55,186,39,'#cd9743' if white else '#303042',edge,3)
    c.circle(174,-7,6,GOLD if white else '#e04650')
    c.poly([(163,-43),(93,-69,51,-30),(48,20),(98,50,166,25)],fill,edge,3)
    if mode=='palm':
        for j in range(4):
            c.line([(100,-20+j*12),(58,-12+j*12,-57+j*9,-26+j*18)],edge,21)
            c.line([(100,-20+j*12),(58,-12+j*12,-57+j*9,-26+j*18)],fill,17)
        c.line([(142,-19),(107,-70,45,-64)],edge,25)
        c.line([(142,-19),(107,-70,45,-64)],sh,20)
    else:
        for j in range(3):
            u=77+j*26
            c.ellipse(u,12+j*3,15,25,sh,edge,2)
        if mode!='fist':
            c.poly([(109,-42),(66,-49),(5,-10),(-5,-1,5,7,16,3),(68,-21),(106,-11)],fill,edge,2.7)
        if mode=='tap':
            c.line([(96,-18),(65,-13,16,15)],edge,19)
            c.line([(96,-18),(65,-13,16,15)],fill,15)
        elif mode!='point':
            u=6 if mode=='pinch' else 52
            c.line([(136,2),(92,48,u,13+gap)],edge,26)
            c.line([(136,2),(92,48,u,13+gap)],fill,21)
    c.g.restore()

def ridge(c,y):
    c.poly([(-25,y+8),(265,y-78,637,y-30,1310,y+15),(1310,850),(-25,850)],'#344157','#27384d',3)
    for j in range(9):
        x=j*172-114
        z=y+6-52*sin(j*.37)
        c.poly([(x,z),(x+93,z-40,x+180,z+2),(x+91,z+141),(x-3,z+45)],'#46556b','#2b384a',4)
        c.line([(x+14,z),(x+90,z-33,x+147,z-10)],'#7389a2',3)

def draw(c,n,t):
    i=c.i
    def e(a,b):
        return ease(i,a,b)
    wob=sin(.17*c.f)
    if n==1:
        d=e(0,34)
        c.bg('under',1.51-.35*d,.45,.56)
        ridge(c,554)
        fx,fy=766+114*d,248-30*e(0,14)
        w=486-98*d
        k=e(13,32)
        c.person('v',169+170*d,119+5*wob,1530-498*d,1,18,'sad',
                 (.92,-.97*e(25,35)+.37),L=(fx-55-248*k,fy+37+212*k),
                 R=(fx-w*.6-249*k,fy+55+158*k),mask='on',wing=.4)
        line(c,fx+7,218,BLUE,43*(1-e(6,18)))
        bass(c,fx,fy,w,-1,True,3*wob)
        bubbles(c,520,148,[12,20])
    elif n==2:
        d=e(9,24)
        c.bg('under',1.62,.52,.45+.1*d)
        c.person('v',237,118-82*d,1710,1,6,'neutral',(.85,.7),mask='on')
        bass(c,1190,432-82*d,587,-1,False,-7*e(18,24)+7*e(24,31))
        tx=661+859*e(18,33)
        ty=420-82*d-144*e(18,31)
        tag(c,tx,ty,.91,10-33*e(18,29))
        tap=31*(1-max(0,1-abs(i-2)/3,1-abs(i-9)/3))
        glove(c,358+270*e(10,17)+859*e(18,33),366-82*d-tap+28*e(10,17)-144*e(18,31),
              1.46,False,-7,'tap' if i<12 else 'pinch',23*(1-e(13,19)))
    elif n==3:
        c.bg('under',1.14,.52,.54)
        ridge(c,519)
        p=e(6,17)
        d=e(11,29)
        u=427-898*d
        z=157+69*p+15*sin(pi*e(0,8))
        spread=60*(1-e(23,28))+61*sin(pi*e(14,27))
        c.person('v',u,z,593,1-2*p,-86*p,expr='smile',nod=12*sin(pi*e(0,8))+53*p,
                 mask='on',wing=.45,feet=[(u+509,247+spread),(u+493,251-spread)] if i>=17 else None)
        bass(c,835,275,312,-1,False,wob*3)
        line(c,842,274)
        bubbles(c,487,164,[1,9])
    elif n==4:
        pan=e(1,28)
        c.bg('under',1.3,.38+.2*pan,.5)
        ridge(c,560)
        u=-477+917*e(0,31)
        q=e(9,32)
        c.person('v',u,230-54*q,604,-1+2*q,-86+62*q,'shock',(.9,.1-.22*q),
                 mask='on',wing=.33,nod=53-28*q)
        v=1511-595*pan
        c.person('d',v,176+wob*3,753,-1,expr='neutral',gaze=(-.8,0),mask='on',
                 R=(v+59,449),L=(v-159,299))
        line(c,909-209*pan,432)
        bass(c,900-209*pan,433,316,-1)
        bubbles(c,511,202,[28])
    elif n==5:
        d=e(14,30)
        c.bg('under',1.59,.48+.12*d,.5)
        u=866+44*e(5,15)-126*d
        c.person('d',u,159,881,-1,expr='neutral',gaze=(-.85,.6*d),mask='on',
                 R=(u+135+73*d,420-97*d),L=(u-109,304))
        c.person('v',353+124*e(0,11)+34*d,155+180*d,877,1,22-17*d,
                 'shock' if i>24 else 'smile',(.95,.4-.7*d),mask='on')
        if i>=18:
            bass(c,1316-457*d,327,355,1,False,wob*4)
    elif n==6:
        c.bg('under',1.32,.63,.46)
        y=154+99*e(0,12)
        glove(c,932,y+51,1.68,False,11,'palm')
        bass(c,538,253,425,-1)
        line(c,545,252)
        bass(c,727,y,425)
        if i<13:
            bubbles(c,615,152,[3,7])
    elif n==7:
        u=1280*2/3
        if i<8:
            c.bg('under',1.5,.72,.29)
            z=19+251*e(0,7)
            bob(c,u,z,147)
            bass(c,u-11,z,107,-1)
            bass(c,u+11,z,107)
        else:
            c.bg('pier',2,.25,.37)
            c.line([(152,-155),(1450,551)],INK,43)
            c.line([(152,-155),(1450,551)],'#517480',30)
            c.line([(197,-140),(1495,565)],'#adf3fc',6)
            a=4.6*(1-e(8,17))
            for r,col in [(147,INK),(141,'#c8e2f4'),(127,'#69889f'),(111,WHITE),(102,'#90afc7'),(51,INK)]:
                c.circle(u,270,r,col)
            for j in range(9):
                theta=a+j*2*pi/9
                c.circle(u+cos(theta)*80,270+sin(theta)*80,17,INK)
            c.circle(u,270,37,'#bde6ee')
            c.line([(u,270),(u+127*cos(a),270+127*sin(a))],INK,16)
            c.circle(u+127*cos(a),270+127*sin(a),21,'#406b76',INK,6)
            c.rect(0,0,1280,540,(255,154,45,round(91*(1-e(8,17)))))
    else:
        return_chapter(c,n,i,e,wob)

def weed(c,x,y,h,sway):
    for j in range(-2,3):
        x2=x+h*sway+j*23
        y2=y-h*(.93-.69*abs(sway)-.09*abs(j))
        c.poly([(x-12,y),(x-43+j*20,y-.32*h,x2,y2),(x+18+j*22,y-h*.25,x+13,y)],
               '#3c8c79' if j%2 else '#5eb59d','#285d5f',2.5)

def return_chapter(c,n,i,e,wob):
    if n==32:
        c.bg('under',1.17,.53,.53)
        hand=e(11,38)
        u=285+115*hand
        z=161+sin(.83*i)*7
        c.person('v',u,z,830,1,11,'laugh',R=(364+266*hand,414-72*hand),L=(487,429),
                 mask='on',wing=.5)
        c.person('d',959,144+4*wob,854,-1,-9,'neutral',(-1,.85),
                 L=(942-221*hand,284+119*hand),R=(790,363),mask='on')
        bass(c,520,337,207,-1)
        line(c,528,335)
        line(c,624,269,GOLD,48)
        bass(c,905,331,258,-1)
        if hand>.8:
            tag(c,726,375,.41)
            tag(c,721,365,.4,-6)
        bubbles(c,u+47,z+30,[6,11,19,27,30,39])
    elif n==33:
        d=e(4,25)
        c.bg('under',1.8,.53,.44)
        c.person('v',96+119*d,175,2480,1,expr='laugh' if i<8 else 'shock',gaze=(1,.4),mask='on')
        glove(c,733+76*d,349,2.54,False,-7,'palm')
        tag(c,775+76*d,291,2.18,-6)
        tag(c,756+76*d,247,2.13,-10)
        glove(c,514+36*d,397,.94,True,-13,'point')
        bubbles(c,305,238,[1,8,13,17])
    elif n==34:
        c.bg('under',1.42,.57,.4)
        turn=e(0,9)
        lift=e(11,29)
        free=e(29,41)
        z=337-128*lift
        glove(c,392-655*e(0,12),421,1.4,True,5,'point')
        bass(c,512,209,403,-1)
        line(c,519,210)
        line(c,731,209,GOLD,64*(1-e(16,29)))
        turnover=e(1,16)
        center=817+109*lift
        glove(c,center+444*free,z+53+168*free,1.43,False,8,'palm')
        bearing=-cos(pi*turnover)
        if abs(bearing)<.22:
            c.ellipse(center,z,37,47,'#bdc9d9',INK,3)
            c.ellipse(center,z+4,19,11,WHITE,INK,2)
            for side in (-1,1):
                c.circle(center+side*26,z-9,6,INK)
        else:
            bass(c,center-186*bearing,z,372,bearing,False,2*wob)
        x=865+425*turn-546*e(9,21)+709*free
        y=405-292*e(7,20)
        glove(c,x,y,1.55,False,-4,'palm' if i<6 else 'pinch')
        if i<9:
            tag(c,x+59+102*turn,y-43,1.2-.61*turn)
            tag(c,x+42+102*turn,y-62,1.2-.61*turn,-5)
    elif n==35:
        d=e(19,33)
        p=e(0,6)-e(11,16)
        a=e(6,11)
        b=e(16,25)
        c.bg('under',1.32,.55,.42+.31*d)
        c.g.save()
        c.g.translate(0,-319*d)
        ridge(c,647)
        c.line([(425,627),(626,653,815,619)],'#132235',6)
        c.person('v',374,167,877,1,7,'smile' if i<15 else 'shock',(.71,1.43*b-.42),
                 R=(555,317),L=(445,457),mask='on',nod=16*b)
        c.person('d',907,155,861,-1,-4,'neutral',(-.66,.93*b),
                 L=(1079,431),R=(797-128*a,239+115*b),mask='on',nod=-16*b)
        bass(c,586,445,195,-1)
        line(c,592,445,BLUE,8*wob)
        bass(c,713,445,185)
        line(c,707,445,GOLD,8*wob)
        c.ellipse(557,317,43,34,WHITE,INK,3)
        for j in range(4):
            c.ellipse(536+j*15,313,10,23,WHITE,INK,2)
        c.line([(559,308),(588-10*p,301-58*p)],INK,27)
        c.line([(559,308),(588-10*p,301-58*p)],WHITE,21)
        tip=(723-145*a+59*b,235+58*(1-p)+163*b)
        c.line([(797-128*a,239+115*b),tip],INK,24)
        c.line([(797-128*a,239+115*b),tip],BLACK,18)
        c.g.restore()
    elif n==36:
        c.bg('under',2.2,.28,.67)
        opened=e(4,18)
        c.rect(0,0,1280,540,'#384358')
        for j in range(3):
            for k in range(6):
                x=k*299-145*j
                z=154*j-50
                c.poly([(x,z),(x+168,z-86,x+335,z),(x+226,z+142),(x+70,z+167)],
                       '#53617a' if k%2 else '#48546b','#283147',6)
                c.line([(x+42,z),(x+177,z-61,x+260,z-8)],'#7e8da5',4)
        c.ellipse(632,264,291,175*opened,INK,INK,6)
        if opened>0:
            c.g.save()
            c.g.clipPath(path([(337,271),(624,251-354*opened,925,253),
                                                   (604,272+297*opened,337,271)],True))
            ux=629+75*e(12,22)
            z=296-72*e(12,22)
            for r,col in [(173,'#9a5524'),(157,'#dda241'),(118,'#ffc352'),(105,'#271f31'),(69,'#171931')]:
                c.circle(ux,z,r,col)
            c.circle(ux-51,z-45,27,WHITE)
            c.circle(ux+63,z+38,8,WHITE)
            bass(c,ux,z+8,69,-1)
            bass(c,ux+6,z+8,69)
            c.g.restore()
        for j in range(4):
            weed(c,61+328*j,641,391-38*(j%2),.97*e(10,24))
    else:
        d=e(0,14)
        pull=e(4,21)
        jaw=e(1,13)-e(16,24)
        jump=e(9,29)
        c.bg('under',1.57-.55*d,.49,.5)
        c.g.save()
        c.g.translate(640,270)
        c.g.scale(1.6-.6*d,1.6-.6*d)
        c.g.translate(-640,-270)
        for j in range(5):
            weed(c,j*158+47,594,209,(.83 if j<4 else -.92)*pull)
        for j in range(11):
            x=(j*211+7*i)%1080
            z=323+sin(j*8)*122
            c.line([(x,z),(x+(661-x)*.4*pull,z+(358-z)*.48*pull)],(174,232,244,129),2)
        c.ellipse(413,624,515,301,'#424e63',INK,5)
        c.poly([(0,721),(0,381),(259,242,521,285,773,347-126*jaw),(700,403),(130,658)],
               '#505a6e',INK,4)
        c.poly([(786,347-126*jaw),(870,343+166*jaw),(397,458)],'#3e243c',INK,6)
        for j,col in enumerate((BLUE,GOLD)):
            x=605+j*110+(145-101*j)*pull
            z=191+183*pull
            line(c,x,z,col,(8+11*j)*(1-jaw))
            if i<21:
                bass(c,x,z,114-59*pull,-1 if j==0 else 1)
        c.poly([(0,722),(770,591,885,344+163*jaw),(822,321+131*jaw),(431,414),
                (232,327,0,429)],'#738097',INK,5)
        if i>=21:
            c.poly([(455,415),(810,322+129*jaw),(786,347-126*jaw),(477,317)],'#4c566a')
            c.line([(413,421),(711,390,819,321+139*jaw)],INK,5)
        for r,col in [(55,INK),(45,'#dc9143'),(31,INK)]:
            c.circle(345,343,r,col)
        c.circle(357,328,9,WHITE)
        k=1-.27*jump
        x=877+133*jump
        z=181-151*jump
        c.person('d',x+123*k,z+5,307*k,-1,32,'shock',L=(x+13,z+42),R=(x+186*k,z+80),mask='on')
        c.person('v',x,z,297*k,-1,31,'shock',mask='on',wing=e(5,13))
        c.line([(x+141*k,z+58*k),(x+78*k,z+70*k,x-8*k,z+42*k)],BLACK,11*k)
        for j in range(6):
            bob(c,x-92+j*31,z+143+(j%3)*31,6+j*.9)
        c.g.restore()
