"""湖上追逐与餐馆。S38–62，24 fps，构图坐标 1280 × 540。"""
from math import pi, sin, cos, sqrt, radians

K='#342d48'
B='#175478'
W='#fff9ed'
T='#fbbb49'
R='#cb3345'
D='#373451'
ICE='#c3e7ff'
A='#83e2e1'
H='#75443e'
S='#ffdcc2'


def ease(x,a=0,b=1):
    u=max(0,min(1,(x-a)/(b-a)))
    return u*u*(3-2*u)


def mix(p,q,t):
    return tuple(x+(y-x)*t for x,y in zip(p,q))


def quad(p,m,q,n=18):
    return [mix(mix(p,m,k/n),mix(m,q,k/n),k/n) for k in range(n+1)]


def rope(c,pts,w=8,col=B):
    c.line(pts,K,w+3)
    c.line(pts,col,w)


def cord(c,p,q,d=0,w=7):
    rope(c,quad(p,((p[0]+q[0])/2,(p[1]+q[1])/2+d),q),w)


def ring(c,x,y,r):
    for k,col,w in [(1,K,7), (1,'#db8037',5),(.93,'#ffcd7d',2)]:
        c.ellipse(x,y,k*r,k*r,None,col,w)


def hand(c,p,who,s=1,pinky=0):
    x,y=p
    col=W if who=='v' else D
    shade='#decdda' if who=='v' else '#504866'
    c.ellipse(x,y,20*s,22*s,col,K,2)
    for j in range(4):
        xx=x+(j-1.4)*9*s
        yy=y+s*(8+2*j)
        if j==3 and pinky:
            a,b=xx+s*(12+18*pinky),yy+s*(26-18*pinky)
            rope(c,[(xx,yy),(a,b),(a+6*s,b-23*s*pinky)],8*s,col)
        else:
            c.ellipse(xx,yy,6*s,10*s,shade,K,2)
    c.ellipse(x-10*s,y-7*s,13*s,6*s,col,K,2)


def rod(c,p,q,key,bend=40,s=1,tip=None,bell=0):
    x,y=p
    dx,dy=q[0]-x,q[1]-y
    size=max(1,(dx*dx+dy*dy)**.5)
    dx,dy=dx/size,dy/size
    col=T if key=='v' else '#336ce0'
    def at(d,h=0):
        return x+(d*dx-h*dy)*s,y+(d*dy+h*dx)*s
    pts=quad(p,((x+q[0])*.5,(y+q[1])*.5-bend),q)
    c.line(pts,'#242349',max(3,s*5))
    for j in (4,9,14,18):
        c.circle(*pts[j],max(2,3*s),T,K,1)
    if tip:
        c.line([q,tip],W,2)
    rope(c,[at(-32),at(36)],11*s,'#d79052')
    for d in (-31,34):
        c.line([at(d,-6),at(d,6)],T,3*s)
    c.line([at(-32),at(-43,9),at(-51,12)],col,4*s)
    c.circle(*at(-39,6),5*s,col,K,1)
    m=at(46,11)
    c.circle(*m,11*s,'#d6cacf',K,2)
    c.circle(*m,5*s,T,K,1)
    c.line([m,at(59,18)],K,3*s)
    c.circle(*at(59,18),3*s,T)
    if bell:
        xx,yy=q
        xx+=bell
        rope(c,[q,(xx,yy+18)],4,T)
        c.poly([(xx-8,yy+17),(xx+8,yy+17),(xx+16,yy+44),(xx-16,yy+44)],W,K)
        c.circle(xx+bell*.48,yy+47,5,T,K)


def wind(c,x,y,w,h,reverse=1):
    for j in range(3):
        p=(x,y+11*j)
        q=(x+reverse*(w-46*j),y-12*j)
        c.line(quad(p,(x+reverse*w*.47,y+h+12*j),q),A if j==1 else W,5-j)


def spray(c,x,y,w,h,f,num=24):
    for k in range(num):
        u=(f*.028+k*.618)%1
        r=(2+k%5)*(1-u*.55)
        xx=x+sin(k*11)*w*(.16+.84*u)
        yy=y-h*(.38+.62*(k%9)/8)*4*u*(1-u)
        c.ellipse(xx,yy,r,r*1.5,W if k%4 else A)


def anchor(c,x,y,w,ang=0):
    u,v=cos(radians(ang))*w/1000,sin(radians(ang))*w/1000
    def p(a,b):
        return x+a*u-b*v,y+b*u+a*v
    def shape(pts,col,edge=None):
        c.poly([p(*pt) for pt in pts],col,edge,2)
    shape([(-49,5),(-22,-280),(22,-280),(49,5)],ICE,B)
    shape([(0,0),(18,-255),(43,0)],'#6aa3db')
    c.circle(*p(0,-300),w*.046,None,B,max(3,w*.023))
    c.circle(*p(0,-300),w*.046,None,ICE,max(2,w*.017))
    c.line([p(-27,-244),p(27,-244)],T,w*.025)
    shape([(-389,0),(389,0),(330,57),(80,77),(0,132),(-80,77),(-330,57)],'#6094cd',B)
    shape([(-389,0),(389,0),(326,33),(43,40),(0,125),(-43,40),(-326,33)],ICE)
    for d in (-1,1):
        shape([(d*330,57),(d*436,73),(d*408,44),(d*476,14),(d*482,-60),(d*515,-44),(d*389,-164),(d*407,-37),(d*433,-55),(d*414,-10),(d*320,0)],ICE,B)
        shape([(d*450,-70),(d*510,-46),(d*396,-153)],'#78b7ef')
        shape([(d*105,23),(d*166,6),(d*291,6),(d*247,23)],W)
    return p(0,-300)


