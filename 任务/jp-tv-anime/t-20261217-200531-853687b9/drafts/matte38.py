"""CPU-only IS-Net Anime extraction for the turn-back shot. Zero-based indices."""
import sys,os,json,hashlib
from pathlib import Path
T=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T.parent/'t-20261217-165543-d3a82dd2/drafts/matte'))
from analyze import MODEL,estimate,ort,np,Image
import cv2 as cv
cv.setNumThreads(2)
CACHE=Path("E:/AI/AnimeVoiceLocal/QA")/T.name/"visual/matte38"
OUT=T/"results/mattes"
W,H=1344,768
def cpu():
 model=MODEL.read_bytes()
 if hashlib.sha256(model).hexdigest()!="f15622d853e8260172812b657053460e20806f04b9e05147d49af7bed31a6e99":
   raise ValueError("isnet-anime.onnx SHA-256 failed")
 opts=ort.SessionOptions()
 opts.intra_op_num_threads=3
 opts.inter_op_num_threads=1
 opts.enable_mem_pattern=False
 opts.enable_cpu_mem_arena=False
 opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
 sess=ort.InferenceSession(model,opts,providers=["CPUExecutionProvider"])
 if sess.get_providers()!=["CPUExecutionProvider"]:
  raise RuntimeError("CPU execution only")
 return sess
def key(tag):
 path=T/'inputs/keys/turn.png' if tag=='turn' else T/'results/retake'/f'{tag}.png'
 return Image.open(path).convert("RGB").resize((W,H),Image.Resampling.LANCZOS)


Y,X=np.ogrid[:H,:W]
def kernel(w,h=None):
 return cv.getStructuringElement(cv.MORPH_ELLIPSE,(w,h or w))
def fillpoly(points):
 return cv.fillPoly(np.zeros((H,W),np.uint8),[np.int32(points)],1)>0
def blur(im,r):
 return cv.GaussianBlur(im.astype(np.float32),(0,0),r)
def ramp(im,a,b):
 return ((im.astype(np.float32)-a)/(b-a)).clip(0.,1.)
def close(im,d,h=None):
 return cv.morphologyEx(im.astype(np.uint8),cv.MORPH_CLOSE,kernel(d,h))>0
def expand(im,d):
 return cv.dilate(im.astype(np.uint8),kernel(d))>0
def major(im,area):
 n,m,stats,center=cv.connectedComponentsWithStats(im.astype(np.uint8))
 return (m>0)&(stats[m,4]>=area)
def runs(s):
 changes=np.diff(np.r_[0,s,0].astype(np.int8))
 return zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1))
def support(rgb,raw,verbose=False):
 r,g,b=cv.split(rgb)
 prior=expand(raw>43,21)
 region=fillpoly([(605,530),(1000,530),(1030,632),(1022,767),(614,767)])
 dark=(r<149)&(g<107)&(b<101)&region
 grain=(g<59)&(b<78)&(r<136)
 hard=major(close(dark,7),450)
 seat=hard&prior
 # Find the outer leg clusters under the rim, independently of hair and shoes.
 density=(seat[681:725]).sum(axis=0)
 ranges=[(a,b) for a,b in runs(density>9) if b-a>8]
 if verbose:print(ranges)
 contacts=[]
 for left,right in ranges:
  z=max(left-30,600)
  k=min(right+10,1035)
  narrow=grain[:,z:k]&seat[:,z:k]&(raw[:,z:k]>67)
  hits=np.flatnonzero(narrow.sum(axis=1)>=4)
  if len(hits)==0:continue
  bottom=int(hits[-1])
  if bottom<668:continue
  rows,cols=np.where(narrow[bottom-4:bottom+1])
  x=round(z+np.median(cols),2)
  if verbose:print('foot',left,right,'landing',x,bottom)
  contacts.append((float(x),bottom))
 return contacts,seat


# Two poses of the same carved stool. Contacts and floor hold-outs are
# measured on the supplied reference poses after fitting to source pixels.
FEET={
 'look_back':(
  ((672,663,90,98),(699,757),[(674,699),(746,696),(718,739),(705,757),(694,758),(687,753),(687,737)]),
  ((811,661,107,101),(865,759),[(838,689),(903,689),(886,730),(869,759),(857,760),(855,756),(857,739),(863,726),(852,725),(843,750),(832,750),(828,744)])),
 'turn':(
  ((672,659,89,100),(699,753),[(684,686),(753,686),(715,741),(705,753),(693,754),(688,749),(688,735)]),
  ((812,658,106,102),(865,757),[(837,689),(907,689),(875,752),(866,758),(857,758),(855,755),(858,737),(863,724),(854,724),(845,746),(832,746),(829,740)]))
}
from functools import lru_cache
@lru_cache(maxsize=2)
def grey_ref(tag):
 return cv.cvtColor(np.asarray(key(tag)),cv.COLOR_RGB2GRAY)
