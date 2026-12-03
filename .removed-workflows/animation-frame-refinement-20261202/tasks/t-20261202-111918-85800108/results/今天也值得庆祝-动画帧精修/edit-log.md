# 《今天也值得庆祝》精修记录

## 工具与保存策略

- 图像工具：内置 ImageGen，`precise-object-edit`。
- 编辑底图：每次均使用上游正式 `SHOT-008.png`，未从失败候选继续传播。
- 原图：保持只读、未覆盖。
- 候选：`assets/candidates/SHOT-008/`。
- 选用包：`assets/selected/SHOT-001.png`—`SHOT-013.png`；其中只有 SHOT-008 为实际精修版，其余 12 张为上游正式原图的可追溯副本。

## SHOT-008 尝试

### v001 — 未采用

- 输出：`assets/candidates/SHOT-008/v001.png`
- 目标：统一视线、腕部、指尖与远景终端的动作线，并轻提终端外沿对比。
- 结果：目标关系更清楚，但艾尔妲闭眼，违反脸部与表演保护项。
- 状态：rejected。

### v002 — 选用

- 输出：`assets/candidates/SHOT-008/v002.png`
- 目标：锁死脸部与睁眼状态，只微调右腕/指尖方向，并轻提反扣终端的外沿和金色角件对比。
- 结果：目标观看尺寸下动作线更清楚；100% 比例下未发现脸部、身份、服装、站位、场景或连续性道具漂移。
- 状态：selected，并复制为 `assets/selected/SHOT-008.png`。

## 最终提示词

```text
Use case: precise-object-edit. Asset type: animation-frame refinement pilot for SHOT-008, candidate v002. Image 1 is the sole edit target; Images 2–5 are design anchors only. CRITICAL FACE LOCK: keep 艾尔妲's entire head, face, expression, BOTH EYES OPEN, gold-blue heterochromia, gaze, hair and horns exactly as in Image 1; do not redraw or alter a single facial feature. Change only two tiny regions: (1) rotate only her extended right wrist and fingertips a few degrees down-right so the fingertips form a clean diagonal toward the face-down work terminal on the distant living-room low table; keep the elbow, upper arm, arm length and midair stopping point unchanged, with no contact; (2) lift only the terminal's outer rim and gold corner-piece contrast by about 10%, keeping it face-down, unlit, fixed in place and secondary. Preserve all other pixels in intent: exact three characters and positions, costumes, left hand and wet greens, crossed-arm refusal, soup stirring, vegetables, pot steam, sink, ribbon, flowers, cup, furniture, camera, crop, perspective, dusk palette and cel-shaded style. Do not alter any face or eye, move any person/object, add or remove limbs/props, add glow/effects/blur/speed lines/text/logo/watermark, or change any other highlight.
```

## 未传播项

- SHOT-001—007、009—013：不适用批量像素编辑。逐镜诊断认为其建立、人物介绍、动作插入、对话停顿或结尾定格功能成立；统一重绘会增加身份、姿态和连续性漂移，收益不足。
