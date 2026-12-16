"""Check, render or measure Chinese dialogue locally. Python 3.9+ and FFmpeg."""
import argparse
import array
import csv
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile

SR = 48000
HOME = Path(os.getenv("INDEXTTS_HOME") or r"E:\Tool\index-tts-windows").expanduser().resolve()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    def unique(items):
        data = dict(items)
        check(len(data) == len(items), f"{path.name} 包含重名字段，请核对角色和配置")
        return data
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def script(path, fps, edit, out):
    if Path(__file__).with_name("handoff.py").is_file():
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from handoff import load_handoff
        data = load_handoff(path)
    else:
        data = read(path)
    lines = data["expected_lines"]
    shots = data.get("shots", [])
    rate = data.get("fps", 24)
    edit_refs = []
    if edit:
        cut = read(edit)
        check((edit.parent/cut["handoff"]).resolve() == path, "制作清单须指向同一交接表")
        edit_refs = cut.get("voice_refs", [])
        check(isinstance(edit_refs, list), "制作清单 voice_refs 应为路径数组")
        rate = cut["fps"]
        check(fps in (None, rate), "帧率与制作清单不符")
    fps = rate if fps is None else fps
    check(type(fps) is int and 1 <= fps <= 120, "fps 应为 1 到 120 的整数")
    check(isinstance(lines, list), "expected_lines 应为数组")
    if edit:
        actual = sorted(cut["lines"], key=lambda x: x["at"])
        check(len(lines) == len(actual), "制作清单与交接表句数不符")
        for row, a in zip(lines, actual):
            key = row["id"]
            check(all(row[k] == a[k] for k in ("id", "actor", "text")), f"{key} 角色、正文或次序已变")
            check((edit.parent/a["file"]).resolve() == (out/(key+".wav")).resolve(),
                  f"{key} 制作清单须使用本次干声")
            check(a.get("from", 0) == 0 and "seconds" not in a, f"{key} 按完整干声排口型，请省略 from 和 seconds")
            row.update(at=a["at"], end=a["end"])
        shots, n = [], 0
        for i, shot in enumerate(cut["shots"], 1):
            count = shot["frames"]
            check(type(count) is int and count > 0, f"第 {i} 镜帧数不合法")
            ident = shot.get("id", f"S{i:02d}")
            check(re.fullmatch(r"S[0-9]{2,}", ident), f"镜号不合法 {ident}")
            shots.append(dict(id=ident, at=n/fps, end=(n+count)/fps))
            n += count
        check(all(row["end"] <= n/fps + .0001 for row in lines), "台词超出制作清单总时长")
    ids = set()
    for row in lines:
        key = row["id"]
        check(re.fullmatch(r"D[0-9]+[A-Za-z0-9_-]*", key) and key.upper() not in ids,
              f"重复或非法台词编号 {key}")
        ids.add(key.upper())
        for field in ("actor", "text"):
            check(isinstance(row[field], str) and row[field].strip(), f"{key} 缺 {field}")
        start, stop = row["at"], row["end"]
        check(all(type(n) in (float, int) and math.isfinite(n) for n in (start, stop))
              and 0 <= start < stop, f"{key} 时间错误")
    return lines, fps, data.get("voice_refs", []), shots, edit_refs


def ffmpeg_path():
    roots = (HOME, HOME/"runtime", HOME/"runtime/Library", HOME/"ffmpeg",
             HOME/"tools/ffmpeg", HOME/"index-tts/ffmpeg", Path(sys.executable).parent)
    locations = [str(x) for root in roots for x in (root, root/"bin")]
    exe = shutil.which("ffmpeg") or shutil.which("ffmpeg", path=os.pathsep.join(locations))
    check(exe, "请将本机 ffmpeg 所在目录加入 PATH")
    return str(Path(exe).resolve())


