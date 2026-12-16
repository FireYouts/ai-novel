"""Synchronized review copy, stacked clean apertures with the V2.1 soundtrack."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'t-20261216-093645-7dcec1e6/exports/挽昼-逆光-V2重剪.mp4'
FIRST = '--first' in sys.argv
NEW = HERE/'exports'/('挽昼-逆光-V2.1重剪.mp4' if FIRST else '挽昼-逆光-V2.1定剪.mp4')
OUT = HERE/'exports'/('逆光-V2与V2.1同屏.mp4' if FIRST else '逆光-V2对V2.1定剪.mp4')


def label(text, font, sz, x, y, color, span=None):
    expr = (f"drawtext=fontfile='C\\:/Windows/Fonts/{font}':text='{text}':"
            f"fontsize={sz}:x={x}:y={y}:fontcolor=0x{color}")
    if span:
        expr+=f":enable='between(n,{span[0]},{span[1]-1})'"
    return expr


def build():
    filters=[]
    for i, y, name, color in [(0,0,'上版','bec7d6'),(1,720,'重剪','ffbf73')]:
        filters += [f"drawbox=x=0:y={y}:w=iw:h=88:color=0x101521:t=fill",
                    f"drawbox=x=34:y={y+26}:w=6:h=36:color=0x{color}:t=fill",
                    label(['V2','V2.1'][i], 'arialbd.ttf',34,59,y+28,color),
                    label(name,'msyhbd.ttc',34,156,y+25,'f3f5f9')]
    filters += [label('挽昼   /   逆光','msyh.ttc',30,260,28,'c6ccd6'),
                label('FUNK MANDALA', 'arialbd.ttf',27,915,31,'8792a4'),
                "drawtext=fontfile='C\\:/Windows/Fonts/consola.ttf':timecode='00\\:00\\:00\\:00':r=60:x=1189:y=28:fontsize=34:fontcolor=0xf3f5f9"]
    notes=[(0,'红蓝同框，接晨光里睁眼'),(208,'合影提前，停步看向塔顶'),(422,'保留回头与落脚'),
           (598,'蓝焰中伸手，牵手回忆多留十二帧'),(879,'蓝焰与红潮连续相撞'),
           (1160,'冲出红潮，金色瞳孔接推门'),(1302,'门缝的光接落下的蓝光'),
           (1442,'黑白反相，碎光飞散'),(1546,'飞鸟移到这里，接同伴回望'),(1705,'先看微笑，再读片名')]
    if not FIRST:
        notes.insert(5,(1062,'红潮中再次看见她的眼睛'))
    for i,(start,note) in enumerate(notes):
        stop=notes[i+1][0] if i+1<len(notes) else 1869
        filters.append(label(note,'msyh.ttc',30,260,748,'ffcd91',(start,stop)))
    filters.append(label('声音   /   V2.1 混音','msyh.ttc',26,'w-tw-39',751,'bec7d6'))
    chain = ''.join(f"[{i}:v]crop=1920:842:0:119:exact=1,scale=1440:632:flags=lanczos,setsar=1,"
                    f"pad=1440:720:0:88:color=black[v{i}];" for i in range(2))
    chain += '[v0][v1]vstack=inputs=2,'+','.join(filters)+'[out]'
    subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-n',
                    '-i',OLD,'-i',NEW,'-filter_complex_threads','4','-filter_complex',chain,
                    '-map','[out]','-map','1:a','-c:a','copy','-c:v','h264_nvenc','-preset','p6',
                    '-rc','vbr','-cq','17','-b:v','12M','-maxrate','18M','-bufsize','24M',
                    '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
                    '-metadata','title=逆光 · V2 与 V2.1 同屏','-movflags','+faststart',OUT],check=True)


if __name__ == '__main__':
    build()
