"""Match global time exactly. An interactive cut-aligned view lives next to this export."""
from stage import root,old
import subprocess as sp
def film(p):return str(p/'exports/v001/film.mp4')
def label(text,x,size,color):
    return f"drawtext=fontfile='C\\:/Windows/Fonts/msyh.ttc':text='{text}':x={x}:y=(62-text_h)/2:fontsize={size}:fontcolor=0x{color}"
def build():
    graph='[0:v]scale=1280:720:flags=lanczos,setsar=1[a];[1:v]scale=1280:720:flags=lanczos,setsar=1[b];[a][b]hstack,pad=2560:784:0:64:0x162637,drawbox=x=1279:y=0:w=2:h=784:color=0x162637:t=fill'
    graph+=','+label('V3.7    原样片',45,30,'ffd69e')+','+label('V3.8    重制版',1325,30,'8ee5da')
    graph+=','+label('第二艘船    /    同一时码',916,24,'edf0ef')+','+label('原速    /    右片声音',2266,24,'edf0ef')+'[v]'
    sp.run(['ffmpeg','-v','error','-n','-i',film(old),'-i',film(root),'-filter_complex',graph,'-map','[v]','-map','1:a','-c:v','libx264','-crf','16','-preset','fast','-threads','8','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(root/'exports/新旧对照.mp4')],check=True)
if __name__=='__main__':build()
