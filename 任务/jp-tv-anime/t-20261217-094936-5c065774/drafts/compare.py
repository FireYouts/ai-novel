"""Synchronized comparison with fixed positions, labels above the panels, no retiming."""
from pathlib import Path
import json, subprocess as sp
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from gaia import SRC, PLAN, ROOT, sha, probe
from tools import tv_anime_finish as finish

OUT = ROOT/"exports"
ROUTES = [SRC, OUT/"gaia.mp4", OUT/"animesr.mp4", OUT/"ebsynth.mp4"]
TITLES = ["原片", "Topaz  Gaia CG", "AnimeSR  v2", "千问 2.1  +  EbSynth"]
SUBS = ["1024 × 576", "整镜 2×", "整镜 4× 缩至 2×", "前 20 帧局部传播"]
ACCENTS = ["#afc6dd", "#62dfd6", "#ffc27a", "#c4a5ff"]
PASSES = [
    ("全景",54,(0,0,2048,1152)), ("面部",54,(378,126,1120,630)),
    ("眼睛与刘海",24,(470,214,576,324)), ("眼睛与刘海",24,(470,214,576,324)),
    ("眼睛与刘海",24,(470,214,576,324)), ("面部",54,(378,126,1120,630))]
DEST = OUT/"comparison.mp4"
FRAME = ROOT/"results/compare.png"
HOLDS = json.loads(PLAN.read_text(encoding="utf8"))["holds"]
FONT = "C:/Windows/Fonts/msyhbd.ttc"
W,H,BAR=1024,576,64
WIDTH,HEIGHT=2*W,2*(H+BAR)

def decode(path):
    cmd = ["ffmpeg","-nostdin","-v","error","-i",path,"-an","-vf",
           "scale=2048:1152:flags=lanczos:in_color_matrix=bt709,format=rgb24",
           "-fps_mode","passthrough","-f","rawvideo","-"]
    return np.frombuffer(sp.check_output(cmd),np.uint8).reshape(54,1152,2048,3)

def headers(part,focus):
    image=Image.new("RGB",(WIDTH,2*BAR),"#0e192d")
    d=ImageDraw.Draw(image)
    large=ImageFont.truetype(FONT,31)
    small=ImageFont.truetype(FONT,23)
    for k,title in enumerate(TITLES):
        x,y=(k%2)*W,(k//2)*BAR
        d.rounded_rectangle((x+22,y+15,x+69,y+49),radius=7,fill=ACCENTS[k])
        d.text((x+45,y+31),"0ABC"[k],font=small,anchor="mm",fill="#0e192d")
        d.text((x+87,y+30),title,font=large,anchor="lm",fill="#f7faff")
        d.text((x+102+d.textlength(title,font=large),y+32),SUBS[k],font=small,anchor="lm",fill=ACCENTS[k])
        d.text((x+W-22,y+31),f"{part} / 6    {focus}    1×",font=small,anchor="rm",fill="#c3d0e4")
    return np.asarray(image)

def soundtrack():
    # A very short edge fade only at replay boundaries in the comparison.
    paths = "".join(f"[s{i}]" for i in range(len(PASSES)))
    trim = [f"[s{i}]atrim=end_sample={n*2000},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d=0.008,afade=t=out:st={n/24-.008:.3f}:d=0.008[a{i}]"
            for i,(_,n,_) in enumerate(PASSES)]
    parts = "".join(f"[a{i}]" for i in range(len(PASSES)))
    return ";".join([f"[1:a]asplit={len(PASSES)}{paths}",*trim,
                     f"{parts}concat=n={len(PASSES)}:v=0:a=1[mix]"])

def main():
    if DEST.exists():
        raise FileExistsError(DEST)
    frames=[decode(path) for path in ROUTES]
    size=f"{WIDTH}x{HEIGHT}"
    holds=[]
    counts=[]
    order=[]
    for part,(focus,count,rect) in enumerate(PASSES,1):
        counts.append(dict(start=len(order),part=part,focus=focus,count=count,crop_xywh=rect))
        holds.extend(len(order)+k for k in HOLDS if k<count)
        order.extend(range(count))
    params="bframes=0:ref=1:scenecut=0:weightp=0:zones="+"/".join(f"{i},{i},q=51" for i in holds)
    cmd=["ffmpeg","-v","error","-n","-f","rawvideo","-pix_fmt","rgb24","-s",size,
         "-framerate","24","-i","pipe:0","-i",SRC,"-filter_complex",soundtrack(),"-map","0:v","-map","[mix]",
         "-vf","scale=iw:ih:flags=lanczos:out_color_matrix=bt709:in_range=full:out_range=tv,format=yuv420p",
         "-c:v","libx264","-crf","12","-preset","fast","-x264-params",params,
         "-colorspace","bt709","-color_trc","iec61966-2-1","-color_primaries","bt709",
         "-color_range","tv","-c:a","aac","-b:a","256k","-movflags","+faststart",DEST]
    sheet=np.zeros((HEIGHT,WIDTH,3),dtype=np.uint8)
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        for part,(focus,count,(x,y,w,h)) in enumerate(PASSES,1):
            band=headers(part,focus)
            sheet[:BAR]=band[:BAR]
            sheet[H+BAR:H+2*BAR]=band[BAR:]
            for n in range(count):
                if n not in HOLDS:
                    for k,arr in enumerate(frames):
                        crop=Image.fromarray(arr[n,y:y+h,x:x+w])
                        row=(k//2)*(BAR+H)+BAR
                        col=(k%2)*W
                        sheet[row:row+H,col:col+W]=np.asarray(crop.resize((W,H),Image.Resampling.LANCZOS))
                    if part==2 and n==11:
                        Image.fromarray(sheet).save(FRAME)
                    data=sheet.tobytes()
                proc.stdin.write(data)
        proc.stdin.close()
        assert proc.wait()==0
    finish.timing(DEST,len(order))
    checks=sp.check_output(["ffmpeg","-v","error","-i",DEST,"-map","0:v","-f","framehash","-"]).decode()
    hashes=[line.split(",")[-1] for line in checks.splitlines() if not line.startswith("#")]
    assert len(hashes)==len(order)
    same=[i for i in range(1,len(order)) if hashes[i]==hashes[i-1]]
    assert same==holds, (set(same)^set(holds))
    result=dict(panels=[str(p.relative_to(ROOT).as_posix()) for p in ROUTES],passes=counts,frames=len(order),
                fps=24,duration=len(order)/24,holds=same,streams=probe(DEST),sha256=sha(DEST))
    (ROOT/"results/comparison.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(len(order),len(same),DEST.stat().st_size)

if __name__=="__main__":
    main()
