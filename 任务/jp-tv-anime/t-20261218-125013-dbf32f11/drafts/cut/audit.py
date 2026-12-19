"""Cross-check decoded picture order, audio alignment, caption packets and edit timing."""
import hashlib,json,sys,subprocess
from pathlib import Path
import numpy as np
import soundfile as sf

root=Path(__file__).resolve().parents[2]
v=sys.argv[1]
folder=root/"exports"/v
out=root/"revisions/cut"/v
out.mkdir(exist_ok=True,parents=True)
read=lambda f:json.loads(f.read_text(encoding="utf-8-sig"))
write=lambda name,data:(out/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
edit=read(folder/"edit.json")
media=read(folder/"media.json")
board=read(folder/"board.json" if (folder/"board.json").exists() else root/"drafts/board.json")
movie=folder/"film.mp4"
assert hashlib.sha256(movie.read_bytes()).hexdigest()==media["sha256"]
assert edit["board_hash"]==hashlib.sha256(json.dumps(board,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
assert edit["frames"]==3375
ff=["ffmpeg","-v","error","-xerror","-nostdin","-i"]
probe=["ffprobe","-v","error","-of","json"]
streams=json.loads(subprocess.check_output(probe+["-show_streams",movie]))["streams"]
video, audio, sub=streams
assert [x["codec_name"] for x in streams]==["h264","aac","mov_text"]
assert (video["width"],video["height"],video["avg_frame_rate"],video["color_space"])==(1920,810,"24/1","bt709")
assert (audio["sample_rate"],audio["channels"])==("48000",2)
assert all(float(x["start_time"])==0 and float(x["duration"])==3375/24 for x in (video,audio))
def frames(path, vf=""):
    data=subprocess.check_output(ff+[path,"-an","-vf",vf+"scale=128:54:flags=area","-pix_fmt","gray","-f","rawvideo","-"])
    return np.frombuffer(data,np.uint8).reshape((-1,54,128)).astype("int16")
actual=frames(movie)
assert len(actual)==3375
timeline={}
checked=[]
exposures=edit["master"]["cut_plan"]["exposures"]
i=0
for item,s in zip(edit["shots"],board["shots"]):
    sid=item["id"]
    src="results/"+sid+"/"+item["version"]+"/take.mp4"
    keys=exposures.get(sid,list(range(*item["use"])))
    assert item==read(root/"results"/sid/"selected.json")
    assert sid==s["id"] and s["edit_span"]==[i,i+len(keys)]
    compare=frames(root/src,"format=gbrp,crop=1344:567:0:100:exact=1,")[keys]
    errors=np.abs(actual[i:i+len(keys)]-compare)
    if s["overlay"]:
        errors=errors[:,:,43:85] # outside the six typography blocks
    delta=errors.mean(axis=(1,2))
    checked.append(dict(id=sid,version=item["version"],span=s["edit_span"],
                        max_mae=round(float(max(delta)),3),peak=i+int(np.argmax(delta))))
    timeline[sid]=dict(source=src,frames=keys)
    i+=len(keys)
assert len(checked)==74 and i==3375
write("timing.json",timeline)
samples,rate=sf.read(root/edit["mix"]["file"],dtype="float32")
assert rate==48000 and samples.shape==(6750000,2)
render=np.frombuffer(subprocess.check_output(ff+[movie,"-vn","-f","f32le","-"]),np.float32).reshape((-1,2))
assert len(samples)<=len(render)<len(samples)+1024
quality=[]
for base in range(0,len(samples),480000):
    a,z=base,min(base+480000,len(samples))
    ref,got=samples[a:z].reshape(-1),render[a:z].reshape(-1)
    quality.append(round(float((ref@got)/(np.linalg.norm(ref)*np.linalg.norm(got))),6))
mixed=read(root/"inputs/audio/v003/mix.json")
lines=[l for l in mixed["lines"] if l["text"]]
subs=subprocess.check_output(ff+[movie,"-map","0:s:0","-f","srt","-"]).decode("utf-8-sig").splitlines()
assert [s for s in subs if s.strip() and not s.isnumeric() and "-->" not in s]==[l["text"] for l in lines]
packets=json.loads(subprocess.check_output(probe+["-select_streams","s","-show_packets",movie]))["packets"]
times=[(float(p["pts_time"]),float(p["duration_time"])) for p in packets if int(p["size"])>2]
assert len(times)==len(lines)==22
for (a,d),l in zip(times,lines):
    assert max(abs(a-l["frames"][0]/24),abs(a+d-l["frames"][1]/24))<.0011
levels=subprocess.run(ff+[movie,"-vn","-loglevel","info","-af","ebur128=peak=true","-f","null","-"],
                      stderr=subprocess.PIPE,check=True).stderr.decode("utf8","replace").split("Summary:")[-1].split("[out#")[0].strip()
stats=dict(sha256=media["sha256"],frames=i,shots=checked,source_keyed_frames=sorted(exposures),
           reference="128 × 54 灰度逐格均差，六处排字镜只用中间 42 列。按选定拍次与摄影表直接解码核对。",
           timing="24 fps，48 kHz 双声道，全长 6,750,000 采样。每十秒计算一次与独立混音的相关性，尾段按实长。",
           audio_correlation=quality,aac=levels,subtitles=len(lines))
write("audit.json",stats)
print(v,"worst",max(checked,key=lambda x:x["max_mae"]),"audio",min(quality),levels)
assert min(quality)>.90 and max(s["max_mae"] for s in checked)<6
