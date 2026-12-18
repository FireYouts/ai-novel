"""Final photography. Render laid-out hand and boat animation in front of the inn and the sea.
Use H3 production negatives only for actors. Preserve source frame numbers for every exposure."""
from plan import root,cuts,save
import film as a,skia as sk,math,sys,subprocess,json
from film import d,line,rect,oval,push,pop,paint,color,grad,ease,sin,cos,pi
table=sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy((root/'inputs/table.png').read_bytes()))
def contact(x,y,w,h,blur,tint):
 p=paint(tint);p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle,blur))
 a.c.drawOval(sk.Rect.MakeXYWH(x-w,y-h,2*w,2*h),p)
def boat(x,y,z,red,r=0,sea=False):
 push(x,y,z,r)
 if not sea:
  contact(38,3,137,12,6,'75592633')
  contact(12,-1,89,4.8,2,'bd7b362f')
  contact(-72,2,37,5,6,'88fff6aa')
 a.boat(0,0,1,red,0,sea)
 # Inner fold, stitch, backlight
 line('M-76 -51 L-1 -133 L79 -46','fff7d9',2.3)
 line('M-70 -49 L-5 -123','e7ab69',.85)
 d('M-6 -126 L-1 -131 L-6 -48 L-20 -52','33ee9663',None)
 line('M-136 -77 L-1 -42 L135 -78','fffdee',2.2)
 line('M-126 -60 L-74 -7 L-15 -7 M-28 -7 L65 -7 L110 -48','d99a76',.8)
 line('M-139 -79 L-120 -58','fffef7',2.4)
 for i in range(21):
  xx=-117+5*i;yy=-59+1.36*i;line(f'M{xx} {yy} L{xx+2.7} {yy+.73}','a98c5a47',.64)
 for i in range(29):
  xx=-33+5*i;yy=-4-1.74*i;line(f'M{xx} {yy} L{xx+2.7} {yy-.94}','a98c5a47',.65)
 if not sea:
  line('M-142 -78 L-69 -2','ffefa8',1)
  # a truncated golden reflection in polished wood
  d('M-66 5 L72 6 L124 40 L-106 33 Z',grad(5,40,'48ffe2a8','00ffffee'),None)
 pop()
def hand(x,y,size,old,w):
 push(x,y,size,(-1 if old else 1)*w*8,-1 if old else 1)
 # A supporting hand loosely curled behind the straight index, neutral wrist
 warm='955047';skin='ffe6d0';palm='eda58c'
 d('M-404 -140 L-200 -114 Q-178 -118 -143 -105 Q-114 -93 -90 -76 L-11 -26 C2 -17 5 -6 -3 -2 Q-10 2 -22 -4 L-99 -41 L-145 -21 L-231 -36 L-315 -40 Z',grad(-120,-2,'fff4d5',skin,'ffe1c1'),warm,1.32)
 d('M-240 -110 L-194 -103 L-204 -82 L-215 -79 L-202 -59 Q-164 -67 -144 -57 Q-93 -45 -28 -11 L-7 -3 L-22 -4 L-99 -38 L-146 -19 L-255 -35',palm,None)
 # folds in the other bent fingers and palm
 d('M-222 -66 Q-190 -63 -155 -66 L-97 -55 Q-82 -50 -81 -37 L-83 -14 Q-83 -5 -92 -4 Q-98 -3 -102 -9 Q-105 1 -113 0 Q-119 0 -122 -5 Q-131 5 -141 1 L-172 -16 L-224 -31',skin,warm,1.18)
 d('M-219 -50 Q-186 -41 -160 -39 L-148 -30 L-153 -12 L-139 -5 L-127 -5 L-121 -18 L-117 -6 L-107 -6 L-99 -18 L-92 -9 L-85 -13 Q-85 -2 -97 -6 L-102 -9 Q-108 4 -122 -5 Q-133 5 -141 1 L-174 -15 L-219 -28',palm,None)
 line('M-100 -9 L-105 -30 Q-104 -38 -114 -39 L-155 -48 M-122 -5 L-126 -23 Q-127 -29 -134 -30 L-169 -38 M-142 0 Q-147 -2 -145 -17 L-156 -21 M-105 -27 L-98 -28 M-123 -24 L-118 -24',warm,1.05)
 d('M-74 -50 L-29 -20 L-6 -7 Q3 -5 -3 -2 L-20 -4 L-78 -32 Z','81e99883',None)
 d('M-25 -33 Q-10 -27 -7 -16 Q-20 -17 -31 -26 Z','fff6e6','dd8f7e',.84)
 line('M-181 -112 Q-143 -112 -94 -77 L-19 -30','fff6c8',2.35)
 line('M-97 -78 L-105 -72 M-54 -50 L-58 -45 M-72 -35 L-69 -39','c37963',.8)
 if old:
  line('M-175 -98 L-185 -90 M-144 -87 L-155 -79 M-104 -80 L-111 -75 M-45 -47 L-48 -42 M-142 -59 L-133 -56','bb7563',.84)
 coat='214842' if old else 'ce7a45'
 d('M-481 -212 Q-363 -200 -238 -150 L-261 -12 L-442 -34 Z',grad(-160,-39,'789272' if old else 'f7b65f',coat),'693c39',1.1)
 d('M-278 -147 L-206 -128 Q-200 -81 -226 -13 L-297 -25 Q-272 -91 -278 -147',grad(-140,-20,'fff7df','f9e3ce','d7a893'),warm,1.07)
 line('M-215 -129 Q-215 -92 -234 -20 M-266 -142 L-266 -114','c58857',1.3)
 oval(-239,-74,7.3,7.3,'e4ae49',warm);oval(-241,-77,3,2,'fffad7')
 pop()
