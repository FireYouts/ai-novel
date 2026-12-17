"""S01, a continuous 54-frame AnimeSR v2 pass. Use Comfy's python.exe -B -X utf8."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "drafts"))
from gaia import SRC, PLAN, enhance, aac, probe, sha

CACHE = Path(os.environ.get("ANIMESR_CACHE", "E:/AI/AnimeUpscaleCache/AnimeSR"))
DEST = ROOT/"exports/animesr.mp4"
REPORT = ROOT/"results/animesr.json"
COMMIT = "80a24bf7a5270907c703158ff6affb3248bf0dc2"
WEIGHT = "AnimeSR_v2.pth"
FILES = {
    WEIGHT: "d0f29c8966b53718828bd424bbdc306e7ff0cbf6350beadaf8b5b2500b108548",
    "official/animesr/archs/vsr_arch.py": "50318dd788cbb983380563079c179c25f6a71daf109e23a46af01cc2ce0254e7",
    "BasicSR-1.4.2/basicsr/archs/arch_util.py": "45b322b874057c4bff382cc8f1b64554857b9aa4e0c47e73fe67e4afc0b28ac1",
    "BasicSR-1.4.2/basicsr/utils/registry.py": "6b4705b017fe4589d29603592defa6bf58c70c8936666d9c82de8485b2e4d0b5",
    "BasicSR-1.4.2/basicsr/utils/dist_util.py": "e6a6d7fced5146ff2e1f16cb0ce1c922171fe7e8b28c011178695ebed4f477b8",
    "BasicSR-1.4.2/basicsr/utils/logger.py": "05825771d4d1909d3dda5c805f07aca71ef0cbe29b1c5017d225e1c9af6bf177",
    "BasicSR-1.4.2/basicsr/ops/dcn/__init__.py": "7e3a858cd37a3911d025650e5cf08ea2e711bd99089169a2d030f946a32a95ef",
    "BasicSR-1.4.2/basicsr/ops/dcn/deform_conv.py": "7587c2f37977dd26d6f1685e1b62766e11c87a4f1044b8cc55ce036bff96d870",
}


def render(holds):
    for name, digest in FILES.items():
        if sha(CACHE/name) != digest:
            raise ValueError(f"Cache checksum differs for {name}")
    os.environ["BASICSR_JIT"] = "False"
    sys.path[:0] = [str(CACHE/"official"), str(CACHE/"BasicSR-1.4.2")]
    import cv2
    import numpy as np
    import torch
    import basicsr.utils
    from basicsr.utils.logger import get_root_logger
    # Use only inference modules, leaving the training package initializers unloaded.
    basicsr.utils.get_root_logger = get_root_logger
    module = importlib.util.spec_from_file_location("vsr_arch", CACHE/"official/animesr/archs/vsr_arch.py")
    architecture = importlib.util.module_from_spec(module)
    module.loader.exec_module(architecture)
    torch.set_num_threads(2)
    model = architecture.MSRSWVSR(num_feat=64, num_block=[5, 3, 2], netscale=4)
    model.load_state_dict(torch.load(CACHE/WEIGHT, map_location="cpu", weights_only=True), strict=True)
    model.eval().cuda()
    raw = sp.check_output(["ffmpeg", *enhance.FF, "-i", SRC, "-map", "0:v:0", "-vf", enhance.DECODE,
                           "-fps_mode", "passthrough", "-pix_fmt", "rgb48le", "-f", "rawvideo", "-"])
    inputs = np.frombuffer(raw, "<u2").reshape(54, 576, 1024, 3)
    def frame(i):
        return torch.from_numpy(inputs[i].copy()).permute(2, 0, 1).unsqueeze(0).cuda().float().div_(65535)
    start = time.monotonic()
    frames, held_changes = [], {}
    with torch.inference_mode():
        prev = cur = frame(0)
        state = cur.new_zeros(1, 64, 576, 1024)
        fb = cur.new_zeros(1, 3, 2304, 4096)
        for n in range(54):
            nxt = frame(n+1) if n < 53 else cur
            fb, state = model.cell(torch.cat((prev, cur, nxt), dim=1), fb, state)
            # Quantize a separate tensor so the next frame sees full-precision feedback.
            image = fb[0].permute(1, 2, 0).clamp(0, 1).mul_(65535).round_().to(torch.uint16)
            pixels = cv2.resize(image.contiguous().cpu().numpy(), (2048, 1152), interpolation=cv2.INTER_LANCZOS4)
            if n in holds:
                held_changes[n] = round(float(cv2.absdiff(frames[-1], pixels).mean()/257), 5)
                pixels = frames[-1]
            frames.append(pixels)
            prev, cur = cur, nxt
            if n % 10 == 0:
                print(n+1, "/54", round(time.monotonic()-start, 2), "s", flush=True)
    return frames, dict(seconds=round(time.monotonic()-start, 3), torch=torch.__version__, cuda=torch.version.cuda,
                        device=torch.cuda.get_device_name(), peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                        opencv=cv2.__version__, numpy=np.__version__, uncorrected_hold_rgb_mad_8bit=held_changes)


def main():
    if DEST.exists() or REPORT.exists():
        raise FileExistsError("Preserve previous files")
    plan = json.loads(PLAN.read_text(encoding="utf8"))
    holds = plan["holds"]
    if holds != [n for n in range(1, 54) if plan["exposures"][n] == plan["exposures"][n-1]]:
        raise ValueError("Inconsistent S01 exposure sheet")
    frames, stats = render(holds)
    params = "bframes=0:ref=1:scenecut=0:weightp=0:zones=" + "/".join(f"{n},{n},q=51" for n in holds)
    with tempfile.TemporaryDirectory(dir=CACHE) as temp:
        out = Path(temp)/"animesr.mp4"
        cmd = enhance._encoder(SRC, out, 1024, 576, "rgb48le")
        cmd[cmd.index("-crf")+1] = "12"
        cmd[-1:-1] = ["-x264-params", params]
        with sp.Popen(cmd, stdin=sp.PIPE) as proc:
            for image in frames:
                proc.stdin.write(image.data)
        if proc.returncode:
            raise RuntimeError("Encoding failed")
        v, a = probe(out)
        if (v["width"], v["height"], v["avg_frame_rate"], v["nb_read_frames"], v["pix_fmt"],
            v["color_space"], v["color_range"], v["color_primaries"], v["color_transfer"]) != (
                2048, 1152, "24/1", "54", "yuv420p", "bt709", "tv", "bt709", "iec61966-2-1"):
            raise RuntimeError(v)
        if a != probe(SRC)[1] or aac(SRC) != aac(out):
            raise RuntimeError("AAC stream changed")
        hashes = sp.check_output(["ffmpeg", *enhance.FF, "-i", out, "-map", "0:v:0", "-fps_mode",
                                  "passthrough", "-f", "framehash", "-"]).decode().splitlines()
        decoded = [s.split(",")[-1].strip() for s in hashes if s and not s.startswith("#")]
        repeated = [i for i in range(1, len(decoded)) if decoded[i] == decoded[i-1]]
        if len(decoded) != 54 or repeated != holds:
            raise ValueError(f"Decoded holds {repeated} differ from planned {holds}")
        DEST.hardlink_to(out)
    report = dict(source="inputs/source.mp4", input_sha256=sha(SRC), source_json_sha256=sha(PLAN),
                  model="TencentARC AnimeSR v2", architecture="MSRSWVSR 64 [5,3,2]", files_sha256=FILES,
                  sources=[f"https://github.com/TencentARC/AnimeSR/tree/{COMMIT}",
                           "https://github.com/XPixelGroup/BasicSR/tree/v1.4.2",
                           "https://drive.google.com/file/d/1E_qsFqlIre-fMUSSLADQboBssNIWSqmm/view",
                           "https://huggingface.co/kadirnar/AnimeSR_v2/blob/63fe75a3cdc43ed13cd483e653d64da8c213dac0/AnimeSR_v2.pth"],
                  weight_verification="Official Google Drive and mirror both match the pinned SHA256",
                  inference="model.cell(previous,current,next) with first/last replication, one continuous pass",
                  precision="fp32", native_scale=4, scale=2, resample="RGB16 cv2.INTER_LANCZOS4", **stats,
                  frames_processed=54, holds=holds, decoded_identical_to_previous=repeated,
                  hold_mode="Repeat previous exposed pixels after inference, never reset or skip hidden state",
                  video="libx264 CRF 12 medium", x264_params=params, streams=[v, a], audio="AAC stream copy",
                  aac_sha256=aac(DEST), sha256=sha(DEST), output="exports/animesr.mp4")
    with REPORT.open("x", encoding="utf8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")
    print("Verified", len(repeated), "holds and AAC", report["sha256"])


if __name__ == "__main__":
    main()
