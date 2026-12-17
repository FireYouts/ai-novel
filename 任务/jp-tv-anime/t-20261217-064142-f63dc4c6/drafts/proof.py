"""First-pass comparison, before masking or tracking, made from the actual reference sheets."""
from io import BytesIO
import json
from pathlib import Path
import subprocess as sp
from PIL import Image, ImageDraw, ImageFont
from stills import TASK, PREVIOUS, FONTS, REG, BOLD, BG, FG, MINT, DIM, SEA, SUN

def main():
    inputs = PREVIOUS.parent/'inputs/cels'
    sources=[('Topaz 参考',inputs/'guide1.png',DIM), ('GPT Image',inputs/'ink1.png',SEA)]
    for label,key,color in [('Animagine XL 4.0','anim54',MINT), ('FLUX.2 Klein 9B','klein',SUN), ('Qwen Image 2.1','qwen','#C7C1FD')]:
        log=TASK/f'results/{key}_p1.json'
        if log.exists():
            sources.append((label,TASK/json.loads(log.read_text(encoding='utf8'))['file'],color))
    width=416*len(sources)+28
    canvas=Image.new('RGB',(width,528),BG)
    draw=ImageDraw.Draw(canvas)
    def label(x,y,s,sz,color=FG,face=REG,anchor='lm'):
        draw.text((x,y),s,font=ImageFont.truetype(str(FONTS/face),sz),fill=color,anchor=anchor)
    label(22,39,'风从海上来',32,FG,BOLD)
    label(221,39,'同一张中景参考   /   首轮补画',24,SEA)
    label(width-24,39,'F201     ·     8.375 秒     /     合成前',23,DIM,REG,'rm')
    draw.line((22,76,width-24,76),fill='#354F62',width=2)
    args=['ffmpeg','-v','error','-xerror','-n','-filter_complex_threads','2','-f','image2pipe','-c:v','png','-i','pipe:0']
    graph=['[0:v]format=rgb24[bg0]']
    for i,(name,path,color) in enumerate(sources):
        x=22+i*416
        label(x,110,name,25,color,BOLD)
        draw.line((x,139,x+399,139),fill=color,width=3)
        args += ['-i',path]
        graph += [f'[{i+1}:v]format=gbrp,crop=iw/2:ih/2:iw/2:ih/2:exact=1,scale=464:424:flags=lanczos,crop=400:360:26:32,format=rgb24[t{i}]',
                  f'[bg{i}][t{i}]overlay={x}:144:format=rgb[bg{i+1}]']
    buf=BytesIO()
    canvas.save(buf,format='PNG')
    dest=TASK/'results/models.png'
    sp.run(args+['-filter_complex',';'.join(graph),'-map',f'[bg{len(sources)}]','-frames:v','1','-pix_fmt','rgb24','-update','1',dest],input=buf.getvalue(),check=True)
    print(dest)

if __name__=='__main__':
    main()
