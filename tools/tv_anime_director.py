"""本地导演复看与单次返拍。所有判断均来自对当前音画的实际审查。"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

if __package__:
    from . import tv_anime as tv, tv_anime_digest as digest
else:
    import tv_anime as tv, tv_anime_digest as digest


def versions(root, sid):
    folder = tv.asset(root, f"results/{sid}")
    if not folder.exists():
        return []
    return sorted((p.name for p in folder.iterdir() if re.fullmatch(r"v[0-9]{3,}", p.name)),
                  key=lambda v: int(v[1:]), reverse=True)


def source(root, target, v):
    """Read a historical take/film in its own timebase, independent of today's board."""
    tv.require(re.fullmatch(r"v[0-9]{3,}", v) and re.fullmatch(r"S[0-9]{2,}|film", target),
               "指定镜号或 film 与 v001 等实际版本")
    film = target == "film"
    folder = "exports" if film else f"results/{target}"
    name = "film.mp4" if film else "take.mp4"
    movie = tv.asset(root, f"{folder}/{v}/{name}")
    path = movie.parent
    media = tv.READ(path / "media.json")
    tv.require(tv.probe(movie, media["canvas"], media["frames"]) == media, "审片媒体与原记录不符")
    review = tv.READ(path / "review.json")
    tv.require(review["sha256"] == media["sha256"], "审片表与媒体不符")
    record = tv.READ(path / ("edit.json" if film else "input.json"))
    if not film:
        tv.require(record["shot"]["id"] == target and record["shot"]["frames"] == media["frames"]
                   and record["canvas"] == media["canvas"], "原拍摄输入与媒体不符")
    use = [0, media["frames"]] if film else review.get("use", record["shot"]["use"])
    a, b = use
    tv.require(type(a) is type(b) is int and 0 <= a < b <= media["frames"], "原审片区间越界")
    return movie, media, record, review, use


def diagnose(movie, use):
    """Low-resolution frame differences locate bursts or holds, never judge acting."""
    pixels = subprocess.check_output([
        "ffmpeg", "-v", "error", "-nostdin", "-i", str(movie), "-map", "0:v:0",
        "-vf", "scale=64:36:flags=area", "-pix_fmt", "gray", "-fps_mode", "passthrough",
        "-f", "rawvideo", "-"])
    stride = 64 * 36
    a, b = use
    tv.require(len(pixels) >= b * stride, "诊断解码帧数不足")
    changes = []
    for i in range(a + 1, b):
        prev = pixels[(i-1)*stride:i*stride]
        here = pixels[i*stride:(i+1)*stride]
        changes.append(sum(abs(x-y) for x, y in zip(prev, here)) / stride)
    top = sorted(range(len(changes)), key=changes.__getitem__, reverse=True)[:5]
    return dict(mean_delta=round(sum(changes) / max(1, len(changes)), 3),
                peaks=[dict(frame=a+1+i, delta=round(changes[i], 3)) for i in top if changes[i] > 0],
                note="选段内相邻帧缩图灰度差，峰值仅供定位。转场、闪烁和曝光也会引起变化。")


def pack(root, target, v, focus=None):
    if __package__:
        from .tv_anime_animatic import QUESTIONS
    else:
        from tv_anime_animatic import QUESTIONS
    movie, media, record, _, use = source(root, target, v)
    info = tv.inspect(root, target, v, focus)
    out = Path(info["evidence"])
    relative = movie.parent.relative_to(root).as_posix()
    film = target == "film"
    packet = dict(
        source=info["source"], media=media, use=use, review=f"{relative}/review.json",
        basis=relative + ("/edit.json" if film else "/input.json"),
        index="index.json", images="frames.jpg", audio="sound.wav", departments=list(QUESTIONS),
        questions=[
            "先原速完整看听原片。按发生顺序复述动作与听清的台词，谁在说话？",
            "对照选段与拍摄依据，静音看动作，单听对白与环境，找最早异常处与前后正确帧。",
            "对照前镜末姿与后镜首姿。突然停顿或跳步发生在哪几格？结合原表演与摄影表判断。",
            "逐帧查眼光、发束亮带、颌影、握点和背景。记录实看实听证据、保留项与下一次改动。",
        ],
        range_note="use 为源帧左闭右开区间。声音为完整音轨，截图不能代替回放。")
    if film:
        packet["edit"] = record["shots"]
    else:
        packet.update(shot=record["shot"], look=record["look"], diagnostic=diagnose(movie, use))
    tv.WRITE(out / "director.json", packet)
    return dict(packet=str(out / "director.json"), movie=str(movie), use=use,
                images=str(out / "frames.jpg"), audio=str(out / "sound.wav"),
                review=str(movie.parent / "review.json"))


