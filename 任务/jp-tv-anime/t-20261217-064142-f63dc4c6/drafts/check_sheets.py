"""Validate local inputs and compare their registration against the original guide, not the GPT drawings."""
from pathlib import Path
import hashlib
import json
import sys
import subprocess as sp
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
E=ROOT.parent/'t-20261217-061733-8012982f'
sys.path.insert(0,str(E/'drafts'))
from register import translation
from audit_motion import metadata, read, FILES


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gray(path,w,h):
    raw=sp.check_output(['ffmpeg','-v','error','-xerror','-i',path,'-vf',
        f'scale={2*w}:{2*h}:flags=lanczos,format=gray','-f','rawvideo','-'])
    return np.frombuffer(raw,np.uint8).reshape(2*h,2*w)


def main():
    out={'coordinates':'Topaz guide panel, pixels; registration window x=68,y=60,w=panel_w-146,h=panel_h-120; integer displacement minimizing mean squared luma error within ±34. Diagnostic only.',
         'sheets':{},'films':{}}
    refs=read(E/'inputs/cels/prompts.json')
    for k,guide in enumerate(refs):
        w,h,*_=guide['crop']
        original=E/guide['source']
        ref=gray(original,w,h)
        targets=[('E',E/guide['result'])]
        for receipt in sorted((ROOT/'results').glob(f'*_p{k}.json')):
            d=read(receipt)
            graph=read(ROOT/'inputs/graphs'/receipt.name)
            sources=[node['inputs']['image'] for node in graph.values() if node['class_type']=='LoadImage']
            assert sources==[original.name] and d['input_sha256']==digest(original)
            image=ROOT/d['file']
            assert d['sha256']==digest(image)
            targets.append((receipt.stem[:-3],image))
        for label,path in targets:
            generated=gray(path,w,h)
            offsets={frame:translation(ref,generated,slot%2*w+68,slot//2*h+60,w-146,h-120,34)
                     for slot,frame in enumerate(guide['frames'])}
            out['sheets'].setdefault(label,{}).update(offsets)
    for label,offsets in out['sheets'].items():
        print(label,len(offsets),'max displacement per axis:',np.max(np.abs(list(offsets.values())),axis=0))
    locked=read(E/'results/E.json')
    for path in sorted((ROOT/'exports').glob('*.mp4')):
        if path.stem in ('compare','models'):
            continue
        report=read(ROOT/'results'/(path.stem+'.json'))
        info=metadata(path,'F')
        assert info['aac_sha256']==locked['render']['aac_sha256']
        assert info['sha256']==report['render']['sha256']
        assert all(report[key]==locked[key] for key in ('base_hash','frames','graph'))
        assert report['base_hash']==digest(FILES['D'])
        out['films'][path.name]=dict(render=info,identical_graph_and_timing=True,identical_aac=True)
        print(path.name,info['decoded_frames'],info['sha256'][:12])
    (ROOT/'results/sheets.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
