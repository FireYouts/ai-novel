"""Re-ink the moving glasses on the S82 negative, and extract only its single laugh."""
import subprocess as sp
from plan import root
import film as a
from film import push,pop,line,d
# Local coordinates in 334 x 330 window on negative. Each rim is drawn
# through bridge, temporal corner and under-eye arc. Use the actual pose.
frames={
 10:(147,89,191,85,214,80,277,71,303,51,26,28),
 11:(144,96,190,91,213,86,276,74,302,53,26,28),
 13:(132,105,184,98,207,94,271,82,300,61,27,31),
 14:(130,111,181,108,206,104,272,89,298,69,26,30),
 15:(130,111,181,108,206,104,272,89,298,69,26,30),
 18:(114,164,168,167,203,172,269,168,295,144,30,30),
 19:(114,164,168,167,203,172,269,168,295,144,30,30),
 20:(102,214,160,218,195,216,265,211,290,190,30,30),
 21:(102,214,160,218,195,216,265,211,290,190,30,30),
 22:(85,262,151,261,191,264,258,261,284,243,31,31),
 23:(85,262,151,261,191,264,258,261,284,243,31,31)}
def rims(k):
    if k not in frames:return
    x,y,m,n,j,t,q,r,b,h,depth,depth2=frames[k]
    push(654,162)
    if k in (14,15):
        d('M131 105 Q153 84 176 93 Q155 92 142 104Z','c54b2d30',None)
        line('M223 69 Q243 61 262 62 L277 59','bd4b2630',2.9)
    if k in (18,19):
        d('M118 154 Q138 138 157 149 Q140 146 122 156 Z','cd592a27',None)
        d('M216 137 Q237 142 271 133 Q268 148 216 137 Z','db59282c',None)
        line('M117 105 Q130 98 148 102 M201 94 Q216 87 247 91','bea35554',2.5)
        line('M180 221 Q210 221 242 210','ca843738',1.8)
    if k in (22,23):
        d('M98 238 Q112 229 142 237 Q118 232 98 240 Z','da59282c',None)
        d('M197 234 Q228 226 259 234 L248 239 Q221 230 197 234Z','d259282c',None)
    for l,w,u,v,dep in ((x,y,m,n,depth),(j,t,q,r,depth2)):
        mid=(u+l)/2
        cy=(v+w)/2
        d(f'M{l} {w} C{l+2} {w-10} {u-3} {v-10} {u} {v} Q{u+1} {v+dep*.83} {mid} {cy+dep*.8} Q{l-1} {w+dep*.78} {l} {w}Z','40fff9e3','b3ad5c2d',1.65)
        line(f'M{l+2} {w} Q{l+2} {w+13} {l+9} {w+17}','e3fffddd',2.7)
        line(f'M{l+7} {w-4} L{mid} {cy-6}','d7ffe4a5',1.0)
    line(f'M{m} {n+3} Q{(m+j)/2} {(n+t)/2-9} {j} {t+2} M{q} {r+2} L{b} {h}','dca64c22',3.3)
    line(f'M{m+1} {n+1} Q{(m+j)/2} {(n+t)/2-9} {j-1} {t} M{q} {r} L{b} {h-1}','cef8c97d',1.15)
    pop()
def mix():
    import numpy as np, soundfile as sf
    from scipy.signal import butter, sosfilt, resample_poly
    inp=root/'results/S82/v001/take.mp4'
    out,sr=sf.read(root/'inputs/music.wav')
    assert sr==48000
    b=sp.check_output(['ffmpeg','-v','error','-i',str(inp),'-ac','1','-ar',str(sr),'-vn','-f','f32le','pipe:1'])
    # Cut before the second breath. Attenuate the unrelated music under the laugh.
    x=np.frombuffer(b,np.float32)[int(.45*sr):int(1.18*sr)]
    x=sosfilt(butter(3,[345,7000],fs=sr,btype='bandpass',output='sos'),x)
    x=resample_poly(x,11,10)
    t=np.arange(len(x))/sr
    x*=np.clip(t/.09,0,1)*np.clip((t[-1]-t)/.14,0,1)
    i=int(23.84*sr)
    out[i:i+len(x)]+=np.outer(x/abs(x).max(),[.129,.165])
    assert abs(out).max()<.99
    sf.write(root/'inputs/final.wav',out,sr,subtype='PCM_16')
if __name__=='__main__':mix()