def compare(root, sid, left, right, anchors=None):
    """Align two performances at explicit source frames. Keep the two soundtracks separate."""
    tv.require(left != right, "请比较两个不同版本")
    whole = sid == "film" and anchors is None
    rows = [source(root, sid, v) for v in (left, right)]
    points = anchors if anchors is not None else [r[-1][0] for r in rows]
    tv.require(len(points) == 2 and all(type(p) is int and r[-1][0] <= p < r[-1][1]
                                       for p, r in zip(points, rows)), "锚帧必须在各自选段内")
    before = min(p-r[-1][0] for p, r in zip(points, rows))
    after = (max if whole else min)(r[-1][1]-p for p, r in zip(points, rows))
    width, height = (960, 540) if whole else (640, 360)
    label = Path("C:/Windows/Fonts/segoeuib.ttf")
    captions = whole and label.exists()
    header = 48 if captions else 0
    out = tv.version(root, f"revisions/compare/{sid}")
    filters, sides = [], []
    args = ["ffmpeg", "-v", "error", "-nostdin", "-n"]
    for i, (p, (movie, media, _, review, use)) in enumerate(zip(points, rows)):
        a, b = p-before, min(use[1], p+after)
        pad = before + after - (b-a)
        display = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        if pad:
            display += f",tpad=stop={pad}:stop_mode=add:color=0x111B2B"
        if captions:
            font = label.as_posix().replace(":", r"\:")
            display += (f",pad=iw:ih+{header}:0:{header}:0x111B2B,"
                        f"drawtext=fontfile='{font}':text='{(left, right)[i]}':"
                        f"fontcolor={'0xEFF4FC' if i == 0 else '0x97E8CF'}:fontsize=24:x=(w-tw)/2:y=12")
        args += ["-i", str(movie)]
        filters.extend([
            f"[{i}:v:0]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,"
            f"{display}[v{i}]",
            f"[{i}:a:0]aresample=48000,atrim=start_sample={a*2000}:end_sample={b*2000},"
            f"asetpts=PTS-STARTPTS,apad=whole_len={(b-a)*2000},atrim=end_sample={(before+after)*2000}[a{i}]"])
        sides.append(dict(source=movie.relative_to(root).as_posix(), sha256=media["sha256"],
                          use=use, anchor=p, shown=[a, b], audio_track=i+1,
                          evidence=[e for e in review["evidence"] if a <= e["frame"] < b],
                          diagnostic=diagnose(movie, [a, b])))
    filters.append("[v0][v1]hstack=inputs=2[v]")
    preview = out / "compare.mp4"
    subprocess.run([*args, "-filter_complex", ";".join(filters), "-map", "[v]",
                    "-map", "[a0]", "-map", "[a1]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-metadata:s:a:0", f"title=Left {left}",
                    "-metadata:s:a:1", f"title=Right {right}", str(preview)], check=True)
    media = tv.probe(preview, [2*width, height+header], before+after)
    summary = dict(left=sides[0], right=sides[1], media=media, anchor_in_preview=before,
                   alignment="指定动作帧" if anchors is not None else "各自选段开头",
                   note=("两版从片头原速播放，先结束的一侧切为空屏和静音。左声轨 1，右声轨 2。" if whole else
                         "仅展示对齐后的公共区间。原速看两遍，分别听音轨 1 和 2，回原片复核区间外与细线。"),
                   questions="按同一动作对齐，哪一版更容易读懂？分别记录节拍、受力、机位和结构的前后证据、改善、退步与保留项。两版均可退修。")
    tv.WRITE(out / "compare.json", summary)
    return dict(video=str(preview), report=str(out / "compare.json"), **summary)


def render_fields(record, root=None):
    """Only real generation inputs count. Renaming a PNG or rewording notes is a no-op."""
    s = record["shot"]
    if s["engine"]["mode"] == "External":
        return dict(mode="External", canvas=record["canvas"], frames=s["frames"],
                    source=record["sha256"][s["source"]])
    engine = tv.shot_profile(s, root)
    fields = dict(canvas=record["canvas"], frames=s["frames"], seed=s["seed"],
                  prompt=record["prompt"], **engine)
    if s.get("guides"):
        fields["guides"] = [[g["frame"], record["sha256"][g["file"]]] for g in s["guides"]]
    if engine["mode"] == "FL2VA":
        for k in ("first", "last"):
            if s.get(k):
                fields[k] = record["sha256"][s[k]]
    else:
        for k in tv.GROUPS:
            fields[k] = [record["sha256"][p] for p in s.get(k, [])]
    return fields


