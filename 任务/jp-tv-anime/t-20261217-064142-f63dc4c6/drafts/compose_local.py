"""Reproduce E with the original shot timing and masks, using only the specified offline sheets."""
import argparse
from pathlib import Path
import json
import subprocess as sp
import sys
import hashlib

TASK=Path(__file__).resolve().parents[1]
OUT=TASK/'exports'
E=TASK.parent/'t-20261217-061733-8012982f'
sys.path.insert(0,str(E/'drafts'))
from finish import FF, N, FILES, REG, filters, hold_map, metadata


def render(name,labels):
    OUT.mkdir(exist_ok=True)
    dest=OUT/name
    assert not dest.exists()
    reports=[json.loads((TASK/'results'/f'{label}_p{k}.json').read_text(encoding='utf8'))
             for k,label in enumerate(labels)]
    checked=json.loads((E/'results/E.json').read_text(encoding='utf8'))
    for j,r in enumerate(reports):
        assert r['page']==j
        assert r['input_sha256']==hashlib.sha256((E/f'inputs/cels/guide{j}.png').read_bytes()).hexdigest()
        assert r['sha256']==hashlib.sha256((TASK/r['file']).read_bytes()).hexdigest()
    keys={i:(j,tuple(offset)) for j,r in enumerate(REG)
          for i,offset in enumerate(r['offsets'],r['span'][0])}
    for group in hold_map():
        assert len({keys.get(i) for i in group})==1, group
    graph,sink=filters(False)
    assert graph==checked["graph"]
    cmd=FF+['-filter_complex_threads','4','-f','rawvideo','-s','2048x1152','-pix_fmt','yuv420p',
            '-framerate','24','-color_range','tv','-colorspace','bt709','-i','pipe:0']
    for j in range(4):
        cmd.extend(['-i',TASK/reports[j]['file']])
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
    assert selected==checked['frames']
    report=metadata(dest,'F')
    assert report['aac_sha256']==metadata(FILES['A'],'A')['aac_sha256']
    with (TASK/'results'/(dest.stem+'.json')).open('x',encoding='utf8') as f:
        json.dump(dict(base='D',sheets=reports,base_hash=hashlib.sha256(FILES['D'].read_bytes()).hexdigest(),
                       frames=selected,render=report,graph=graph),f,indent=2,ensure_ascii=False)
        f.write('\n')
    print(dest,report['sha256'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--name',default='F.mp4')
    parser.add_argument('labels',nargs=4)
    args=parser.parse_args()
    render(args.name,args.labels)
