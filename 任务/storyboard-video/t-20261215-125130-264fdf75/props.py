from stage import *
def slate(k,t,u):
 a=camera(plate('L3'),1.07)
 b=np.zeros((498,902,3),np.uint8);b[:]=col('1c1b2a')
 box(b,6,6,890,486,'333443')
 box(b,18,103,865,3,'e3d8bc')
 for j in range(8):
    x=j*126-55
    poly(b,[(x,6),(x+65,6),(x+119,83),(x+56,83)],'ffefcc')
 for y in [33,58]:oval(b,27,y,8,8,'787880')
 if k=='rule':
    txt(b,'特别行动组',451,173,42)
    txt(b,'禁止说实话',451,300,126,'ffbf54')
    box(b,136,400,630,6,'f66047')
 else:
    txt(b,'反诈片',451,210,101)
    box(b,18,300,865,3,'e3d8bc');box(b,572,304,3,173,'e3d8bc')
    txt(b,'第十八条',293,388,77,'ffbf54');txt(b,'收 工' if k=='wrap' else '实 拍',738,388,54)
 ang=24*(1-ease(t/.31))
 x=190;y=164+int(13*decay(t-.3))
 if k=='rule':
    w=int(902*max(.05,ease(t/.27)));x=640-w//2
    over(a,cv.resize(b,(w,498)),x,y-30);return a
 over(a,b,x,y)
 c=b[:89].copy()[:,::-1];pos=cv.getRotationMatrix2D((25,83),ang,1);pos[:,2]+=(x,y-86)
 cv.warpAffine(c,pos,(W,H),dst=a,borderMode=cv.BORDER_TRANSPARENT)
 return a
def hand(a,x,y,right=False):
 d=-1 if right else 1
 def pts(ps):return [(x+d*i,y+j) for i,j in ps]
 p=pts([(-660,155),(-348,79),(-263,42),(-172,-16),(-37,-30),(-6,-19),(5,-2),(-4,16),(-26,24),(-121,35),(-86,60),(-102,95),(-117,129),(-154,158),(-200,175),(-290,185),(-635,336)])
 poly(a,p,'353047');line(a,p,'171626',6)
 poly(a,pts([(-275,131),(-198,87),(-129,39),(-24,20),(-129,33),(-90,63),(-118,126),(-192,171),(-289,181)]),'242137')
 for j in range(3):line(a,pts([(-124-13*j,35+34*j),(-163-13*j,34+34*j),(-201-13*j,50+34*j)]),'181620',4)
 line(a,p[1:6],'b6857c',5)
 poly(a,pts([(-350,76),(-276,42),(-224,208),(-365,265),(-593,340),(-580,132)]),'445884' if right else '242232')
 line(a,pts([(-291,53),(-241,203)]),'f58440' if right else '61536a',16)
 line(a,pts([(-342,70),(-284,223)]),'8196bd' if right else '181522',7)
def tag(a,x,y,w,h,size):
 box(a,x+4,y+6,w,h,'9e7563');box(a,x,y,w,h,'ffd27b')
 box(a,x+2,y+1,w-3,3,'fff5ce')
 txt(a,'赛斯',x+w*.5,y+h*.5,size,'5b302c')
