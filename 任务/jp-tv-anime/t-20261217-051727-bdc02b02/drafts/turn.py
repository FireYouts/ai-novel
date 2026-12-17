"""Expose up to 16 individually redrawn poses on their own moving H3 frames.
Only the existing video and the newly inked drawings are composited. No flow interpolation.
"""
import argparse
import json
from pathlib import Path
import subprocess as sp

ROOT=Path(__file__).resolve().parents[1]
TURN=ROOT/'inputs/turn'
SOURCE=ROOT/'inputs/turn-source.mp4'
def prep():
    for n in (18,26,34):
        sp.run(['ffmpeg','-v','error','-n','-i',str(SOURCE),'-vf',
                f"trim=start_frame={n},select='not(mod(n,2))',crop=540:454:188:0,tile=2x2",
                '-frames:v','1',str(TURN/f'page{n}.png')],check=True)


    sp.run(['ffmpeg','-v','error','-n','-i',str(SOURCE),'-vf',
            "select='eq(n,42)+eq(n,44)+eq(n,48)+eq(n,50)',crop=540:454:188:0,tile=2x2",
            '-frames:v','1',str(TURN/'page42.png')],check=True)


def render(out,full):
    # Exposure of the original drawing numbers, 24 fps. Blink at 22. Fast through front.
    holds=[(0,1),(1,1),(2,1),(3,1),(4,1),(5,1),(6,1),(7,1),(8,3),(10,3),(12,2),
           (14,2),(16,2),(18,2),(20,2),(22,1),(24,1),(26,1),(28,2),(30,1),
           (32,2),(34,2),(36,2),(38,3),(40,3),(42,2),(44,2),(46,3),(48,3),(50,2)]
    if full:
        holds[-5:]=[(42,3),(44,3),(48,3),(50,3)]
    order=[frame for frame,n in holds for _ in range(n)]
    assert len(order)==54
    # The 2x2 sheets use the exact video crop in prep. Each panel is its own drawing.
    # Soften only the outer edge of the cel on sky and the bottom edge across the scarf.
    args=['ffmpeg','-v','error','-n','-i',str(SOURCE)]
    graph=['[0:v]split=54'+''.join(f'[s{i}]' for i in range(54))]
    for i,f in enumerate(order):
        graph.append(f'[s{i}]trim=start_frame={f}:end_frame={f+1},setpts=PTS-STARTPTS[t{i}]')
    graph.append(''.join(f'[t{i}]' for i in range(54))+'concat=n=54:v=1:a=0,settb=1/24,setpts=N[base]')
    panels = []
    last='base'
    for j,start in enumerate((18,26,34,42) if full else (18,26,34),1):
        args.extend(['-i',str(TURN/f'clean{start}.png')])
        graph.append(f'[{j}:v]split=4'+''.join(f'[page{start+2*k}]' for k in range(4)))
        for k in range(4):
            f=(42,44,48,50)[k] if start==42 else start+2*k
            panels.append(f)
            begin=order.index(f)
            end=begin+order.count(f)-1
            graph.append(f"[page{start+2*k}]format=rgb24,crop=iw/2:ih/2:{k%2}*iw/2:{k//2}*ih/2:exact=1,"
                         "scale=540:454:flags=lanczos,format=yuva444p,setsar=1,"
                         "geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':"
                         "a='255*min(1,min(min(X,W-1-X)/22,(H-1-Y)/32))':i=nearest"
                         f"[draw{f}]")
            layer=last
            last=f'over{f}'
            graph.append(f"[{layer}][draw{f}]overlay=188:0:enable='between(n,{begin},{end})':eof_action=repeat[over{f}]")
    args.extend(['-filter_complex',';'.join(graph),'-map',f'[{last}]','-an','-fps_mode','passthrough',
                 '-c:v','libx264','-pix_fmt','yuv420p','-crf','12','-movflags','+faststart',str(out)])
    sp.run(args,check=True)
    out.with_suffix('.json').write_text(json.dumps(dict(source=SOURCE.name,exposures=order,
        panels=[dict(source=f,begin=order.index(f),end=order.index(f)+order.count(f)) for f in panels]),
        ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--prepare',action='store_true')
    p.add_argument('--out',default='turn-v2.mp4')
    p.add_argument('--initial',action='store_true')
    opt=p.parse_args()
    if opt.prepare:
        prep()
    else:
        render(ROOT/'inputs'/opt.out,not opt.initial)
