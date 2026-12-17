"""Render synchronized views of actual decoded frames. Captions live outside the pictures."""
from measure import RESULTS, ROOT, OUT, tv
from pathlib import Path
from functools import lru_cache
import subprocess as sp
import shutil

from PIL import Image, ImageDraw, ImageFont

W, H = 1408, 1320
BG, TEXT, SOFT = "#101b29", "#f4f6f6", "#aebfcb"
COL = dict(A="#ffb08a", B="#adcbff", C="#d5b6fb", D="#66e1ca")
FONTS = Path("C:/Windows/Fonts")


def trial(scene, version):
    # D3 is the inspected, position-corrected lineart eye pass.
    return "D3" if (scene, version) == ("face", "D") else version


@lru_cache(None)
def font(size, bold):
    return ImageFont.truetype(str(FONTS/("msyhbd.ttc" if bold else "msyh.ttc")), size)


def txt(p, x, y, s, size=24, fill=TEXT, bold=False, right=False):
    p.text((x, y), s, fill=fill, font=font(size, bold), anchor="rm" if right else "lm")


@lru_cache(None)
def data(scene, version):
    version = trial(scene, version)
    return tv.READ(RESULTS/f"{scene}-{version}.json")["measures"]


@lru_cache(None)
def frames(scene, version):
    version = trial(scene, version)
    movie = ROOT/"revisions"/scene/(version+".mp4")
    count = 24 if scene == "face" else 20
    crop = "crop=640:512:518:204," if scene == "face" else ""
    f = crop+"scale=iw:ih:in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24"
    raw = sp.check_output(["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", movie,
                           "-vf", f, "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    length = 640*512*3
    assert len(raw) == length*count
    return [Image.frombytes("RGB", (640, 512), raw[n*length:(n+1)*length]) for n in range(count)]


def card(scene, n, speed):
    face = scene == "face"
    image = Image.new("RGB", (W, H), BG)
    p = ImageDraw.Draw(image)
    title = "风从海上来   /   侧脸" if face else "汐凪駅   /   建筑横移"
    txt(p, 48, 49, title, 37, bold=True)
    txt(p, W-48, 51, f"{speed}      F{n:03d}", 29, COL["D"], True, True)
    p.line((48, 92, W-48, 92), fill="#365061", width=2)
    names = ["旧版成片" if face else "普通补画", "Canny 边缘控制", "线稿控制",
             "线稿 · 只修眼部" if face else "边缘 · 只修玻璃"]
    plate = data(scene, "A")["plate"][n][2]
    for i, key in enumerate("ABCD"):
        x, y = 48+(i%2)*672, 161+(i//2)*588
        image.paste(frames(scene, key)[n], (x, y))
        txt(p, x, y-36, key, 30, COL[key], True)
        txt(p, x+42, y-36, names[i], 25, TEXT, True)
        width = data(scene, key)["candidate"][n][2]
        txt(p, x+636, y-36, f"{width:.0f} px   ({width-plate:+.0f})", 23, COL[key], True, True)
    label = "鼻尖至耳外缘" if face else "两侧墙角外缘"
    txt(p, 48, H-30, f"底片 · {label}   {plate:.0f} px", 21, SOFT)
    txt(p, W-48, H-30, "括号内为相对同帧底片的宽度差（像素）", 21, SOFT, right=True)
    return image


def chart(scene):
    face = scene == "face"
    w, h = 1408, 910
    im = Image.new("RGB", (w, h), BG)
    p = ImageDraw.Draw(im)
    title = "风从海上来    /    鼻尖至耳外缘" if face else "汐凪駅    /    两侧墙角外缘"
    txt(p, 48, 52, title, 36, bold=True)
    txt(p, w-48, 52, "逐帧对照    ·    24 fps", 24, SOFT, right=True)
    ns = (3, 4, 19, 20) if face else (0, 5, 13, 19)
    for j, n in enumerate(ns):
        x = 168+j*300
        plate = data(scene, "A")["plate"][n][2]
        txt(p, x, 121, f"F{n:03d}    底片 {plate:.0f} px", 22, SOFT)
        for i, key in enumerate("AD"):
            y = 154+282*i
            width = data(scene, key)["candidate"][n][2]
            if not j:
                txt(p, 44, y+83, key, 42, COL[key], True)
                txt(p, 44, y+134, ("原版" if face else "普通") if i == 0 else "保护", 23, TEXT, True)
            im.paste(frames(scene, key)[n].resize((292, 234), Image.Resampling.LANCZOS), (x, y))
            txt(p, x, y+256, f"{width:.0f} px", 22, COL[key], True)
            txt(p, x+288, y+256, f"偏差 {width-plate:+.0f} px", 20, SOFT, right=True)
    p.line((48, 725, w-48, 725), fill="#365061", width=2)
    txt(p, 48, 764, "相邻帧额外宽度变化的峰值" if face else "同帧墙角位置偏差的峰值", 25, TEXT, True)
    txt(p, 48, 809, "扣除底片同一时刻的运动" if face else "同时检查左右两侧的横移", 21, SOFT)
    for i, k in enumerate("ABCD"):
        x = 480+222*i
        label = ["原版" if face else "普通", "边缘", "线稿", "局部保护"][i]
        txt(p, x, 765, f"{k}    {label}", 23, COL[k], True)
        field = "peak_extra_width_px" if face else "peak_edge_error_px"
        txt(p, x, 825, f"{data(scene, k)[field]:.0f} px", 40, TEXT, True)
    txt(p, 48, 878, "仅统计画面中这对标志点。零偏差表示测量结果跟随底片，不能说明所有线条都已修复。", 19, SOFT)
    return im


def render():
    OUT.mkdir(exist_ok=True)
    for scene in ("face", "building"):
        assert data(scene, "D")["movie_ok"]
        for v in "ABCD":
            file = ROOT/"revisions"/scene/(trial(scene, v)+".mp4")
            assert data(scene, v)["movie"] == tv.digest(file)
    shutil.copyfile(ROOT/"revisions/face/D3.mp4", OUT/"profile-D.mp4")
    dest = OUT/"comparison.mp4"
    ff = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
          "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
          "-vf", "scale=iw:ih:out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_range",
          "tv", "-preset", "fast", "-crf", "13", "-movflags", "+faststart", dest]
    with sp.Popen(ff, stdin=sp.PIPE) as encoder:
        for scene in ["face", "building"]:
            chart(scene).save(OUT/(scene+".png"))
            for repeat, caption in ((1, "原速"), (1, "原速"), (6, "1/6 速")):
                for n in range(len(frames(scene, "A"))):
                    rgb = card(scene, n, caption).tobytes()
                    for _ in range(repeat):
                        encoder.stdin.write(rgb)
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("comparison encode failed")
    assert sp.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                            "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", dest]).strip() == b"352"
    sp.run(["ffmpeg", "-v", "error", "-xerror", "-i", dest, "-f", "null", "-"], check=True)


if __name__ == "__main__":
    render()
