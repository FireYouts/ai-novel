"""Extract matched video samples directly with FFmpeg. Type and chapter markers match the video."""
import subprocess as sp
from tempfile import TemporaryDirectory
from PIL import Image, ImageDraw
from compare import TASK, SOURCES, BG, TINT, SEA, SUN, FG, DIM, LINE, BOLD, REG, LATIN, font

ROWS = [(19, 580, 268, '转头前'), (20, 580, 268, '转头起点'),
        (124, 720, 288, '眼部特写'), (201, 430, 378, '回望中景')]
TITLES = ['原版  /  Lanczos 2×', 'Topaz  /  Artemis LQ', 'Real-CUGAN', 'Real-ESRGAN  /  动画版', '局部补画合成']
W, H, DX, DY, LEFT, TOP = 400, 240, 412, 252, 156, 144


def sheet(cols, rows, filename):
    width = LEFT + DX*len(cols) + 14
    height = TOP + DY*len(rows) + 12
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    def label(x, y, content, size, color=FG, name=REG, align="lm"):
        draw.text((x, y), content, fill=color, font=font(name, size), anchor=align)
    label(22, 38, "风从海上来", 32, FG, BOLD)
    label(221, 39, "同帧细节对照", 26, SEA, BOLD)
    label(width-25, 39, "同位置裁切   /   每格 400 × 240   /   帧号从 0 起", 20, DIM, REG, 'rm')
    draw.line((22,74,width-26,74),fill=LINE,width=2)
    for j,i in enumerate(cols):
        x = LEFT + j*DX
        draw.rounded_rectangle((x,90,x+34,124),radius=6,fill=TINT[i])
        label(x+17, 106, "ABCDE"[i], 24, BG, LATIN, "mm")
        label(x+47, 106, TITLES[i], 23, FG, BOLD)
        draw.line((x,TOP-5,x+W-1,TOP-5),fill=TINT[i],width=3)
    for n,(f,_,_,title) in enumerate(rows):
        y = TOP + n*DY + 116
        label(24,y-34,f"F{f:03}",28, SUN if f in (19,201) else SEA, LATIN)
        label(24,y+4,title,22,FG,BOLD)
        label(24,y+42,f"{f/24:.3f} s",19,DIM)
    dest = TASK/'results'/filename
    with TemporaryDirectory(dir=TASK/'drafts') as work:
        template = work+'/grid.png'
        canvas.save(template)
        args = ['ffmpeg','-v','error','-xerror','-n','-filter_complex_threads','3','-i',template]
        graph=['[0:v]format=gbrp[grid0]']
        idx = 0
        for j,i in enumerate(cols):
            args += ['-threads','2','-i',SOURCES[i]]
            selected = '+'.join(f'eq(n,{f})' for f,_,_,_ in rows)
            sizes = '2048:1152' if i==0 else 'iw:ih'
            graph += [f"[{j+1}:v]select='{selected}',scale={sizes}:flags=lanczos:in_color_matrix=bt709:in_range=tv:out_range=full,format=gbrp,split={len(rows)}" +
                      ''.join(f'[c{j}_{n}]' for n in range(len(rows)))]
            for n,(_,cx,cy,_) in enumerate(rows):
                graph += [f'[c{j}_{n}]trim=start_frame={n}:end_frame={n+1},setpts=PTS-STARTPTS,crop={W}:{H}:{cx}:{cy}[tile{idx}]',
                          f'[grid{idx}][tile{idx}]overlay={LEFT+j*DX}:{TOP+n*DY}:format=gbrp[grid{idx+1}]']
                idx+=1
        sp.run(args+['-filter_complex',';'.join(graph),'-map',f'[grid{idx}]','-frames:v','1','-pix_fmt','rgb24','-update','1',dest], check=True)
        print(dest)


if __name__ == '__main__':
    sheet(range(5), ROWS, '五版同帧.png')
    sheet([0,4], [ROWS[0],ROWS[3]], 'AE.png')
