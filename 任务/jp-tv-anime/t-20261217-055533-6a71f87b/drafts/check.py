"""Verify the four runs, measure held cels and export same-pixel contact sheets."""
import json
import os
import subprocess as sp
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from upscale import TASK, ORIGINAL, SHA, aac_digest, media, digest

NAMES = ['lanczos','proteus','gaia','artemis']
TITLES = ['普通放大   Lanczos','Proteus   v4','Gaia CG   v5','Artemis LQ   v13']
# Each crop is exactly 400 x 240 output pixels and is shown without further resizing.
SAMPLES = [(19,580,268,'补画前'),(20,580,268,'补画起点'),(124,720,288,'睁眼'),(201,430,378,'中景')]
OUT = TASK/'results'
FONT = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/msyhbd.ttc'


def frame_samples(path):
    # Decode every frame and keep the small inspection regions, not the video.
    w,h = 2048,1152
    frames = {}
    held = json.loads((ORIGINAL.parents[2]/'inputs/turn-v2.json').read_text(encoding='utf8'))['exposures']
    before = None
    diffs = []
    cmd = ['ffmpeg','-v','error','-xerror','-i',path,'-an','-f','rawvideo','-pix_fmt','rgb24','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as p:
        for n in range(248):
            rgb=np.frombuffer(p.stdout.read(w*h*3),np.uint8).reshape(h,w,3)
            if n < len(held):
                part=rgb[155:600,590:1330].astype(np.float32)
                y=part @ np.array([.2126,.7152,.0722],np.float32)
                if n and held[n]==held[n-1]:
                    diffs.append((n, float(np.mean(abs(y-before)))))
                before=y
            for num,x,y,_ in SAMPLES:
                if n==num:
                    frames[n]=Image.fromarray(rgb[y:y+240,x:x+400].copy())
        assert not p.stdout.read(1) and p.wait()==0
    return frames, dict(pairs=len(diffs),mean=round(float(np.mean([e[1] for e in diffs])),3),
                        worst_second_frame=max(diffs,key=lambda z:z[1])[0],peak=round(max(v for _,v in diffs),3))


def audio(file):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-xerror','-i',file,
                                         '-vn','-ac','1','-ar','48000','-f','f32le','-']),'<f4')


def inspect():
    assert digest(ORIGINAL)==SHA
    original_sound=aac_digest(ORIGINAL)
    stats=dict(source_sha256=SHA, source_aac_sha256=original_sound,
               method='F0–53 中源帧号相同的相邻帧对。取左上角 (590,155) 处 740×445 区域，按 Rec.709 权重从解码 RGB 计算 0–255 亮度值，先逐对取绝对差均值，再对所有帧对取均值。含编码误差，仅用于检查静止画的变化。',versions={})
    sheet=Image.new('RGB',(1812,1190),'#0C1D28')
    pen=ImageDraw.Draw(sheet)
    def label(x,y,s,size=22,color='#f5f8f6'):
        pen.text((x,y),s,font=ImageFont.truetype(str(FONT),size),anchor='lm',fill=color)
    label(26,42,'风从海上来    /    Topaz 高清试验',31)
    label(1130,42,'同帧局部      ·      400 × 240 像素      ·      100% 比例',23,'#acc1ca')
    for j,(n,x,y,desc) in enumerate(SAMPLES):
        label(26,237+254*j,f'F{n:03}',29,'#8ce4d8')
        label(26,282+254*j,desc,23)
    for i,key in enumerate(NAMES):
        x=146+i*414
        label(x,104,TITLES[i],24,('#8ce4d8' if i==0 else '#ffc79a' if i==3 else '#f5f8f6'))
        path=OUT/(key+'.mp4')
        meta=json.loads(path.with_suffix('.json').read_text(encoding='utf8'))
        assert meta['sha256']==digest(path) and aac_digest(path)==original_sound
        parts,motion=frame_samples(path)
        stats['versions'][key]=dict(held=motion,verified_frames=248,audio_same=True)
        for j,(n,_,_,_) in enumerate(SAMPLES):
            sheet.paste(parts[n],(x,136+254*j))
    label(26,1160,'V3.1     /     同一条 1024 × 576 原片放大两倍，保持原帧数和播放速度。',19,'#acc1ca')
    with (OUT/'frames.png').open('xb') as f:
        sheet.save(f,format='PNG')
    compare=TASK/'exports/compare.mp4'
    sp.run(['ffmpeg','-v','error','-xerror','-i',compare,'-f','null','-'],check=True)
    snd=audio(compare)
    a=audio(ORIGINAL)[:496000]
    corr=[round(float(np.corrcoef(a,snd[i*len(a):(i+1)*len(a)])[0,1]),7) for i in range(2)]
    assert min(corr)>.99
    stats['compare']=dict(sha256=digest(compare),streams=media(compare),correlations=corr)
    print(json.dumps(stats['versions'],ensure_ascii=False),corr)
    with (OUT/'check.json').open('x',encoding='utf8') as f:
        json.dump(stats,f,ensure_ascii=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    inspect()
