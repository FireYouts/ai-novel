"""48 kHz dialogue premix for this edit. Timeline in 24 fps frames."""
from pathlib import Path
import argparse
import json
import subprocess
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile
import seaside

ROOT = Path(__file__).resolve().parents[1]
SR = 48000
SPF = 2000


def read(path):
    cmd = ['ffmpeg','-v','error','-nostdin','-i',str(ROOT/path),'-vn',
           '-ac','1','-ar',str(SR),'-f','f32le','pipe:1']
    return np.frombuffer(subprocess.check_output(cmd),dtype='<f4').astype(float)


def gain(db):
    return 10.**(db/20.)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--turn',type=int,required=True)
    p.add_argument('--gust',type=int,required=True)
    p.add_argument('--breath',type=int,required=True)
    p.add_argument('--take',default='mix01')
    args = p.parse_args()
    b = json.loads((ROOT/'drafts/board.json').read_text(encoding='utf8'))
    a,dialogue,tail=[s['use'] for s in b['shots']]
    assert dialogue[0] == 0
    start = a[1]-a[0]
    length = b['edit_frames']
    assert start + dialogue[1] + tail[1]-tail[0] == length
    pos = np.arange(SPF*length)/SPF
    # Soft drop under the lines, no dependency on compressor release time.
    sea = seaside.render(length,args.turn/24.,args.gust/24.,1)
    vol = np.interp(pos,[0, start-8, start+8, start+102,start+132,length],
                    [0.,0.,-4.,-4.,.5,.5])
    out = sea*gain(vol[:,None])
    # Keep just the short intake of breath, far from the garbled speech.
    breath = read('results/S02/v002/take.mp4')[36*SPF:50*SPF]
    breath *= np.hanning(len(breath))**.66
    breath *= .082/max(abs(breath))
    begin = SPF*(args.breath-7)
    out[begin:begin+len(breath)] += breath[:,None]
    # Dry voice at center, a single low-level early reflection off the pier.
    voice = read('inputs/audio/phrase.wav')[:dialogue[1]*SPF]
    voice = sosfilt(butter(2,92,'highpass',fs=SR,output='sos'),voice)
    reflected = sosfilt(butter(2,3800,'lowpass',fs=SR,output='sos'),voice)
    for ch,ms in [(0,28),(1,35)]:
        for delay,level,source in [(0,1.6,voice),(ms,-20,reflected)]:
            loc = start*SPF+delay*48
            out[loc:loc+len(source),ch] += source*gain(level)
    peak = float(np.max(np.abs(out)))
    out *= min(gain(1.0),gain(-1.7)/peak)
    result = ROOT/'inputs/sea'/args.take
    with result.with_suffix('.wav').open('xb') as stream:
        wavfile.write(stream,SR,np.rint(out*32767.).astype(np.int16))
    record = dict(rate=SR,fps=24,frames=length,turn=args.turn,gust=args.gust,
                  footsteps_seconds=[.55,.90],breath_center=args.breath,
                  breath_source='S02 v002 [36,50)',speech_source='inputs/audio/phrase.wav',
                  voice_start_frame=start,spoken_beats=[[start+x,start+y] for x,y in
                  ((15,32),(49,72),(81,103))],samples=len(out),
                  peak_dbfs=float(20*np.log10(np.max(abs(out)))),
                  rms_dbfs=float(10*np.log10((out*out).mean())))
    with result.with_suffix('.json').open('x',encoding='utf8') as f:
        json.dump(record,f,ensure_ascii=False,indent=2)
        f.write('\n')
    print(record)


if __name__ == '__main__':
    main()
