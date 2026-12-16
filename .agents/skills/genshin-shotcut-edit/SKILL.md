---
name: genshin-shotcut-edit
description: 原神 Funk A 版或 Shotcut 精剪。用 Codex、Shotcut MCP 和 MLT 实际组接、回读、渲染可重开的工程。用于新剪和本场景返修。
---

# 原神 Funk · A 版

读[场景](../../../scenarios/genshin-shotcut/workflow.json)、[双版本指南](../../../docs/原神Funk双版本.md)和[声画复核指南](../../../docs/Funk短片V2声画复核.md)。使用 tools/genshin_shotcut.py。仅讨论直接答。保留旧任务快照，MotionUI 旧任务跨引擎改剪时新建 A 版并引用旧片源。

1. 按作者要求选定音乐和授权画面。用 analyze 取得 Beat This! 原曲拍点、小节重拍和 PySceneDetect 候选。实听完整乐句，实看原片，区分音乐起音、节拍、动作峰值和剪切。工具缺失时可以实听实看并说明未运行的分析。未经同意不外传素材。
2. 按角色造型、元素光、字幕及界面逐段填写 approved。保留原皮、二维和自然演出。按源帧填 edit.json，人物不插帧，不变速。首尾含源帧，画框等比。配乐用独立 A1。片中有音乐拼接或非整帧入点时使用 48 kHz 完整混音。已登记的音源和片源跨版本只读引用。
3. 先检查本机 Shotcut MCP 服务和 Melt。用 pilot 建立真实 .mlt 工程并听看有声预览，必要时比较两个草稿。使用不同签名独立保存，遵守 GUI 与 MCP 错开保存的约束。输入输出时间线均以工程帧计，MLT 的 out 包含尾帧。24/30 fps 转 60 fps 后在切点前后复看实际取样。对照原片检查遮挡、反应和动作方向。
4. 选定后 check 锁表，inspect 回读，export 由 Shotcut MCP 渲染并验证，review --master --external --focus 做声画复核。交付工程、来源、回读和导出凭证，记录实际检查范围。锁后返修用 revise。核心服务不可用时登记等待，禁止以其他渲染冒充。按作者要求决定是否另做封面和标题，不自动发布。