def desk(s,t):
 # Left child and right matron use different camera offsets, with matched boat geometry
 a.c.drawImageRect(table,sk.Rect.MakeXYWH(0 if s==2 else -132*ease(.01,1.85,t),-63,1160,652.5),sk.SamplingOptions(sk.FilterMode.kLinear))
 a.dust(t+cuts[s-1]/24)
 for i in range(8):
  h=sin(i*153+t*4)
  if h>0:a.sparkle(245+68*sin(49*i)-(0 if s==2 else 132*ease(.01,1.85,t)),250+i*7,.67*h)
 if s==2:
  x=-128+526*ease(.25,1.98,t);w=ease(2.11,2.91,t)
  u=x-141-338*w
  contact(u-103,444,129,12,9,'49582522')
  boat(x,445,1.07,True)
  hand(u,370-74*w,1,False,w)
 else:
  # The left boat stays still on the table. Camera trucks right as the second boat slides in.
  dx=-132*ease(.01,1.85,t)
  x=1200-456*ease(.35,2.52,t)+dx
  w=ease(2.62,3.39,t);u=x+168+345*w
  contact(u+120,451,129,12,10,'48582522')
  boat(398+dx,445,1.07,True)
  boat(x,457,1.27,False)
  hand(u,368-74*w,1.05,True,w)
def frame(s,f,actor,width):
 lo,hi=cuts[s-1:s+1]
 if s in (1,9):return a.scene(lo+f,width)
 surf=sk.Surface(width,width*9//16);a.c=surf.getCanvas();c=a.c
 c.scale(width/1024,width/1024)
 if s in (2,6):desk(s,f/24)
 else:
  if s in [3,5]:
   zoom=1+.109*ease(0,84,f) if s==3 else 1.145-.045*ease(4,83,f)
   c.translate(631,273);c.scale(zoom,zoom);c.translate(-631,-273)
  c.drawImageRect(actor,sk.Rect.MakeXYWH(0,-4.57,1024,585.14),sk.SamplingOptions(sk.FilterMode.kLinear))
  if s==4:
   import gaze
   push(0,-4.57,1024/1344);gaze.track(actor,f);pop()
  if s==8:
   boat(422,492,.63,True);boat(618,497,.79,False)
 return surf.makeImageSnapshot()
def render(s,width=2048):
 lo,hi=cuts[s-1:s+1]
 dest=root/'inputs'/('S%02d.mp4'%s)
 frames=None
 if s in [3,4,5,7,8]:
  data=json.loads((root/'drafts/timing.json').read_text('utf8'))[str(s)]
  src=root/data['source'];frames=data['frames'];assert len(frames)==hi-lo
  read=subprocess.Popen(['ffmpeg','-v','error','-i',str(src),'-f','rawvideo','-pix_fmt','bgra','-'],stdout=subprocess.PIPE)
  k=-1
 cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-video_size',f'{width}x{width*9//16}','-pix_fmt','bgra','-r','24','-i','-','-ss',str(lo/24),'-t',str((hi-lo)/24),'-i',str(root/'inputs/music.wav'),'-c:a','aac','-b:a','256k','-c:v','libx264','-crf','14','-preset','fast','-threads','4','-pix_fmt','yuv420p',str(dest)]
 with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
  pic=None
  for j in range(hi-lo):
   if frames is not None:
    while k<frames[j]:
     buf=read.stdout.read(1344*768*4);k+=1
     if k==frames[j]:
      pic=sk.Image.frombytes(buf,(1344,768),colorType=sk.kBGRA_8888_ColorType)
   proc.stdin.write(frame(s,j,pic,width).tobytes())
 if frames is not None:read.communicate()
 if proc.returncode:raise RuntimeError(s)
 print(s,flush=True)
if __name__=='__main__':
 if sys.argv[1]=='keys':
  for s,f in [(2,46),(2,75),(6,48),(6,61),(6,95)]:
   frame(s,f,None,880).save(str(root/f'drafts/push{s}-{f}.png'),sk.kPNG)
 else:
  for i in sys.argv[1:]:render(int(i))
