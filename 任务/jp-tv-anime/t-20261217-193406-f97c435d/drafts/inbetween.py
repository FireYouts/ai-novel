"""Two in-shot blink transitions. Keep both anchors, 24 fps and all edit points."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import ModuleType
from unittest.mock import patch

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
import cv2 as cv
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT.parent / "t-20261217-182355-2b80df5b/exports/v001/film.mp4"
COMFY = Path(os.environ.get("TV_ANIME_COMFY_DIR", "E:/ComfyUI-aki-v1/ComfyUI-aki-v1.7/ComfyUI"))
EXT = COMFY / "custom_nodes/comfyui-frame-interpolation"
ARCH = EXT / "vfi_models/rife/rife_arch.py"
WEIGHTS = EXT / "ckpts/rife/rife47.pth"
OUT = ROOT / "results/inbetween"
EXP = ROOT / "exports/inbetween"
W, H, FPS = 2048, 1152, 24
# cut bounds exclusive at end, anchors, boxes in source coordinates
CASES = [
    (103,127,113,116,(900,0,800,800),(557,198,426,540)),
    (564,576,567,570,(545,0,1040,1040),(0,346,619,806)),
]
MCI = "minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bilat:me=epzs:vsbmc=1:scd=none"
LABELS = ["Original", "FFmpeg MCI", "RIFE 4.7 s1", "RIFE 4.7 s0.5"]
FF = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-threads", "2", "-filter_threads", "2"]
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def load_rife():
    # This standalone CPU test needs only the device chooser in rife_arch.
    # Avoid ComfyUI's automatic import of GPU-only Triton kernels.
    device_helper = ModuleType("comfy.model_management")
    device_helper.get_torch_device = lambda: torch.device("cpu")
    module_spec = importlib.util.spec_from_file_location("rife_arch",ARCH)
    impl = importlib.util.module_from_spec(module_spec)
    with patch.dict(sys.modules, {"comfy.model_management": device_helper}):
        module_spec.loader.exec_module(impl)
    assert impl.device.type=="cpu"
    model = impl.IFNet(arch_ver="4.7")
    model.load_state_dict(torch.load(WEIGHTS,map_location="cpu",weights_only=True))
    return model.eval().cpu()

def tensor(bgr):
    return torch.from_numpy(cv.cvtColor(bgr, cv.COLOR_BGR2RGB)).permute(2,0,1).unsqueeze(0).float()/255

@torch.inference_mode()
def rife(model, a, b, span, scale):
    x,y=tensor(a),tensor(b)
    for i in range(1,span):
        z=model(x,y,timestep=i/span,scale_list=[int(v/scale) for v in (8,4,2,1)],
                training=False,fastmode=True,ensemble=True)
        rgb=z[0].clamp(0,1).mul(255).round().to(torch.uint8).permute(1,2,0).numpy()
        yield cv.cvtColor(rgb,cv.COLOR_RGB2BGR)

def mci(a,b,span):
    # Give the filter two copies of each endpoint as context. Only retain interior output.
    stream = a.tobytes()*2 + b.tobytes()*2
    cmd=FF+["-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-framerate",f"{FPS}/{span}","-i","pipe:0",
            "-vf","format=yuv444p,"+MCI,"-fps_mode","passthrough","-f","rawvideo","-pix_fmt","bgr24","pipe:1"]
    raw=subprocess.run(cmd,input=stream,capture_output=True,check=True).stdout
    out=np.frombuffer(raw,np.uint8).reshape(-1,H,W,3)
    assert len(out)>=2*span+1
    for actual,ref in ((out[span],a),(out[span*2],b)):
        assert cv.mean(cv.absdiff(actual,ref))[0]<2
    return out[span+1:2*span]

def crop(im,box):
    x,y,w,h=box
    return im[y:y+h,x:x+w]

def resize(im,w,h):
    return cv.resize(im,(w,h),interpolation=cv.INTER_AREA)

def title(im,s):
    canvas=cv.copyMakeBorder(im,32,0,0,0,cv.BORDER_CONSTANT,value=(45,29,19))
    cv.putText(canvas,s,(10,22),cv.FONT_HERSHEY_SIMPLEX,.54,(225,239,246),1,cv.LINE_AA)
    return canvas

def save(name,im):
    (OUT/name).write_bytes(cv.imencode(".jpg",im,[cv.IMWRITE_JPEG_QUALITY,96])[1].tobytes())

def inspect(seq,box):
    lumas=[cv.cvtColor(crop(im,box),cv.COLOR_BGR2GRAY) for im in seq]
    steps=[round(float(np.mean(cv.absdiff(i,j))),3) for i,j in zip(lumas,lumas[1:])]
    return dict(delta_Y8=steps,peak=max(steps))

def review_clip(views, lo,hi,box):
    frames=[]
    for i in range(lo,hi):
        row=[]
        for name,seq in zip(LABELS,views):
            full=resize(seq[i],448,252)
            x,y,w,h=box
            detail=resize(seq[i][max(0,y):y+h,x:x+w],448,448)
            row.append(title(np.vstack((full,detail)), f"{name}   F{i:03d}"))
        frames.append(np.hstack(row))
    return frames

def export(clips,filename="blink.mp4"):
    EXP.mkdir(parents=True,exist_ok=True)
    target=EXP/filename
    frame=clips[0][0]
    h,w=title(frame,"").shape[:2]
    cmd=FF+["-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{w}x{h}","-framerate","24","-i","pipe:0",
            "-c:v","libx264","-threads","3","-crf","16","-preset","fast","-pix_fmt","yuv420p","-an","-movflags","+faststart",str(target)]
    count=0
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for frames in clips:
            for mult in (1,1,4):
                for frame in frames:
                    tile=title(frame,"1x  /  24 fps" if mult==1 else "0.25x  /  inspection only")
                    assert tile.shape==(h,w,3)
                    proc.stdin.write(tile.tobytes()*mult)
                    count+=mult
        proc.stdin.close()
        assert proc.wait()==0
    cap=cv.VideoCapture(str(target),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert cap.get(cv.CAP_PROP_FPS)==FPS
    n=0
    while cap.read()[0]:
        n+=1
    assert n==count
    cap.release()
    return dict(file=target.name,frames=count,sha256=sha(target),sequence_per_shot=["1x","1x","0.25x"])

def main():
    cv.setNumThreads(2)
    torch.set_num_threads(5)
    torch.set_num_interop_threads(1)
    OUT.mkdir(parents=True,exist_ok=True)
    EXP.mkdir(parents=True,exist_ok=True)
    print("Loading RIFE on CPU",flush=True)
    model=load_rife()
    report=dict(source_sha256=sha(SRC),device="cpu",fps=24,model_sha256=sha(WEIGHTS),arch_sha256=sha(ARCH),
                ffmpeg=subprocess.check_output(["ffmpeg","-version"]).decode().splitlines()[0],
                torch=torch.__version__,filter=MCI,cases=[])
    movies=[]
    cap=cv.VideoCapture(str(SRC),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert cap.get(cv.CAP_PROP_FPS)==FPS and int(cap.get(7))==768
    for lo,hi,a,b,face,hand in CASES:
        cap.set(cv.CAP_PROP_POS_FRAMES,lo)
        original={i:cap.read()[1] for i in range(lo,hi)}
        assert all(x.shape==(H,W,3) for x in original.values())
        print("Interpolating",a,b,flush=True)
        views=[original]
        costs={}
        methods=(mci,lambda x,y,k:rife(model,x,y,k,1),lambda x,y,k:rife(model,x,y,k,.5))
        for name,fn in zip(LABELS[1:],methods):
            t=time.perf_counter()
            frames=original.copy()
            output=list(fn(original[a],original[b],b-a))
            assert len(output)==b-a-1
            for offset,im in enumerate(output,1):
                frames[a+offset]=im
            assert all(frame is original[k] for k,frame in frames.items() if not a<k<b)
            views.append(frames)
            costs[name]=round(time.perf_counter()-t,2)
            print(name,costs[name],flush=True)
        case=dict(bounds_exclusive=[lo,hi],anchors=[a,b],runtime_seconds=costs)
        for region,box in (("face",face),("hand",hand)):
            rows=[]
            case[region]=dict(box_xywh=box)
            for name,seq in zip(LABELS,views):
                span=[seq[j] for j in range(a,b+1)]
                case[region][name]=inspect(span,box)
                h=312
                w=round(h*box[2]/box[3])
                rows.append(np.hstack([title(resize(crop(im,box),w,h),f"{name}   F{a+i:03d}") for i,im in enumerate(span)]))
            save(f"{region}_{a}.jpg",np.vstack(rows))
        report["cases"].append(case)
        movies.append(review_clip(views,lo,hi,face))
    cap.release()
    report["movie"]=export(movies)
    (OUT/"metrics.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(report["movie"])
if __name__=="__main__":
    main()