def board(k,t,u):
 a=camera(plate('L4' if k in ('month','hold') else 'L3'),1.3)
 box(a,68,42,1144,618,'443847');box(a,77,50,1126,605,'eddfc1');box(a,77,50,1126,123,'27314b')
 if k=='month':
    b=a.copy();txt(b,'反诈巡演排班   /   30 天',640,108,53)
    for j in range(3):
        x=85+j*373
        for l,s in enumerate(['上午演骗子','下午讲防骗']):txt(b,s,x+123+l*159,207,23,'393042')
        for i in range(10):
            n=10*j+i;y=240+i*40
            txt(b,str(n+1).zfill(2),x+23,y+18,21,'554259')
            tag(b,x+51,y,143,31,22)
            if n==0 or u>.13+.010*n:tag(b,x+210,y,143,31,22)
    return camera(b,1+1.8*(1-ease((u-.10)*2.35)),.19,.39)
 txt(a,'反诈巡演排班表',640,111,55);box(a,638,173,4,474,'988679')
 for j,s in enumerate(['上午 · 演骗子','下午 · 讲防骗']):txt(a,s,350+575*j,258,50,'3a3449')
 for y in (326,517,593):box(a,78,y,1121,3,'a39077')
 dx=round(390*ease((t-.4)/1.45)-92*ease((t-1.99)/.24)) if k=='board' else round(45*ease(u*2))
 x=214+dx
 tag(a,x,367,284,107,63)
 hand(a,x+67-280*(1-ease(t*4)),423)
 if k!='peel':
    reach=ease((t-(1.66 if k=='board' else .33))*4)
    hand(a,x+240+700*(1-reach),453,True)
 return a
def call(k,t,u):
 a=camera(plate('L3'),1.27)
 x=640+int(9*sin(t*48));y=355
 for j in range(3):
    w=int(190+90*((t*1.66+j/3)%1))
    cv.circle(a,(640,y),w,col('ffe2a6'),3,cv.LINE_AA)
 box(a,x-172,35,344,650,'1b1929');box(a,x-160,48,320,624,'33415e')
 oval(a,x,77,8,8,'161528')
 oval(a,x,232,83,83,'aab5c5')
 oval(a,x,221,33,33,'4b5771');oval(a,x,279,50,25,'4b5771')
 txt(a,'陌生号码',x,375,44);txt(a,'视频来电' if k=='call' else '来电',x,435,29,'a1ccd5')
 for j in [0,1]:
    z=x-85+170*j;oval(a,z,566,46,46,['cf4645','319b85'][j])
    txt(a,['拒','接'][j],z,566,36)
 if k=='call':hand(a,x+94+590*(1-ease(u*1.8)),560,True)
 return a
def ui(a,f,rec=False):
 for x,d in [(48,1),(1232,-1)]:
    for y,q in [(43,1),(677,-1)]:line(a,[(x,y+q*45),(x,y),(x+d*61,y)],'fff7ed',4)
 if f%24<17:oval(a,103,84,11,11,'fe4248' if rec else '51e8be')
 txt(a,'REC' if rec else '视频通话',200 if not rec else 157,84,29,'ffffff',2)
 if not rec:txt(a,'00:%02d'%max(0,int(f/24-98)),1127,84,30,'ffffff',2)
 return a
@lru_cache(None)
def plant():
 m=np.zeros((470,836),np.uint8)
 poly(m,[(543,212),(613,210),(610,223),(661,242),(714,258),(711,337),(691,351),(646,342),(655,386),(644,390),(640,448),(621,450),(608,447),(579,446),(572,387),(567,385),(563,364),(565,337),(535,350),(522,347),(533,320),(516,316),(521,297),(527,267),(555,254),(542,242)],255)
 a=plate('L2').copy();b=a.copy()
 b[:,515:]=plate('L1')[:,515:]
 diff=cv.absdiff(a,b).max(axis=2)
 foliage=np.uint8((diff>44)&(np.indices(diff.shape)[0]>200))*255
 foliage=cv.morphologyEx(foliage,cv.MORPH_CLOSE,np.ones((5,5),np.uint8))
 m[:360]=foliage[:360]
 m[360:]=0
 poly(m,[(566,371),(652,371),(650,391),(644,392),(641,444),(581,444),(575,392),(568,392)],255)
 return b,np.dstack((a,m))
