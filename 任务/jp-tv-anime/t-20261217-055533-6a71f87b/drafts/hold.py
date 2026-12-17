"""Test original cel exposure after Artemis. Never hold across distinct poses."""
from itertools import groupby
import json
import subprocess as sp
import time
from upscale import TASK, ORIGINAL, SHA, digest, media, aac_digest, APP, META, DATA, OPTIONS
from check import frame_samples
import os


def stabilize():
    src=TASK/'results/artemis.json'
    ref=json.loads(src.read_text(encoding='utf8'))
    assert ref['input_sha256']==digest(ORIGINAL)==SHA
    assert OPTIONS['artemis'][1] in ref['filter']
    exposures=ORIGINAL.parents[2]/'inputs/turn-v2.json'
    order=json.loads(exposures.read_text(encoding='utf8'))['exposures']
    assert len(order)==54 and len(set(order))==29
    # Source pose equality is the original photographer's decision. Only S01 has this table.
    cells=[]
    for _,group in groupby(range(len(order)),key=order.__getitem__):
        block=list(group)
        cells.append(block)
    cells.extend([[i] for i in range(54,248)])
    env=dict(os.environ,TVAI_MODEL_DIR=str(META)+'\\',TVAI_MODEL_DATA_DIR=str(DATA)+'\\')
    out=TASK/'exports/artemis-held.mp4'
    assert not out.exists()
    out.parent.mkdir(exist_ok=True,parents=True)
    dec=[APP/'ffmpeg.exe','-v','error','-n','-nostdin','-i',ORIGINAL,'-an','-vf',ref['filter'],
         '-fps_mode','passthrough','-pix_fmt','yuv420p','-f','rawvideo','pipe:1']
    enc=['ffmpeg','-v','error','-n','-nostdin','-f','rawvideo','-pix_fmt','yuv420p','-s','2048x1152',
         '-framerate','24','-i','pipe:0','-i',ORIGINAL,'-map','0:v','-map','1:a:0','-c:a','copy',
         '-c:v','libx264','-crf','13','-preset','medium','-pix_fmt','yuv420p','-colorspace','bt709',
         '-color_trc','iec61966-2-1','-color_primaries','bt709','-color_range','tv','-movflags','+faststart',out]
    size=2048*1152*3//2
    start=time.monotonic()
    selected=[]
    with sp.Popen(dec,stdout=sp.PIPE,env=env) as reader,sp.Popen(enc,stdin=sp.PIPE) as writer:
        for indices in cells:
            images=[reader.stdout.read(size) for _ in indices]
            if any(len(raw)!=size for raw in images):
                raise EOFError(indices)
            mid=(len(indices)-1)//2
            selected.extend([indices[mid]]*len(indices))
            for _ in indices:
                writer.stdin.write(images[mid])
        writer.stdin.close()
        assert not reader.stdout.read(1)
        if reader.wait() or writer.wait():
            raise RuntimeError('render failed')
    elapsed=round(time.monotonic()-start,2)
    assert len(selected)==248 and selected[54:]==list(range(54,248))
    assert all(order[i]==order[s] for i,s in enumerate(selected[:54]))
    streams=media(out)
    assert streams[0]['nb_read_frames']=='248' and streams[0]['avg_frame_rate']=='24/1'
    assert aac_digest(out)==ref['aac_sha256']
    _,measured=frame_samples(out)
    result=dict(**{k:ref[k] for k in ['source','input_sha256','filter','version','aac_sha256']},
                name='artemis-held',seconds=elapsed,streams=streams,sha256=digest(out),
                original_exposure_hash=digest(exposures),first_shot_input_frames=selected[:54],held=measured)
    with out.with_suffix('.json').open('x',encoding='utf8') as f:
        json.dump(result,f,indent=2,ensure_ascii=False)
        f.write('\n')
    print(measured,elapsed)


if __name__=='__main__':
    stabilize()
