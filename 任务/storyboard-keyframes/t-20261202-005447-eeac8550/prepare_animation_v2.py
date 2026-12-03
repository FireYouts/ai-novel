#!/usr/bin/env python3
"""Prepare the 69-shot keyframe revision while preserving the 25-shot delivery."""

from __future__ import annotations

import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parents[2]
STORYBOARD = WORKSPACE / "任务" / "storyboard" / "t-20261201-140105-4d259918"
SHOT_SOURCE = STORYBOARD / "results" / "特别行动组禁止说实话-AI分镜" / "shot-list.json"
INPUT = ROOT / "inputs" / "source" / "shot-list.json"
V1 = ROOT / "results" / "特别行动组禁止说实话-分镜关键帧"
V2 = V1 / "v2-animation"
OLD_LOG = V1 / "keyframe-generation.json"
OLD_IMAGES = V1 / "assets" / "keyframes"


shot_list = json.loads(SHOT_SOURCE.read_text(encoding="utf-8"))
old_log = json.loads(OLD_LOG.read_text(encoding="utf-8"))
old_shots = {shot["id"]: shot for shot in old_log["shots"]}

registry = {}
for shot in old_log["shots"]:
    for ref in shot.get("references", []):
        ref_id = ref.get("id")
        if not ref_id or ref_id.startswith("SHOT-"):
            continue
        registry.setdefault(ref_id, ref)

archive = ROOT / "inputs" / "source" / "v1-25-shots"
archive.mkdir(parents=True, exist_ok=True)
if INPUT.is_file() and not (archive / "shot-list.json").exists():
    shutil.copy2(INPUT, archive / "shot-list.json")
shutil.copy2(SHOT_SOURCE, INPUT)

(V2 / "assets" / "keyframes" / "candidates").mkdir(parents=True, exist_ok=True)
generation = {
    "schema_version": 2,
    "revision": "animation-density-v2-2026-12-02",
    "source_shot_list": "../../../inputs/source/shot-list.json",
    "spec": {
        "aspect_ratio": "16:9",
        "image_tool": "built-in ImageGen",
        "text_strategy": "画面内正式文字后期叠加",
        "target_shots": len(shot_list["shots"]),
        "legacy_candidates": 25,
        "new_frames_required_before_reuse_review": 44,
    },
    "shots": [],
}

reuse_rows = []
for shot in shot_list["shots"]:
    shot_id = shot["id"]
    references = []
    for ref_id in shot.get("references", []):
        if ref_id not in registry:
            raise SystemExit(f"missing reference registry entry: {ref_id} for {shot_id}")
        references.append(dict(registry[ref_id]))
    record = {
        "id": shot_id,
        "edit_role": shot.get("edit_role"),
        "source_image_prompt": shot["image_prompt"],
        "references": references,
        "binding_strategy": "staged" if len(references) > 5 else "single_pass",
        "attempts": [],
        "selected_file": None,
        "status": "pending",
    }
    legacy = shot.get("legacy_anchor")
    if legacy:
        source_image = OLD_IMAGES / f"{legacy}.png"
        candidate_dir = V2 / "assets" / "keyframes" / "candidates" / shot_id
        candidate_dir.mkdir(parents=True, exist_ok=True)
        candidate = candidate_dir / f"legacy-{legacy}.png"
        shutil.copy2(source_image, candidate)
        old = old_shots[legacy]
        record["attempts"].append({
            "version": "legacy-v1",
            "mode": "reuse_candidate",
            "actual_prompt": old["source_image_prompt"],
            "reference_ids": [ref["id"] for ref in old.get("references", []) if not ref["id"].startswith("SHOT-")],
            "output": str(candidate.relative_to(V2)).replace("\\", "/"),
            "status": "candidate",
            "reason": f"由旧版 {legacy} 导入；仅作为连续性与构图候选，需按 {shot_id} 新提示词复核后才能选用",
        })
        record["status"] = "reuse_candidate"
        reuse_rows.append((shot_id, legacy, shot["beat"]))
    generation["shots"].append(record)

(V2 / "keyframe-generation.json").write_text(
    json.dumps(generation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
(V2 / "production-brief.md").write_text(
    """# 逐镜关键帧制作简报 ·《特别行动组禁止说实话》EP001 v2 动画版

| 项 | 定案 |
| --- | --- |
| 修订原因 | 旧版 180 秒仅 25 个有效画面，平均 7.2 秒，形成二游/PPT式停留 |
| 来源镜头表 | `inputs/source/shot-list.json`；上游分镜动画密度 v2 |
| 范围 | SHOT-001—SHOT-069，共 69 镜；剧情、台词和总时长不变 |
| 节奏目标 | 23 镜/分钟；平均 2.61 秒；最长 4 秒；一镜最多一个对白轮次 |
| 表演覆盖 | 建立、对白、反应、插入、动作预备/接触/结果、笑点定格 |
| 画幅与尺寸 | 16:9 横屏；正式选用图仍统一为 1672 × 941 PNG |
| 资产来源 | 原视觉素材任务人物、场景、道具选用版，版本不变 |
| 旧图策略 | 25 张旧选用图完整保留；复制为 v2 候选，不自动宣称符合新镜头 |
| 新图需求 | 先补 44 个无旧图镜头，再逐一复核 25 个复用候选，必要时定向返修 |
| 输出位置 | `results/特别行动组禁止说实话-分镜关键帧/v2-animation/` |

## 停止条件

69 镜全部具有可读选用版，机器覆盖校验通过，连续性硬项通过，并完成时间顺序的动画节奏与表演姿态验收后，才能重新交付。
""",
    encoding="utf-8",
)

table = [
    "# 旧版关键帧复用候选复核",
    "",
    "旧版25张图只导入为候选，不自动成为v2选用图。需要检查新镜头的景别、单一叙事拍、表情和动作阶段。",
    "",
    "| v2镜号 | 旧镜号 | 新镜头用途 | 状态 |",
    "| --- | --- | --- | --- |",
]
table.extend(f"| {new} | {old} | {beat} | 待复核 |" for new, old, beat in reuse_rows)
(V2 / "legacy-reuse-review.md").write_text("\n".join(table) + "\n", encoding="utf-8")

print(f"PREPARED {V2} shots={len(generation['shots'])} reuse_candidates={len(reuse_rows)} new={len(generation['shots'])-len(reuse_rows)}")
