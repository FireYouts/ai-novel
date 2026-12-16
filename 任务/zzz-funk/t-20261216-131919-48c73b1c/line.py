"""Transition test. Let the door rim become the descending light on the downbeat."""
from dawn import BASE, Finish, np, subprocess

def soft(t):
    t=np.clip(t,0,1)
    return t*t*(3.-2.*t)

def frames():
    film=Finish()
    def image(n,rect):
        return np.frombuffer(film.frame(n,1302,rect),'u1').reshape(1080,1920,3)
    x=np.abs(np.arange(1920,dtype='f')-960)[None,:]
    for j in range(16):
        a=image(5232+j//2,[146,138,1624,712])[119:961].astype('f')
        k=7104 if j<5 else 7105 if j<10 else 7106+(j-10)//2
        rgb=image(k,[148,138,1624,712]).copy()
        b=rgb[119:961].astype('f')
        # Preserve the central strip of moving sunlight as the blue field pushes in.
        # Its tip yields to the light already present on the original animation.
        p=soft((j+.5)/12)
        bright=soft((a[:,:,1]-198)/46)
        edge=soft((x-((1-p)*970+44)+160)/260)
        sky=1-(1-edge*soft((j+.5)/4))*(1-.82*soft(j/10))
        core=bright*soft((230-161*soft(j/11)-x)/84)*soft((14-j)/4)
        blend=(sky*(1-core))[:,:,None]
        a*=1.+soft(j/10)*np.array([-.3,-.135,-.012],dtype='f')
        out=a*(1-blend)+b*blend
        if j>=10:
            out=np.maximum(out,b)
        rgb[119:961]=np.clip(out+.5,0,255)
        yield rgb.tobytes()

if __name__=='__main__':
    path=BASE/'inputs/门隙落光.mkv'
    cmd=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
         '-framerate','60','-i','pipe:0','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv444p',
         '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
         '-c:v','libx264','-qp','0','-preset','fast',path]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for data in frames(): proc.stdin.write(data)
    if proc.returncode: raise SystemExit(proc.returncode)