def eye(c,x,y,r):
    c.circle(x,y,r,'#a45e28',K,5)
    c.ellipse(x,y+r*.33,r*.82,r*.58,T)
    c.ellipse(x,y-r*.09,r*.49,r*.73,'#412c32')
    c.circle(x-r*.3,y-r*.45,r*.25,W)
    c.circle(x+r*.38,y+r*.37,r*.1,W)


def fan(c,x,y,w,h):
    center=(x+w*.04,y)
    edge=[(x+w*(.68+.32*cos(a)),y+h*sin(a)) for a in [(i-10)*.174 for i in range(21)]]
    c.poly([center]+edge,'#53516c',K,3)
    for i in range(1,20,2):
        c.poly([center,edge[i],edge[i+1]],'#393850')


def fish(c,x,y,w,angle=0):
    """x,y 是鼻尖。正宽度朝右。"""
    a=angle*pi/180
    def p(u,v):
        return (x-w*u*cos(a)-abs(w)*v*sin(a),y-w*u*sin(a)+abs(w)*v*cos(a))
    fan(c,*p(.73,0),-w*.27,abs(w)*.142)
    def shape(pts,col,edge=K):
        c.poly([p(*uv) for uv in pts],col,edge)
    shape([(.23,-.05),(.38,-.14),(.47,-.126),(.57,-.063),(.68,-.08),(.64,0)],D)
    shape([(.56,.04),(.66,.12),(.61,.118),(.45,.058)],D)
    top=[(0,0),(.04,-.045),(.13,-.083),(.29,-.105),(.48,-.093),(.72,-.04),(.8,-.026)]
    belly=[(.8,.03),(.6,.063),(.38,.108),(.16,.094),(.04,.055)]
    shape(top+belly,'#55546b')
    shape(belly+[(0,.012),(.14,.041),(.37,.071)],'#bab7d0',None)
    for j in range(8):
        for k in range(2):
            u=.22+.062*j+.025*k
            v=(k-.5)*(.085-.006*j)
            r=.043-.0026*j
            shape([(u-r,v),(u,v-r*.85),(u+r,v-r*.6),(u+r*1.27,v),(u+r*.6,v+r*.7),(u-r*.2,v+r*.58)],'#68667a',D)
    shape([(.195,.03),(.33,.013),(.388,.03),(.36,.121),(.23,.074)],'#434057')
    c.line([p(0,.013),p(.072,.02),p(.125,.043)],K,3)
    eye(c,*p(.094,-.016),abs(w)*.014)


def net(c,x,y,r,handpos):
    dx,dy=handpos[0]-x,handpos[1]-y
    d=max(1,(dx*dx+dy*dy)**.5)
    socket=(x+dx*r/d,y+dy*r/d)
    rope(c,[socket,handpos],max(6,r*.11),'#a06342')
    c.circle(*socket,max(5,r*.1),T,K)
    for a in (-1,1):
        for k in range(-6,7):
            h=k*r*.15
            v=sqrt(r*r-h*h)
            c.line([(x+.707*(h-v),y+.707*a*(h+v)),(x+.707*(h+v),y+.707*a*(h-v))],(208,213,245,154),2)
    c.circle(x,y,r,None,K,9)
    c.circle(x,y,r,None,W,5)


def cloth(c,x,y,w,h,sag=0,dy=0,rows=4,cols=12):
    def p(i,j):
        a,b=i/cols,j/rows
        return x+w*a,y+dy*a+h*b+sag*4*a*(1-a)*(.22+.78*b)
    for j in range(rows):
        for i in range(cols):
            col=('#fff3df','#e34c49')[(i+j)%2]
            c.poly([p(i,j),p(i+1,j),p(i+1,j+1),p(i,j+1)],col,col,1)
    c.line([p(i,rows) for i in range(cols+1)],H,3)


def fringe(c,x,y,s=1,lift=0):
    c.line([(x,y),(x,y+22*s)],W,8*s)
    c.circle(x,y+22*s,10*s,W,H,2)
    c.circle(x,y+34*s,9*s,W,H,2)
    tip=(x-86*s*lift,y+s*(112-83*lift))
    for j in range(-3,4):
        pts=quad((x+j*2*s,y+35*s),(x+4*j*s,y+88*s),(tip[0]+j*6*s,tip[1]+j*4*s*lift),9)
        c.line(pts,'#9f7876',8*s)
        c.line(pts,W,6*s)
    return tip


