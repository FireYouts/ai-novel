"""Animate the V3.1 gaze and revised dialogue on the original moving H3 closeup."""
from pathlib import Path
import sys
import subprocess as sp
import argparse
import numpy as np
import gaze

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/'t-20261217-043606-a0316586'/'drafts'))
import dialogue_cels as mouth

# Current phoneme anchors on the new recording mapped to viseme keys of the prior lip drawing.
# This changes the drawing schedule, never the video playback rate.
MOUTH = [(0,0),(11,12),(13,15),(17,18),(20,21),(23,24),(25,26),(29,28),
         (32,30),(34,32),(48,48),(49,50),(51,52),(53,55),(55,57),(58,59),
         (59,61),(60,63),(61,65),(63,67),(65,69),(67,71),(79,79),
         (81,81),(83,83),(85,85),(86,87),(88,89),(89,91),(91,93),(93,95),
         (94,96),(95,98),(96,99),(98,101),(100,104),(123,123)]


def render(out):
    # Re-index just the mouth keys, while rest follows the original jaw position.
    base=mouth.keys
    mouth.keys=[(f,*mouth.tween(phase,base)) for f,phase in MOUTH]
    src=ROOT/'inputs/face-source.mp4'
    cmd=['ffmpeg','-v','error','-nostdin','-n']
    with sp.Popen(cmd+['-i',str(src),'-an','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],
                  stdout=sp.PIPE) as rd, sp.Popen(cmd+['-f','rawvideo','-pix_fmt','rgb24','-s','1024x576',
                  '-r','24','-i','pipe:0','-i',str(ROOT/'inputs/audio/breath-dialogue.wav'),
                  '-filter_complex','[1:a]atrim=start_sample=108000:end_sample=354000,asetpts=PTS-STARTPTS[voice]',
                  '-map','0:v','-map','[voice]','-c:v','libx264','-pix_fmt','yuv420p','-crf','13',
                  '-c:a','aac','-b:a','192k','-ac','2','-movflags','+faststart',str(out)],stdin=sp.PIPE) as wr:
        for n in range(124):
            data=rd.stdout.read(1024*576*3)
            frame=np.frombuffer(data,np.uint8).reshape(576,1024,3).copy()
            if n>=123:
                continue
            gaze.draw(frame,n,retouch=out.stem!="face-v1")
            mouth.paint(frame,n,True)
            wr.stdin.write(frame.tobytes())
        wr.stdin.close()
        if rd.wait() or wr.wait():
            raise RuntimeError("face cel render failed")

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',default='face-v2.mp4')
    render(ROOT/'inputs'/p.parse_args().out)
