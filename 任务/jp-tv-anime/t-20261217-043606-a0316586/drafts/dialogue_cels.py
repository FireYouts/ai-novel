"""Timed 2D dialogue cels over a moving H3 performance, for this cut only."""
from pathlib import Path
import numpy as np
import subprocess as sp
from PIL import Image, ImageDraw, ImageFilter
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'results/S02/v001/take.mp4'
DEST = ROOT/'inputs/spoken.mp4'
AUDIO = ROOT/'inputs/audio/phrase.wav'
# XY in the cropped cel, width of a resting mouth, vertical half-smile, perspective.
rest = [(0,145,69,83,-3,-.173),(26,145,69,83,-3,-.173),(44,142,69,89,-2,-.157),
        (54,138,65,99,2,-.123),(61,134,61,120,4,-.1),(70,128,57,140,7,-.087),
        (78,123,55,146,9,-.085),(97,121,55,149,9,-.085),(111,118,44,154,10,-.082),
        (123,118,44,154,10,-.082)]
# Frames, width factor, separation in pixels, upper teeth, rounding.
keys = [(0,1,0,0,0),(13,1,0,0,0),
        (15,1.12,10,.7,.1),(17,1.19,16,.75,0),(18,1.1,8,.6,0),
        (19,1,5,.55,.1),(21,1.16,40,.5,.1),(23,1.18,32,.6,.1),
        (24,1.23,15,.74,0),(25,1.1,6,.6,0),(27,1.22,35,.6,0),(29,1.23,28,.65,0),
        (31,1.12,5,.3,.05),(32,1,0,0,0),(48,1,0,0,0),
        (50,.72,24,.1,.8),(52,.67,30,.05,1),(54,.72,9,.22,.5),(55,.88,8,.45,.12),
        (57,1.12,39,.4,.1),(59,1.05,28,.5,.14),(61,1,12,.81,.02),(63,1.04,14,.9,0),
        (65,.65,21,.12,.9),(67,.75,27,.17,.65),(69,1.04,12,.7,.04),(71,1,0,0,0),
        (79,1,0,0,0),(81,1,12,.9,0),(83,1.01,16,.8,0),(84,.91,4,.5,0),
        (85,.8,0,0,0),(86,.79,0,0,0),(87,.51,18,.1,.9),(89,.53,25,.05,.89),
        (90,.82,10,.7,.1),(91,.94,8,.66,0),(93,1,39,.55,.02),(95,.96,26,.71,.13),
        (96,.93,9,.63,0),(97,.88,6,.51,0),(99,.81,28,.46,.35),(101,.83,20,.3,.3),
        (103,.98,4,.2,0),(104,1,0,0,0),(123,1,0,0,0)]


def tween(f, table):
    t = np.array(table, float).T
    return [float(np.interp(f, t[0], r)) for r in t[1:]]


