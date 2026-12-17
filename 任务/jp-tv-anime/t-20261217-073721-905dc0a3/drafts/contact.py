"""Produce the native paired-frame comparison from the two final masters, without recompressing crops."""
from pathlib import Path
import subprocess as sp
import tempfile
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
old = root.parent/'t-20261217-061733-8012982f/exports/E.mp4'
new = root/'exports/v004/film.mp4'
out = root/'results/接点对照.png'
rows = [(19,464,400,520,168),(202,396,338,442,332),(215,396,338,484,336)]
ff = ['ffmpeg','-v','error','-xerror','-nostdin','-n']
with tempfile.TemporaryDirectory() as tmp:
    args, lines = [], []
    for j,(start,w,h,x,y) in enumerate(rows):
        header = Image.new('RGB',(1600*2,53*2),'#111e26')
        draw = ImageDraw.Draw(header)
        face = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',41)
        time = ImageFont.truetype('C:/Windows/Fonts/consola.ttf',40)
        for i,name,tint in [(0,'E 版  ·  GPT Image','#b4d8d6'),(1,'V3.2  ·  本机 Qwen','#f1cfb1')]:
            draw.text((i*1600+41,51),name,fill=tint,font=face,anchor='lm')
            draw.text((i*1600+1554,51),f'F{start:03}  /  F{start+1:03}',fill='#f5f2eb',font=time,anchor='rm')
        head=Path(tmp)/f'head{j}.png'
        header.resize((1600,53),Image.Resampling.LANCZOS).save(head)
        args.extend(['-i',head])
        lines.append(f'[{6+j}:v]format=rgb24[header{j}]')
        for i in (0,1):
            lines.append(f'[{2*j+i}:v]crop={w}:{h}:{x}:{y},scale=396:338:in_color_matrix=bt709:in_range=tv:out_range=full:flags=lanczos,format=rgb24,setsar=1,tile=2x1:padding=2:color=0x111e26[p{j}{i}]')
        lines.append(f'[p{j}0]pad=806:338:0:0:0x111e26[left{j}]')
        lines.append(f'[left{j}][p{j}1]hstack[pair{j}]')
    lines.append('[header0][pair0][header1][pair1][header2][pair2]vstack=inputs=6[o]')
    movies=[a for start,*_ in rows for file in (old,new) for a in ['-ss',str(start/24),'-i',file]]
    sp.run([*ff,*movies,*args,'-filter_complex_threads','3','-filter_complex',';'.join(lines),
            '-map','[o]','-frames:v','1','-update','1',out],check=True)
