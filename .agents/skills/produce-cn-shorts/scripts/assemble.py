"""Build a local edit from rendered shots and separate audio. Python 3.9+, FFmpeg/ffprobe.
The manifest declares creative provenance. Only technical properties are machine-checked.
"""
import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path, PureWindowsPath

from handoff import load_handoff, unique


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def invoke(cmd, cwd=None):
    result = sp.run(cmd, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace")
    require(result.returncode == 0, result.stderr.strip()[-1200:] or "命令失败")
    return result.stdout


def number(x):
    require(type(x) in (int, float) and math.isfinite(x), f"数值错误 {x!r}")
    return x


def stamp(t):
    mins, ms = divmod(round(t * 1000), 60000)
    hrs, mins = divmod(mins, 60)
    return f"{hrs:02}:{mins:02}:{ms//1000:02},{ms%1000:03}"


def check_script(root, p, draft):
    """Check the edit against the frozen script, allowing retiming in spoken order."""
    handoff = None
    if "handoff" in p:
        name = p["handoff"]
        require(isinstance(name, str) and name.strip() and not PureWindowsPath(name).anchor,
                "handoff 应为相对清单的交接表路径")
        handoff = load_handoff(root / name)
        require(handoff["kind"] == p["kind"], "kind 与交接表不一致")
    else:
        require(draft and "expected_lines" in p,
                "需提供 handoff 相对路径，只有预演可改用明确的 expected_lines")

    def index(rows):
        require(isinstance(rows, list), "台本应为台词列表")
        result = {}
        for row in rows:
            key = row["id"]
            require(isinstance(key, str) and key.strip() and key not in result, f"重复或空台词 ID {key}")
            actor, text = row["actor"], row["text"]
            require(isinstance(actor, str) and actor.strip() and isinstance(text, str) and text.strip(),
                    f"{key} 说话人或正文不合法")
            result[key] = (actor, text.strip())
        return result

    expected = index((handoff or p)["expected_lines"])
    if handoff and "expected_lines" in p:
        require(list(index(p["expected_lines"]).items()) == list(expected.items()),
                "清单内的 expected_lines 与交接表不一致")
    actual = index(p["lines"])
    for key, entry in expected.items():
        require(key in actual, f"漏掉台词 {key}，待配也要保留这一行")
        require(actual[key] == entry, f"{key} 角色或正文与台本不符")
    for key in actual.keys() - expected.keys():
        raise ValueError(f"台本外台词 {key}")
    order = sorted(p["lines"], key=lambda line: number(line["at"]))
    require([line["id"] for line in order] == list(expected), "台词按 at 排列后与台本顺序不符")
    return handoff


def subtitle_cues(p):
    """Allow wrapping and punctuation edits, and account for both speakers in one cue."""
    enabled = p.get("subtitles", True)
    require(type(enabled) is bool, "subtitles 请填布尔值")
    lines = sorted(p["lines"], key=lambda line: line["at"])
    cues = []

    def words(s):
        # Preserve decimal points and time separators between digits.
        return re.sub(r"""[\s，。！？、；…—“”‘’「」『』《》,?!;"']|(?<!\d)[.:：]|[.:：](?!\d)""", "", s)

    for i, line in enumerate(lines):
        key, text = line["id"], line["text"]
        show = line.get("subtitle", True)
        require(type(show) is bool, f"{key} subtitle 请填布尔值")
        caption = line.get("subtitle_text", text).strip().splitlines()
        require(1 <= len(caption) <= 2 and all(s.strip() for s in caption), f"{key} 字幕应为一行或两行")
        following = lines[i+1] if i+1 < len(lines) else None
        start, stop = line["at"], line["end"]
        if show and following and following.get("subtitle") is False and (enabled or "subtitle_text" in line):
            require(following["at"] < stop and len(caption) == 2 and
                    [words(s) for s in caption] == [words(text), words(following["text"])],
                    f"{key} 与 {following['id']} 需有叠话，两行字幕依次对应两句原文")
            stop = max(stop, following["end"])
        else:
            require(words("".join(caption)) == words(text), f"{key} 字幕与台本不符")
        if enabled and not show:
            require(i and lines[i-1].get("subtitle", True), f"{key} 缺对应字幕")
        if enabled and show:
            require(not cues or start >= cues[-1][1], "字幕重叠，将同屏对白排成一条双行字幕")
            cues.append((start, stop, "\n".join(caption)))
    return cues


def decode_audio(path, offset=0, span=None):
    """Use the same input seek and duration as the mixer, before applying gain."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-ss", str(offset)]
    if span is not None:
        cmd += ["-t", str(span)]
    result = sp.run(cmd + ["-i", str(path), "-map", "0:a:0", "-ar", "48000", "-ac", "1",
                           "-f", "s16le", "pipe:1"], capture_output=True)
    require(result.returncode == 0 and result.stdout,
            f"音频解码失败或为空 {path} " + result.stderr.decode("utf-8", "replace")[-600:])
    return result.stdout


def check_references(root, p):
    """Treat designated reference files as inputs to synthesis only, even in drafts."""
    refs = p.get("voice_refs", [])
    require(isinstance(refs, list), "voice_refs 应为音色参考文件路径列表")
    if not refs:
        return []

    def digest(path):
        h = hashlib.sha256()
        with path.open("rb") as data:
            for block in iter(lambda: data.read(1024 * 1024), b""):
                h.update(block)
        return h.digest()

    fingerprints = {}
    paths = {(root / name).resolve() for name in refs}
    for path in paths:
        require(path.is_file(), f"无法核对音色参考文件 {path}")
        fingerprints.setdefault(path.stat().st_size, set()).add(digest(path))
    used = [e for e in p["lines"] if p["cast"][e["actor"]]["voice"] != "pending"]
    sources = {(root / e["file"]).resolve() for e in used + p.get("beds", []) if e.get("file")}
    for src in sources:
        candidates = fingerprints.get(src.stat().st_size)
        require(not candidates or digest(src) not in candidates,
                f"音色参考文件或其副本不可混入对白或环境轨 {src.name}")
    return [(path.name, decode_audio(path)) for path in paths]


def check_clip(key, path, offset, span, gain, refs):
    pcm = decode_audio(path, offset, span)
    if key:
        # Remove DC so a constant nonzero sample cannot pass as speech.
        samples = memoryview(pcm).cast("h")
        n = len(samples)
        variance = n * sum(x*x for x in samples) - sum(samples)**2
        require(variance > 0, f"{key} 实际使用的对白片段静音")
        db = 20 * math.log10(math.sqrt(variance) / n / 32768) + gain
        require(db > -55, f"{key} 对白增益后近静音 {db:.1f} dBFS，请检查片段和增益")
    for name, ref in refs:
        short, long = sorted((pcm, ref), key=len)
        # A cut can change a few resampled samples at either end. Compare the interior too.
        core = short[960:-960] if len(short) >= 9600 else short
        require(not (short in long or (core in long and core.strip(b"\0"))),
                f"{key or path} 所用音频与参考样音 {name} 重复")
    if key:
        return round(db, 1)


def review_timing(takes, end):
    """Whole clip lengths include silences. These are listening cues, not rejection rules."""
    warnings = []
    previous = None
    for line, span in sorted(takes, key=lambda item: item[0]["at"]):
        at, key = line["at"], line["id"]
        stop = at + span
        count = len(re.findall(r"[\u3400-\u9fff]", line["text"]))
        if count >= 5 and count / span > 5.5:
            warnings.append(f"{key} 约 {count / span:.1f} 汉字/秒，复听重音和换气")
        if end - stop < .12 or stop > line["end"] + .005:
            warnings.append(f"{key} 声音贴近片尾或超过台词时段，复听尾音")
        if previous and at - previous[1] < .10:
            gap = at - previous[1]
            warnings.append(f"{previous[0]} 至 {key} 间隔 {gap:.3f} 秒，复听接话，负值表示叠话")
        previous = (key, stop)
    return warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--draft", action="store_true", help="allow pending lines, name as draft")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--burn-font", help="installed CJK font family for libass")
    args = ap.parse_args()
    require(shutil.which("ffprobe") and shutil.which("ffmpeg"), "需要 ffmpeg 和 ffprobe")
    plan = args.plan.resolve()
    p = json.loads(plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    out = args.output.resolve()
    require(out.suffix.lower() == ".mp4", "输出使用 .mp4")
    if args.draft:
        out = out.with_name(out.stem + ".draft.mp4")
    side = out.with_suffix(".srt")
    fps, w, h = p["fps"], p["width"], p["height"]
    require(type(fps) is int and 1 <= fps <= 120, "fps 请用 1–120 整数")
    require(all(type(n) is int and n > 0 and n % 2 == 0 for n in (w, h)), "请用正偶数宽高")
    require(p["kind"] in ("fan", "original"), "kind 应为 fan 或 original")
    if p["kind"] == "fan":
        for k in ("style_ref", "cast_ref", "location_ref"):
            require(str(p.get(k) or "").strip(), "缺原作核对记录 " + k)
    handoff = check_script(plan.parent, p, args.draft)
    refs = check_references(plan.parent, p)
    cache = {}

    def media(item, what):
        src = (plan.parent / item["file"]).resolve()
        require(src.is_file(), "缺文件 " + str(src))
        if src not in cache:
            cache[src] = json.loads(invoke(["ffprobe", "-v", "error", "-show_streams",
                                            "-show_format", "-of", "json", str(src)]))
        info = cache[src]
        track = next((s for s in info["streams"] if s["codec_type"] == what
                      and not s.get("disposition", {}).get("attached_pic")), None)
        require(track is not None, f"{src.name} 缺 {what} 轨")
        start = number(item.get("from", 0))
        dur = float(track.get("duration", info["format"].get("duration", 0)))
        require(0 <= start < dur and math.isfinite(dur), f"源片段起点或时长错误 {src.name}")
        return str(src), start, dur - start, track

    cuts, total = [], 0
    for c in p["shots"]:
        path, start, available, track = media(c, "video")
        frames = c["frames"]
        require(type(frames) is int and frames > 0 and frames/fps <= available+0.5/fps,
                f"{path} 镜头帧数不合法或不足，禁止自动定格补时")
        ratio = track["width"] / track["height"]
        require(abs(ratio / (w/h)-1) < .005 and track.get("sample_aspect_ratio","1:1") in ("1:1","N/A"),
                f"{path} 先按目标画幅重构，不能拉伸或盲裁")
        require(not any(x.get("rotation") for x in track.get("side_data_list", [])),
                "先将旋转元数据规范为正向像素")
        cuts.append((path, start, frames))
        total += frames
    require(total > 0, "没有镜头")
    end = total/fps
    audio, missing = [], []
    cast = p.get("cast", {})
    for line in p["lines"]:
        key = line["id"]
        who = line["actor"]
        role = cast[who]
        mode = role["voice"]
        require(role["type"] in ("canon","original","npc"), f"{who} 类型不明")
        start, stop = number(line["at"]), number(line["end"])
        text = line["text"].strip()
        require(0 <= start < stop <= end+0.0001 and text and "\n\n" not in text, f"{key} 字幕范围或文字错误")
        if mode == "pending" or not line.get("file"):
            require(args.draft, f"{key} {who} 缺可用对白，只可制作待配版")
            missing.append(key)
            continue
        allowed = {"original-clip","original-cast","licensed-character"}
        if role["type"] != "canon":
            allowed.add("cast")
        if role.get("approved_alternative") is True:
            allowed.add("alternative")
        require(mode in allowed and str(role.get("ref") or "").strip(), f"{who} 的配音与角色要求不符或缺声源依据")
        audio.append((line, key))
    if handoff:
        # Detect stale IndexTTS takes even if an editor skipped the voice inspection step.
        original = {row['id']:row for row in handoff['expected_lines']}
        fingerprints = [hashlib.sha256(pcm).hexdigest() for _, pcm in refs]
        for item, key in audio:
            path = (plan.parent / item["file"]).resolve()
            stamp_path = path.with_suffix(".voice.json")
            if stamp_path.is_file():
                from voice import line_key
                cached = json.loads(stamp_path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
                require(any(cached["line"] == line_key(original[key], h) for h in fingerprints),
                        f"{key} 合成记录与原文、角色、演出要求或登记的音色参考不符")
                require(hashlib.sha256(decode_audio(path)).hexdigest() == cached["pcm"],
                        f"{key} 干声已变，需复核配音版本和来源")
    cues = subtitle_cues(p)
    srt = "\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{txt}" for i,(a,b,txt) in enumerate(cues,1))
    tracks, takes, levels = [], [], {}
    for e, key in audio + [(a,None) for a in p.get("beds",[])]:
        path, offset, remaining, _ = media(e, "audio")
        at = number(e["at"])
        span = number(e.get("seconds", remaining))
        gain = number(e.get("db",0))
        require(0 <= at < end and 0 < span <= remaining+.005 and at+span <= end+.005,
                f"{key or path} 音频超出源文件或成片，不能截断")
        if key:
            if offset > 0 or span < remaining - 1e-6:
                require(e.get("trim_verified") is True, f"{key} 裁切了对白，复听首尾后标 trim_verified 为 true")
            require(at+span <= e["end"]+.10, f"{key} 声音超出台词时段，请重排")
            takes.append((e, span))
        require(-80 <= gain <= 18, "分贝增益超限")
        if key or refs:
            level = check_clip(key, path, offset, span, gain, refs)
            if key:
                levels[key] = level
        tracks.append((path,offset,span,at,gain))
    if args.burn_font:
        require(cues and re.fullmatch(r'[\w .-]+', args.burn_font), "压制字幕需要字幕数据和有效字体名")
    if not args.draft:
        from review import check_review, export_binding
        check_review(plan, p, handoff)
    summary = dict(frames=total, seconds=round(end,4), takes=len(audio), pending=missing, line_dbfs=levels,
                   shots=len(cuts), draft=args.draft, output=str(out), warnings=review_timing(takes, end))
    print(json.dumps(summary, ensure_ascii=False))
    if args.check_only:
        return
    require(not out.exists() and not side.exists(), "请用新文件名，禁止覆盖旧版")
    proof = out.with_suffix(".export.json")
    require(not proof.exists(), "已有导出记录，请使用新文件名")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as wd:
        tmp = Path(wd)
        ff = ["ffmpeg", "-hide_banner","-loglevel","error","-xerror","-nostdin","-n"]
        enc = ["-c:v","libx264","-crf","16","-preset","fast","-pix_fmt","yuv420p"]
        segments = []
        for i,(path,start,frames) in enumerate(cuts):
            name = f"shot{i}.mp4"
            vf = f"fps={fps},scale={w}:{h}:flags=lanczos,setsar=1"
            invoke(ff+["-ss",str(start),"-i",path,"-map","0:V:0","-an","-vf",vf,
                       "-frames:v",str(frames),*enc,"-video_track_timescale",str(fps*1000),
                       "-movie_timescale",str(fps*1000),name],wd)
            count = invoke(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
                            "stream=nb_frames","-of","csv=p=0",name],wd)
            require(int(count.strip())==frames, f"镜头 {i+1} 解码帧不足")
            segments.append(f"file '{name}'")
        (tmp/"cuts.txt").write_text("\n".join(segments)+"\n",encoding="ascii")
        if srt:
            (tmp/"zh.srt").write_text(srt+"\n",encoding="utf-8")
        cmd = ff + ["-f","concat","-safe","1","-i","cuts.txt"]
        # Mix into one lossless bus in groups to bound command-line length on Windows.
        for batch in range(0,len(tracks),24):
            bus = ff.copy()
            filters = []
            if batch:
                bus += ["-i",f"mix{batch-24}.wav"]
                filters.append("[0:a]anull[a0]")
            for path,offset,span,at,gain in tracks[batch:batch+24]:
                j = len(filters)
                bus += ["-ss",str(offset),"-t",str(span),"-i",path]
                filters.append(f"[{j}:a:0]aresample=48000,aformat=channel_layouts=stereo,"
                               f"asetpts=PTS-STARTPTS,volume={gain}dB,adelay={round(at*48000)}S:all=1[a{j}]")
            join = "".join(f"[a{j}]" for j in range(len(filters)))
            filters.append(join+f"amix=inputs={len(filters)}:normalize=0:duration=longest[m]")
            invoke(bus+["-filter_complex",";".join(filters),"-map","[m]","-c:a","pcm_f32le",f"mix{batch}.wav"],wd)
        if tracks:
            cmd += ["-i",f"mix{batch}.wav"]
        cmd += ["-map","0:v:0"]
        if tracks:
            cmd += ["-map","1:a:0","-af",f"apad,atrim=end={end},alimiter=limit=0.89:level=false:latency=true",
                    "-ar","48000","-ac","2","-c:a","aac","-b:a","192k"]
        if args.burn_font:
            style = f"FontName={args.burn_font},FontSize=13,MarginV=47,Outline=1,Shadow=0,Alignment=2"
            cmd += ["-vf", f"subtitles=zh.srt:force_style='{style}'", *enc]
        else:
            cmd += ["-c:v","copy"]
        invoke(cmd+["-movie_timescale",str(math.lcm(fps,48000)),"-video_track_timescale",str(fps*1000),
                    "-movflags","+faststart","movie.mp4"],wd)
        if srt:
            shutil.move(str(tmp/"zh.srt"),str(side))
        shutil.move(str(tmp/"movie.mp4"),str(out))
        if not args.draft:
            with proof.open("x",encoding="utf-8") as f:
                json.dump(export_binding(plan, p, out), f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        sys.exit(f"合成中止 {exc}")
