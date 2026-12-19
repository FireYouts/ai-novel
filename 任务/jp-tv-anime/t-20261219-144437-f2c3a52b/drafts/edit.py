"""Six second exposure test with the original sound. All cut intervals are half open."""
import subprocess
from pathlib import Path
T=Path(__file__).resolve().parents[1]
old=T.parent/'t-20261218-125013-dbf32f11'
ab=T.parent/'t-20261219-073327-f59862d3'
master=ab/'inputs/video/original-v314.mp4'
out=T/'exports'
out.mkdir(exist_ok=True)
short=out/'试片.mp4'
pair=out/'新旧对照.mp4'
def render(inputs,filters,dest):
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-y']
    for path in inputs:cmd+=['-i',str(path)]
    subprocess.run([*cmd,'-filter_complex',filters,'-map','[v]','-map','0:a:0',
        '-c:a','copy','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-threads','6',
        '-movflags','+faststart','-t','6',str(dest)],check=True)
def clip(n,i,j,framing,name):
    cut='trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS'%(i,j)
    if framing:cut+=',crop='+framing+',scale=1920:810:flags=lanczos'
    return f'[{n}:v]{cut},setsar=1,format=yuv420p[{name}];'
cuts=''.join([clip(0,0,50,'','a'),clip(1,0,12,'1010:426:234:342','b'),clip(1,12,42,'1344:568:0:134','c'),
              clip(0,92,105,'','d'),clip(2,0,39,'1344:568:0:100','e')])
render([master,old/'results/S39/v003/take.mp4',T/'results/S40/v001/take.mp4'],cuts+
       '[a][b][c][d][e]concat=n=5:v=1:a=0[v]',short)
def band(n,text,name):
    return f"[{n}:v]scale=1536:648:flags=lanczos,setsar=1,pad=1536:708:0:60:0x112932,drawtext=fontfile='C\\:/Windows/Fonts/msyh.ttc':text='{text}':x=32:y=12:fontcolor=0xfaf9ee:fontsize=30[{name}];"
render([master,short],band(0,'原版  /  S38 – S40　双人落锚','a')+band(1,'试剪  /  抓握切近，悬空引风，单人承重','b')+
       '[a][b]vstack=inputs=2[v]',pair)
