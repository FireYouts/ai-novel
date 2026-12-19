"""Serial cut with a declared last shot, framing and a separate soundtrack."""
import shutil
import subprocess

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


def master(root, board, edit):
    plan = board["cut_plan"]
    tv.require("master" not in board and board.get("schema") == "tv-cel/2",
               "分段剪辑使用选定拍次和独立构图，请勿再指定 master")
    tv.require(edit["mix"] and edit["mix"]["mode"] == "replace", "分段剪辑须给出独立替换声轨")
    canvas = plan.get("canvas", board["canvas"])
    crop = plan.get("crop_xywh", [0, 0, *board["canvas"]])
    tv.require(len(canvas) == 2 and all(type(x) is int and 32 <= x <= 4096 and x%2 == 0 for x in canvas)
               and len(crop) == 4 and all(type(x) is int for x in crop), "检查分段剪辑的画幅与裁切")
    x,y,w,h = crop
    tv.require(0 <= x < x+w <= board["canvas"][0] and 0 <= y < y+h <= board["canvas"][1]
               and canvas[0]*h == canvas[1]*w, "裁切越界或比例不符")
    ranges = {row["id"]: row["use"] for row in edit["shots"]}
    for sid, frames in plan.get("exposures", {}).items():
        tv.require(sid in ranges, "摄影表镜号不在选段内")
        a,b = ranges[sid]
        tv.require(isinstance(frames, list) and len(frames) == b-a
                   and all(type(f) is int and a <= f < b for f in frames)
                   and frames == sorted(frames), f"{sid} 摄影表应在选段内顺时排列，保持镜长")
    record = dict(canvas=canvas, crop_xywh=crop, cut_plan=plan)
    for k,suffix in (("titles",".ass"),("subtitles",".srt")):
        if k in plan:
            file = tv.asset(root, plan[k])
            tv.require(file.suffix.lower() == suffix, "字幕格式与剪辑计划不符")
            record[k + "_sha256"] = tv.digest(file)
    return record


def stream(root, board, edit, pipe):
    # Decode tagged and untagged masters separately before converting to a common matrix.
    size = board["canvas"][0]*board["canvas"][1]*3
    for row in edit["shots"]:
        sid = row["id"]
        path = tv.asset(root, f"results/{sid}/{row['version']}/take.mp4")
        a,b = row["use"]
        order = board["cut_plan"].get("exposures", {}).get(sid, range(a,b))
        with subprocess.Popen(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(path),"-an",
                               "-vf",f"trim=start_frame={a}:end_frame={b}", "-pix_fmt","rgb24",
                               "-f","rawvideo","-"], stdout=subprocess.PIPE) as process:
            count = 0
            for frame in range(a,b):
                data = process.stdout.read(size)
                tv.require(len(data) == size, f"{sid} 源帧缺失")
                while count < len(order) and order[count] == frame:
                    pipe.write(data)
                    count += 1
            tv.require(not process.stdout.read(1) and process.wait() == 0 and count == b-a,
                       f"{sid} 源片解码或摄影表有误")


def encode(root, board, edit, work):
    plan = board["cut_plan"]
    sw, sh = board["canvas"]
    width, height = edit["master"]["canvas"]
    x,y,w,h = edit["master"]["crop_xywh"]
    mix = edit["mix"]
    out = work / "film.mp4"
    args = ["ffmpeg","-v","error","-xerror","-n","-f","rawvideo","-pixel_format","rgb24",
            "-video_size",f"{sw}x{sh}","-framerate",str(tv.FPS),"-i","-",
            "-i",str(tv.asset(root,mix["file"]))]
    vf = (f"crop={w}:{h}:{x}:{y}:exact=1,scale={width}:{height}:flags=lanczos:"
          "out_color_matrix=bt709,setsar=1,format=yuv420p")
    if "titles" in plan:
        shutil.copyfile(tv.asset(root,plan["titles"]), work/"titles.ass")
        vf += ",ass=titles.ass"
    if "subtitles" in plan:
        args += ["-i",str(tv.asset(root,plan["subtitles"]))]
    args += ["-map","0:v:0","-map","1:a:0"]
    if "subtitles" in plan:
        args += ["-map","2:s:0","-c:s","mov_text",
                 "-metadata:s:s:0","language=zho","-disposition:s:0","default"]
    args += ["-vf",vf,"-colorspace","bt709","-color_primaries","bt709",
             "-color_trc","iec61966-2-1","-color_range","tv","-c:v","libx264","-threads","10",
             "-crf","16","-preset","medium","-maxrate","5050k","-bufsize","8800k",
             "-af",f"aresample=48000,atrim=end_sample={edit['frames']*2000},asetpts=PTS-STARTPTS,"
             f"volume={mix.get('gain_db',0)}dB","-ac","2","-c:a","aac","-b:a","256k",
             "-movflags","+faststart","-movie_timescale","48000",str(out)]
    with subprocess.Popen(args, cwd=work, stdin=subprocess.PIPE) as encoder:
        stream(root, board, edit, encoder.stdin)
        encoder.stdin.close()
        tv.require(encoder.wait() == 0, "分段剪辑编码失败")
    media = tv.probe(out, [width,height], edit["frames"])
    tv.require(tv.edl(root,board,rough=edit.get("rough", False)) == edit, "剪辑过程中输入变化")
    folder = tv.version(root,"exports")
    shutil.move(out,folder/"film.mp4")
    tv.WRITE(folder/"edit.json",edit)
    tv.WRITE(folder/"media.json",media)
    tv.WRITE(folder/"review.json",tv.film_form(root,board,media,tv.FILM_CHECKS,folder.name))
    return dict(candidate=str(folder/"film.mp4"),media=media)
