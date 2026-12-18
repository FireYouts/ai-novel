"""24 fps photography and exposure lists, separate draft and final assets.
Run from repository root with py -3 drafts/render.py pre 1 ... or final 1 ...
Input takes are previous production's original H3 frames, not an upscale of the previous edit.
"""
from pathlib import Path
import json,subprocess as sp,sys
import skia as sk
from plan import root,cuts
from stage import old,save
import film as art, sea, desk
from expression import eyes
from bridge import rims

def exposure(*spans):
    return [a+min(b-a-1,int(k*(b-a)/count)) for a,b,count in spans for k in range(count)]
def timing(s,pre):
    if s==3: return old/'results/S31/v002/take.mp4',exposure((0,16,44),(16,23,17),(23,29,23))
    if s==5: return old/'results/S31/v002/take.mp4',exposure((32,49,26),(49,70,30),(70,90,28))
    if s==4: return old/'results/S41/v001/take.mp4',exposure((0,46,72))
    if s==7: return old/'results/S41/v001/take.mp4',exposure((1,47,60))
    if s==8 and not pre: return root/'results/S82/v001/take.mp4',exposure((0,1,5),(0,73,73),(72,73,6))
    return None,None

def still(p):
    return sk.Image.MakeFromEncoded(sk.Data.MakeWithCopy(p.read_bytes()))

def negative(s,pre):
    n=cuts[s]-cuts[s-1]
    src,keys=timing(s,pre)
    if src is None:
        if s==8:
            for k,file in [(26,'pair-C'),(23,'lead'),(35,'land')]:
                img=still(root/f'inputs/{file}.png')
                for _ in range(k):yield img
        else:
            for _ in range(n):yield None
        return
    assert len(keys)==n
    idx=-1
    with sp.Popen(['ffmpeg','-v','error','-nostdin','-i',str(src),'-an','-f','rawvideo','-pix_fmt','bgra','pipe:1'],stdout=sp.PIPE) as proc:
        for k in keys:
            while idx<k:
                buf=proc.stdout.read(1344*768*4)
                idx+=1
                if len(buf)!=1344*768*4:raise IOError((s,idx))
                if k==idx:
                    img=sk.Image.frombytes(buf,(1344,768),colorType=sk.kBGRA_8888_ColorType)
            yield img
        while proc.stdout.read(1048576):pass
        if proc.wait():raise RuntimeError(src)

def frame(s,f,img,width):
    if s in (1,9):return sea.render(s,f,width)
    if s in (2,6):return desk.render(s,f,width)
    surf=sk.Surface(width,width*9//16)
    c=art.c=surf.getCanvas()
    c.scale(width/1024,width/1024)
    # The character drawings are full motion clips. The close-up uses one optical
    # reframing around the gaze line; the shared two-shot is kept locked.
    if s in (3,4,5,7):
        focal={3:(652,209),4:(342,276),5:(642,280),7:(337,277)}[s]
        zoom={3:1.00,4:1.025,5:1.095,7:1.075+.073*art.ease(0,33,f)}[s]
        c.translate(*focal);c.scale(zoom,zoom);c.translate(-focal[0],-focal[1])
    dest=sk.Rect.MakeXYWH(0,-4.57142857,1024,585.142857)
    c.drawImageRect(img,dest,sk.SamplingOptions(sk.FilterMode.kLinear))
    if s in (4,7):
        art.push(0,-4.57142857,1024/1344)
        eyes(s,f)
        art.pop()
    if s==8:
        if width==2048:
            art.push(0,-4.57142857,1024/1344)
            rims(f-5)
            art.pop()
        for x,y,z,r in [(403,511,.55,True),(626,517,.66,False)]:
            desk.boat(x,y,z,r)
    return surf.makeImageSnapshot()

def run(s,pre):
    lo,hi=cuts[s-1:s+1]
    width=704 if pre else 2048
    file=root/('drafts' if pre else 'inputs')/f'S{s:02}.mp4'
    cmd=['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','bgra','-s',f'{width}x{width*9//16}','-r','24','-i','pipe:0']
    if not pre:
        audio='final.wav' if s==8 else 'music.wav'
        cmd+=['-ss',str(lo/24),'-t',str((hi-lo)/24),'-i',str(root/'inputs'/audio),'-c:a','aac','-b:a','224k']
    cmd+=['-c:v','libx264','-threads','5','-preset','veryfast' if pre else 'fast','-crf','18' if pre else '14','-pix_fmt','yuv420p',str(file)]
    with sp.Popen(cmd,stdin=sp.PIPE) as w:
        for f,img in enumerate(negative(s,pre)):
            cell=frame(s,f,img,width)
            w.stdin.write(cell.tobytes())
        w.stdin.close()
        if w.wait(): raise RuntimeError(s)
    print(file.name,hi-lo,flush=True)

def report():
    t={}
    for s in (3,4,5,7,8):
        src,frames=timing(s,False)
        t[str(s)]=dict(source=src.relative_to(root.parent).as_posix(),frames=frames)
    save('drafts/timing.json',t)
if __name__=='__main__':
    pre=sys.argv[1]=='pre'
    if not pre:report()
    for s in map(int,sys.argv[2:]):run(s,pre)
