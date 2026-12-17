"""Read only the encoded clips. Source-driven motion compensation is for QA only."""
import json, subprocess as sp, sys
from pathlib import Path
import cv2
import numpy as np
from scipy import ndimage as nd
from compare import ROOT, ROUTES, HOLDS, sha, probe, finish

PREVIOUS = ROOT.parent/"t-20261217-084954-0e5fdc77/exports/profile-D.mp4"
ACTIVE = [n for n in range(20) if n not in HOLDS]
X,Y,W,H=352,64,1184,752
# HD coordinates. Same windows for all routes, large enough for the small profile motion.
BOXES = dict(eye=[638,346,790,483], bangs=[583,142,870,337],
             cheek=[602,492,859,642], ear=[970,342,1116,574], hair=[1128,203,1398,600])
def data(path):
    vf=f"scale=2048:1152:flags=lanczos:in_color_matrix=bt709,format=rgb24,crop={W}:{H}:{X}:{Y}"
    raw=sp.check_output(["ffmpeg","-v","error","-i",path,"-map","0:v","-frames:v","21",
                         "-vf",vf,"-fps_mode","passthrough","-f","rawvideo","-"])
    rgb=np.frombuffer(raw,np.uint8).reshape(21,H,W,3).astype(np.float32)
    return .2126*rgb[:,:,:,0]+.7152*rgb[:,:,:,1]+.0722*rgb[:,:,:,2]

def inspect(path):
    v,a = probe(path)
    finish.timing(path,54)
    assert finish.audio_hash(path)==finish.audio_hash(ROUTES[0])
    assert v["avg_frame_rate"]=="24/1" and int(v["nb_read_frames"])==54
    assert (v["width"],v["height"])==((1024,576) if path==ROUTES[0] else (2048,1152))
    assert v["color_space"]=="bt709" and v["color_range"]=="tv"
    out=sp.check_output(["ffmpeg","-nostdin","-v","error","-i",path,"-map","0:v","-fps_mode",
                         "passthrough","-f","framehash","-"]).decode()
    h=[line.split(",")[-1] for line in out.splitlines() if not line.startswith("#")]
    same=[i for i in range(1,54) if h[i]==h[i-1]]
    if path!=ROUTES[0]:
        assert same==HOLDS,(str(path),set(same)^set(HOLDS))
    return dict(sha256=sha(path),aac_adts=finish.audio_hash(path),frame_pts="n/24",decoded_holds=same)

def contour(y):
    # Retain the previous profile test's nose and outer ear windows on the HD canvas.
    result=[]
    for n in ACTIVE+[20]:
        im=region(y[n],(500,100,1180,800))
        mark=nd.label(im[372:503,:260]>125)[0]
        assert mark[73,221]>0
        left=int(np.where(mark==mark[73,221])[1].min())+500
        ear=nd.binary_opening(im[223:448,452:642]>125,iterations=2)
        labels=nd.label(ear)[0]
        right=int(np.where(labels==np.bincount(labels.ravel())[1:].argmax()+1)[1].max())+952
        result.append([left,right,right-left])
    return np.asarray(result)

def flows(y):
    yy,xx=np.indices((H,W),np.float32)
    coords=np.stack([xx,yy],axis=2)
    dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    result=[]
    for i,j in zip(ACTIVE,ACTIVE[1:]+[20]):
        a,b=[np.rint(y[n]).astype(np.uint8) for n in [i,j]]
        pos=coords+dis.calc(b,a,None)
        inv=dis.calc(a,b,None)
        valid=np.linalg.norm(pos+cv2.remap(inv,pos,None,cv2.INTER_LINEAR)-coords,axis=2)<1.5
        result.append((i,j,pos,valid))
    return result

def region(frame,box):
    x,y,r,b=box
    return frame[y-Y:b-Y,x-X:r-X]

def measure(y,maps):
    records={}
    for name,box in BOXES.items():
        line=[]
        for n in ACTIVE:
            p=region(y[n],box)
            dy,dx=np.gradient(cv2.GaussianBlur(p,(0,0),.6))
            line.append(float(np.percentile(np.hypot(dx,dy),97)))
        records[name]=dict(contrast_p97=round(float(np.mean(line)),3),aligned_abs=[],coverage=[])
    for i,j,pos,mask in maps:
        err=np.abs(y[j]-cv2.remap(y[i],pos,None,cv2.INTER_LINEAR))
        for name,box in BOXES.items():
            valid=region(mask,box)
            records[name]["aligned_abs"].append(round(float(region(err,box)[valid].mean()),3))
            records[name]["coverage"].append(round(float(valid.mean()),3))
    for stats in records.values():
        vals=stats["aligned_abs"]
        stats["handoff"]=vals[-1]
        stats["mean_profile"]=round(float(np.mean(vals[:-1])),3)
        stats["max_profile"]=max(vals[:-1])
        stats["max_frame"]=ACTIVE[1:][int(np.argmax(vals[:-1]))]
    return records

def main():
    cv2.setNumThreads(4)
    report=dict(boxes_xyxy=BOXES,active=ACTIVE,handoff=[19,20],profile_pairs=len(ACTIVE)-1,
                method="Same backward DIS flow from source Y for every decoded route. "
                       "Mask forward/back disagreement >= 1.5 px. Average absolute luma error in 0-255. "
                       "F18 represents held F19. Sharpness, occlusion, drawing and motion affect this quantity. "
                       "No pass/fail threshold. The previous D export is diagnostic only.",
                opencv=cv2.__version__,routes={})
    original=data(ROUTES[0])
    maps=flows(original)
    base=contour(original)
    for path in ROUTES+[PREVIOUS]:
        if "--partial" in sys.argv and not path.exists():
            continue
        quality=inspect(path) if path!=PREVIOUS else dict(sha256=sha(path))
        frames=data(path)
        quality["regions"]=measure(frames,maps)
        coords=contour(frames)
        error=coords-base
        delta=np.diff(error,axis=0)
        quality["outline"]=dict(frames=ACTIVE+[20],nose_ear_width=coords.tolist(),
                                max_abs_profile_error_px=np.abs(error[:-1]).max(axis=0).tolist(),
                                peak_extra_step_px=np.abs(delta[:-1]).max(axis=0).tolist(),
                                extra_handoff_px=delta[-1].tolist())
        print(quality["outline"]["peak_extra_step_px"],quality["outline"]["extra_handoff_px"])
        report["routes"][path.stem]=quality
        print(path.stem, len(quality.get("decoded_holds",[])),
              {k:[v["mean_profile"],v["max_profile"],v["max_frame"],v["handoff"],v["contrast_p97"]]
               for k,v in quality["regions"].items()},flush=True)
    if "--partial" not in sys.argv:
        (ROOT/"results/continuity.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":
    main()