def locate(gray,reference,box):
 x,y,w,h=box
 query=gray[max(0,y-78):y+h+40,x-108:x+w+110]
 patch=reference[y:y+h,x:x+w]
 scores=cv.matchTemplate(query,patch,cv.TM_CCOEFF_NORMED)
 _,s,_,(u,v)=cv.minMaxLoc(scores)
 return (round(s,4),u-108,v-78)
def clip_legs(rgb,alpha,center,verbose):
 gray=cv.cvtColor(rgb,cv.COLOR_RGB2GRAY)
 matches=[]
 for leg in (0,1):
  best=max((locate(gray,grey_ref(tag),poses[leg][0]),tag) for tag,poses in FEET.items())
  matches.append(best)
 if verbose: print('foot matches',matches)
 if min(m[0][0] for m in matches)<.66:
  return alpha,center
 points=[]
 for leg,((s,dx,dy),tag) in enumerate(matches):
  (x,y,w,h),contact,outline=FEET[tag][leg]
  points.append((contact[0]+dx,contact[1]+dy))
  inside=blur(fillpoly(np.int32(outline)+[dx,dy]),.72)
  rect=(X>x+dx-16)&(X<x+dx+w+16)&(Y>=717+dy)
  alpha[rect]*=inside[rect]
 return alpha,np.mean(points,axis=0).tolist()


SOLES={
 'look_back':((375,665,191,102),[(375,667),(567,667),(564,698),(559,717),(537,736),(511,766),(502,767),(504,760),(521,729),(489,748),(470,750),(414,731),(382,713)]),
 'turn':((380,664,208,100),[(373,655),(606,655),(585,730),(573,738),(546,755),(535,782),(510,784),(534,750),(504,766),(485,766),(450,758),(428,751),(397,743),(366,735)])
}
def sole_filter(rgb,alpha,verbose):
 gray=cv.cvtColor(rgb,cv.COLOR_RGB2GRAY)
 (s,dx,dy),tag=max((locate(gray,grey_ref(t),a),t) for t,(a,b) in SOLES.items())
 if verbose: print('shoes',tag,s,dx,dy)
 if s<.81:return alpha
 box,points=SOLES[tag]
 outline=np.int32(points)+[dx,dy]
 inside=blur(fillpoly(outline),.85)
 rect=(X>360+dx)&(X<605+dx)&(Y>=680+dy)
 alpha[rect]*=inside[rect]
 if tag=='look_back':
  heel=np.int32([(526,719),(551,716),(553,719),(533,736),(511,765),(504,765),(505,762),(525,731)])+[dx,dy]
  alpha=np.maximum(alpha,blur(fillpoly(heel),.8))
 return alpha


def matte(rgb,raw,verbose=False):
 r,g,b=[t.astype(np.float32) for t in cv.split(rgb)]
 contacts,seat=support(rgb,raw,verbose)
 center=None
 if len(contacts)>=2:
  left,right=contacts[0],contacts[-1]
  center=[round((left[0]+right[0])*.5,2),round((left[1]+right[1])*.5,2)]
 # Isolate actor and seat, suppress faint crockery from the matte.
 body=major(raw>72,5600)
 support_body=expand(body,7)
 alpha=ramp(raw,49,213)*support_body
 alpha[(X>1107)&(Y>360)]=0.
 # Gold shoe heel and trim, excluding the streaked floor.
 shoes=fillpoly([(105,454),(524,423),(595,585),(590,767),(225,767)])
 gold=(r-g>12)&(g-b>7)&(g<142)&(r<195)&shoes&expand(raw>95,5)
 trim=major(close(gold,3),30)&(raw>74)
 alpha=np.maximum(alpha,blur(trim,.78))
 alpha=sole_filter(rgb,alpha,verbose)
 # Retain carved dark legs. Stop at the foot tips, above their reflection.
 legs=seat & (raw>111)
 alpha=np.maximum(alpha,blur(legs,.76))
 alpha,center=clip_legs(rgb,alpha,center,verbose)
 # Transparent wing membranes are pink against the cooler windows. Let
 # the destination show through there, retaining bright gold outlines.
 roi=fillpoly([(345,144),(691,146),(878,265),(839,367),(618,488),(447,534),(347,368)])
 pink=roi&(r>148)&(r-g>17)&(b-g>0)&(r+b-2*g>26)&(raw>132)
 membrane=blur(major(close(pink,19,9),430),2.1)*ramp(r+b-2*g,2,25)
 alpha*=1-.205*membrane
 gap=fillpoly([(784,207),(825,180),(922,200),(868,290),(848,290),(805,250)])
 alpha*=1-gap*ramp(b-r,9,22)*ramp(242.-raw,0,50)
 return np.rint(alpha.clip(0.,1.)*255).astype(np.uint8),center


