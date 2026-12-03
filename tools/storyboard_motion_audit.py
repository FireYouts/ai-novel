#!/usr/bin/env python3
"""Audit whether a shot list has enough editorial and performance density.

The audit is profile-driven.  A shot list without ``spec.animation_pacing``
receives advisory warnings only; animation projects should declare explicit
targets so a sparse but otherwise valid storyboard cannot silently pass.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from pathlib import Path
from typing import Any


SUBTLE_CAMERA_RE = re.compile(r"固定|缓慢|轻微|小幅|拉焦")


def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取 {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("镜头表根节点必须是 JSON 对象")
    return data


def percentile(values: list[float], ratio: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, math.ceil(len(ordered) * ratio) - 1)
    return ordered[index]


def number(value: Any, fallback: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shot_list", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--profile")
    parser.add_argument("--target-shots-per-minute", type=float)
    parser.add_argument("--max-average-shot-seconds", type=float)
    parser.add_argument("--max-hold-seconds", type=float)
    parser.add_argument("--max-dialogue-lines-per-shot", type=int)
    args = parser.parse_args()

    try:
        data = read_json(args.shot_list)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    spec = data.get("spec") if isinstance(data.get("spec"), dict) else {}
    declared = spec.get("animation_pacing") if isinstance(spec.get("animation_pacing"), dict) else {}
    profile = args.profile or declared.get("profile")
    targets = {
        "shots_per_minute": args.target_shots_per_minute or number(declared.get("target_shots_per_minute")),
        "average_shot_seconds": args.max_average_shot_seconds or number(declared.get("max_average_shot_seconds")),
        "hold_seconds": args.max_hold_seconds or number(declared.get("max_hold_seconds")),
        "dialogue_lines_per_shot": (
            args.max_dialogue_lines_per_shot
            if args.max_dialogue_lines_per_shot is not None
            else declared.get("max_dialogue_lines_per_shot")
        ),
    }
    allow_long = set(declared.get("allow_long_shots") or [])
    allow_multi = set(declared.get("allow_multi_dialogue_shots") or [])
    require_edit_role = bool(declared.get("require_edit_role", False))

    errors: list[str] = []
    warnings: list[str] = []
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shot-list.json 缺少非空 shots 数组")
        shots = []

    durations: list[float] = []
    long_shots: list[str] = []
    multi_dialogue: list[str] = []
    missing_roles: list[str] = []
    subtle_shots: list[str] = []
    ids: set[str] = set()
    max_hold = targets["hold_seconds"]
    max_lines = targets["dialogue_lines_per_shot"]

    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            errors.append(f"第 {index + 1} 个镜头不是对象")
            continue
        shot_id = shot.get("id")
        if not isinstance(shot_id, str) or not shot_id:
            errors.append(f"第 {index + 1} 个镜头缺少 id")
            continue
        if shot_id in ids:
            errors.append(f"镜号重复：{shot_id}")
        ids.add(shot_id)
        duration = number(shot.get("duration_seconds"))
        if duration is None or duration <= 0:
            errors.append(f"{shot_id} 时长无效")
            continue
        durations.append(duration)
        if max_hold is not None and duration > max_hold and shot_id not in allow_long:
            long_shots.append(shot_id)
        dialogue = shot.get("dialogue")
        line_count = len(dialogue) if isinstance(dialogue, list) else 0
        if isinstance(max_lines, int) and line_count > max_lines and shot_id not in allow_multi:
            multi_dialogue.append(shot_id)
        if require_edit_role and not str(shot.get("edit_role") or "").strip():
            missing_roles.append(shot_id)
        if SUBTLE_CAMERA_RE.search(str(shot.get("camera") or "")):
            subtle_shots.append(shot_id)

    total = sum(durations)
    shot_count = len(durations)
    average = total / shot_count if shot_count else 0
    shots_per_minute = shot_count / (total / 60) if total else 0

    if not profile:
        warnings.append("未声明 animation_pacing.profile；本次只给建议，不执行动画密度硬门")
    if targets["shots_per_minute"] is not None and shots_per_minute < targets["shots_per_minute"]:
        errors.append(
            f"有效画面密度 {shots_per_minute:.2f} 镜/分钟，低于目标 {targets['shots_per_minute']:.2f}"
        )
    if targets["average_shot_seconds"] is not None and average > targets["average_shot_seconds"]:
        errors.append(
            f"平均镜长 {average:.2f} 秒，超过目标 {targets['average_shot_seconds']:.2f} 秒"
        )
    if long_shots:
        errors.append("超过单画面停留上限的镜头：" + "、".join(long_shots))
    if multi_dialogue:
        errors.append("单镜对白轮次过多的镜头：" + "、".join(multi_dialogue))
    if missing_roles:
        errors.append("缺少 edit_role 的镜头：" + "、".join(missing_roles))
    density_missed = (
        targets["shots_per_minute"] is not None
        and shots_per_minute < targets["shots_per_minute"]
    )
    average_missed = (
        targets["average_shot_seconds"] is not None
        and average > targets["average_shot_seconds"]
    )
    if shot_count and len(subtle_shots) / shot_count > 0.8 and (density_missed or average_missed):
        warnings.append("长镜头中超过 80% 依赖固定或弱运镜；应先增加切镜和表演姿态，而不是只添加镜头运动")

    report = {
        "schema_version": 1,
        "shot_list": str(args.shot_list.resolve()),
        "profile": profile,
        "targets": targets,
        "metrics": {
            "shot_count": shot_count,
            "total_seconds": round(total, 3),
            "shots_per_minute": round(shots_per_minute, 3),
            "average_shot_seconds": round(average, 3),
            "median_shot_seconds": statistics.median(durations) if durations else None,
            "p90_shot_seconds": percentile(durations, 0.9),
            "max_shot_seconds": max(durations) if durations else None,
            "subtle_camera_shots": len(subtle_shots),
            "multi_dialogue_shots": len(multi_dialogue),
        },
        "long_shots": long_shots,
        "multi_dialogue_shots": multi_dialogue,
        "missing_edit_roles": missing_roles,
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
    }
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
