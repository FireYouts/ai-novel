# 原神 Funk 双版本 · 历史入口

A 版 Shotcut MCP 和 B 版 DIRECT-Claw 现适用于《原神》《绝区零》等任意游戏。新建和续做见[游戏 Funk 双版本指南](游戏Funk双版本.md)。已有原神任务保留原场景 ID 和版本快照。

[早期预剪对照](../任务/genshin-direct-claw/t-20261216-172001-7427b0ce/exports/v001/AB-同步对照.mp4)的 A 版仅使用本地预剪，[原记录](../任务/genshin-motionui/t-20261216-171928-8c1d27ce/drafts/v001/制作记录.md)说明授权状态与交接单。

## 历史任务 · MotionUI 和 Premiere Pro

仅供原 genshin-motionui 任务按快照续查。历史命令用 `$tool = 'tools/genshin_motionui.py'`。A 版新任务走 Shotcut。

按[厂商接入指南](https://www.motionui.net/guides/gpt-6-3-astra-premiere-pro)准备 Premiere Pro 26.0+、MotionUI Pro 与 Codex。由 MotionUI 应用 Premiere 页安装插件、连接 Codex，重启 Premiere 并保持 Window → UXP Plugins → MotionUI 面板打开。实际功能见[工具表](https://www.motionui.net/help/premiere-pro-mcp)。先确认工具可读正确工程，使用任务专用副本。执行剪辑时使用插件提供的真实工具；项目命令负责交接与验收。

```powershell
py -3 $tool handoff $id
# 用 MotionUI 按草稿交接单试剪，必要时修改未锁镜表、重新交接
py -3 $tool check $id
py -3 $tool handoff $id
```

交接单包含阶段、锁表或草稿签名、目标序列名、主轨、音频与独立标记。通过 Codex 读取并转换为当前插件工具参数。核对每镜画面、速度、出入点和前后邻镜。草稿与定稿相同可沿用选定序列，命名以正式单为准。叠加层单独记录，禁止遮挡关键表演。

### Premiere 回读

保存项目副本于任务内。将独立读取的实际序列归一化为本版 readback.json，引用原始回读记录。全部路径使用仓库根相对路径和正斜线，时间相对序列起点。主画面按 V1 排序，源与输出均从零计、含入点不含出点。source_fps 用素材实际帧率，speed 用倍数，rect 为源画布像素。音乐入点用 48 kHz 样本。独立复查有无额外可听轨或覆盖层。下例仅说明字段。

```json
{
  "project":"任务/genshin-motionui/任务ID/drafts/v001/剪辑.prproj",
  "sequence":"本版实际序列名",
  "width":1920,"height":1080,"fps":60,
  "clips":[{"path":"素材/动画.mp4","source_fps":30,"source_in":120,"source_out":155,
            "start":0,"end":70,"rect":[0,0,1920,1080],"speed":1}],
  "audio":{"path":"素材/配乐.wav","start":0,"end":70,"in_sample_48000":384000}
}
```

```powershell
$base = "任务/genshin-motionui/$id"
py -3 $tool reconcile $id --readback "$base/drafts/v001/readback.json"
# 由 Premiere 输出对应版本的 MP4，检查帧采样、尺寸、原速与 AAC
py -3 $tool accept $id --movie "$base/exports/v001/master.mp4"
py -3 $tool review $id --master --external --focus
```

accept 再查回读、工程散列及锁表，调用外部母版检测。比对通过仅表示提供的字段一致，仍需回看实际成片。普通 render 仅用于本地对照，不可代交 Premiere 母版。
