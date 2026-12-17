"""V3.8. Restore two in-shot transitions in existing frame slots, CPU-only."""
import os,sys,json
from pathlib import Path
os.environ["CUDA_VISIBLE_DEVICES"]="-1"
T=Path(__file__).resolve().parents[1]
OUT=T/'results/micro38'
TEST=T.parent/'t-20261217-193406-f97c435d'
GUIDE=TEST/'results/motion/guide.mp4'
sys.path.insert(0,str(TEST/'drafts'))
from inbetween import SRC,H,W,WEIGHTS,CASES,sha,load_rife,crop,resize,title,inspect,cv,np,torch,tensor,rife
from inbetween_mask import SHAPES,PROTECT,merge

def read(path,start,stop):
    cap=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert cap.isOpened()
    cap.set(cv.CAP_PROP_POS_FRAMES,start)
    frames={i:cap.read()[1] for i in range(start,stop)}
    cap.release()
    assert all(im is not None for im in frames.values())
    return frames

def guide():
    return {104+i:cv.resize(im[6:-6],(W,H),interpolation=cv.INTER_CUBIC) for i,im in read(GUIDE,9,16).items()}

@torch.inference_mode()
def between(model,a,b,t):
    z=model(tensor(a),tensor(b),timestep=float(t),scale_list=[8,4,2,1],training=False,fastmode=True,ensemble=True)
    rgb=z[0].clamp(0,1).mul(255).round().to(torch.uint8).permute(1,2,0).numpy()
    return cv.cvtColor(rgb,cv.COLOR_RGB2BGR)

# Make a temporary endpoint. Reuse the actor's very short closed lip from F115.
# All pixels in the actual F117 are untouched, as is F116's spoken vowel.
def closed_lips(src,f):
    assert f==117
    x,y=1338,431
    ref=src[f].copy()
    patch=src[115][424-38:424+38,1322-42:1322+42]
    m=np.zeros((76,84),np.uint8)
    cv.ellipse(m,(42,38),(34,31),0,0,360,255,-1)
    m=cv.GaussianBlur(m,(15,15),2.5)[:,:,None]/255.
    dst=ref[y-38:y+38,x-42:x+42]
    dst[:]=np.rint(patch*m+dst*(1-m)).astype(np.uint8)
    return ref

CROPS={113:(832,0,960,704),567:(384,0,1664,1152)}
def compose(model,src,a,b,t):
    box=CROPS[a]
    im=src[a].copy()
    ref=closed_lips(src,b) if a==113 else src[b]
    crop(im,box)[:]=between(model,crop(src[a],box),crop(ref,box),t)
    return im

POLYGONS = dict(SHAPES)
POLYGONS[113] = [(956,-100),(956,488),(1002,513),(1107,600),(1162,623),(1182,532),(1248,539),(1275,541),(1387,530),(1428,526),(1448,569),(1544,614),(1621,554),(1698,477),(1698,-100)]
def mask_for(a):
    mask=np.zeros((H,W),np.uint8)
    cv.fillPoly(mask,[np.array(POLYGONS[a],np.int32)],255)
    return cv.GaussianBlur(mask,(41,41),7)

def match(main,src,box,d=80):
    x,y,w,h=box
    gray=lambda z:cv.cvtColor(z,cv.COLOR_BGR2GRAY)
    patch=gray(src[y:y+h,x:x+w])
    search=gray(main[y-d:y+h+d,x-d:x+w+d])
    score=cv.matchTemplate(search,patch,cv.TM_CCOEFF_NORMED)
    _,s,_,(rx,ry)=cv.minMaxLoc(score)
    return round(s,3),rx-d,ry-d

# The two sides have different amounts of motion. A grey-value template
# match locates each eyelid directly in the RIFE pose. The closed lashes come
# from the same shot with integer translation and no stretching of the art.
LIDS={
 113:[((1295,300,116,58),[(1292,294),(1399,282),(1412,305),(1378,326),(1303,334),(1288,323)])],
 567:[((797,478,142,115),[(826,521),(888,505),(973,496),(1011,517),(985,586),(867,602),(831,566)]),
      ((1115,346,222,145),[(1104,420),(1260,364),(1313,354),(1341,380),(1273,451),(1114,506),(1093,486)])]
}
def lid_cleanup(im,source,a):
    im=im.copy()
    records=[]
    for region,pts in LIDS[a]:
        s,dx,dy=match(im,source,region,120)
        assert s>.7, (s,dx,dy)
        mask=np.zeros((H,W),np.uint8)
        cv.fillPoly(mask,[np.array(pts,np.int32)],255)
        mask=cv.GaussianBlur(mask,(19,19),3.6)
        x,y,w,h=cv.boundingRect(mask)
        m=mask[y:y+h,x:x+w,None]/255.
        dst=crop(im,(x+dx,y+dy,w,h))
        dst[:]=np.rint(m*crop(source,(x,y,w,h))+(1-m)*dst).astype(np.uint8)
        records.append(dict(score=s,dx=dx,dy=dy))
    return im,records

