"""Synchronized review copy, stacked clean apertures with the V2 soundtrack."""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1]/'storyboard-video/t-20261215-125232-d97945df/exports/挽昼-逆光-高燃反差版.mp4'
NEW = HERE/'exports/挽昼-逆光-V2重剪.mp4'
OUT = HERE/'exports/逆光-新旧同屏对照.mp4'


def label(text, font, sz, x, y, color, span=None):
    expr = (f"drawtext=fontfile='C\\:/Windows/Fonts/{font}':text='{text}':"
            f"fontsize={sz}:x={x}:y={y}:fontcolor=0x{color}")
    if span:
        expr+=f":enable='between(n,{span[0]},{span[1]-1})'"
    return expr


def build():
    filters=[]
    for i, y, name, color in [(0,0,'原版','bec7d6'),(1,720,'重剪','ffbf73')]:
        filters += [f"drawbox=x=0:y={y}:w=iw:h=88:color=0x101521:t=fill",
                    f"drawbox=x=34:y={y+26}:w=6:h=36:color=0x{color}:t=fill",
                    label(f'V{i+1}', 'arialbd.ttf',36,60,y+28,color),
                    label(name,'msyhbd.ttc',34,134,y+25,'f3f5f9')]
    filters += [label('挽昼   /   逆光','msyh.ttc',30,260,28,'c6ccd6'),
                label('FUNK MANDALA', 'arialbd.ttf',27,915,31,'8792a4'),
                "drawtext=fontfile='C\\:/Windows/Fonts/consola.ttf':timecode='00\\:00\\:00\\:00':r=60:x=1189:y=28:fontsize=34:fontcolor=0xf3f5f9"]
    notes=[(0,'红影、冷光与睁眼'),(208,'从人群切到停步'),(422,'先看她回头，再看红影'),
           (598,'蓝焰间闪回牵手'),(879,'铜管停顿时，看见同伴'),(1090,'红眼呼应开场，金瞳留到突围'),
           (1248,'门缝的光，接回落下的蓝光'),(1442,'剪影恢复原速，接反相'),
           (1583,'保留回望与微笑'),(1705,'片尾题字与余响')]
    for i,(start,note) in enumerate(notes):
        stop=notes[i+1][0] if i+1<len(notes) else 1869
        filters.append(label(note,'msyh.ttc',30,260,748,'ffcd91',(start,stop)))
    filters.append(label('声音   /   V2 混音','msyh.ttc',26,'w-tw-39',751,'bec7d6'))
    chain = ''.join(f"[{i}:v]crop=1920:842:0:119:exact=1,scale=1440:632:flags=lanczos,setsar=1,"
                    f"pad=1440:720:0:88:color=black[v{i}];" for i in range(2))
    chain += '[v0][v1]vstack=inputs=2,'+','.join(filters)+'[out]'
    subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-n',
                    '-i',OLD,'-i',NEW,'-filter_complex_threads','4','-filter_complex',chain,
                    '-map','[out]','-map','1:a','-c:a','copy','-c:v','h264_nvenc','-preset','p6',
                    '-rc','vbr','-cq','17','-b:v','12M','-maxrate','18M','-bufsize','24M',
                    '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
                    '-metadata','title=逆光 · 新旧同屏对照','-movflags','+faststart',OUT],check=True)


if __name__ == '__main__':
    build()