def knot(c,x,y,s=1,left=0,right=0,open_=0):
    ring(c,x,y,13*s)
    a,b=x-s*25,y+21*s
    if open_<1:
        rope(c,quad((a,b),(a-130*s*(1-open_),b-29*s),(a-66*s*(1-open_),b+16*s))+[(a,b)],8*s,R)
        c.circle(a,b,10*s,R,H)
    ends=[]
    for j,extra in [(-1,left),(1,right)]:
        end=(a+s*(j*13-12),b+s*(109+extra))
        rope(c,[(x,y),(a,b),end],6*s,R)
        c.circle(*end,6*s,R,H)
        ends.append(end)
    return ends


def diner(c,x,y,s,blink=0,side=1,idx=0):
    """支点 (x,y) 固定在鼻尖。"""
    def p(u,v):
        return x+side*s*u,y+s*v
    def shape(pts,col,edge=H):
        c.poly([p(*a) for a in pts],col,edge,2)
    hair=['#764237','#c68c4e','#503a3f','#81777b'][idx%4]
    coat=['#797245','#b96164','#57597b','#876349'][idx%4]
    shape([(-184,111),(-112,110),(-90,225),(-231,201)],S)
    shape([(-272,264),(-222,146),(-82,172),(-38,265)],coat)
    shape([(-230,155),(-217,128),(-84,159),(-75,187)],W)
    c.ellipse(*p(-160,27),112*s,117*s,hair,H,2)
    shape([(-181,65),(-153,-41),(-96,-49),(-25,6),(0,0),(3,23),(21,46),(35,82),(14,98),(-84,118),(-147,79)],S)
    c.ellipse(*p(-150,68),23*s,28*s,S,H,2)
    shape([(-262,7),(-210,-75),(-143,-94),(-90,-79),(-68,-43),(-101,-58),(-125,-11),(-182,55),(-162,8),(-237,100)],hair)
    c.line([p(-209,-51),p(-168,-68),p(-122,-67)],'#de9971',max(1,6*s))
    c.line([p(-93,-13),p(-75,-18),p(-56,-12+10*blink)],H,max(1,4*s))
    if blink<.9:
        c.ellipse(*p(-64,14),17*s,15*s*(1-blink),W,H,2)
        c.ellipse(*p(-57,9+6*blink),8*s,12*s*(1-blink),'#9e551e',K,1)
        if blink<.55:c.circle(*p(-55,5),3*s,W)
    else:c.line([p(-83,20),p(-62,8),p(-43,11)],K,max(2,5*s))
    c.line([p(15,41),p(3,44),p(-5,53)],H,max(1,3*s))


def deck(c,x,y,w):
    c.rect(x,y,x+w,650,'#c68456',H)
    c.rect(x,y,x+w,y+12,'#fbd595',H)
    for i in range(1,9):
        xx=x+w*i/9
        c.line([(xx,y+12),(xx-13,550)],H,2)


def rail(c,x,y,w):
    for i in range(8):
        xx=x+i*w/7
        c.rect(xx-8,y,xx+8,580,'#bf875a',H)
    c.rect(x-16,y,x+w+14,y+16,'#ffcf8f',H)