PROTECTED={
 113:[(550,175),(930,175),(930,934),(550,934)],
 567:[(0,521),(480,521),(540,591),(568,697),(685,820),(690,1160),(0,1160)]
}
LIPS_116=(1309,404,54,51)
def finalize(src,estimate,a,i):
    mask=mask_for(a)
    if i==116:
        lock=np.full((H,W),255,np.uint8)
        cv.ellipse(lock,(1337,452),(91,65),0,0,360,0,-1)
        mask=cv.min(mask,cv.GaussianBlur(lock,(19,19),3.5))
    result=merge(src[i],estimate,mask)
    diff=cv.absdiff(src[i],result)
    guard=np.zeros_like(mask)
    cv.fillPoly(guard,[np.array(PROTECTED[a],np.int32)],255)
    if i==116:
        crop(guard,LIPS_116)[:]=255
    assert not np.any(diff[guard>0]), i
    assert not np.any(diff[mask==0]), i
    assert not np.any(crop(diff,PROTECT[a])), i
    path=OUT/f"{i}.png"
    path.write_bytes(cv.imencode(".png",result,[cv.IMWRITE_PNG_COMPRESSION,4])[1].tobytes())
    reread=cv.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv.IMREAD_COLOR)
    assert np.array_equal(result,reread) and result.shape==(1152,2048,3)
    return result,dict(frame=i,png=path.name,sha256=sha(path),
        protected_max_absdiff=int(diff[guard>0].max()),outside_max_absdiff=int(diff[mask==0].max()),
        changed_px=int(np.count_nonzero(np.any(diff>0,axis=-1))))

def sheet(a,frames,face,labels):
    rows=[]
    for name,seq in labels:
        rows.append(np.hstack([title(resize(crop(seq[i],face),306,306),f"{name}  F{i}") for i in frames]))
    rows.append(np.hstack([title(resize(labels[-1][1][i],306,172),f"V3.8 full  F{i}") for i in frames]))
    (OUT/f"comparison_{a}.jpg").write_bytes(cv.imencode(".jpg",np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,96])[1].tobytes())

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    cv.setNumThreads(2)
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    model=load_rife()
    report=dict(base=str(SRC.relative_to(T.parent)),sha256=sha(SRC),guide_sha256=sha(GUIDE),
        rife47_weights_sha256=sha(WEIGHTS),cpu=True,frame_numbering="zero-based",input_and_output="OpenCV BGR uint8, 2048x1152",
        guide_usage="F113-117 mapped to guide 9-13. Pose review only. Guide is still blinking after the original F115 eye opening.",
        audio="no audio processing",shots=[])
    for lo,hi,a,b,face,hand in CASES:
        last=117 if a==113 else b
        src=read(SRC,a,last+1)
        indices=range(a,last+1)
        old=src.copy()
        new=src.copy()
        for k,z in enumerate(rife(model,src[a],src[b],b-a,1),a+1):
            old[k]=merge(src[k],z,mask_for(a))
        info=dict(anchors=[a,last],face_xywh=face,mask=POLYGONS[a],guard=PROTECTED[a],frames=[])
        for i,t in zip(range(a+1,last),(.30,.65,.58) if a==113 else (.30,.68)):
            if i==116:
                # Blend eye and hair movement from the two immediately adjacent poses.
                # Lock the original vowel and its surroundings in finalize().
                box=CROPS[a]
                est=src[i].copy()
                crop(est,box)[:]=between(model,crop(new[115],box),crop(src[117],box),t)
            else:
                est=compose(model,src,a,last,t)
            if i==a+1:
                est,info["lid_matches"]=lid_cleanup(est,src[a],a)
            new[i],record=finalize(src,est,a,i)
            record.update(rife_t=t,left=115 if i==116 else a,right=last)
            info["frames"].append(record)
        if a==113:
            info["original_lip_lock_xywh"]=LIPS_116
            info["mouth_reference"]="F115 closed lip guides F114-115. F116 original open mouth verified pixel-exact."
            row=[("V3.7",src),("H3 guide",guide()),("RIFE base",old),("V3.8",new)]
        else:
            row=[("V3.7",src),("RIFE base",old),("V3.8",new)]
        info["face_step_luma"]={name:inspect([seq[i] for i in indices],face) for name,seq in row}
        sheet(a,indices,face,row)
        print(a,info["face_step_luma"],flush=True)
        report["shots"].append(info)
    (OUT/"checks.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
