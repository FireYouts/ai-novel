"""RIFE 4.7 head-only synthesis using FFmpeg maskedmerge in planar RGB."""
from inbetween import (CASES, FF, H, OUT, SRC, W, crop, cv, inspect, json,
                       load_rife, np, resize, rife, save, sha, subprocess, title, torch)

# Draw in source pixels. Follow the area around the head through both poses.
# Top/bottom points outside the canvas keep the falloff off screen.
SHAPES = {
    113: [(960,-100),(960,420),(960,474),(1050,503),(1165,554),
          (1277,554),(1394,550),(1498,568),(1610,526),(1655,499),(1655,-100)],
    567: [(500,-100),(480,320),(510,480),(557,597),(640,668),(730,768),
          (737,911),(817,1034),(879,1230),(1120,1230),(1120,935),(1450,918),
          (1525,934),(1563,1220),(1720,1220),(1777,930),(1920,848),(2148,818),(2148,-100)]
}
# Rectangles include moving fingers and watch. These are independently checked.
PROTECT = {113:(604,205,325,517),567:(0,529,514,623)}

def merge(source,candidate,mask):
    def planar(im):
        return np.ascontiguousarray(im[:,:,[1,0,2]].transpose(2,0,1))
    pipe=np.concatenate((planar(source),planar(candidate),np.repeat(mask[None],3,axis=0)),axis=2)
    chain=("[0:v]split=3[x][y][z];[x]crop=iw/3:ih:0:0[a];"
           "[y]crop=iw/3:ih:iw/3:0[b];[z]crop=iw/3:ih:2*iw/3:0[c];"
           "[a][b][c]maskedmerge")
    cmd=FF+["-f","rawvideo","-pix_fmt","gbrp","-s",f"{3*W}x{H}","-framerate","24","-i","pipe:0",
            "-filter_complex_threads","2","-filter_complex",chain,"-f","rawvideo","-pix_fmt","gbrp","pipe:1"]
    raw=subprocess.run(cmd,input=pipe.tobytes(),check=True,capture_output=True).stdout
    return np.ascontiguousarray(np.frombuffer(raw,np.uint8).reshape(3,H,W)[[1,0,2]].transpose(1,2,0))

def roi(im,box):
    x,y,w,h=box
    return resize(crop(im,(x,y,w,h)),418,418)

def clip_view(im, face, hand, i, label):
    upper=resize(im,832,468)
    lower=resize(np.hstack([roi(im,hand),roi(im,face)]),832,416)
    return title(np.vstack([upper,lower]),f"{label}   F{i:03d}")

def main():
    import inbetween as ib
    OUT.mkdir(parents=True,exist_ok=True)
    cv.setNumThreads(2)
    torch.set_num_threads(5)
    torch.set_num_interop_threads(1)
    model=load_rife()
    report={"source_sha256":sha(SRC),"blend":"FFmpeg maskedmerge, gbrp 8-bit","scale":1,
            "kernel":"41x41 gaussian sigma=7","shots":[]}
    cap=cv.VideoCapture(str(SRC),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    movies=[]
    for lo,hi,a,b,face,hand in CASES:
        cap.set(cv.CAP_PROP_POS_FRAMES,lo)
        original={i:cap.read()[1] for i in range(lo,hi)}
        result=original.copy()
        mask=np.zeros((H,W),np.uint8)
        cv.fillPoly(mask,[np.array(SHAPES[a],np.int32)],255)
        mask=cv.GaussianBlur(mask,(41,41),7)
        outside=mask==0
        inside=mask==255
        shot=dict(anchors=[a,b],protected_xywh=PROTECT[a],polygon=SHAPES[a],frames=[])
        # The region covers the head, with the room immediately behind moving hair.
        rows=[]
        seams=[]
        for i,new in enumerate(rife(model,original[a],original[b],b-a,1),a+1):
            before=original[i]
            final=merge(before,new,mask)
            dif=cv.absdiff(before,final)
            guard=crop(dif,PROTECT[a])
            assert not np.any(dif[outside])
            assert not np.any(guard)
            assert not np.any(cv.absdiff(new,final)[inside])
            result[i]=final
            detail=final[402:666,895:1690] if a==113 else final[828:1152,645:1935]
            seams.append(title(detail,f"Seam at native resolution   F{i}"))
            shot["frames"].append(dict(frame=i,outside_pixel_count=int(outside.sum()),
                outside_changed_px=int(np.count_nonzero(dif.max(2)[outside])),
                protected_changed_px=int(np.count_nonzero(guard.max(2)))))
            proof=final.copy()
            boundary,_=cv.findContours((mask>0).astype(np.uint8),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
            cv.drawContours(proof,boundary,-1,(74,215,231),3)
            boundary,_=cv.findContours(inside.astype(np.uint8),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
            cv.drawContours(proof,boundary,-1,(246,226,20),3)
            rows.append(np.hstack([title(resize(frame,608,342),f"{label}   F{i}")
                                   for label,frame in [("Original",before),("RIFE + maskedmerge",final),("Mask edges",proof)]]))
        save(f"mask_{a}.jpg",np.vstack(rows))
        save(f"seam_{a}.jpg",np.vstack(seams))
        span=[result[i] for i in range(a,b+1)]
        shot["face"]=inspect(span,face)
        shot["hand"]=inspect(span,hand)
        for j in range(lo,hi):
            if not a<j<b:
                assert result[j] is original[j]
        report["shots"].append(shot)
        print(shot["frames"],flush=True)
        detail={113:(520,165,525,525),567:(0,442,710,710)}[a]
        movies.append([np.hstack([clip_view(stream[i],face,detail,i,label)
                                  for stream,label in [(original,"Original"),(result,"Head only   /   RIFE 4.7 + maskedmerge")]])
                       for i in range(lo,hi)])
    cap.release()
    report["movie"]=ib.export(movies,"head_only.mp4")
    (OUT/"mask_metrics.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":
    main()
