"""Re-expose each held source once. Composite the corrected face cels onto moving D."""
from pathlib import Path
import subprocess as sp
import json
import hashlib
import argparse
from itertools import groupby
from audit_motion import FILES, exposure_pairs, metadata

TASK=Path(__file__).resolve().parents[1]
OUT=TASK/'exports'
REG=json.loads((TASK/'drafts/registration.json').read_text(encoding='utf8'))
FF=['ffmpeg','-v','error','-nostdin','-n','-xerror']
N=2048*1152*3//2


def hold_map():
    pairs=exposure_pairs()
    repeats=set(i for ns in pairs.values() for i in ns)
    times=[]
    for i in range(248):
        times.append(times[-1] if i in repeats else i)
    return [list(ns) for _,ns in groupby(range(248),key=times.__getitem__)]


def mat(k, first_pass):
    # Alpha falloff is confined to the border of the new cel. Never crossfade poses.
    if k < 4:
        border='min(min((X-2)/27,(W-3-X)/37),min((Y-3)/110,(H-3-Y)/45))'
        if first_pass:
            return border
        # Let the original locks continue down across the neck. The transition
        # follows the long strand next to the cheek, then rises below the ear.
        split=[387,368,345,330][k]
        shaft=f'({split}-X+0.12*(Y-380))'
        ends=f'max(min({shaft}/32,(520-Y)/55),(408-Y)/83)'
        ear=f'min((X-{split}-29)/37,(498-Y)/36)'
        return f'min({border},max(max(({split}-X)/32,{ends}),{ear}))'
    if k <= 7:
        cx,cy,rx,ry=193,201,181,166
    elif k==8:
        cx,cy,rx,ry=184,203,170,166
    elif k==9:
        cx,cy,rx,ry=231,208,163,167
    elif k<12:
        cx,cy,rx,ry=237,214,158,164
    else:
        cx,cy,rx,ry=230,220,152,166
    return f'(1-pow(abs((X-{cx})/{rx}),4)-pow(abs((Y-{cy})/{ry}),4))*2.45'


def position(start, offsets, axis, base):
    # Register a drawing to the original exposure in output coordinates.
    terms=[]
    for val,items in groupby(enumerate(offsets),key=lambda pair: pair[1][axis]):
        idx=[start+item[0] for item in items]
        if val:
            # Use presentation time, not overlay's one-based x/y counter.
            terms.append(f'+({val})*between(24*t,{idx[0]-.5},{idx[-1]+.5})')
    return str(base)+''.join(terms)


def filters(first_pass):
    g=[]
    for i in range(4):
        g.append(f'[{i+1}:v]format=gbrp,split=4'+''.join(f'[p{i*4+j}]' for j in range(4)))
    base='0:v'
    for k,r in enumerate(REG):
        w,h,x,y=r['crop']
        a,b=r['span']
        j=r['slot']
        fg=f"crop=iw/2:ih/2:{j%2}*iw/2:{j//2}*ih/2:exact=1"
        alpha=mat(k, first_pass)
        g.append(f"[p{k}]{fg},scale={w}:{h}:flags=lanczos:out_color_matrix=bt709:out_range=tv,"
                 "format=yuva444p,setsar=1,"
                 "geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':"
                 f"a='255*clip({alpha},0,1)':i=nearest[ink{k}]")
        xp=position(a,r['offsets'],0,x)
        yp=position(a,r['offsets'],1,y)
        g.append(f"[{base}][ink{k}]overlay=x='{xp}':y='{yp}':enable='between(n,{a},{b-1})':"
                 f"format=yuv420:eof_action=repeat[comp{k}]")
        base=f'comp{k}'
    return ';'.join(g),base


def render(name):
    dest=(TASK/'drafts' if name=='E-test.mp4' else OUT)/name
    assert not dest.exists()
    keys={i:(j,tuple(offset)) for j,r in enumerate(REG)
          for i,offset in enumerate(r['offsets'],r['span'][0])}
    for group in hold_map():
        assert len({keys.get(i) for i in group})==1, group
    graph,sink=filters(name=='E-test.mp4')
    cmd=FF+['-filter_complex_threads','4','-f','rawvideo','-s','2048x1152','-pix_fmt','yuv420p',
            '-framerate','24','-color_range','tv','-colorspace','bt709','-i','pipe:0']
    for j in range(4):
        cmd.extend(['-i',TASK/'inputs/cels'/f'ink{j}.png'])
    cmd+=['-i',FILES['A'],'-filter_complex',graph,'-map',f'[{sink}]','-map','5:a:0',
          '-c:a','copy','-c:v','libx264','-crf','12','-preset','medium','-pix_fmt','yuv420p',
          '-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','iec61966-2-1',
          '-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1',
          '-movflags','+faststart',dest]
    selected=[]
    with sp.Popen(FF+['-i',FILES['D'],'-an','-pix_fmt','yuv420p','-f','rawvideo','-'],stdout=sp.PIPE) as rd, sp.Popen(cmd,stdin=sp.PIPE) as wr:
        for group in hold_map():
            packets=[rd.stdout.read(N) for _ in group]
            if any(len(p)!=N for p in packets):
                raise EOFError('incomplete input')
            i=(len(group)-1)//2
            for _ in group:
                wr.stdin.write(packets[i])
                selected.append(group[i])
        wr.stdin.close()
        if rd.stdout.read(1) or rd.wait() or wr.wait():
            raise ValueError('video export failed')
    report=metadata(dest,'E')
    assert report['aac_sha256']==metadata(FILES['A'],'A')['aac_sha256']
    with (TASK/'results'/(dest.stem+'.json')).open('x',encoding='utf8') as f:
        json.dump(dict(base='D',base_hash=hashlib.sha256(FILES['D'].read_bytes()).hexdigest(),
                       frames=selected,render=report,graph=graph),f,indent=2,ensure_ascii=False)
        f.write('\n')
    print(dest,report['sha256'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--name',default='E.mp4')
    render(parser.parse_args().name)
