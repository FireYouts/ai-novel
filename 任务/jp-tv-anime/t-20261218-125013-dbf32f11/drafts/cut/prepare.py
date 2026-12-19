"""Editorial changes only. Do not change the approved drawings, take IDs or board clock."""
from pathlib import Path
import json
import shutil

W=Path(__file__).resolve().parents[2]
A=W/"inputs/audio/v003"
D=W/"drafts/cut"
read=lambda f:json.loads(f.read_text(encoding="utf8"))
def write(file,data):
    file.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+"\n").encode("utf8"))

before=W/"revisions/cut/source/board.json"
before.parent.mkdir(exist_ok=True,parents=True)
if not before.exists():
    shutil.copyfile(W/"drafts/board.json",before)
b=read(before)
current=read(W/"drafts/board.json")
assert all(current[k]==v for k,v in b.items() if k!="mix")
shots=b["shots"][:74]
assert shots[-1]["id"]=="S74" and shots[-1]["edit_span"][-1]==3375
lines=[l for l in read(A/"mix.json")["lines"] if l["text"]]
assert [(l["text"],l["original"]) for l in lines]==[(l["text"],l["frames"]) for l in b["dub"][:22]]
def clock(f):
    ms=round(f*1000/24)
    return f"00:{ms//60000:02d}:{ms//1000%60:02d},{ms%1000:03d}"
def ass(f):
    c=f*100//24
    return f"0:{c//6000:02d}:{c//100%60:02d}.{c%100:02d}"

srt=[]
for i,l in enumerate(lines,1):
    a,z=l["frames"]
    srt.append(f'{i}\n{clock(a)} --> {clock(z)}\n{l["text"]}\n')
(D/"speech.srt").write_text("\n".join(srt),encoding="utf8")

titles=r"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 810
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Microsoft YaHei,67,&H00F4FAFF,&H00FFFFFF,&H35342515,&H7627180F,-1,0,0,0,100,100,5,0,1,2.3,2,7,0,0,0,1
Style: Note,Microsoft YaHei,43,&H00D3EDFF,&H00FFFFFF,&H18352416,&H7827180F,-1,0,0,0,100,100,3,0,1,2.2,1.6,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
positions={"S01":(1410,81),"S04":(1470,582),"S08":(103,610),
           "S20":(98,58),"S26":(98,58),"S71":(101,65)}
for s in shots:
    if not s["overlay"]:continue
    x,y=positions[s["id"]]
    parts=s["overlay"].replace("，","　").split("　")
    a,z=s["edit_span"]
    start=ass(a)
    stop=ass(z)
    def label(style,dy,text,decoration=""):
        return (f"Dialogue: 0,{start},{stop},{style},,0,0,0,,"
                +r"{\pos("+str(x)+","+str(y+dy)+r")\fad(120,130)"+decoration+"}"+text+"\n")
    titles+=label("Main",0,parts[0])
    length=60*len(parts[0])
    titles+=label("Note",77,f"m 0 5 l 5 0 10 5 5 10 m 16 4 l {length} 4 {length} 6 16 6",
                  r"\p1\bord0.65\shad0.6\1c&H84DEFF&")
    if len(parts)>1:
        titles+=label("Note",94,parts[1])
(D/"titles.ass").write_text(titles,encoding="utf-8-sig")

# Monotone, selected source frames. Keep reaching, lifting and the pause between clauses.
exp={
    "S14":[0,3,6,9,11,12,13,14,15,16,17,18,20,22,23,25,28,31,32]+
          [33]*4+[34]*4+[35]*4+[36]*3+[37]*3+[38]*7+
          [39,39,40,40,41,42,42,43,44,44,45,46,47,47,48,49,49,50,50,50],
    "S42":list(range(12))+[12,12,14,16]+list(range(16,38)),
    "S47":[0,3,6,9,11,12]+[13]*4+[14]*4+[15]*4+[16]*3+[17]*4+list(range(18,31)),
    "S51":[0,1,2,3,4,4,7,8]+list(range(8,35)),
    "S61":list(range(49))+[50,52,54,56,57,57,57,57,57],
}
for s in shots:
    a,z=s["edit_span"]
    assert s["use"]==[0,z-a]
    assert len(exp.get(s["id"],range(z-a)))==z-a
b["mix"]={"mode":"replace","file":"inputs/audio/v003/mix.wav","source":"S01–74 沿用 VoxCPM2 试演与笑声，独立环境、效果、拟音及短配乐。时码和增益见 inputs/audio/v003/mix.json。"}
b["cut_plan"]=dict(through="S74",reason="作者要求停拍后续镜头，以抽椅为结尾。",canvas=b["delivery"]["canvas"],
                   crop_xywh=b["delivery"]["crop_xywh"],exposures=exp,
                   titles="drafts/cut/titles.ass",subtitles="drafts/cut/speech.srt")
write(W/"drafts/board.json",b)
write(D/"cuts.json",sorted([s["edit_span"][0] for s in shots]+[228]))
print("74 shots, 3375 frames. 22 lines and six titles.")
