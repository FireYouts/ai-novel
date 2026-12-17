"""Six-frame DWPose diagnostic. No image synthesis, grading or GPU inference."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FILM = ROOT.parent / "t-20261217-182355-2b80df5b/exports/v001/film.mp4"
AUX = Path("E:/ComfyUI-aki-v1/ComfyUI-aki-v1.7/ComfyUI/custom_nodes/comfyui_controlnet_aux")
BOX = {  # Manual bounds of visible character, excluding trailing wings and hair.
    154: (425, 0, 1515, 1152), 186: (470, 0, 1515, 1152),
    350: (945, 90, 1710, 914), 459: (630, 0, 1715, 1152),
    480: (845, 0, 1650, 1152), 606: (596, 20, 1610, 972),
}
NAMES = ["nose", "eyeL", "eyeR", "earL", "earR", "shoulderL", "shoulderR",
         "elbowL", "elbowR", "wristL", "wristR", "hipL", "hipR", "kneeL",
         "kneeR", "ankleL", "ankleR"]
MIRROR = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15]
# Same display cutoff as controlnet_aux's Wholebody.format_result.
VIS = 0.3
LEFT, RIGHT, CROSS = "#46efe7", "#ffc239", "#fdfdfd"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def visible(points):
    x, y, s = points.T
    return (s >= VIS) & (x >= 0) & (x < 2048) & (y >= 0) & (y < 1152)


def serial(points):
    if points is None:
        return None
    return {name: [round(float(v), 4) for v in pt] for name, pt in zip(NAMES, points)}


def tile(image, x0, points):
    out = Image.fromarray(cv2.cvtColor(image[:, x0:x0 + 1536], cv2.COLOR_BGR2RGB))
    if points is not None:
        draw = ImageDraw.Draw(out)
        keep = visible(points)
        coords = [(round(x - x0), round(y)) for x, y, _ in points]
        for chain, colour in [([5, 6], CROSS), ([11, 12], CROSS),
                              ([9, 7, 5, 11, 13, 15], LEFT),
                              ([10, 8, 6, 12, 14, 16], RIGHT)]:
            for i, j in zip(chain, chain[1:]):
                if keep[i] and keep[j]:
                    draw.line([coords[i], coords[j]], fill="#161d39", width=17)
                    draw.line([coords[i], coords[j]], fill=colour, width=10)
        for i in range(5, 17):
            if keep[i]:
                x, y = coords[i]
                draw.ellipse((x - 16, y - 16, x + 16, y + 16),
                             fill=LEFT if i % 2 else RIGHT, outline="#15213c", width=6)
    return out.resize((480, 360), Image.Resampling.LANCZOS)


def run(args):
    src = args.aux / "src/custom_controlnet_aux/dwpose/dw_onnx"
    sys.path.insert(0, str(src))
    from cv_ox_det import inference_detector
    from cv_ox_pose import inference_pose
    ckpt = args.aux / "ckpts/yzd-v/DWPose"
    files = [ckpt / "yolox_l.onnx", ckpt / "dw-ll_ucoco_384.onnx"]
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    cv2.setNumThreads(2)
    detector, pose = [ort.InferenceSession(str(p), options, providers=["CPUExecutionProvider"])
                      for p in files]
    assert all(s.get_providers() == ["CPUExecutionProvider"] for s in (detector, pose))
    cap = cv2.VideoCapture(str(FILM), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    assert cap.isOpened() and cap.get(cv2.CAP_PROP_FPS) == 24
    data = dict(sha256={f.name: sha(f) for f in [*files, FILM, src/"cv_ox_det.py",
                                               src/"cv_ox_pose.py"]},
                ort=ort.__version__, opencv=cv2.__version__, provider=pose.get_providers(),
                display_min=VIS, coordinate_format=["x_px", "y_px", "score"], frames={})
    page = Image.new("RGB", (1472, 80 + 6 * 368), "#141c33")
    ui = ImageDraw.Draw(page)
    normal = ImageFont.truetype(str(args.font), 19)
    title = ImageFont.truetype(str(args.font), 24)
    for c, text in enumerate(["原片局部", "YOLOX 自动框 + DWPose", "人工框 + DWPose"]):
        ui.text((15 + 488 * c, 8), text, fill="white", font=title)
    ui.text((15, 47), "薇斯纳   /   原片帧号从 0 开始", fill="#bbcbe7", font=normal)
    ui.text((503, 47), "青色为角色左侧", fill=LEFT, font=normal)
    ui.text((680, 47), "黄色为角色右侧", fill=RIGHT, font=normal)
    ui.text((991, 47), "线条表示模型估计，不代表人体正确", fill="#bbcbe7", font=normal)
    for row, (index, box) in enumerate(BOX.items()):
        cap.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, im = cap.read()
        assert ok and im.shape[:2] == (1152, 2048)
        assert int(cap.get(cv2.CAP_PROP_POS_FRAMES)) == index + 1

        def infer(source, coords):
            xy, scores = inference_pose(pose, np.array([coords]), source, (288, 384))
            return np.column_stack((xy[0, :17], scores[0, :17])).astype(float)

        det = inference_detector(detector, im)
        auto = None if det is None or not len(det) else infer(im, det[0])
        man = infer(im, box)
        x1, y1, x2, y2 = box
        flip = infer(cv2.flip(im, 1), [2048 - x2, y1, 2048 - x1, y2])[MIRROR]
        flip[:, 0] = 2047 - flip[:, 0]
        shared = visible(man) & visible(flip)
        diff = np.linalg.norm(man[:, :2] - flip[:, :2], axis=1)
        delta = {NAMES[i]: round(float(diff[i]), 1) for i in range(5, 17) if shared[i]}
        data["frames"][index] = dict(detections=[] if det is None else det.tolist(),
                                     auto=serial(auto), box=box, manual=serial(man),
                                     mirrored_back=serial(flip), mirrored_diff_px=delta)
        print(index, "auto/manual visible joints", 0 if auto is None else sum(visible(auto)[5:]),
              sum(visible(man)[5:]), delta)
        origin = max(0, min(512, (x1 + x2)//2 - 768))
        y = 80 + 368 * row
        for col, kp in enumerate([None, auto, man]):
            x = 8 + col * 488
            page.paste(tile(im, origin, kp), (x, y))
            label = f"F{index}" if not col else ("未检出人物" if kp is None else
                                                f"{sum(visible(kp)[5:])} / 12 点")
            ui.rounded_rectangle((x + 6, y + 6, x + 25 + ui.textlength(label, font=normal), y + 42),
                                 radius=6, fill="#141c33")
            ui.text((x + 15, y + 10), label, font=normal, fill="white")
    cap.release()
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out / "points.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    page.save(args.out / "comparison.jpg", quality=93, subsampling=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--aux", type=Path, default=AUX)
    cli.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/msyh.ttc"))
    cli.add_argument("--out", type=Path, default=ROOT / "results/pose")
    run(cli.parse_args())