def grip(a,x,y,returning):
 # Cupped fingertips along pot rim. Forearm extends out of frame.
 def p(points):return [(x+i,y+j) for i,j in points]
 jacket='605154' if returning else '242334'
 outer=p([(42,17),(92,2),(107,-8),(280,-94),(279,51),(99,66),(69,54),(42,52)])
 poly(a,outer,jacket);line(a,outer,'161721',3)
 palm=p([(110,10),(55,-15),(21,-21),(-2,-14),(-5,-6),(-1,-1),(-18,5),(-20,11),(-14,18),(-12,26),(-4,32),(0,39),(16,47),(44,50),(70,43),(103,45)])
 poly(a,palm,'423949');line(a,palm,'1d182b',3)
 for j in range(3):
    line(a,p([(-8+j*6,15+j*11),(18+j*4,10+j*12),(35+j*5,7+j*11)]),'1c1725',3)
 line(a,p([(0,0),(17,-6),(32,-5),(40,-12)]),'1c1725',3)
 line(a,p([(0,-14),(21,-21),(55,-15)]),'ffa86b',2)
 line(a,p([(96,-3),(112,55)]),'161624',8)
 line(a,p([(104,-5),(118,53)]),'826778',3)
def pots(k,t,u,f):
 if k in ('pots','live','live3'):a=plate('L2')
 else:
    b,p=plant();a=b.copy()
    v=1 if k=='live2' else ease((t-.12)*1.28) if k=='move' else 1-ease(u*1.8)
    x=round(312*v*v);y=round(-109*math.sin(v*pi*.84))
    if v<.99:
        over(a,p,x,y)
        if k in ('move','return'):
            offset=int(240*(1-ease((t+.01)*7))) if k=='move' else int(230*ease((u-.58)*3))
            grip(a,604+x+offset,386+y,k=='return')
 a=camera(a,1.011,.5,.97,3*sin(t*9),1)
 if k=='pots':
    for j,x in enumerate((331,650,976)):
        if t>.18+.31*j:
            y=230-round(18*decay(t-.18-.31*j));oval(a,x,y,31,31,'e15437');txt(a,str(j+1),x,y,41)
 else:ui(a,f)
 return a
def monitor(k,t,u,f):
 a=plate('L4').copy()
 if k in ['tape','replay']:
    b=act('B1' if k=='tape' else 'P4',t,u,f)
    b[::3]=(b[::3]*.84).astype('uint8')
    txt(b,'第十八条' if k=='tape' else '花絮',176,94,35,'ffdc87',3)
    over(a,cv.resize(b,(614,290)),110,39)
 else:
    b=np.full((290,614,3),col('171928'),np.uint8)
    if k=='credits':
        txt(b,'诈骗犯',181,145,49);txt(b,'赛斯',443,145,49,'ffd275')
    else:
        txt(b,'诈骗犯，以及诈骗犯的防骗顾问',307,108,36)
        txt(b,'赛斯',307,196,54,'ffd275')
    over(a,b,110,39)
 return camera(a,1.22+.075*ease(u),.5,.12)
def scene(s,f):
 k=s['key'];t=(f-s['start'])/24;u=(f-s['start'])/(s['end']-s['start'])
 if k in ('rule','slate','wrap'):return slate(k,t,u)
 if k in ('board','month','hold','peel'):return board(k,t,u)
 if k in ('ring','call'):return call(k,t,u)
 if k in ('pots','live','live2','live3','move','return'):return pots(k,t,u,f)
 if k in ('credits','replay','fix','tape'):return monitor(k,t,u,f)
 if k=='time':
    a=camera(plate('L1'),1.18);a=cv.convertScaleAbs(a,alpha=.42);txt(a,'二十分钟后',640,355,79,'fff1c5',3)
    return a
 if k=='shut':
    a=camera(plate('L2'),1.06)
    box(a,450,0,349*(1-ease(t*6)),625,'171627')
    return a
 if k=='knock':k='M2'
 if k=='D1' and t<.35:k='M1'
 if k=='seal':k='K3'
 a=act(k,t,u,f)
 if k=='N4':ui(a,f,True)
 if k in ['H4','I1','P1','I3'] or (k=='P2' and f>2800):ui(a,f)
 return a
