"""Pair actual decoded film frames at matching beats. No image synthesis."""
import subprocess as sp
from stage import old, root
from compare import film
pairs=[
 (457,457,'折角与手指', '800:450:1248:440'),
 (587,563,'各自切前', None),
 (588,564,'各自切后', None),
 (647,647,'从桌面', '1344:756:352:396'),
 (702,702,'到海面', '1344:756:352:396')]
graph=[]
for stream in (0,1):
    graph.append(f'[{stream}:v]split={len(pairs)}'+''.join(f'[s{stream}_{i}]' for i in range(len(pairs))))
for i,row in enumerate(pairs):
    for stream in (0,1):
        frame=row[stream]
        box='crop='+row[3]+',' if row[3] else ''
        col=['ffd697','8de6dc'][stream]
        label=['原版    V3.7','重制    V3.8'][stream]
        graph.append(f"[s{stream}_{i}]trim=start_frame={frame}:end_frame={frame+1},setpts=PTS-STARTPTS,"+box+
        f"scale=640:360:flags=lanczos,setsar=1,pad=644:410:2:48:0x152638,drawtext=fontfile='C\\:/Windows/Fonts/msyh.ttc':text='{label}     /     F{frame}     /     {row[2]}':x=20:y=11:fontsize=22:fontcolor=0x{col}[v{stream}_{i}]")
    graph.append(f'[v0_{i}][v1_{i}]hstack[r{i}]')
graph.append(''.join(f'[r{i}]' for i in range(len(pairs)))+f'vstack={len(pairs)}[still]')
sp.run(['ffmpeg','-v','error','-n','-i',film(old),'-i',film(root),'-filter_complex',';'.join(graph),'-map','[still]','-frames:v','1','-q:v','2',str(root/'results/关键帧对照.jpg')],check=True)