def paint(frame,f,final=False):
    x,y,width,smile,tilt = tween(f,rest)
    span,opening,teeth,roundness = tween(f,keys)
    if f <= (13 if final else 10):
        return
    # Reconstruct uninterrupted cheek colour across the old mouth area.
    cell = frame[336:478,480:700]
    yy,xx = np.mgrid[0:142,0:220]
    if final:
        left = np.median(cell[25:82,14:33],axis=(0,1))
        right = np.median(cell[28:60,201:214],axis=(0,1))
        cheek = left*(1-xx[...,None]/219)+right*(xx[...,None]/219)
        m=np.clip((1.12-abs((xx-128)/94)**4-abs((yy-(y+7)-tilt*(xx-x))/41)**3)*2.15,0,1)
        mask = (m*m*(3.-2.*m))[...,None]
    else:
        left = np.mean(cell[:,18:24],1)
        right = np.mean(cell[:,202:208],1)
        cheek = left[:,None,:]*(1-xx[...,None]/219)+right[:,None,:]*(xx[...,None]/219)
        mask = np.clip((1.14-((xx-133)/96)**4-((yy-(y+7)-tilt*(xx-x))/37)**4)*4,0,1)[...,None]
    # Paint only the lip drawing on a fourfold supersampled cel.
    S=4
    overlay=Image.new("RGBA",(220*S,142*S))
    pen=ImageDraw.Draw(overlay)
    t=np.linspace(-1,1,95)
    half=width*span/2
    bulge=(1-t*t)**(.90-.26*roundness)
    center=y+tilt*t*half+smile*bulge*span
    high=center-opening*.29*bulge
    low=center+opening*.71*bulge
    def band(top,base,color):
        coords=list(zip(np.rint(S*(x+t*half)).astype(int),np.rint(S*top).astype(int)))
        coords+=list(zip(np.rint(S*(x+t[::-1]*half)).astype(int),np.rint(S*base[::-1]).astype(int)))
        pen.polygon(coords,fill=color)
    # Vermilion border, oral cavity, tongue plane, and tooth strip.
    band(high-(8+1.9*np.sin(t*7))*bulge,low+15*bulge,(238,126,110,172))
    if opening>0:
        band(high,low,(107,43,57,255))
        band(high+opening*(.4+.28*t*t)*bulge,low,(223,113,112,255))
        band(high,np.minimum(low,high+min(opening*.48,9)*teeth*bulge),(255,238,218,255))
        band(low-.4*bulge,low+1.05*bulge,(127,54,50,235))
    band(high-.75*bulge**.4,high+1.1*bulge**.4,(95,36,44,252))
    def point(u):
        return (x+u*half,float(np.interp(u,t,low))+7.8)
    gx,gy=point(-.11)
    pen.ellipse(tuple(round(z*S) for z in (gx-4,gy-1.35,gx+4,gy+1.35)),(255,234,208,228))
    comp=np.asarray(overlay.resize((220,142),Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(.52))).astype(float)
    a=comp[...,3:]/255.
    base=cell*(1-mask)+cheek*mask
    opacity=1. if final else min(1.,(f-10)/4.)
    cell[:]=np.rint((1-opacity)*cell + opacity*(base*(1-a)+comp[...,:3]*a)).clip(0,255).astype(np.uint8)


def render(dest=DEST, final=False):
    if dest.exists():
        raise FileExistsError(dest)
    if not AUDIO.is_file():
        sp.run(['ffmpeg','-v','error','-n','-i',str(ROOT/'inputs/audio/D01.wav'),
                '-filter_complex',"[0:a]aresample=48000,asplit=3[a][b][c];[a]atrim=start=0.22:end=0.93,asetpts=PTS-STARTPTS,rubberband=tempo=0.81:pitch=1.065:transients=smooth,volume=-3.4dB,adelay=560|560[x];[b]atrim=start=0.962:end=1.89,asetpts=PTS-STARTPTS,rubberband=tempo=0.83:pitch=1.013:transients=smooth,adelay=2010|2010[y];[c]atrim=start=1.92:end=2.93,asetpts=PTS-STARTPTS,rubberband=tempo=0.82:pitch=0.994:transients=smooth,adelay=3330|3330[z];[x][y][z]amix=inputs=3:normalize=0,apad=whole_len=248000,atrim=end_sample=248000",'-ar','48000',str(AUDIO)],check=True)
    cmd=['ffmpeg','-nostdin','-v','error','-n']
    pix=['-pix_fmt','rgb24']
    with sp.Popen(cmd+['-i',str(SOURCE),'-an','-f','rawvideo',*pix,'-'],stdout=sp.PIPE) as rd, \
         sp.Popen(cmd+['-f','rawvideo',*pix,'-s','1024x576','-r','24','-i','pipe:0','-i',str(AUDIO),
                       '-c:v','libx264','-crf','13','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',
                       '-ac','2','-movflags','+faststart',str(dest)],stdin=sp.PIPE) as wr:
        for i in range(124):
            f=np.frombuffer(rd.stdout.read(1024*576*3),dtype=np.uint8).reshape(576,1024,3).copy()
            paint(f,i,final)
            wr.stdin.write(f.tobytes())
        assert not rd.stdout.read(1)
        wr.stdin.close()
        if rd.wait() or wr.wait():
            raise RuntimeError('video export failed')

if __name__ == '__main__':
    render()
