"""只合并作者收尾时已选用的第 1–74 镜。只读原片，不启动模型。"""
from pathlib import Path
import json
import subprocess
import tempfile

import gallery


ROOT = gallery.ROOT
OUT = ROOT / "exports" / "S01-S74"


def stamp(frame):
    seconds, ms = divmod(round(frame*1000/24), 1000)
    minutes, seconds = divmod(seconds, 60)
    return f"00:{minutes:02d}:{seconds:02d},{ms:03d}"


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "钓一条就走.mp4"
    if target.exists():
        raise FileExistsError(target)
    board = gallery.read(ROOT / "drafts/board.json")
    selected = gallery.collect(ROOT)["shots"][:74]
    mix = ROOT / board["mix"]["file"]
    assert gallery.digest(mix) == gallery.read(mix.with_suffix(".json"))["sha256"]
    shots, captions, inputs = [], [], ["ffconcat version 1.0"]
    cursor = 0
    for row, shot in zip(selected, board["shots"]):
        sid, v = row["id"], row["preferred"]
        assert row["state"] == "已选" and not row["note"]
        assert next(t["wide"] for t in row["takes"] if t["name"] == v)
        a, z = row["edit_span"]
        assert a == cursor and row["use"] == [0, z-a] and shot["id"] == sid
        path = ROOT / "results" / sid / "preview" / v / (sid + ".mp4")
        inputs.extend([f"file 'results/{sid}/preview/{v}/{sid}.mp4'", f"duration {(z-a)/24:.9f}"])
        shots.append(dict(id=sid, version=v, span=[a,z], sha256=gallery.digest(path)))
        if shot["overlay"]:
            captions.append((a, z, shot["overlay"]))
        cursor = z
    assert cursor == 3375 and shots[-1]["id"] == "S74"
    assert shots[49]["version"] == "v003"
    for cue in board["dub"]:
        a, z = cue["frames"]
        if z <= cursor:
            captions.append((a,z,cue["text"]))
    # S71 交代时间的画面字和对白同屏，合为一条可开关的双行字幕。
    events = sorted(set(i for a,z,_ in captions for i in (a,z)))
    pieces = []
    for a,z in zip(events, events[1:]):
        lines = [text for start,end,text in captions if start <= a and z <= end]
        if lines:
            pieces.append(f"{len(pieces)+1}\n{stamp(a)} --> {stamp(z)}\n"+"\n".join(lines)+"\n")
    srt = OUT / "钓一条就走.srt"
    srt.write_text("\n".join(pieces), encoding="utf8")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        manifest = Path(tmp)/"edits.ffconcat"
        manifest.write_text("\n".join(inputs).replace("file 'results/", "file '../results/")+"\n", encoding="utf8")
        movie = Path(tmp)/"screen.mp4"
        subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-xerror","-n",
                        "-f","concat","-safe","0","-i",manifest,"-i",mix,"-i",srt,
                        "-map","0:v:0","-map","1:a:0","-map","2:s:0",
                        "-vf","settb=1/24,setpts=N,setsar=1","-r","24","-fps_mode","cfr",
                        "-c:v","libx264","-crf","17","-maxrate","4850k","-bufsize","6800k",
                        "-pix_fmt","yuv420p","-preset","veryfast","-threads","8",
                        "-af",f"atrim=end_sample={cursor*2000},afade=t=out:ss={cursor*2000-4800}:ns=4800",
                        "-c:a","aac","-b:a","224k","-c:s","mov_text","-metadata:s:s:0","language=zho",
                        "-disposition:s:0","default","-metadata","title=钓一条就走 · 第 1–74 镜",
                        "-movflags","+faststart","-movie_timescale","48000",movie], check=True)
        probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",movie]))
        video, audio, subs = probe["streams"]
        assert int(video["nb_frames"]) == cursor and video["avg_frame_rate"] == "24/1"
        assert (video["width"], video["height"]) == (1920,810)
        assert abs(float(audio["duration"]) - cursor/24) < .001 and int(audio["sample_rate"]) == 48000
        assert subs["codec_name"] == "mov_text" and movie.stat().st_size < 100 * 1024**2
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",movie,"-map","0:v","-map","0:a",
                        "-f","null","-"],check=True)
        movie.rename(target)
    result = dict(scope="S01–S74",fps=24,frames=cursor,canvas=[1920,810],seconds=cursor/24,
                  file=target.name,sha256=gallery.digest(target),mix=gallery.digest(mix),
                  subtitle=gallery.digest(srt),shots=shots)
    (OUT/"selection.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(target, result["seconds"], target.stat().st_size, result["sha256"])


if __name__ == "__main__":
    build()
