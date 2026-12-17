"""Run Ezsynth's two single-key passes on the soft profile, using the local EbSynth DLL."""
import json, os, sys, time, subprocess as sp
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

from gaia import SRC, PLAN, ROOT, aac, probe, sha, enhance
from key import KEY, W, H, X, Y, DEST as DRAWING, GUIDE
CACHE = Path(os.getenv("EBSYNTH_CACHE", "E:/AI/AnimeUpscaleCache/EbSynth"))
VERSION = "b198f2d7051eee542c4efc51c2d43dc442630bbf"
EZ = CACHE/("Ezsynth-"+VERSION[:8])
sys.path[:0] = [str(EZ), str(CACHE/"pydeps")]
TARGET = ROOT/"exports/ebsynth.mp4"
REPORT = ROOT/"results/ebsynth.json"
HOLDS = json.loads(PLAN.read_text(encoding="utf8"))["holds"]
ACTIVE = [i for i in range(20) if i not in HOLDS]
REGION = (slice(Y,Y+H), slice(X,X+W))

def read_all():
    raw = sp.check_output(["ffmpeg", "-v", "error","-nostdin","-i", SRC, "-vf",
                           "scale=2048:1152:flags=lanczos:in_color_matrix=bt709,format=rgb24",
                           "-an","-fps_mode","passthrough","-f","rawvideo","-"])
    return np.frombuffer(raw, np.uint8).reshape((54,1152,2048,3))

def run_eb(frames):
    from ezsynth.aux_run import run_a_pass, RunConfig, EasySequence, RAFT_flow, ebsynth
    from ezsynth.edge_detection import EdgeDetector
    dll = EZ/"ezsynth/utils/ebsynth.dll"
    assert sha(dll) == "e3cfad210d445fcbfa6c7dcd2f9bdaaf36d550746c108c79a94d2d1ecce41369"
    key = ACTIVE.index(KEY)
    imgs = [cv2.cvtColor(frames[n][REGION], cv2.COLOR_RGB2BGR) for n in ACTIVE]
    assert np.array_equal(np.asarray(Image.open(GUIDE)), imgs[key][:,:,::-1])
    style = cv2.cvtColor(np.asarray(Image.open(DRAWING).convert("RGB")),cv2.COLOR_RGB2BGR)
    assert style.shape == imgs[key].shape
    det = EdgeDetector("Classic")
    edges = [det.compute_edge(img) for img in imgs]
    cfg = RunConfig()
    eb = ebsynth(**cfg.get_ebsynth_cfg())
    eb.runner.initialize_libebsynth()
    eb.runner.EBSYNTH_BACKEND_AUTO = eb.runner.EBSYNTH_BACKEND_CUDA
    raft = RAFT_flow("sintel", "RAFT")
    t = time.perf_counter()
    poses = {}
    costs = []
    # Use the released pass unchanged, with its endpoint order in both directions.
    for a,b,mode in [(0,key,EasySequence.MODE_REV),(key,len(imgs)-1,EasySequence.MODE_FWD)]:
        seq = EasySequence(a,b,mode,[0])
        outputs,errors,flows = run_a_pass(seq,mode,imgs,style,edges,cfg,raft,eb)
        assert len(outputs)==b-a+1 and len(errors)==len(flows)==b-a
        assert all(np.isfinite(e).all() for e in errors+flows)
        for n,frame in zip(ACTIVE[a:b+1],outputs):
            poses[n] = cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
        costs.append(dict(mode=mode, interval=[ACTIVE[a], ACTIVE[b]],
                          mae_cost=[round(float(np.mean(e)),5) for e in errors]))
    assert np.array_equal(poses[KEY],style[:,:,::-1]) and sorted(poses)==ACTIVE
    info = dict(ezsynth=VERSION, dll_sha256=sha(dll), backend="CUDA", edge="Classic",
                flow="RAFT-Sintel", flow_sha256=sha(EZ/"ezsynth/utils/flow_utils/models/raft-sintel.pth"),
                config=cfg.get_ebsynth_cfg(), guide_weights=[cfg.edg_wgt,cfg.img_wgt,cfg.pos_wgt,cfg.wrp_wgt],
                upstream_note="Unmodified run_a_pass. Position array is zero after upstream uint8 % 1.",
                seconds=round(time.perf_counter()-t,3), passes=costs)
    return poses, info

def encode(base, poses):
    # Keep the surrounding scenery, the independently moving outermost hair and the scarf.
    rows,cols = np.mgrid[0:H,0:W].astype(np.float32)
    alpha = np.clip(np.minimum(np.minimum(cols,W-1-cols)/132,(H-1-rows)/126),0,1)
    alpha = (alpha*alpha*(3-2*alpha))[:,:,None]
    params = "bframes=0:ref=1:scenecut=0:weightp=0:zones=" + "/".join(f"{n},{n},q=51" for n in HOLDS)
    enc = enhance._encoder(SRC,TARGET,1024,576,"rgb48le")
    enc[enc.index("-crf")+1]="12"
    enc[-1:-1]=["-x264-params",params]
    with sp.Popen(enc,stdin=sp.PIPE) as p:
        for i in range(54):
            if i not in HOLDS:
                img=base[i].copy()
                if i in poses:
                    img[REGION]=np.rint(img[REGION]*(1-alpha)+poses[i]*alpha).astype(np.uint8)
                packet=(img.astype("<u2")*257).tobytes()
            p.stdin.write(packet)
        p.stdin.close()
        assert p.wait()==0

def main():
    if TARGET.exists() or REPORT.exists():
        raise FileExistsError("Previous output exists")
    base=read_all()
    poses,info=run_eb(base)
    encode(base,poses)
    v,s=probe(TARGET)
    assert s==probe(SRC)[1] and aac(SRC)==aac(TARGET)
    assert v["nb_read_frames"]=="54" and v["avg_frame_rate"]=="24/1"
    info.update(source=sha(SRC),key=KEY,key_sha256=sha(DRAWING),area_xywh=[X,Y,W,H],
                propagation_exposures=ACTIVE, last_frame=19,uncorrected="Lanczos 2x, frames 20-53",
                edge_feather_xy=[132,126],holds=HOLDS,streams=[v,s],aac=aac(TARGET),sha256=sha(TARGET))
    REPORT.write_text(json.dumps(info,indent=2)+"\n",encoding="utf8")
    print(info["seconds"],info["sha256"])
if __name__=="__main__":
    main()