from shoe38 import DELTA,clean_shoe
def heel_mask(alpha,i):
 alpha=alpha.astype(np.float32)/255.
 # The sole on the clean source frame is outlined through the frame edge.
 # Transfer it with the same translation as clean_shoe(). Preserve the
 # actual lower-leg animation above the shoe.
 if i>=7:
  dx,dy=DELTA.get(i,(0,0))
  outline=np.int32([(522,657),(607,661),(603,678),(590,690),(586,710),
   (578,735),(560,746),(542,760),(536,766),(525,766),(525,763),(542,739),(515,755),(506,760),
   (494,764),(469,764),(447,759),(430,752),(411,748),(394,741),(388,736),(391,733),
   (418,722),(448,711),(473,697),(500,678)])+[dx,dy]
  shoe=blur(fillpoly(outline),.77)
  # Keep the top of the instep from the neural trimap where visible.
  f=ramp(Y,666+dy,687+dy)*ramp(X,621+dx,599+dx)
  f=np.maximum(f,(X<430+dx)*ramp(Y,635,660))
  f*=X>=335
  alpha=alpha*(1.-f)+f*shoe
 else:
  dx,dy=[(0,0),(0,0),(0,0),(2,3),(2,3),(8,7),(8,7)][i]
  heel=np.int32([(530,715),(554,718),(542,728),(511,766-dy),(502,765-dy),(505,758),(518,738)])+[dx,dy]
  alpha=np.maximum(alpha,blur(fillpoly(heel),.9))
 return np.uint8(np.rint(255*alpha))


def frames(tag,n):
 src=T/'results/retake'/f'{tag}.mp4'
 cache=CACHE/hashlib.sha256(src.read_bytes()).hexdigest()[:18]
 cache.mkdir(exist_ok=True,parents=True)
 cap=cv.VideoCapture(str(src),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 if not cap.isOpened():raise ValueError(f'cannot open {src}')
 sess=None
 try:
  for i in range(n):
   ok,bgr=cap.read()
   if not ok or bgr.shape!=(H,W,3):raise ValueError(f'expected {W}x{H} at frame {i}')
   rgb=cv.cvtColor(bgr,cv.COLOR_BGR2RGB)
   pred=cache/f"isnet_{i:03}.png"
   if not pred.is_file():
    if sess is None: sess=cpu()
    estimate(sess,Image.fromarray(rgb)).save(pred)
   raw=np.asarray(Image.open(pred).convert("L"))
   yield i,rgb,raw
 finally:
  cap.release()

def show(rgb,alpha,foot,dst):
 a=alpha[:,:,None].astype(np.float32)/255
 check=np.uint8(a*rgb+(1.-a)*np.float32([54,79,93]))
 cv.circle(check,tuple(map(round,foot)),5,(252,0,0),2)
 Image.fromarray(check).save(dst)

def run(tag,n,preview=False):
 if n<1 or n>39:raise ValueError('expected 1..39 frames')
 if tag not in ('turn_back','turn_pair'):raise ValueError('requires turn_back or turn_pair')
 CACHE.mkdir(exist_ok=True,parents=True)
 donor_cap=cv.VideoCapture(str(T/'results/retake'/f'{tag}.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 donor_cap.set(cv.CAP_PROP_POS_FRAMES,29)
 donor=donor_cap.read()[1][:,:,::-1]
 donor_cap.release()
 feet=[]
 masks=[]
 for i,rgb,p in frames(tag,n):
  alpha,point=matte(rgb,p,preview)
  if tag=='turn_back':
   rgb=clean_shoe(rgb,i,donor)
   alpha=heel_mask(alpha,i)
  if not point and not preview:raise ValueError(f'leg contact check failed at {i}')
  show(rgb,alpha,point or (0,0),CACHE/f'{tag}_check{i:03}.png')
  assert alpha.shape==(H,W) and alpha.dtype==np.uint8
  assert alpha.min()==0 and alpha.max()==255
  feet.append(point)
  masks.append(alpha)
  print(tag,i,point,flush=True)
 if preview:return
 OUT.mkdir(exist_ok=True,parents=True)
 for i,alpha in enumerate(masks):
  path=OUT/f'{i:03}.png'
  Image.fromarray(alpha).save(path)
  with Image.open(path) as im:
   assert im.mode=='L' and np.array_equal(np.asarray(im),alpha)
 (OUT/'feet.json').write_text(json.dumps(feet)+'\n',encoding='utf8')

if __name__=='__main__':
 run(sys.argv[1],int(sys.argv[2]),'--preview' in sys.argv)
