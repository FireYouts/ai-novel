# 逐镜关键帧交付记录 ·《特别行动组禁止说实话》EP001

任务：`t-20261202-005447-eeac8550`。工作流：`storyboard-keyframes`。关联作品：`短篇/特别行动组禁止说实话`。

## 交付范围

- SHOT-001—SHOT-025，共 25 张选用 PNG。
- 规格：1672 × 941，16:9 横屏。
- 选用原图：[`assets/keyframes/`](assets/keyframes/)。
- 候选回退：`assets/keyframes/candidates/SHOT-xxx/v001.png`。
- 逐镜来源、参考职责和尝试版本：[keyframe-generation.json](keyframe-generation.json)。
- 最终缩略总览：[keyframes-contact-sheet.jpg](keyframes-contact-sheet.jpg)。
- 机器报告：[keyframe-validation.json](keyframe-validation.json)。
- 人工验收：[keyframe-review.md](keyframe-review.md)。

## 来源

- 上游分镜任务：`t-20261201-140105-4d259918`。
- 上游视觉素材任务：`t-20261201-171943-4b74ae1b`。
- 本任务保存只读来源副本：`inputs/source/shot-list.json`、`storyboard-production-brief.md`、`asset-manifest.md`、`legacy-keyframe-prompts.md`。

## 下游使用

动画、视频或逐镜修订必须按镜号引用 `assets/keyframes/SHOT-xxx.png`。缩略总览只用于浏览，不作为生产原图。需要替换镜头时，先把当前选用图转存到对应候选目录，新增 attempt 并重新运行机器校验和人工快扫。

## 结论

关键帧制作包可独立打开和按镜号使用。比例母图仍在上游视觉素材任务中待复核，但不影响本任务的 25 镜关键帧交付。