def retake(root, board, sid, parent, change, keep, run=False):
    shots = tv.check(board)
    tv.require(board["schema"] == "tv-cel/2" and sid in shots, "需要 tv-cel/2 分镜板的实际镜号")
    tv.described(dict(change=change, keep=keep), "change keep", sid)
    history = versions(root, sid)
    tv.require(parent in history, "父版不存在")
    for v in history[:history.index(parent)]:
        d = tv.asset(root, f"results/{sid}/{v}")
        tv.require((d / "failure.json").exists() and not (d / "media.json").exists(),
                   f"已有后续版本 {v}，先审查最新成片，不能跳过待审样片")
    movie, media, record, review, use = source(root, sid, parent)
    verdict = review["verdict"]
    tv.require(verdict in ("repair", "pass") or (tv.natural(root) and verdict == "rough"),
               "先实看实听并填写父版审片表")
    if tv.natural(root) and verdict != "pass":
        tv.direction().return_stage(review)
    tv.require(use in (record["shot"]["use"], shots[sid]["use"]), "父版审片区间与原输入或当前剪辑均不符")
    tv.review(movie.parent / "review.json", media, tv.TAKE_CHECKS, use=use, verdict=verdict)
    new = tv.prepare(root, board, shots[sid])
    old_fields, fields = render_fields(record, root), render_fields(new, root)
    changed = {k: dict(before=old_fields.get(k), after=fields.get(k))
               for k in sorted(old_fields.keys() | fields.keys()) if old_fields.get(k) != fields.get(k)}
    tv.require(changed, "生成输入未变。仅改选段请复审后重新选片")
    for v in history[history.index(parent)+1:]:
        path = tv.asset(root, f"results/{sid}/{v}/input.json")
        if path.with_name("media.json").is_file():
            tv.require(render_fields(tv.READ(path), root) != fields, f"与 {v} 生成输入相同，请先复看已有版本")
    plan = dict(id=sid, parent=parent, parent_sha256=media["sha256"],
                parent_input=tv.signature(record), parent_review=review,
                purpose="alternative" if verdict == "pass" else "repair",
                change=change, keep=keep, changed=changed, input_hash=tv.signature(new))
    if not run:
        return dict(preview=True, plan=plan)
    tv.require(versions(root, sid) == history, "镜头版本刚刚变化，请重新检查")
    out = tv.version(root, f"revisions/retake/{sid}")
    tv.WRITE(out / "plan.json", plan)
    try:
        result = tv.shoot(root, board, shots[sid])
    except (OSError, LookupError, TypeError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        tv.WRITE(out / "failure.json", dict(error=type(exc).__name__, reason=str(exc)[-1800:]))
        raise
    child = Path(result["take"])
    tv.require(child.name not in history and tv.READ(child / "input.json") == new,
               "拍摄输入或版本发生变化，请保留现场检查")
    tv.WRITE(out / "result.json", dict(version=child.name, sha256=result["media"]["sha256"]))
    return dict(**result, plan=str(out / "plan.json"), next="pack")


def next_steps(root, board):
    natural = tv.natural(root)
    if natural:
        tv.direction().staging.validate(board)
    shots = tv.check(board)
    if "cut_plan" in board:
        shots = {s["id"]: s for s in tv.cut_shots(board)}
    rows = []
    for sid, shot in shots.items():
        history = versions(root, sid)
        row = dict(id=sid, latest=history[0] if history else None)
        rows.append(row)
        try:
            tv.prepare(root, board, shot)
        except (ValueError, OSError, KeyError) as exc:
            row.update(next="keys", reason=str(exc))
            continue
        try:
            row["selected"] = tv.selected(root, board, shot)["version"]
        except (ValueError, OSError, KeyError) as exc:
            if (root / "results" / sid / "selected.json").exists():
                row["selection_issue"] = str(exc)
        if not history:
            row.update(next="shoot")
            continue
        latest = history[0]
        d = tv.asset(root, f"results/{sid}/{latest}")
        if (d / "failure.json").is_file():
            row.update(next="diagnose", failure=tv.READ(d / "failure.json"))
        elif not (d / "review.json").is_file():
            row.update(next="check_worker")
        elif latest == row.get("selected"):
            row.update(next="selected")
        else:
            try:
                media, review = tv.READ(d / "media.json"), tv.READ(d / "review.json")
                if review["verdict"] == "repair" or (natural and review["verdict"] == "rough"):
                    tv.require(tv.digest(d / "take.mp4") == media["sha256"], "审片媒体变化")
                    tv.review(d / "review.json", media, tv.TAKE_CHECKS, use=shot["use"], verdict=review["verdict"])
                    stage = tv.direction().return_stage(review) if natural else "retake"
                    row.update(next=stage, reason=review["repair"])
                    if review["verdict"] == "rough":
                        row["rough_only"] = True
                elif review["verdict"] == "pass":
                    tv.selection(root, board, shot, latest)
                    row.update(next="select")
                else:
                    row.update(next="pack")
            except (ValueError, OSError, KeyError) as exc:
                row.update(next="recheck", reason=str(exc))
    pilot = board["pilot"]
    if natural:
        completed = {r["id"] for r in rows if r.get("selected")}
        for sid in tv.direction().outside_pilots(board, list(shots.values())):
            try:
                tv.selected(root, board, next(s for s in board["shots"] if s["id"] == sid))
                completed.add(sid)
            except (ValueError, OSError, KeyError, subprocess.CalledProcessError):
                pass  # Waiting rows below name the missing representative.
        for row in rows:
            for rep in tv.direction().staging.dependencies(board, row["id"]):
                if rep not in completed and row["next"] in ("shoot", "select", "retake"):
                    row.update(next="wait_pilot", pilot=rep)
                    break
    elif pilot in shots and not next(r for r in rows if r["id"] == pilot).get("selected"):
        for row in rows:
            if row["id"] != pilot and row["next"] in ("shoot", "retake"):
                row.update(next="wait_pilot", pilot=pilot)
    result = dict(shots=rows, ready_to_cut=False)
    if natural:
        result["pilots"] = tv.direction().staging.pilots(board)
    if all("selected" in r for r in rows):
        try:
            tv.edl(root, board)
            result["ready_to_cut"] = True
        except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
            result["cut_issue"] = str(exc)
    return result


def main(*, cli=False):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for cmd in ("next", "pack", "compare", "retake"):
        p = commands.add_parser(cmd)
        p.add_argument("task")
        if cmd != "pack":
            digest.add_options(p)
        if cmd != "next":
            p.add_argument("target", help="镜号，pack 和 compare 也接受 film")
            p.add_argument("version")
        if cmd == "pack":
            p.add_argument("--focus", nargs=2, type=int, metavar=("START", "STOP"))
        if cmd == "compare":
            p.add_argument("other")
            p.add_argument("--anchors", nargs=2, type=int, metavar=("LEFT_FRAME", "RIGHT_FRAME"))
        if cmd == "retake":
            p.add_argument("--change", required=True)
            p.add_argument("--keep", required=True)
            p.add_argument("--run", action="store_true", help="实际执行一次本机推理，默认只展示改动")
    args = parser.parse_args()
    root = tv.project(args.task)
    brief = (cli and args.action != "pack" and not getattr(args, "run", False)
             and digest.compact(root, args.review_output))
    result = dispatch(root, args)
    if cli:
        digest.emit(args.action, result, brief)
    return result


def dispatch(root, args):
    if args.action == "pack":
        return pack(root, args.target, args.version, args.focus)
    if args.action == "compare":
        return compare(root, args.target, args.version, args.other, args.anchors)
    production = None
    if args.action == "next":
        production = tv.planning().status(root)
        if production and (production["next"] in ("intake", "story", "script", "storyboard", "board")
                           or production.get("needs_transfer")
                           or (production["next"] == "assets" and tv.planning().supplied_board(root))):
            return dict(shots=[], ready_to_cut=False, production=production)
    board = tv.READ(tv.asset(root, "drafts/board.json"))
    tv.require(board["schema"] == "tv-cel/2", "导演返拍需要 tv-cel/2 任务板")
    if args.action == "next":
        if production and production["next"] in ("acting", "animatic"):
            status = dict(shots=[], ready_to_cut=False)
        else:
            status = next_steps(root, board)
        if production:
            status["production"] = production
        steps = tv.READ(root / "task.json")["steps"]
        if "acting" in steps:
            if __package__:
                from . import tv_anime_acting
            else:
                import tv_anime_acting
            status["acting"] = tv_anime_acting.status_for_board(root, board)
        if "animatic" in steps:
            if __package__:
                from .tv_anime_animatic import status_for_board
            else:
                from tv_anime_animatic import status_for_board
            status["animatic"] = status_for_board(root, board)
        if "finish" in steps:
            plan = tv.asset(root, "drafts/finish.json")
            status["finish"] = dict(
                planned=plan.is_file(),
                mode=tv.READ(plan).get("mode", "final") if plan.is_file() else None,
                action="用 tv_anime_finish.py plan 检查原片与补画范围，Klein 只预览，Qwen 定稿"
                if plan.is_file() else "锁定剪辑后决定是否高清处理。沿用原片时在 finish 记录版本和理由",
            )
        return status
    if not args.run:
        return retake(root, board, args.target, args.version, args.change, args.keep)
    with tv.tasks.edit_lock(root):
        tv.require(board == tv.READ(tv.asset(root, "drafts/board.json")), "镜头板刚刚变化，请复核")
        return retake(root, board, args.target, args.version, args.change, args.keep, run=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main(cli=True)
    except (OSError, LookupError, TypeError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"TV director: {error}")
