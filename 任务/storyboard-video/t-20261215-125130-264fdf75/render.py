"""Render 150 s, 24 fps. Run timeline.py and mix.py first."""
from props import *
import subprocess,time
temp=Path(os.environ['TEMP'])
def render(s,f):
 a=scene(s,f)
 for c in cues:
    if c['start']<=f<c['end']+2:
        txt(a,c['text'],640,570 if s['key']=='B2' else 636 if 98*24<f<124*24 or s['key']=='N4' else 645,44,'fffdf4',4)
        break
 return a
if __name__=='__main__':
 start=time.time()
 if 'check' in sys.argv:
    for h in range(4):
        out=np.zeros((6*180,4*320,3),np.uint8)
        for i,s in enumerate(shots[h*24:h*24+24]):
            a=render(s,(s['start']+s['end'])//2)
            over(out,cv.resize(a,(320,180),interpolation=cv.INTER_AREA),320*(i%4),180*(i//4))
            for f in [s['start'],s['end']-1]:render(s,f)
        cv.imwrite(str(temp/f'sheet{h}.jpg'),out)
        print('sheet',h,time.time()-start,flush=True)
 else:
    p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','bgr24','-s','1280x720','-r','24','-i','-','-i',f'results/mix{suffix}.flac','-c:v','libx264','-pix_fmt','yuv420p','-threads','8','-crf','16','-preset','fast','-maxrate','4600k','-bufsize','6800k','-vf','scale=out_color_matrix=bt709','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart','-c:a','aac','-b:a','160k','-ar','48000',f'exports/EP001{suffix}.mp4'],stdin=subprocess.PIPE)
    for i,s in enumerate(shots):
        for f in range(s['start'],s['end']):p.stdin.write(render(s,f).tobytes())
        if not i%10:print(i,round(time.time()-start),flush=True)
    p.stdin.close();assert p.wait()==0;print('3600 frames',time.time()-start)
