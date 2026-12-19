"""按成片时间核对表演计划、镜头选段和独立对白干声。只读，表演效果需另行看听。"""
from __future__ import annotations

import argparse
import sys
import wave

import numpy as np

if __package__:
    from . import tv_anime as tv
else:
    import tv_anime as tv


RATE = 48000
SPF = RATE // tv.FPS
TRACKS = ("speech", "gaze", "turn")


def source_ranges(shots, start, stop):
    """Intersect the cue with each selected take, including trimmed handles."""
    cursor, parts = 0, []
    for shot in shots:
        a, b = shot["use"]
        end = cursor + b - a
        left, right = max(start, cursor), min(stop, end)
        if left < right:
            parts.append(dict(id=shot["id"], edit=[left, right],
                              source=[a + left - cursor, a + right - cursor]))
        if end >= stop:
            break
        cursor = end
    return parts


def measure(path, frames, cues):
    """Peak across channels and joint RMS, without summing stereo to mono."""
    with wave.open(str(path), "rb") as wav:
        channels = wav.getnchannels()
        tv.require(wav.getframerate() == RATE and wav.getsampwidth() == 2
                   and wav.getcomptype() == "NONE" and channels in (1, 2),
                   "对白需为 48 kHz、16 位 PCM 单声道或双声道 WAV")
        tv.require(wav.getnframes() == frames * SPF, "干声需从第零帧开始，样本数与整片等长")
        wav.setpos(frames * SPF - 1)
        tv.require(len(wav.readframes(1)) == channels * 2, "干声数据被截断")
        for i, cue in enumerate(cues):
            a, b = cue["range"]
            wav.setpos(a * SPF)
            count = (b - a) * SPF
            data = wav.readframes(count)
            tv.require(len(data) == count * channels * 2, f"speech[{i}] 干声数据被截断")
            samples = np.frombuffer(data, dtype="<i2").astype(np.float64) / 32768.
            peak = np.max(np.abs(samples))
            tv.require(peak > 0, f"speech[{i}] 第 {a} 至 {b-1} 帧没有信号")
            cue.update(samples=[a * SPF, b * SPF],
                       peak_dbfs=round(float(20 * np.log10(peak)), 2),
                       rms_dbfs=round(float(10 * np.log10(np.mean(samples ** 2))), 2))
    return dict(rate=RATE, channels=channels, samples=frames * SPF, sha256=tv.digest(path))


def audit(root, board, plan):
    shots = tv.check(board).values()
    frames = board["edit_frames"]
    tv.require(type(frames) is int and frames > 0, "成片帧数须为正整数")
    tv.require(isinstance(plan, dict), "表演计划需要 JSON 对象")
    basis = board
    if tv.natural(root):
        # Signing off paint or swapping the final mix does not move an acting cue.
        fields = ("id", "use", "start", "action", "end", "camera", "layout", "direction", "lines")
        basis = dict(shots=[{k: s.get(k) for k in fields} for s in shots],
                     dub=board.get("dub", []), edit_frames=frames)
    result = dict(fps=tv.FPS, frames=frames, board_hash=tv.signature(basis),
                  acting_hash=tv.signature(plan),
                  method="range 和 edit 为成片帧，source 为对应镜头选片前的帧。所有区间左闭右开。"
                         "峰值取各声道最大值，RMS 按全部声道和区间内所有样本计算。")
    for kind in TRACKS:
        rows = plan.get(kind, [])
        tv.require(isinstance(rows, list), f"{kind} 需要列表")
        result[kind] = []
        previous = 0
        for i, row in enumerate(rows):
            label = f"{kind}[{i}]"
            tv.described(row, "intent text" if kind == "speech" else "intent", label)
            span = row.get("range")
            tv.require(isinstance(span, list) and len(span) == 2 and
                       all(type(n) is int for n in span) and 0 <= span[0] < span[1] <= frames,
                       f"{label} 请用成片整数帧号，区间不可为空或越界")
            a, b = span
            tv.require(a >= previous, f"{label} 同类区间需按时间顺序排列且不能重叠")
            previous = b
            cue = dict(range=[a, b], seconds=[round(n / tv.FPS, 6) for n in span],
                       intent=row["intent"], shots=source_ranges(shots, a, b))
            if kind == "speech":
                cue["text"] = row["text"]
            result[kind].append(cue)
    tv.require(any(result[k] for k in TRACKS), "请至少安排一段 speech、gaze 或 turn")
    if result["speech"] or "dialogue" in plan:
        tv.described(plan, "dialogue", "表演计划")
        path = tv.asset(root, plan["dialogue"])
        audio = measure(path, frames, result["speech"])
        result["dialogue"] = dict(file=plan["dialogue"], **audio)
    return result


def status_for_board(root, board):
    """Expose stale timing or audio evidence without blocking shots that have no acting."""
    try:
        plan = tv.asset(root, "drafts/acting.json")
        if not plan.is_file():
            return dict(status="no_plan", note="无人物表演可在任务中注明不适用。")
        current = audit(root, board, tv.READ(plan))
        report = tv.asset(root, "results/acting.json")
        if not report.is_file():
            return dict(status="unrecorded", note="已排表演，尚未保存核对结果。")
        previous = tv.READ(report)
        tv.require(isinstance(previous, dict), "表演核对结果需要 JSON 对象")
        changed = [k for k in ("board_hash", "acting_hash", "dialogue", *TRACKS)
                   if current.get(k) != previous.get(k)]
        if changed:
            return dict(status="stale", changed=changed, note="重新核对干声、停顿和动作后更新记录。")
        return dict(status="current", cues={k: len(current[k]) for k in TRACKS},
                    note="仅核对数据，表演与口型另行看听。")
    except (OSError, LookupError, TypeError, ValueError, EOFError, wave.Error) as error:
        return dict(status="invalid", reason=str(error))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("--board", default="drafts/board.json", help="任务内的分镜文件")
    args = parser.parse_args()
    root = tv.project(args.task)
    board = tv.READ(tv.asset(root, args.board))
    plan = tv.READ(tv.asset(root, "drafts/acting.json"))
    return dict(task=args.task, board=args.board, **audit(root, board, plan))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        tv.tasks.emit(main())
    except (OSError, LookupError, TypeError, ValueError, EOFError, wave.Error) as error:
        sys.exit(f"TV acting: {error}")