def draw(c,n,t):
    f=c.i
    e=lambda a,b:ease(f,a,b)
    v,d='v','d'
    if n==38:
        c.bg('lake',1.6,.35,.74-.39*e(6,31))
        pop=e(8,29)
        leap=e(27,48)
        ledge=356+116*pop
        spray(c,640,411,430,95+315*sin(pi*t),f,68)
        grips=[(239,ledge-47),(1040,ledge-47)]
        for j,key in enumerate('vd'):
            sign=2*j-1
            x=640+sign*(95+197*leap)
            y=650-570*pop+140*leap
            grip=grips[j]
            left=mix((x-100,y+135),(grip[0],grip[1]-23),leap)
            c.person(key,x,y,473,face=sign,tilt=sign*27*leap,expr='closed' if 20<=f<27 else 'shock',
                     gaze=(sign*.4,1),L=left,R=(x+50,y+150),mask='up' if f>=24 else 'on',net='L' if not j else '',wing=.95*pop,nod=sign*17*leap)
        deck(c,-10,ledge,1300)
        for j,p in enumerate(grips):
            q=(483+j*310,239+95*pop+8*sin(f*1.4))
            rod(c,p,q,'vd'[j],170,1.7,(638,470),bell=12*cos(f*.96-j))
        spray(c,624,438,450,286*sin(t*pi),f+5,40)

    elif n==39:
        c.bg('lake',1.65,.29+.38*e(12,40),.53)
        pull=e(12,38)
        deck(c,-810*pull,424,822)
        for j,key in enumerate('vd'):
            land=e(0,10-j*3)
            x=260+318*j+262*pull
            y=95+42*land+33*pull
            L=(x+104+53*pull,y+168-70*pull-23*(1-e(1,6)))
            toe=(x+35,424-50*(1-land)+39*pull)
            R=(x-106+92*pull*j,y+156+25*pull)
            c.person(key,x,y,370,tilt=13+16*pull,L=L,R=R,mask='up',gaze=(.3+.7*e(12,17),1-.6*e(12,17)),
                     knees=[(x+60,y+198),(x-85,y+209)],feet=[toe,(x-115-53*pull,390-91*pull)],
                     net='' if j else 'L',wing=.6,expr='shock')
            grip=(L[0],L[1]+23*(1-e(1,6)))
            rod(c,grip,(x+401,247-130*pull+21*j),key,190+140*land-192*pull,1,(1288,399+j*39))
            hand(c,L,key,.6)
            if pull:
                spray(c,*toe,179*pull,68*pull,f,30)
                wind(c,toe[0]-281,toe[1],280,-30)

    elif n in (40,41):
        up=e(9,32) if n==40 else e(3,47)
        c.bg('lake',1.62,.33+.26*t,.63-(.18 if n==40 else .31)*up)
        if n==40:
            x,y,w,ang=620,745-317*up,857,17*(1-up)
            h=390
            cliff=e(35,51)
            wx,wy=1370-160*cliff,516-313*cliff
        else:
            x,y,w=258+610*up,440-195*up,473
            ang=-25*sin(pi*up)
            h=230
            wx,wy=1053-262*up,103+330*up
        if n==41:
            # 坡面在刃面下方相切，越过浪头后才脱离。
            run=742-645*up
            wy=y+29+283*e(31,46)
            wx=x+run
            slope=[]
            for j in range(29):
                m=(j-14)/14
                dx=m*run if m>0 else 585*m
                height=wy+dx*sin(radians(ang))-min(358,run*.48)*max(0,m)**2
                slope.append((x+dx,height))
            wy=slope[-1][1]
        else:
            slope=quad((wx-530,wy+377),(wx-271,wy+343),(wx,wy))
        c.poly(slope+[(1480,wy+59),(1480,890),(wx-530,890)],'#4189ac')
        c.line(slope,ICE,17)
        c.line([(a,b+35+9*sin(i+f*.24)) for i,(a,b) in enumerate(slope)],'#67c4d1',9)
        spray(c,wx,wy+39,105,97,f)
        wind(c,x-w*.7,y+35,w*.93,66)
        ringpos=anchor(c,x,y,w,ang)
        for j,key in enumerate('vd'):
            dx=(j-.5)*w*.33
            toe=x+dx
            base=y+dx*sin(radians(ang))
            landing=e(21+5*j,30+5*j) if n==40 else 1
            anchor_y=base if n==41 else mix((480,),(base,),landing)[0]
            press=sin(pi*e(24+5*j,45+5*j)) if n==40 else sin(pi*t)
            hx=toe+.09*h
            hy=anchor_y-h*(.8-.13*press)
            L=(hx+h*.29,hy+h*.29)
            lift=e(5,22) if n==40 else 1
            R=(hx-h*.24,hy+h*(.42-.31*lift if j else .29+.12*lift-.39*up*(n==41)))
            if j:cord(c,ringpos,R,(58+43*up)*landing)
            else:wind(c,*R,-165,49)
            c.person(key,hx,hy,h,tilt=12,mask='up',wing=.88,L=L,R=R,
                     knees=[(toe+.17*h,hy+.52*h),(toe-.09*h,hy+.55*h)],
                     feet=[(toe+a*h,anchor_y+a*h*sin(radians(ang))) for a in (.11,-.13)],net='' if j else 'L',
                     gaze=(.78,1-1.78*e(31-j*2,41-j*2) if n==40 else -.63),nod=-9*up)
            rod(c,L,(hx+h*1.03,hy+(-.04 if j else .2)*h),key,78 if j else 31,h/350,(1380,175+68*j))
        if n==40:spray(c,x,504,w*.54,153*sin(pi*t)+32,f,69)
        else:spray(c,x-w*.3,y+13,w*.4,43*(1-up),f)

    elif n==42:
        c.bg('lake',2,.33+.05*t,.25)
        p=e(4,24)
        for j,key in enumerate('vd'):
            x=408+448*j
            y=238-(53 if j else 91*p)
            L=(x+(1 if j else -1)*223,y+191)
            R=(x-128,y+287)
            if j:cord(c,R,(645,580),-92)
            c.person(key,x,y,836,face=1 if j else 0,tilt=6,expr='neutral' if j else 'smile',L=L,R=R,
                     gaze=(.92 if j else .21,-e(9,20) if j else -.35*p),wing=.18+.82*p,net='' if j else 'L',mask='up',nod=-12*e(18,35) if j else 0)
            rod(c,L,(1358 if j else -108,-65),key,0,1.9)
        c.poly([(681,-110),(1290,-110),(1290,106*e(25,37)+24),(715,112*e(25,37)-14)],(38,34,68,90))

    elif n==43:
        c.bg('lake',2.15,.3,.35-.1*e(18,34))
        pan=e(17,34)
        for j,key in enumerate('vd'):
            x=351+525*j
            y=234+486*pan
            c.person(key,x,y,1300 if j else 1030,mask='up',face=1,nod=-19*(1 if j else e(14,25)),wing=.6,
                     expr='neutral' if j else 'smile' if f<14 else 'shock',gaze=(.95,-1 if j else -e(9,17)))
        c.rect(-1,-2,1290,112+454*pan,(36,43,69,103))
        fan(c,1455-89*pan,-326+434*pan,-1173,381)

    elif n==44:
        c.bg('lake',2.5,.5,.72)
        kick=e(4,20)
        pt=anchor(c,681+1480*kick,395+60*kick,1468)
        cord(c,(914,-12),pt,885+228*kick,13)
        for j,x in enumerate((381,594,851,1040)):
            yy=395+17*e(14,20)
            col=W if j<2 else D
            c.poly([(x-36,-12),(x+29,-12),(x+13,yy-47),(x-24,yy-47)],W,K)
            heel=[(x-15,yy-23),(x-19,yy)] if j>=2 else []
            c.poly([(x-35,yy-98),(x+25,yy-87),(x+19,yy-49),(x+81,yy-20),(x+85,yy),(x+16,yy)]+heel+[(x-36,yy)],col,K,3)
            c.line([(x-34,yy-88),(x+26,yy-81)],T,6)
        c.poly([(49,-5),(194,-5),(270,174),(138,211)],W,K)
        hand(c,(217+34*e(1,7),177),v,3.3,e(1,6))
        if f>=4:wind(c,180+1010*kick,420,706,-57)

    elif n in (45,46,47):
        c.bg('lake',1.7,.49,.36+.14*e(0,30) if n==45 else .5)
        drop=e(0,29) if n==45 else 1
        pop=e(0,3)*(1-e(31,37)) if n==47 else 0
        q=1 if n==45 else 1.33 if n==46 else 1.12
        hit=46*sin(pi*e(3,21)) if n==47 else 0
        x,y=446+35*drop,148+97*drop-hit
        xx,yy=828-97*drop,114+200*drop-hit
        if n==46:y=260;yy=270
        if n==45:
            fan(c,2220-2120*t,18+20*drop,-1100,107)
        if n==46:fan(c,86-180*e(0,6),14,-850,151)
        if pop:
            spikes=[]
            for i in range(29):
                a=i*pi/14
                r=214 if i%2 else 141
                spikes.append((x+r*cos(a),y+r*sin(a)))
            c.poly(spikes,'#ffd275',H)
        look=e(17,23) if n==46 else int(n==47)
        arm=(x+194+98*drop,yy+80)
        L=(x-141,y+219)
        c.person(v,x,y,1000*q+217*pop,mask='up',face=1,tilt=-22,expr='shock' if n!=45 else 'angry',wing=.96-.54*drop,
                 L=L,R=arm,gaze=(.87,-.95+1.12*look),nod=-18+27*look)
        rod(c,L,(-98,-201),v,31,1.85)
        grip=(xx+281,yy+141-62*drop)
        black=(xx+200,yy+178-36*e(8,20)*(n==47))
        cord(c,black,(1370,593),98-90*t*(n==47))
        c.person(d,xx,yy,777*q,face=1,tilt=-12-66*drop,mask='up',L=grip,R=black,gaze=(.58,-.72))
        rod(c,grip,(1419,-193),d,25,1.8)
        if n!=45:
            burst=e(1,15) if n==47 else 0
            for k in range(24):
                a=k*pi/12+.08*t
                cx=606+(554+260*burst)*cos(a)
                cy=278+(218+142*burst)*sin(a)
                if n==46 and f<5+k%9 or n==47 and f>1+k%5:
                    c.ellipse(cx,cy,5,10,W,A)
                else:
                    for j in range(5):
                        z=j*2*pi/5
                        c.circle(cx+11*cos(z),cy+11*sin(z),8,'#ffc3d5',W,1)
                    c.circle(cx,cy,5,T)

    elif n==48:
        c.bg('lake',1.56,.43,.4+.16*e(0,19))
        ret=e(0,16)
        compress=sin(pi*e(12,24))
        pos=anchor(c,990-381*ret,573-143*ret,927,22*(1-ret))
        for j,key in enumerate('vd'):
            x=443+j*(121+214*ret)
            y=78+52*ret+38*compress
            R=(x-45+123*(1-ret),y+143) if j else (x+132-192*e(9,18),y+34+74*ret)
            L=(x+(155 if j else -115),y+101)
            if j:cord(c,pos,R,22)
            c.person(key,x,y,376,mask='up',face=(1 if f<17 else 0 if f<22 else -1) if j else 1,
                     tilt=-66*(1-ret) if j else 4,net='' if j else 'L',wing=.42,expr='smug' if j and f>=18 else 'shock' if not j else 'neutral',
                     gaze=(1-2*e(18,21) if j else 1,1-e(17,21)),R=R,L=L,
                     knees=[(x+a+157*j*(1-ret),y+191-80*j*(1-ret)) for a in (67,-12)],
                     feet=[(x+a+277*j*(1-ret),430-(76+161*j)*(1-ret)) for a in (43,-59)])
            rod(c,L,(x+(273 if j else -251),84-62*e(38,43)),key,74*(1-e(38,43)),1,(1350,327+j*26))

    elif n==49:
        pan=e(9,40)
        c.bg('lake',1.25,.4+.2*pan,.6)
        edge=960-221*pan
        deck(c,edge,408,780)
        rail(c,edge,329,670)
        for j in range(8):
            diner(c,edge+39+j*85,349-26*e(26+j,37+j),.33,0,-1,j)
        cloth(c,edge-16,127,819,68,18)
        wind(c,210,363,660-140*pan,-166)
        x=350-126*pan
        a=anchor(c,x,455,411)
        for j,key in enumerate('vd'):
            hx=x-69+j*144
            grip=(hx+59,367)
            c.person(key,hx,317,167,mask='up',wing=.41,L=grip,net='' if j else 'L',
                     R=(hx-37,373),gaze=(1,-pan),nod=-29*sin(pi*e(7,24))*j)
            if j:cord(c,(hx-37,373),a,52,4)
            tip=(hx+155,242-42*e(5,15))
            rod(c,grip,tip,key,9,.59)
            hook=(600-260*e(6,19)+(2*j-1)*202*e(6,19),305-113*sin(pi*e(6,23)))
            c.line([tip,hook],W)
            c.circle(*hook,7,T if not j else '#277bf3',K)
            c.line(quad(hook,(hook[0]+3,hook[1]+32),(hook[0]-9,hook[1]+10)),K,3)
        leap=e(5,45)
        if f>5:
            fish(c,698+578*leap,453-364*e(5,31),602,-35+36*leap)
            spray(c,675-50*pan,352,294,167*sin(pi*leap),f,33)

    elif n==50:
        pan=e(1,19)
        c.bg('cafe',2.6,.24+.11*pan,.59)
        # 白手先并柄，黑手合指后白手才沿原路线退出。
        x=341-63*pan
        p=(444+196*pan,263-26*pan)
        q=(780-102*pan,237)
        retreat=e(23,36)
        # White hand supports the lower handle, leaving the upper grip to the black hand.
        left=mix((p[0]-11*pan,p[1]+45*pan),(x+118,390),retreat)
        cord(c,(1033,324),(1267,581),94)
        c.person(v,x,3,934,mask='up',L=left,R=(x-185,303),wing=.39)
        c.person(d,873,-55,1021,face=-1,L=(q[0]-18*e(15,22),229),R=(1033,324),mask='up')
        net(c,x+122,488,65,(x+118,376))
        for key,g in [(d,q),(v,p)]:
            rod(c,g,(g[0]+140+(-73 if key==v else 48)*pan,-434),key,5,2.15)
        hand(c,(1033,324),d,1.44)
        grip=e(15,22)
        hand(c,(q[0]-18*grip,230),d,1.66+.17*grip)
        if grip>0:
            c.line([(q[0]-12,215),(q[0]-22*grip,205,q[0]-40*grip,219)],'#51465c',10)
        hand(c,left,v,1.34)
        if f>=32:c.circle(x+118,399,7,T,K)

    elif n==51:
        pan=e(2,23)
        c.bg('cafe',2.45,.77+.036*pan,.57+.12*pan)
        c.rect(743,366,1200,620,'#854732',H)
        c.poly([(743,366),(818,302),(1254,302),(1200,366)],'#c17e4e',H)
        for x in (884,1071):c.ellipse(x,336,61,21,'#40272f',K)
        L=(414+236*e(0,6)-173*e(9,34),154+74*pan+65*e(15,32))
        cord(c,(198,364),(-104,517),56)
        c.person(d,288+96*e(0,10),120,958,mask='up',tilt=5,L=L,R=(198,364),gaze=(1,.5))
        for j,key in enumerate('vd'):
            u=e(2+j*2,12+j*7)
            grip=(373+j*116+(511+j*71)*u,137+166*u)
            tip=(grip[0]-358*(1-u),-1085)
            rod(c,grip,tip,key,4,2.55)
            c.line(quad((tip[0],-19),(937,120),(1111-218*j,-34)),W)
        c.rect(743,366,1200,535,'#854732',H)
        for x in (765,1177):
            for y in (390,510):c.rect(x-20,y-17,x+20,y+17,T,H)
        hand(c,L,d,1.83)

    elif n==52:
        rise=e(3,29)
        c.bg('cafe',1.78,.66,.56-.26*rise)
        x=1382-600*rise
        c.poly([(-30,-8),(1440,-8),(1392,184),(1022,355),(485,326),(-30,205)],'#474659',K)
        for j in range(7):
            a=x-1254+j*182
            c.poly([(a,110),(a+72,56),(a+179,71),(a+211,155),(a+134,237),(a+48,221)],'#646279',K)
        eye(c,x,181,93)
        grip=(482+163*rise,508-160*rise)
        c.person(v,246,334,1398,mask='up',back=True,L=grip,wing=.31,nod=-14*rise)
        c.line(quad((108,300),(201,262),(368,212)),D,16)
        c.ellipse(370,230,28,42,(170,232,244,199),D,7)
        c.line([(360,221),(374,202)],W,5)
        net(c,607+175*rise,582-401*rise,107,grip)
        hand(c,grip,v,1.69)

    elif n==53:
        pan=e(0,11)
        c.bg('lake',2.3,.3+.23*pan,.3+.34*pan)
        a=425+430*(1-pan)
        b=91+429*(1-pan)
        cloth(c,a-46,b-260,1352,254,27)
        fringe(c,a,b,2)
        knot(c,a-31,b,1.25)
        y=181-457*pan
        if y+145>0:c.rect(-18,-16,1410,y+145,'#545266',K)
        if y>-119:eye(c,782-528*pan,y,93)
        if f>=18:
            c.rect(-5,0,1295,258*e(17,21),(50,45,67,108))
            c.person(d,1488-371*e(17,22),255,1320,mask='up',face=-1,tilt=-11,gaze=(-1,.1),expr='angry')
        net(c,782-357*pan,181+60*pan+476*e(18,34),107,(245,682))

    elif n==54:
        fly=e(1,36)
        c.bg('cafe',1.98-.37*fly,.6,.58)
        for j in range(4):
            for side in (-1,1):
                diner(c,650+side*(233+j*63+63*fly),355+j*27,.39+.11*j,0,-side,j)
        deck(c,195,469,916)
        x=618+17*e(0,17)-65*e(17,37)
        y=96+198*fly
        rt=(529-139*fly,177+135*fly)
        left=(x+109+74*e(0,12),y+167-89*e(0,12))
        c.person(v,x,y,536+184*fly,mask='up',wing=1-.75*e(4,22),expr='angry',gaze=(-.72,.6-.58*fly),tilt=-28-40*fly,nod=30*fly,face=-1,
                 L=left,R=rt,net='L' if f>=12 else '')
        if f<12:net(c,left[0]+63,left[1]+70,51,left)
        fringe(c,513,74,1.33)
        knot(c,461,64,1.83)
        hand(c,rt,v,1.2,.85)

    elif n==55:
        rise=e(17,39)
        c.bg('lake',1.85,.36+.25*rise,.49-.17*rise)
        corner=(427-262*rise,142-37*rise)
        x,y=corner
        pull=e(0,12)
        tip=(385-109*pull,303+68*pull)
        grip=mix(tip,corner,e(13,23))
        cloth(c,x-34,y-195,1444,190+91*rise,97*rise,-53*rise)
        for j in range(9):
            ring(c,x+j*132,y-(44*rise*j/8)+13*sin(pi*e(10+2*j,21+2*j)),15)
        fringe(c,x+39,y+6,1.15,rise)
        if f<13:
            knot(c,x,y,1.21,open_=pull)
            rope(c,[(x,y),tip],8,'#cb3345')
        else:rope(c,[tip,(tip[0]-133,456+340*rise)],8,'#cb3345')
        c.person(v,566-41*pull-162*rise,295-48*rise,971,face=-1,tilt=-42+47*rise,mask='up',wing=.22+.78*sin(pi*rise),net='L',R=grip,
                 gaze=(-.93,.11-.88*e(10,16)),expr='angry')
        if f>18:wind(c,594,362,655,-227)
        hand(c,grip,v,1.6,1-pull)

    elif n==56:
        pan=e(9,33)
        c.bg('lake',1.8,.36+.22*pan,.43)
        c.poly([(113,-10),(1290,-10),(1290,54),(840,115),(392,72)],'#5b596d',K)
        offset=499*pan
        handpos=(379-offset+79*e(3,10),224+48*sin(pi*e(0,9)))
        a=anchor(c,271-offset,474,474)
        cord(c,a,handpos,66)
        rail(c,38-offset,413,1725)
        c.person(d,302-offset,142,387,mask='up',tilt=16,gaze=(1,-.1),R=handpos,L=(277-offset,309))
        take=e(29,39)
        start=523-offset
        pitch=133-27*take
        cloth(c,start-10,245,pitch*9,61,134,-70)
        pts=[(start+j*pitch,245-70*j/9+121*j*(9-j)/81+6*sin(pi*e(j*4,j*4+5))) for j in range(10)]
        for j,p in enumerate(pts):ring(c,*p,22-j*.8)
        k=min(9,f/4)
        path=[handpos]+pts[:int(k)+1]
        path.append(mix(pts[int(k)],pts[min(9,int(k)+1)],k%1))
        if f<3:path=[handpos,(449,295),mix((460,302),pts[0],f/3)]
        rope(c,path,10)
        c.circle(*path[-1],8,T,K)
        for p in pts:c.line([(p[0]-18,p[1]-3),(p[0]-12,p[1]+10)],T,5)

    elif n==57:
        c.bg('lake',2.17,.25,.46)
        c.g.save()
        c.g.rotate(-41,641,278)
        diner(c,641,278,1.83,e(20,24))
        c.g.restore()
        fall=e(9,38)
        if f<19:fan(c,715,-86+240*e(0,19),448,174)
        # 布兜顶住重量，鼻尖 y=278，最低格底 y=263，末八格停住。
        cloth(c,-80,-164,1440,193,59+175*fall,rows=4)

    elif n==58:
        pan=e(14,52)
        c.bg('lake',1.55,.57-.22*pan,.44)
        x=402+382*pan
        deck(c,x,447,1179)
        for j in range(5):
            diner(c,x+364+j*102,344+.8*j,.41,1,1,j)
        rail(c,x,325,872)
        anchor(c,x-144,434,356)
        step=e(0,10)
        heave=e(15,49)
        lift=sin(pi*heave)
        head=(x-67-24*heave,171+31*sin(pi*e(8,25)))
        wrist=(x+32-181*heave,227-79*lift)
        c.person(d,*head,298,face=1-2*e(13,21),tilt=18-43*heave,mask='up',
                 R=wrist,L=(wrist[0]+22,wrist[1]-16+59*heave),gaze=(-.1-.88*e(14,20),1-e(14,20)),
                 knees=[(x+7,259),(x-83,328)],feet=[(x+4,285+40*step),(x-118,435)])
        xx=x+95-736*heave
        yy=139-126*lift+15*heave
        sw=480
        sag=151-71*lift-68*e(46,55)
        cloth(c,xx,yy,sw,44,sag,-37*heave,3,10)
        for j in range(8):ring(c,xx+j*sw/7,yy-37*heave*j/7,6)
        cord(c,wrist,(xx+sw*heave,yy-37*heave),-13,6)
        c.line([(xx,yy),(xx+sw,yy-37*heave)],B,5)
        V=(xx+sw,yy-37*heave)
        loose=e(46,55)
        c.person(v,V[0]+76+87*loose,V[1]+8+58*loose,221,face=-1,mask='up',wing=1-.6*loose,net='L',
                 R=(V[0]+123*loose,V[1]+112*loose),gaze=(-1,.53-.58*heave),tilt=-24)
        if not loose:wind(c,V[0],V[1]+174,-336,38)

    elif n==59:
        pan=e(10,36)
        c.bg('lake',1.31,.51-.185*pan,.42+.23*pan)
        rail(c,1110+129*pan,311,705)
        x=600+392*pan
        y=94+148*pan
        drop=e(0,29)
        if f<30:fish(c,363-144*drop,136+393*drop**2,-491,-6-47*drop)
        cloth(c,x,y,636,61,99-44*pan,-37)
        rope(c,[(x+65,y-12),(x+195,y-63),(1460,225)],7)
        c.circle(x+65,y-12,6,T,K)
        for j in range(8):ring(c,x+j*88,y-5*j,7)
        if f>=24:
            u=e(20,45)
            for j in range(3):c.ellipse(376,428,64+u*(401-53*j),12+u*(87-18*j),None,W,5)
            pts=[(243-120*u,424)]
            for j in range(11):
                a=249+j*(22+41*u)
                b=419-(88+172*(1-(j/10-.5)**2)+81*sin(11*j))*u
                q=.37+.63*u
                pts.extend([(a-36*q,425-(428-b)*.57,a-24*q,b+31*u),
                            (a-17*q,b-24*u,a+14*q,b+4*u),
                            (a+26*q,b+19*u,a+17*q,b+48*u)])
                c.ellipse(a-9,b-22*u,8*u,13*u,W)
            c.poly(pts+[(958,445)],(124,211,230,214))
            c.line(pts,W,8)
            for j in range(5):
                x0=267+(47+65*u)*j
                c.line([(x0,427),(x0+25,394-111*u,x0+55,415-173*u)],ICE,5)
            spray(c,477+224*u,454,713*u,431*u,f,125)

    elif n==60:
        c.bg('lake',1.73,.24,.4)
        for j in range(6):
            diner(c,152+179*j,351+43*(j%2),.86-j*.039,1-e(60+j,65+j),1 if j<3 else -1,j)
        pull=e(13,54)
        x,y=152-66*pull,143-56*pull
        cloth(c,x-34,y-267,1420,262,98-54*pull,18,5,14)
        ring(c,x,y,14)
        fringe(c,x+39,y,1.27,.58*(1-pull))
        knot(c,x,y,1,open_=1-e(40,58))
        if 34<=f<=67:
            h=e(33,42)-e(58,67)
            p=(x-234+196*h,y+164-119*h)
            rope(c,[(-202,333),p],36,D)
            hand(c,p,d,1.26)
        for j,k in enumerate((0,1,2,5,7,10,12,16,18,22,25,29,34,40,47,58,68)):
            age=f-k
            if 0<=age<8:
                for i in range(1 if j==0 or j>11 else 5):
                    xx=203+(j*103+i*35)%1024
                    yy=29+(j*43+i*29)%78
                    rad=sin((age+1)*pi/9)
                    c.ellipse(xx,yy,23*rad,11*rad,(107,30,46,101))
                    c.line(quad((xx-15,yy),(xx,yy+23*rad),(xx+15,yy)),W,3)
                    c.ellipse(xx,yy,22+3*age,6+age,None,(255,250,241,132),2)

    elif n==61:
        c.bg('lake',2.4,.29,.43)
        cloth(c,284,-193,1263,287,32)
        fringe(c,427,99,2.12,e(13,20))
        pull=e(3,35)
        a,b=knot(c,384,101,1.7,26*(1-pull),-23*(1-pull))
        c.person(d,694,213,1381,face=-1,mask='up',tilt=8,L=b,R=a,nod=-14,
                 gaze=(-.77-.23*e(18,21),.59-.95*e(18,21)))
        hand(c,a,d,1.38)
        hand(c,b,d,1.38)

    elif n==62:
        c.bg('lake',3.7,.19,.58)
        cloth(c,297,-337,1520,385,47)
        for i in range(1,9):fringe(c,426+98*i,54+8*i,1.9)
        tip=fringe(c,426,55,1.93,1-e(1,23))
        p=mix((414,118),tip,e(11,37))
        drop=e(39,44)
        # 接 S63 毯角的水珠中心 (426,295)。
        y=p[1]+9+15*drop
        c.ellipse(p[0],y,12-2*drop,10+9*sin(pi*e(34,44)),'#c6f8ff','#4d9fb8',2)
        c.ellipse(p[0]-4,y-6,3,5,W)
    else:
        raise ValueError(n)
