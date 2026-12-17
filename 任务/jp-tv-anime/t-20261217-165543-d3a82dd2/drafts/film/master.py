"""Run the existing AnimeSR v2 pass on the 1344 × 756 RGB layout."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time

import cv2 as cv
import numpy as np
import torch

from multiplane import W, H

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 't-20261217-094936-5c065774' / 'drafts'))
from animesr import CACHE, FILES, WEIGHT, COMMIT

TARGET = ROOT / 'inputs/animated.mp4'
REPORT = ROOT / 'results/finish.json'
WIDTH, HEIGHT = 2048, 1152
FPS, TOTAL = 24, 768
cv.setNumThreads(4)
torch.set_num_threads(2)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def init():
    for name, value in FILES.items():
        if digest(CACHE / name) != value:
            raise ValueError(name)
    os.environ['BASICSR_JIT'] = 'False'
    sys.path[:0] = [str(CACHE / 'official'), str(CACHE / 'BasicSR-1.4.2')]
    import basicsr.utils
    from basicsr.utils.logger import get_root_logger
    basicsr.utils.get_root_logger = get_root_logger
    spec = importlib.util.spec_from_file_location('vsr_arch', CACHE / 'official/animesr/archs/vsr_arch.py')
    arch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(arch)
    model = arch.MSRSWVSR(num_feat=64, num_block=[5, 3, 2], netscale=4)
    model.load_state_dict(torch.load(CACHE / WEIGHT, map_location='cpu', weights_only=True), strict=True)
    return model.eval().cuda()


def encoder(starts, target):
    # Preserve the original cut boundaries for exact stream-copy splits.
    key = 'expr:' + '+'.join(f'eq(n,{n})' for n in starts)
    return [
        'ffmpeg', '-hide_banner', '-loglevel', 'error', '-xerror', '-n', '-nostdin',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-video_size', f'{WIDTH}x{HEIGHT}',
        '-framerate', str(FPS), '-i', '-', '-an',
        '-vf', 'scale=iw:ih:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '15', '-threads', '6', '-bf', '0',
        '-maxrate', '24M', '-bufsize', '22M', '-force_key_frames', key, '-movflags', '+faststart',
        str(target)
    ]


def read(cap):
    ok, bgr = cap.read()
    if not ok or bgr.shape != (H, W, 3):
        raise ValueError(f'Expected a full {W}x{H} RGB frame')
    rgb = cv.cvtColor(bgr, cv.COLOR_BGR2RGB)
    return rgb, torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).cuda().float().div_(255)


@torch.inference_mode()
def master(path):
    if TARGET.exists() or REPORT.exists():
        raise FileExistsError('Archive prior pass first')
    assert W % 4 == H % 4 == 0 and W * 9 == H * 16
    timings = HERE / 'timings.json'
    cuts = json.loads(timings.read_text(encoding='utf8'))
    # The consecutive Q1/Q2/Q3 poses are one continuous take up to the punch-in at F735.
    starts = [cut[0] for cut in cuts if cut[0] not in (697, 719)]
    assert starts[0] == 0 and cuts[-1][1] == TOTAL
    assert all(a[1] == b[0] for a,b in zip(cuts, cuts[1:]))
    cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 2])
    if not cap.isOpened() or abs(cap.get(cv.CAP_PROP_FPS)-FPS) > 1.e-6:
        raise ValueError(f'Expected 24 fps lossless layout: {path}')
    assert (cap.get(cv.CAP_PROP_FRAME_WIDTH), cap.get(cv.CAP_PROP_FRAME_HEIGHT)) == (W,H)
    model = init()
    t = time.monotonic()
    held = []
    with TemporaryDirectory(dir=TARGET.parent) as tmp:
        dest = Path(tmp) / TARGET.name
        with sp.Popen(encoder(starts, dest), stdin=sp.PIPE) as pipe:
            for a, b in zip(starts, starts[1:] + [TOTAL]):
                rgb, cur = read(cap)
                prev = cur
                state = cur.new_zeros(1, 64, H, W)
                fb = cur.new_zeros(1, 3, H*4, W*4)
                for f in range(a, b):
                    rgb2, nxt = read(cap) if f < b-1 else (rgb, cur)
                    if f > a and np.array_equal(rgb, prior):
                        held.append(f)
                    else:
                        fb, state = model.cell(torch.cat((prev, cur, nxt), dim=1), fb, state)
                        sr = fb[0].permute(1,2,0).clamp(0,1).mul_(255).round_().to(torch.uint8)
                        small = cv.resize(sr.contiguous().cpu().numpy(), (WIDTH, HEIGHT),
                                          interpolation=cv.INTER_LANCZOS4)
                        lines = cv.resize(rgb, (WIDTH, HEIGHT), interpolation=cv.INTER_CUBIC)
                        pixels = cv.addWeighted(small, .80, lines, .20, 0)
                    pipe.stdin.write(pixels.tobytes())
                    prior, rgb, prev, cur = rgb, rgb2, cur, nxt
                print(a, b, round(time.monotonic()-t, 2), flush=True)
            assert not cap.read()[0]
            cap.release()
            pipe.stdin.close()
            if pipe.wait():
                raise RuntimeError('Encode failed')
        record = dict(
            engine='AnimeSR v2', upstream=COMMIT, weights=FILES[WEIGHT],
            layout_sha256=digest(path), layout_size=[W,H], timings_sha256=digest(timings),
            history_reset=starts, held=held, passes=TOTAL-len(held),
            mix={'AnimeSR v2': .8, 'source': .2}, frames=TOTAL, fps=FPS,
            width=WIDTH, height=HEIGHT, output_sha256=digest(dest),
            h264=dict(crf=15, maxrate='24M', bufsize='22M'),
            seconds=round(time.monotonic()-t, 2), device=torch.cuda.get_device_name(),
            peak_memory=torch.cuda.max_memory_allocated())
        stamp = Path(tmp) / REPORT.name
        stamp.write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
        dest.rename(TARGET)
        stamp.rename(REPORT)
    print(record)


if __name__ == '__main__':
    master(Path(sys.argv[1]))
