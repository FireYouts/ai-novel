"""Prepare approved ranges for DIRECT-Claw and recover original frame references."""
import argparse
import csv
import math
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import funk_cli as core, funk_cut, funk_render, funk_review, novel_tasks as tasks
from tools.funk_cut import require

SCENE = "genshin-direct-claw"
REV = "57cae5e57e8e28fd481e67d3e3b1119dfa0f9385"


def checked(item):
    path = core.stored(item["path"])
    require(core.sha(path) == item["sha256"], f"素材已改变 {item['path']}")
    return path


def mapping(row, fps):
    length = max(1, math.floor((row["last"] - row["first"] + 1) * fps / row["rate"] + .5))
    return funk_cut.source_indices(row["first"], row["last"], length, row["rate"], fps, True)


def proxy(path, clip, row, fps):
    indices = mapping(row, fps)
    shot = dict(path=clip["path"], source_fps=row["rate"], indices=indices,
                rect=[0, 0, clip["width"], clip["height"]])
    command = [*funk_render.FFMPEG, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "640x360",
               "-framerate", str(fps), "-i", "pipe:0", "-an", "-c:v", "libx264", "-crf", "17", path]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        funk_render._write_shot(shot, core.ROOT, 640, 360, encoder.stdin)
    require(not encoder.returncode and core.probe_video(path)["frames"] == len(indices),
            "代理帧数异常，请核对原片")


