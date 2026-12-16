"""Extract selected frames at original size plus a contact sheet, without changing the source."""
import argparse
import json
import math
import subprocess as sp
import sys
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movie',type=Path)
    parser.add_argument('--frames',required=True,help='从零开始的源片帧号，用逗号隔开，按顺序填写')
    parser.add_argument('--out',required=True,type=Path)
    a=parser.parse_args()
    frames=[int(v) for v in a.frames.split(',')]
    if frames!=sorted(set(frames)) or frames[0]<0 or len(frames)>24:
        raise ValueError('请按升序提供最多 24 个不重复的非负帧号')
    movie=a.movie.resolve(strict=True)
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    ff=['ffmpeg','-nostdin','-v','error','-xerror','-n','-protocol_whitelist','file']
    selection='+'.join('eq(n\\,'+str(n)+')' for n in frames)
    sp.run(ff+['-i',str(movie),'-map','0:V:0','-vf','select='+selection,'-vsync','0',
               '-frames:v',str(len(frames)),'-start_number','0','pick-%02d.png'],cwd=out,check=True)
    if len(list(out.glob('pick-*.png')))!=len(frames):
        raise ValueError('帧号越界，请按源片帧数重新选帧并使用新目录')
    w=min(3,len(frames))
    h=math.ceil(len(frames)/w)
    sp.run(ff+['-start_number','0','-i','pick-%02d.png','-vf',
        f'scale=448:252:force_original_aspect_ratio=decrease,pad=448:252:(ow-iw)/2:(oh-ih)/2,tile={w}x{h}:padding=3',
        '-frames:v','1','sheet.png'],cwd=out,check=True)
    mapping={}
    for i,n in enumerate(frames):
        name=f'frame-{n:06d}.png'
        (out/f'pick-{i:02d}.png').rename(out/name)
        mapping[name]=n
    (out/'index.json').write_text(json.dumps(mapping,indent=2)+'\n',encoding='utf-8')
    print('从左到右、从上到下，源片帧号',frames)
    print(out/'sheet.png')


if __name__=='__main__':
    try:main()
    except (OSError,ValueError,sp.CalledProcessError) as exc:sys.exit('抽帧未完成 '+str(exc))
