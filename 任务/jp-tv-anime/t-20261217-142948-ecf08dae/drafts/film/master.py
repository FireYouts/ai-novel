"""Stream AnimeSR v2 with separate history per cut. Input is the lossless 24 fps film layout."""
import os, time, sys, hashlib, json, importlib.util, subprocess as sp
from pathlib import Path
import cv2 as cv
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'t-20261217-094936-5c065774'/'drafts'))
from animesr import CACHE, FILES, WEIGHT, COMMIT
cv.setNumThreads(4)
torch.set_num_threads(2)
def digest(p):
    with p.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()
def init():
    for name, value in FILES.items():
        if digest(CACHE/name)!=value:raise ValueError(name)
    os.environ["BASICSR_JIT"]="False"
    sys.path[:0] = [str(CACHE/"official"), str(CACHE/"BasicSR-1.4.2")]
    import basicsr.utils
    from basicsr.utils.logger import get_root_logger
    basicsr.utils.get_root_logger = get_root_logger
    module = importlib.util.spec_from_file_location("vsr_arch", CACHE/"official/animesr/archs/vsr_arch.py")
    architecture = importlib.util.module_from_spec(module)
    module.loader.exec_module(architecture)
    model = architecture.MSRSWVSR(num_feat=64, num_block=[5, 3, 2], netscale=4)
    model.load_state_dict(torch.load(CACHE/WEIGHT, map_location="cpu", weights_only=True), strict=True)
    return model.eval().cuda()
@torch.inference_mode()
def master(path):
    target=ROOT/'inputs/animated.mp4'
    report=ROOT/'results/finish.json'
    if target.exists() or report.exists():raise FileExistsError('Archive prior pass first')
    model=init()
    cuts=json.loads((HERE/'timings.json').read_text(encoding='utf8'))
    starts=[x[0] for x in cuts if x[0] not in (697,719)]
    key="expr:"+"+".join("eq(n,%d)"%n for n in starts)
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-xerror','-n','-nostdin','-f','rawvideo','-pix_fmt','rgb24','-video_size','2048x1152','-framerate','24','-i','-','-an',
         '-vf','scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
         '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:v','libx264','-preset','fast','-crf','15','-threads','6','-bf','0','-force_key_frames',key,'-movflags','+faststart',str(target)]
    cap=cv.VideoCapture(str(path))
    assert cap.isOpened()
    def read():
        ok,bgr=cap.read()
        assert ok and bgr.shape==(576,1024,3)
        rgb=cv.cvtColor(bgr,cv.COLOR_BGR2RGB)
        return rgb,torch.from_numpy(rgb).permute(2,0,1).unsqueeze(0).cuda().float().div_(255)
    t=time.monotonic()
    held=[]
    with sp.Popen(cmd,stdin=sp.PIPE) as pipe:
        for a,b in zip(starts,starts[1:]+[768]):
            rgb,cur=read()
            prev=cur
            state=cur.new_zeros(1,64,576,1024)
            fb=cur.new_zeros(1,3,2304,4096)
            for f in range(a,b):
                rgb2,nxt=read() if f<b-1 else (rgb,cur)
                if f>a and np.array_equal(rgb,prior):
                    held.append(f)
                else:
                    fb,state=model.cell(torch.cat((prev,cur,nxt),dim=1),fb,state)
                    sr=fb[0].permute(1,2,0).clamp(0,1).mul_(255).round_().to(torch.uint8)
                    small=cv.resize(sr.contiguous().cpu().numpy(),(2048,1152),interpolation=cv.INTER_LANCZOS4)
                    lines=cv.resize(rgb,(2048,1152),interpolation=cv.INTER_CUBIC)
                    pixels=cv.addWeighted(small,.80,lines,.20,0)
                pipe.stdin.write(pixels.tobytes())
                prior,rgb=rgb,rgb2
                prev,cur=cur,nxt
            print(a,b,round(time.monotonic()-t,2),flush=True)
        assert not cap.read()[0]
        cap.release()
        pipe.stdin.close()
        if pipe.wait(): raise RuntimeError('encode failed')
    record=dict(engine='AnimeSR v2',upstream=COMMIT,weights=FILES[WEIGHT],layout_sha256=digest(path),history_reset=starts,held=held,passes=768-len(held),mix={'AnimeSR v2':.8,'source':.2},frames=768,fps=24,width=2048,height=1152,output_sha256=digest(target),seconds=round(time.monotonic()-t,2),device=torch.cuda.get_device_name(),peak_memory=torch.cuda.max_memory_allocated())
    report.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(record)
if __name__=='__main__':master(Path(sys.argv[1]))