def prepare(args, media, edit, out):
    require(edit["approved"] and args.prompt.strip(), "请先核准连续镜段并说明剪辑意图")
    song = media["song"]
    data = out / "data"
    wav = funk_review.audition(checked(song), data, args.from_s, args.to_s, song["duration_s"])
    wav.rename(data / "music.wav")
    rows = {}
    fps = edit["fps"]
    require(funk_cut.integer(fps) and fps > 0, "输出帧率无效")
    for key, use in edit["approved"].items():
        clip = media["videos"][key]
        require(clip["kind"] != "reference" and use["style"] == edit["style"]
                and use["skin"] in (edit["skin"], "无角色"), f"未核准 {key} 的类型或造型")
        checked(clip)
        if clip["kind"] in ("ai", "composite"):
            core.stored(use["evidence"])
        for a, b in use["ranges"]:
            require(funk_cut.integer(a) and funk_cut.integer(b) and 0 <= a <= b < clip["frames"],
                    f"{key} 源帧越界")
            vid = f"range{len(rows) + 1:05d}"
            row = dict(src=key, first=a, last=b, rate=clip["fps"], sha256=clip["sha256"])
            proxy(data / f"{vid}.mp4", clip, row, fps)
            rows[vid] = row
    require(rows, "请至少核准一个连续片段")
    with (data / "ranges.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["video_id", "filepath"])
        writer.writerows((vid, f"{vid}.mp4") for vid in rows)
    # JSON is a subset of YAML. These names follow main_agent.py, not the README example.
    game = media.get("game")
    prompt = f"Game: {game}\n{args.prompt}" if game else args.prompt
    tasks.write_json(out / "task.yaml", dict(video_csv="ranges.csv", music_path="music.wav",
                                           user_prompt=prompt, video_fps=fps))
    manifest = dict(rev=REV, fps=fps, from_sample=round(args.from_s * 48000),
                    to_sample=round(args.to_s * 48000), song=song["sha256"], ranges=rows,
                    inputs={p.relative_to(out).as_posix(): core.sha(p)
                            for p in [out / "task.yaml", *sorted(data.iterdir())]})
    if game:
        manifest["game"] = game
    tasks.write_json(out / "ranges.json", manifest)
    return dict(ranges=len(rows), fps=fps, next="确认 DIRECT-Claw 环境和模型访问范围后 run-direct")


def conform(manifest, selected):
    fps = manifest["fps"]
    shots, gaps = [], []
    cursor = 0
    for c in selected["video_candidates"]:
        a, b = c["start_frame"], c["end_frame"]
        require(funk_cut.integer(a) and funk_cut.integer(b) and a >= 0, "候选帧号无效")
        vid = c["video_id"]
        if vid == "BLACK_SCREEN" and a == 0 and b == -1:
            continue
        require(b >= a, "候选区间为空")
        end = cursor + b - a + 1
        if vid == "BLACK_SCREEN":
            gaps.append([cursor, end])
        else:
            row = manifest["ranges"][vid]
            src = mapping(row, fps)
            require(b < len(src), "候选超出核准代理范围")
            natural = max(1, math.floor((src[b] - src[a] + 1) * fps / row["rate"] + .5))
            shots.append(dict(src=row["src"], first=src[a], last=src[b], candidate=[cursor, end],
                              proxy=vid, length_delta=natural - (end - cursor),
                              cadence_changed=src[a:b+1] != funk_cut.source_indices(
                                  src[a], src[b], natural, row["rate"], fps, True)))
        cursor = end
    require(cursor == selected["total_frames"] and cursor > 0, "候选帧数与上游记录不符")
    target = round((manifest["to_sample"] - manifest["from_sample"]) * fps / 48000)
    return dict(song_s=manifest["from_sample"] / 48000, frames=cursor, target_frames=target,
                missing_ranges=gaps, shots=shots, note="先补黑场，复看舍入和节奏差异，再按原画填写镜表")


def stage_upstream(repo, root):
    # Only adapt the disposable copy at the pinned revision. Keep the author's
    # environment, weights, API configuration and feature caches out of Git.
    weights = Path("U-2-Net/saved_models/u2net/u2net.pth")
    require((repo / weights).is_file() and (repo / "U-2-Net/model").is_dir(),
            f"请在 DIRECT-Claw 目录准备 U-2-Net/model 与 {weights}")
    for name in ("src", "configs", "U-2-Net/model"):
        shutil.copytree(repo / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
    (root / weights).parent.mkdir(parents=True)
    shutil.copyfile(repo / weights, root / weights)

    def adapt(file, old, new):
        path = root / "src" / file
        body = path.read_text(encoding="utf-8")
        require(body.count(old) == 1, f"上游接口有变化，请检查 {file}")
        path.write_text(body.replace(old, new), encoding="utf-8")

    adapt("preprocess/shot_detect.py", "detect(str(video_path), AdaptiveDetector())",
          "detect(str(video_path), AdaptiveDetector(), start_in_scene=True)")
    adapt("main_agent.py", '"file://" + str(candidate_path.absolute())',
          "candidate_path.resolve().as_uri()")
    # UMAP spectral init requires more than n_components+1 examples.
    # For small banks keep one visual cluster and the upstream VLM summarizer.
    adapt("agent/planner_summary.py", "reduced = umap_model.fit_transform(embeddings)",
          "small_bank = len(shots) <= UMAP_N_COMPONENTS + 1\n"
          "    reduced = embeddings if small_bank else umap_model.fit_transform(embeddings)")
    adapt("agent/planner_summary.py", "labels = clusterer.fit_predict(reduced)",
          "labels = np.zeros(len(shots), dtype=int) if small_bank else clusterer.fit_predict(reduced)")


def windows_models(root, runtime):
    """Adapt the isolated upstream copy to a single Windows GPU with offline weights."""
    for filename in ["preprocess/calc/clip_embed.py", "preprocess/calc/saliency.py",
                     "preprocess/calc/optical_flow.py", "agent/interaction_utils.py"]:
        p = root / "src" / filename
        body = p.read_text(encoding="utf-8").replace("num_workers=4", "num_workers=0")
        body = body.replace("batch_size = 32", "batch_size = 4")
        body = body.replace('pretrained="laion2b-s34b-b79k"', f'pretrained={str(runtime / "clip.safetensors")!r}')
        p.write_text(body, encoding="utf-8")


def run_direct(args, bundle, out):
    repo = args.repo.resolve(strict=True)
    revision = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    manifest = tasks.read_json(bundle / "ranges.json")
    require(revision == manifest["rev"] == REV, f"请使用已核对接口的 DIRECT-Claw {REV}")
    for name, digest in manifest["inputs"].items():
        path = tasks.local_path(bundle, bundle / name)
        require(core.sha(path) == digest, f"输入已改变 {name}")
    interpreter = args.python.resolve(strict=True)
    with TemporaryDirectory(prefix="direct-") as temp:
        root = Path(temp)
        stage_upstream(repo, root)
        shutil.copytree(bundle / "data", root / "data")
        shutil.copyfile(bundle / "task.yaml", root / "task.yaml")
        runtime = getattr(args, "windows_runtime", None)
        if runtime:
            from tools.direct_windows import adapt
            import os
            runtime = runtime.resolve(strict=True)
            os.environ["TORCH_HOME"] = str(runtime / "torch")
            windows_models(root, runtime)
            adapt(root, args.music_map)
            work = runtime / "work"
            marker = work / "manifest.sha"
            if marker.exists() and marker.read_text().strip() == core.sha(bundle / "ranges.json"):
                # Only reuse local, trusted feature caches from the same prepared input.
                for vid in manifest["ranges"]:
                    source = work / "output" / f"{vid}.pkl"
                    if source.exists():
                        (root / "output").mkdir(exist_ok=True)
                        shutil.copyfile(source, root / "output" / source.name)
        for cmd in (["-m", "src.main_preprocess", "--csv", "data/ranges.csv"],
                    [Path(__file__).with_name("direct_capture.py").resolve(), "--yaml_path",
                     "task.yaml", "--result_path", "rough.mp4"]):
            subprocess.run([interpreter, *cmd], cwd=root, check=True, stdout=sys.stderr)
        selected = tasks.read_json(root / "selection.json")
        result = conform(manifest, selected)
        rough = root / "rough.mp4"
        require(core.probe_video(rough)["frames"] == result["frames"], "粗样丢帧，请检查上游解码")
        for name in ("rough.mp4", "selection.json"):
            shutil.copyfile(root / name, out / name)
        tasks.write_json(out / "proposal.json", result)
        log = (root / "output/out.log").read_text(encoding="utf-8", errors="replace")
        fallback = log.count("Validation disabled or max attempts reached")
        if runtime:
            shutil.copyfile(root / "music-map.json", out / "music-map.json")
            lines = [line for line in log.splitlines() if any(key in line for key in
                     ("Retrieval query for segment", "pacing_control:", "LLM validation", "weight_profile:",
                      "Validation disabled or max attempts", "Global Narrative Flow:"))]
            (out / "planning.log").write_text("\n".join(lines), encoding="utf-8")
        tasks.write_json(out / "run.json", dict(rev=revision, validation_fallbacks=fallback,
                                               manifest=core.sha(bundle / "ranges.json"),
                                               selection=core.sha(out / "selection.json"),
                                               rough=core.sha(rough), config=core.sha(root / "configs/cfg.yaml")))
    return dict(shots=len(result["shots"]), gaps=result["missing_ranges"], frames=result["frames"],
                validation_fallbacks=fallback)


def check_run(task, folder):
    edit = tasks.read_json(folder / "edit.json")
    version = edit.get("direct_version", int(folder.name[1:]))
    require(funk_cut.integer(version) and 0 < version <= int(folder.name[1:]),
            "direct_version 应指向本版或已核准旧版")
    source = core.current(task, version)
    manifest_file = tasks.local_path(task, source / "direct-input/ranges.json")
    dest = tasks.local_path(task, source / "direct-result")
    require((dest / "run.json").is_file(), "请先 run-direct 或用 direct_version 引用同任务已验收的检索版本")
    run = tasks.read_json(dest / "run.json")
    manifest = tasks.read_json(manifest_file)
    media = tasks.read_json(task / "inputs/media.json")
    require(run["rev"] == manifest["rev"] == REV and run["manifest"] == core.sha(manifest_file)
            and run["selection"] == core.sha(dest / "selection.json")
            and run["rough"] == core.sha(dest / "rough.mp4"), "DIRECT-Claw 检索凭证已变化")
    require(manifest["song"] == media["song"]["sha256"] and manifest["fps"] == edit["fps"],
            "原曲或时间基已变化，请重新检索")
    require(manifest.get("game") == media.get("game"), "游戏已变化，请重新检索")
    require(conform(manifest, tasks.read_json(dest / "selection.json")) == tasks.read_json(dest / "proposal.json"),
            "回填建议与选镜结果不符")
    for row in manifest["ranges"].values():
        require(row["sha256"] == media["videos"][row["src"]]["sha256"], "候选片源已变化")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1] not in ("prepare", "run-direct"):
        if sys.argv[1:2] in (["--help"], ["-h"]):
            print("DIRECT-Claw 追加命令: prepare / run-direct，详见各命令 --help")
        if sys.argv[1:2] == ["check"] and not {"-h", "--help"}.intersection(sys.argv):
            check = argparse.ArgumentParser()
            check.add_argument("task")
            check.add_argument("--version", type=int)
            options = check.parse_args(sys.argv[2:])
            try:
                task = core.locate(options.task, SCENE)
                check_run(task, core.current(task, options.version))
            except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
                check.error(str(exc))
        core.main(SCENE, "游戏 B 版 DIRECT-Claw ", multi_game=True)
        return
    parser = argparse.ArgumentParser(description="DIRECT-Claw 核准区间、上游运行与回填建议")
    parser.add_argument("cmd", choices=["prepare", "run-direct"])
    parser.add_argument("task")
    parser.add_argument("--version", type=int)
    if sys.argv[1] == "prepare":
        parser.add_argument("--from-s", type=float, required=True)
        parser.add_argument("--to-s", type=float, required=True)
        parser.add_argument("--prompt", required=True)
    else:
        parser.add_argument("--repo", type=Path, required=True)
        parser.add_argument("--python", type=Path, required=True)
        parser.add_argument("--windows-runtime", type=Path, help="本机可信离线权重与特征缓存目录")
        parser.add_argument("--music-map", type=Path, help="已复听的分段和拍点，配合本地 Qwen3-VL")
    args = parser.parse_args()
    if args.cmd == "run-direct" and bool(args.windows_runtime) != bool(args.music_map):
        parser.error("--windows-runtime 与 --music-map 需一同提供")
    try:
        task = core.locate(args.task, SCENE)
        with tasks.edit_lock(task):
            folder = core.current(task, args.version)
            require(not (folder / "cut.json").exists(), "已锁定，先 revise")
            bundle = tasks.local_path(task, folder / "direct-input")
            dest = bundle if args.cmd == "prepare" else tasks.local_path(task, folder / "direct-result")
            require(not dest.exists(), "本版已有结果，请沿用或 revise 建新版")
            with TemporaryDirectory(dir=folder) as temp:
                stage = Path(temp) / "result"
                stage.mkdir()
                if args.cmd == "prepare":
                    status = prepare(args, tasks.read_json(task / "inputs/media.json"),
                                     tasks.read_json(folder / "edit.json"), stage)
                else:
                    status = run_direct(args, bundle, stage)
                stage.rename(dest)
        tasks.emit(dict(folder=core.relative(dest), **status))
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
