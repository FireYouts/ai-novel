"""CPU-only DIS anime masks for the first pass. Run with Python 3.12, numpy, pillow, onnxruntime, ffmpeg.
Place https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-anime.onnx
in the external work directory. No footage or weights are uploaded.
"""
import hashlib, os, subprocess as sp, time
from pathlib import Path

os.environ.update(CUDA_VISIBLE_DEVICES="-1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="3")
import numpy as np
from PIL import Image
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[2]
WORK = Path("E:/AI/AnimeVoiceLocal/QA") / ROOT.name / "visual"
M = WORK/"matte"
MODEL = WORK/"isnet-anime.onnx"


def estimate(sess, img):
    x = np.asarray(img.resize((1024,1024), Image.Resampling.LANCZOS), dtype=np.float32)
    x /= np.max(x)
    x -= np.asarray([.485, .456, .406], np.float32)
    y = sess.run(None, {sess.get_inputs()[0].name:x.transpose(2,0,1)[None]})[0][0,0]
    return Image.fromarray(np.rint(np.clip(y,0,1)*255).astype(np.uint8)).resize(img.size, Image.Resampling.LANCZOS)


if __name__ == "__main__":
    with MODEL.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest() != "f15622d853e8260172812b657053460e20806f04b9e05147d49af7bed31a6e99":
            raise ValueError("Check isnet-anime.onnx SHA-256")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    opts.enable_mem_pattern=False
    opts.enable_cpu_mem_arena=False
    opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
    sess = ort.InferenceSession(str(MODEL),opts,providers=["CPUExecutionProvider"])
    if sess.get_providers() != ["CPUExecutionProvider"]:
        raise RuntimeError("CPU execution only")
    tmp = M/"analysis"
    tmp.mkdir(exist_ok=True, parents=True)
    mask = estimate(sess,Image.open(ROOT/"inputs/keys/E1.png").convert("RGB"))
    mask.save(tmp/"reverse.png")
    with sp.Popen(["ffmpeg","-v","error","-nostdin","-threads","2","-i",str(ROOT/"inputs/h3/run.mp4"),
                   "-frames:v","56","-pix_fmt","rgb24","-f","rawvideo","-"], stdout=sp.PIPE) as pipe:
        for i in range(56):
            buf=pipe.stdout.read(864*480*3)
            img=Image.frombytes("RGB",(864,480),buf)
            img.save(tmp/f"x{i:03}.png",compress_level=1)
            crop = (147,0,666,480)
            mask = Image.new("L",img.size)
            mask.paste(estimate(sess,img.crop(crop)),crop)
            mask.save(tmp/f"p{i:03}.png",compress_level=1)
            if i%8==0 or i==55:
                print("analysed",i,time.strftime("%H:%M:%S"),flush=True)
        if pipe.wait():
            raise ValueError("source decode failed")