def decode(exe, path):
    check(path.is_file(), f"缺少声音文件 {path}")
    result = subprocess.run([exe, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist",
                             "file", "-i", str(path), "-map", "0:a:0", "-ar", str(SR), "-ac", "1",
                             "-f", "s16le", "pipe:1"], capture_output=True)
    check(result.returncode == 0, f"{path.name} 解码失败 " + result.stderr.decode("utf-8", "replace")[-500:])
    raw = result.stdout
    samples = array.array("h", raw)
    if sys.byteorder != "little":
        samples.byteswap()
    check(len(samples) >= SR // 15, f"{path.name} 声音过短")
    mean = sum(samples) / len(samples)
    power = sum(x*x for x in samples) / len(samples) - mean**2
    check(power >= 32768**2 * 10**(-55/10), f"{path.name} 近乎静音或只有直流偏移")
    return samples, raw


def take(exe, path, refs):
    samples, pcm = decode(exe, path)
    for ref in refs:
        short, long = sorted((pcm, ref), key=len)
        core = short[960:-960] if len(short) >= 9600 else short
        check(not (short in long or (core in long and core.strip(b"\0"))),
              f"{path.name} 与音色参考相同或包含其片段，不能作对白")
    return samples, hashlib.sha256(pcm).hexdigest()


def activity(samples, start=0, fps=1, shots=()):
    """10 ms RMS windows. Keep pauses of 80 ms or more for visual review."""
    step = SR // 100
    dc = round(sum(samples) / len(samples))
    threshold = max(50, max(max(samples)-dc, dc-min(samples)) * .02)
    spans = []
    for i in range(0, len(samples), step):
        win = samples[i:i+step]
        if sum((v-dc)**2 for v in win) < len(win) * threshold ** 2:
            continue
        if not spans or i - spans[-1][1] >= 8 * step:
            spans.append([i, i + len(win)])
        else:
            spans[-1][1] = i + len(win)
    check(spans, "未检测到清晰声音，请检查录音电平")
    offset = round(start * SR)
    result = []
    for a, b in spans:
        start, end = (offset+a)/SR, (offset+b)/SR
        ids = [s["id"] for s in shots if s["at"] < end and s["end"] > start]
        result.append(dict(at=round(start, 6), end=round(end, 6), shots=ids,
                           first=(offset+a)*fps//SR, stop=math.ceil((offset+b)*fps/SR)))
    return result


def model_paths():
    roots = [HOME/n for n in ("", "index-tts", "IndexTTS", "app", "IndexTTS-2")]
    repo = next((p for p in roots if (p/"indextts/infer_v2.py").is_file()), None)
    check(repo, "未找到 indextts/infer_v2.py，请核实 INDEXTTS_HOME")
    model = os.getenv("INDEXTTS_MODEL")
    folders = [Path(model).expanduser().resolve()] if model else [
        p/n for p in (repo, HOME) for n in ("checkpoints_2", "checkpoints")]
    folder = next((p for p in folders if (p/"config.yaml").is_file()), None)
    check(folder, "未找到模型 config.yaml，请核实 INDEXTTS_MODEL")
    return repo, folder


def engine_class(repo, exe):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1",
                      PATH=str(Path(exe).parent) + os.pathsep + os.getenv("PATH", ""))

    def offline(event, args):
        if event in {"socket.connect", "socket.sendto"} and args[0].family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError("已阻止联网，请核实本机权重和缓存")

    sys.addaudithook(offline)
    os.chdir(repo)
    sys.path.insert(0, str(repo))
    return importlib.import_module("indextts.infer_v2").IndexTTS2


def load_model(repo, folder, exe):
    cls = engine_class(repo, exe)
    return cls(cfg_path=str(folder/"config.yaml"), model_dir=str(folder),
               use_fp16=False, use_cuda_kernel=False, use_deepspeed=False)


def line_key(row, ref_hash):
    fields = [row["id"], row["actor"], row["text"], row.get("delivery", ""), ref_hash]
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def synth(rows, out, exe, refs, prompts, fingerprints, redo, repo, folder):
    if not rows:
        return
    # Check script/config contents and weight metadata without re-reading multi-GB files.
    fingerprint = hashlib.sha256((repo/"indextts/infer_v2.py").read_bytes())
    fingerprint.update((folder/"config.yaml").read_bytes())
    for p in sorted(folder.rglob("*")):
        if p.suffix.lower() in {".pth", ".pt", ".bin", ".safetensors", ".ckpt"}:
            fingerprint.update(str((p, p.stat().st_size, p.stat().st_mtime_ns)).encode())
    model = fingerprint.hexdigest()
    tts = None
    for row in rows:
        key, actor = row["id"], row["actor"]
        target, stamp = out/(key+".wav"), out/(key+".voice.json")
        token = line_key(row, fingerprints[actor])
        if target.exists() and key not in redo:
            check(stamp.is_file(), f"{key} 已有无缓存记录的干声，先用 --inspect 或另选目录")
            old = read(stamp)
            check(old["pcm"] == take(exe, target, refs)[1], f"{key} 已被手动更换，保留并停止自动覆盖")
            if old["line"] == token and old["model"] == model:
                print(key, "复用")
                continue
        if tts is None:
            tts = load_model(repo, folder, exe)
        print(key, actor, "生成中", flush=True)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            wav = Path(tmp)/"take.wav"
            tts.infer(spk_audio_prompt=str(prompts[actor]), text=row["text"], output_path=str(wav))
            samples, digest = take(exe, wav, refs)
            activity(samples)
            info = Path(tmp)/"info.json"
            write(info, dict(line=token, model=model, pcm=digest))
            if target.exists() or stamp.exists():
                backup = Path(tempfile.mkdtemp(prefix=key+"-backup-", dir=out))
                for old in (target, stamp):
                    if old.exists():
                        shutil.copy2(old, backup)
                print(key, "上一版", backup)
            wav.replace(target)
            info.replace(stamp)


def inspect(lines, shots, out, fps, exe, refs, actors, fingerprints):
    results, errors = [], []
    old_reports = [out/f for f in ("lip-review.csv","voice-report.json") if (out/f).exists()]
    if old_reports:
        backup = Path(tempfile.mkdtemp(prefix="review-backup-", dir=out))
        for report in old_reports:
            shutil.copy2(report, backup)
        print("上次测量表已备份", backup)
    with (out/"lip-review.csv").open("w", encoding="utf-8-sig", newline="") as sheet:
        writer = csv.writer(sheet)
        writer.writerow(["编号", "说话人", "听者", "整句", "表演", "段", "起秒", "止秒", "首帧", "止帧不含",
                         "镜号", "实听重音与唇形", "开合修正帧", "听者反应", "复看结果"])
        for row in lines:
            key, actor = row["id"], row["actor"]
            wav, stamp = out/(key+".wav"), out/(key+".voice.json")
            record = dict(row, file=wav.name, mode=actors[actor]["mode"])
            results.append(record)
            try:
                a, digest = take(exe, wav, refs)
                spans = activity(a, row["at"], fps, shots)
                stop = round(row["at"]*SR) + len(a)
                extra = max(0, stop - round(row["end"]*SR))
                record.update(seconds=round(len(a)/SR, 6), wav_end=round(stop/SR, 6),
                              head=round(spans[0]["at"]-row["at"], 6), tail=round(stop/SR-spans[-1]["end"], 6),
                              overrun=round(extra/SR, 6), activity=spans, pcm=digest)
                if extra:
                    errors.append(f"{key} 超时 {extra/SR:.4f} 秒，请重排或重配")
                if stamp.is_file():
                    old = read(stamp)
                    check(old["pcm"] == digest and actor in fingerprints and record["mode"] == "indextts2"
                          and old["line"] == line_key(row, fingerprints[actor]),
                          "干声与缓存、台词或声源不符，请核实版本")
                record["cached"] = stamp.is_file()
                fields = [str(row.get(k, "")) for k in ("id", "actor", "listener", "text", "delivery")]
                fields = ["'" + x if x.lstrip().startswith(("=", "+", "-", "@")) else x for x in fields]
                for i, s in enumerate(spans, 1):
                    writer.writerow(fields + [i, s["at"], s["end"], s["first"], s["stop"],
                                               "/".join(s["shots"])] + [""]*4)
            except (ValueError, OSError, KeyError, TypeError) as exc:
                record["error"] = str(exc)
                errors.append(f"{key} {exc}")
    write(out/"voice-report.json", dict(fps=fps, lines=results, errors=errors))
    print("干声实测", out/"voice-report.json", "口型待复核", out/"lip-review.csv")
    check(not errors, "\n".join(errors))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check-engine", action="store_true", help="离线检查 IndexTTS 2 导入和模型路径，不合成")
    ap.add_argument("handoff", type=Path, nargs="?")
    ap.add_argument("voices", type=Path, nargs="?")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--fps", type=int, help="用于计算复核帧号，默认用交接帧率或 24")
    ap.add_argument("--edit", type=Path, help="改用制作清单的帧率、剪点与对白时段")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--generate", action="store_true", help="本机合成后检查所有干声")
    group.add_argument("--inspect", action="store_true", help="只检查既有干声")
    ap.add_argument("--redo", action="append", default=[], metavar="D01", help="仅重做指定合成句，可重复")
    args = ap.parse_args()
    if args.check_engine:
        if len(sys.argv) != 2:
            ap.error("--check-engine 单独使用")
        repo, folder = model_paths()
        cls = engine_class(repo, ffmpeg_path())
        check(callable(getattr(cls, "infer", None)), "缺 IndexTTS2.infer")
        import torch
        print("IndexTTS 2 导入通过", repo, folder, "CUDA", torch.cuda.is_available(), "未加载权重或合成。")
        return
    if not (args.handoff and args.voices and args.out):
        ap.error("需要 handoff、voices 和 --out")
    out = args.out.resolve()
    plan, config = args.handoff.resolve(), args.voices.resolve()
    lines, fps, other_refs, shots, edit_refs = script(plan, args.fps, args.edit, out)
    settings = read(config)
    actors = settings["actors"]
    check(isinstance(actors, dict), "actors 应为角色名到声音设置的对象")
    refs = settings.get("voice_refs", [])
    check(isinstance(refs, list) and isinstance(other_refs, list), "voice_refs 应为路径数组")
    paths = {(config.parent/p).resolve() for p in refs} | {(plan.parent/p).resolve() for p in other_refs}
    prompts = {k: (config.parent/v["ref"]).resolve() for k, v in actors.items() if v.get("ref")}
    paths.update(prompts.values())
    if args.edit:
        declared = {(args.edit.parent/p).resolve() for p in edit_refs}
        check(paths <= declared, "请在制作清单 voice_refs 中登记全部参考音")
        paths = declared
    selected = []
    for row in lines:
        actor = row["actor"]
        mode = actors.get(actor, {}).get("mode")
        check(mode in ("recorded", "indextts2"), f"请为 {actor} 指定 recorded 或 indextts2")
        if mode == "indextts2":
            check(actor in prompts, f"{actor} 缺少授权样音 ref")
            selected.append(row)
    redo = set(args.redo)
    check(not redo or args.generate and redo <= {r["id"] for r in selected},
          "--redo 必须与 --generate 同用，且只能指定已有编号的合成句")
    check(not out.exists() or out.is_dir(), "输出路径应为目录")
    check(all(out not in p.parents and out != p for p in paths), "参考音频要放在干声目录之外")
    exe = ffmpeg_path()
    audio = {p: decode(exe, p)[1] for p in paths}
    protected = audio.values()
    fingerprints = {k: hashlib.sha256(audio[p]).hexdigest() for k, p in prompts.items()}
    if selected and not args.inspect:
        repo, folder = model_paths()
        print("IndexTTS 2", repo, folder)
    if not args.generate and not args.inspect:
        print(f"预检通过，共 {len(lines)} 句，拟合成 {len(selected)} 句，{fps} fps。未载入模型或核实干声。")
        return
    out.mkdir(parents=True, exist_ok=True)
    if args.generate and selected:
        cwd = Path.cwd()
        try:
            synth([r for r in selected if not redo or r["id"] in redo], out, exe,
                  protected, prompts, fingerprints, redo, repo, folder)
        finally:
            os.chdir(cwd)
    inspect(lines, shots, out, fps, exe, protected, actors, fingerprints)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"配音中止 {type(exc).__name__} {exc}")
