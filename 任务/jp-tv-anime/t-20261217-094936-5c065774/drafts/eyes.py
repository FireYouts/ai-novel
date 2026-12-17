"""Inspect three old drawing joins and the transition to the original clean cel."""
import subprocess as sp
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from compare import ROUTES, ROOT, FONT, ACCENTS
PREVIOUS=ROOT.parent/"t-20261217-084954-0e5fdc77/exports/profile-D.mp4"
NUMBERS=[3,4,8,11,14,16,18,20]
W,H=204,162
X,Y=616,326
B=178
def main():
    canvas=Image.new("RGB",(B+8*(W+4)+3*14,58+(H+6)*5),"#0e192d")
    d=ImageDraw.Draw(canvas)
    body=ImageFont.truetype(FONT,22)
    small=ImageFont.truetype(FONT,19)
    d.text((18,26),"眼部接点",font=body,anchor="lm",fill="#e1edff")
    lefts=[B+idx*(W+4)+14*(idx//2) for idx in range(8)]
    for n,left in zip(NUMBERS,lefts):
        d.text((left+W//2,26),f"F{n:03d}   {n/24:.2f} s",font=small,anchor="mm",fill="#e1edff")
    for k,(name,path,color) in enumerate(zip(["原片","Gaia CG","AnimeSR v2","千问 + EbSynth","上版 D"],
                                               ROUTES+[PREVIOUS],ACCENTS+["#ffafb1"])):
        vf=f"scale=2048:1152:flags=lanczos:in_color_matrix=bt709,format=rgb24,crop={W}:{H}:{X}:{Y}"
        raw=sp.check_output(["ffmpeg","-nostdin","-v","error","-i",path,"-an","-frames:v","21",
                             "-vf",vf,"-fps_mode","passthrough","-f","rawvideo","-"])
        rgb=np.frombuffer(raw,np.uint8).reshape(21,H,W,3)
        top=58+k*(H+6)
        d.text((13,top+H//2),name,font=body if k!=3 else small,anchor="lm",fill=color)
        for left,n in zip(lefts,NUMBERS):
            canvas.paste(Image.fromarray(rgb[n]),(left,top))
    canvas.save(ROOT/"results/eyes.png")
if __name__=="__main__":
    main()
