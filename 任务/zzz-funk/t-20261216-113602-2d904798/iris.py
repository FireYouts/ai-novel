"""A second diagonal cut. Keep the vortex running behind the eye at its previous cadence."""
import csv
from pathlib import Path
import subprocess

import numpy as np
from finish21 import Finish, BASE


def ramp(t):
    a = min(1.,max(t,0.))
    return a*a*(3-2*a)


def draw():
    with (BASE/'drafts/v002/frames.csv').open(encoding='utf-8-sig') as src:
        bg = [int(line['源帧']) for line in csv.DictReader(src)][1062:1096]
    assert len(bg)==34 and bg[0]==6987 and bg[-1]==7009
    film = Finish()
    def frame(n,crop):
        return np.frombuffer(film.frame(n,0,crop),'u1').reshape(1080,1920,3)
    eyes = [frame(n,[343,211,1232,540])[119:961].copy() for n in range(6658,6675)]
    y,x = np.mgrid[-421:421,-960:960].astype('f')
    diag = x+.96*y
    for i,n in enumerate(bg):
        rgb = frame(n,[148,138,1624,712]).copy()
        base = rgb[119:961]
        eye = eyes[i//2].astype('f')
        # Cool the skin shadows and preserve the iris's original cyan and gold.
        lum = eye[:,:,1:2]
        eye *= (.83,.94,1.07)
        eye += np.clip(1-lum/190,0,1)*np.array([-23,-21,14],'f')
        enter,leave = ramp((i+.6)/6),ramp((i-27)/7)
        width = (474+60*i/33)*enter*(1-leave)
        mid = 32-74*i/33 + 500*leave
        dist = np.abs(diag-mid)-width
        alpha = np.clip(.5-dist*.23,0,1)[...,None]
        line = np.clip(3.2-np.abs(dist-3),0,1)+.22*np.exp(-np.abs(dist)*.061)
        edge = line[...,None]*np.array([197,172,128],'f')
        base[:] = np.clip(base*(1-alpha)+eye*alpha+edge,0,255)
        yield rgb.tobytes()


if __name__=='__main__':
    path = BASE/'inputs/红潮-眼神.mkv'
    cmd=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
         '-framerate','60','-i','pipe:0','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv444p',
         '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
         '-c:v','libx264','-qp','0','-preset','fast',path]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
        for rgb in draw():
            p.stdin.write(rgb)
    if p.returncode:
        raise SystemExit(p.returncode)
