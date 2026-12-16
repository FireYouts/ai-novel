"""两段用户提供的连续原画合成同一画面。原片 30 fps，每张画保留两个输出帧。"""
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/'任务/storyboard-video/t-20261215-073430-5d31b3e7'))
from flat_film import Stock

SIZE = (1920, 1080)
W, H = 1920, 842


def original(reader, f, x, h, y=138):
    im = Image.frombytes("RGB", SIZE, reader.fetch(f))
    width = round(h*1280/H)
    return np.array(im.crop((x,y,x+width,y+h)).resize((1280,H), Image.Resampling.LANCZOS), dtype=np.float32)


def overture(second=False, gaze=False):
    left, right = Stock(), Stock()
    y, x = np.mgrid[:H,:640].astype('f')
    x += 640
    slant = x-960 + (y-H/2)*.425
    for i in range(34):
        if i%2 == 0:
            reds = (original(left, 6317+i//2, 753, 624, 236) if second else original(left, 6317+i//2, 755, 645))
            blues = original(right, 6782+i//2, 263, 680, 136) if gaze else (original(right, 6774+i//2, 313, 592, 136) if second else original(right, 6773+i//2, 235, 658))
        # The ink edge follows the diagonal in the following eye close-up.
        seam = slant - (64*np.exp(-i*.22) - 22*i/33)
        m = np.clip((seam+4)/8,0,1)[...,None]
        a = np.zeros((1080,W,3), dtype='f')
        active = a[119:961]
        active[:,:1280] = reds * (1.06,1.0,.997)
        active[:,1280:] = blues[:,640:]
        strip=active[:,640:1280]
        strip *= (1-m)
        strip += blues[:,:640]*m
        shadow = np.clip((np.abs(seam)-5.5)/1.2,0,1)[...,None]
        strip *= .08+.92*shadow
        # A small glint runs up the seam. No global exposure flash.
        strength = np.exp(-((y-920+34*i)/210)**2)
        edge = np.clip(2.35-np.abs(seam+1.4),0,1)
        ink = (edge*(.52+.48*strength)+.21*strength*np.exp(-np.abs(seam)*.045))[...,None]
        strip += ink * np.array([255,221,163], 'f')
        yield a.clip(0,255).astype('uint8').tobytes()


if __name__ == '__main__':
    gaze = '--gaze' in sys.argv
    second = gaze or '--balanced' in sys.argv
    path = HERE/'inputs'/('对视-双瞳.mkv' if gaze else '对视-重构图.mkv' if second else '对视-双画面.mkv')
    cmd=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
         '-framerate','60','-i','pipe:0','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv444p',
         '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
         '-c:v','libx264','-qp','0','-preset','fast',path]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
        for rgb in overture(second,gaze):
            p.stdin.write(rgb)
    if p.returncode:
        raise SystemExit(p.returncode)
