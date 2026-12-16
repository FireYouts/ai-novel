# 日式 AI 动画制作 · 现代日系 TV 动画赛璐璐

对 Codex 说「用日式 TV 动画工作流拍一位女站务员归还失物，先做一镜」「用这篇小说做 30 秒现代日系赛璐璐动画」「继续上次 jp-tv-anime，S02 票夹消失得太早，只重做这一镜」即可。明确调用用 `$jp-tv-anime`。本场景有自己的[清单](../scenarios/jp-tv-anime/workflow.json)、[制片技能](../.agents/skills/jp-tv-anime/SKILL.md)和工程。无需先建小说、游戏短片或通用分镜任务。

| 原创近景基准 | S01 首帧 |
| --- | --- |
| ![近景](../.agents/skills/jp-tv-anime/assets/look.png) | ![站台中景](../.agents/skills/jp-tv-anime/assets/S01.png) |
| S02 首帧 | S02 尾帧 |
| ![持蓝票夹](../.agents/skills/jp-tv-anime/assets/S02.png) | ![右手已空](../.agents/skills/jp-tv-anime/assets/S02-end.png) |

[作者样帧提炼与色指定](../.agents/skills/jp-tv-anime/references/look.md) · [作画、声音与返修](../.agents/skills/jp-tv-anime/references/cel-direction.md) · [原画生成提示词](../.agents/skills/jp-tv-anime/references/image-prompts.md) · [日本作者六次制作记录研究](日本作者H3动画制作研究.md)

## 本机和职责

Codex 负责理解剧本、演出、提示、文件管理与声画审查。适合用 GPT‑6.3 Astra 会话。实际看听需要会话能访问视频及声音，或在本机解码后逐段复看、实听。Python 不会替你选择会话模型、上传视频、自行评价美术或编造审批。示例原画用内置 imagegen 绘制，今后可用作者原画、本地或获准的生图工具。H3 负责本机实际视频推理。FFmpeg 负责解码、裁切、音轨处理和封装。

| 组件 | 本机配置 |
|---|---|
| 显卡与内存 | RTX 4070 Ti SUPER 16 GiB，系统内存约 64 GiB。一个子进程跑一镜，与其他生成任务错开。 |
| 控制端 | 项目根目录，Python 3.12，Pillow，PATH 中的 ffmpeg、ffprobe、libx264、AAC |
| 推理端 | `E:\ComfyUI-aki-v1\ComfyUI-aki-v1.7\ComfyUI`，同级 `python\python.exe`。可在当前会话设 `TV_ANIME_COMFY_DIR`、`TV_ANIME_COMFY_PYTHON`。 |
| 图与声音 | H3 FL2VA W4A8 ConvRot，视频 VAE INT8、音频 VAE FP32。ClipProj 流式 Qwen3-VL 4B INT4 和 v3.1 投影，Turbo ckpt500、6 步，精确文件名见 doctor。 |
| 运行方式 | 本机子进程调用 ComfyUI 原生节点、ComfyUI-ClipProj 与 ComfyUI-MiniMax-H3-Turbo。只加载所需扩展，不连接网页队列，不启动服务器，不改全局设置。开启 Triton，给临时计算和桌面预留 4.5 GiB。 |
| 输入边界 | 六类参考可查阅多张，视频节点只喂首帧或首尾两张。没有接入 Ref2VA、外部声驱动或 LoRA 训练。现成录音或 IndexTTS 等另制的声音可以在后期回贴。 |

```powershell
py -3 tools/tv_anime.py doctor
py -3 tools/tv_anime.py doctor --nodes
py -3 tools/tv_anime.py example
```

依次检查文件头和编码工具、由本机推理端校验两种图和 Triton 后端、打印《站台失物》两条完整提示。三条命令都不做采样。模型文件只检查签名与长度，未逐字节校验。换电脑或节点有变时重跑。缺项按错误修复，不会自动安装、下载或切到云端。执行 `shoot` 前用 `nvidia-smi` 看并行进程和即时占用。冷读模型、编译 Triton 和采样可能持续数分钟。

**本机试拍建议。** 第一次验证手物交接、双端姿态或转身时，先将任务板的 canvas 改为 `[512,288]`，当前 PowerShell 会话运行 `$env:TV_ANIME_RESERVE_GIB='6.5'` 再试拍。预留提高会让更多权重留在系统内存，速度取决于当时负载。回到常规画幅时用 `Remove-Item Env:TV_ANIME_RESERVE_GIB -ErrorAction SilentlyContinue` 恢复默认 4.5 GiB。保留高分辨率原画，改画幅后必须重新生成和选片，草样只查动作。遇显存不足先核对加速后端、是否多任务争用、桌面可用量。等待时看子进程采样进度，避免重复提交。[实测耗时与失败镜头](../任务/jp-tv-anime/t-20261216-181615-de91738e/results/验证记录.md)可供复核。

## 新片与可复跑的双镜练习

项目根 PowerShell 中运行。新片用自己的片名，准备 `drafts/board.json` 和 `inputs`，按下面的字段写入。只有明确要用随附的双镜练习时执行 `sample`。

```powershell
$new = py -3 tools/novel_tasks.py new --scene jp-tv-anime --title '站台失物 · 双镜练习' --goal '先试 S01，再按结果处理同轴接镜' | ConvertFrom-Json
$id = $new.id
py -3 tools/tv_anime.py sample $id
py -3 tools/tv_anime.py check $id
```

任务根是 `任务/jp-tv-anime/<ID>/`。把故事、来源、范围、对白和当次限制写进 brief.md，剧本和演出依据写入 `results/direction.md`。练习保留未勾选的原画检查项。先将原画与人物和构图基准并排看，再在本任务板中写 `key_review` 并将 `keys_ok` 设为 true。例如 S01 可记录人物居左、看向画左、右手在腰前持票夹、斜带向右上、发束与蓝眼符合近景。S02 随实际 S01 选段再审。只做分镜时可以没有图。

| 板字段 | 规则 |
|---|---|
| `schema/style/look` | 见[双镜工作表](../.agents/skills/jp-tv-anime/assets/station.json)。固定流程和风格名，model、line、palette、shadow、light 写本片具体基准。 |
| `canvas/pilot/edit_frames` | H3 工作画布宽高为 32 的倍数，练习 1024×576。指定最易失败的一镜和整片剪辑总帧数。 |
| `shots` | 按放映顺序。每镜唯一 id 如 S01，写 purpose、layout、start、action、end。上镜 end 与下镜 start 共用同一句交接说明。跳时写完整转场事件。 |
| `refs` | 每镜按需选 identity、space、layout、action、state、continuity。各项 use 说明约束，file 可选，路径相对任务根。 |
| `first/last` | 首帧必填，尾帧可省略。单张 RGB PNG，至少画布尺寸，宽高比例只容忍 1 像素取整差。画面不带字幕和色卡。 |
| `frames/use/seed` | 24 fps，按本机节点建议取 124、141、158…362，间隔 17 帧。use 从零起，含入点、不含出点，例如 [4,124] 只取 120 帧。seed 记录每次尝试。 |
| `description/soundscape/lines` | 英文单镜正文显式包含 2D cel shading 或 2D 与 cel colors。声音另填。每句写说话者、`<d>[Chinese] 等一下！</d>` 等原文及对应 lines 的 speaker、text、源帧区间 frames。无对白用空列表。命令自动生成对齐行和三字段。配乐留在后期。 |

## 从试拍到交接

```powershell
py -3 tools/tv_anime.py prepare $id S01
py -3 tools/tv_anime.py shoot $id S01
py -3 tools/tv_anime.py inspect $id S01 v001
py -3 tools/tv_anime.py inspect $id S01 v001 --focus 35 51
```

`inspect` 在 revisions/inspect 内保存按行排列的图、源帧号与秒数索引、整段 WAV。默认抽看 16 帧，加 --focus 导出左闭右开区间内的每帧，最长 24 帧。整片可用 `inspect $id film v001`。截图只供定位疑点，仍需回放原片并听声音。

`prepare` 输出实际送入的文字和可追溯的图像摘要。先检查文字和图之间有没有矛盾。每次 `shoot` 新建 `results/S01/v001/` 等版本目录。检查 input.json、实际渲染图 render.json、take.mp4 和 media.json。失败版本保留，重试用新号。原速实看实听后填写该版 review.json。以下命令中版本均以实际输出为准。

- 每项 checks 写观察内容。单镜覆盖造型、线影、表演、接触、空间、对白与环境声音；没有接触或对白也要说清依据。整片复查接点、色彩、节奏、对白、混音、静音和单听。
- evidence 是数组，每条记录 `frame`（从 0 起的实看帧号）、`seen` 和 `heard`，聚焦动作、声音与跨镜风险。实看实听后才将 watched、listened 设为 true。verdict 取 pass 或 repair。修订写 repair 和 revisions 下的前后对照。保留原始 sha256。
- `select` 核准这次取用的版本，其余镜只有在试拍通过后才可采样。只改剪辑范围可调整 use 与 edit_frames 后重选，无需重跑推理。选段变化时重看新边界。上游设定、源图、生成文字或种子变化将使相应选用失效。换图另存文件，改板前在 revisions 留副本。续做时读任务快照和这些版本文件。

```powershell
py -3 tools/tv_anime.py select $id S01 v001
py -3 tools/tv_anime.py prepare $id S02
py -3 tools/tv_anime.py shoot $id S02
# 复核 S02 并填写它自己的审片意见
py -3 tools/tv_anime.py select $id S02 v001
py -3 tools/tv_anime.py cut $id
# 完整复核 exports/v001/film.mp4，填写同目录 review.json
py -3 tools/tv_anime.py verify $id v001
```

默认按选段保留原声，转成 48 kHz 双声道。可在板顶层加 `"mix": {"mode":"bed","file":"inputs/bgm.wav","source":"原创配乐","gain_db":-16}`。文件从成片零点对齐并覆盖全长。bed 叠加底声，replace 用完整混音替换原声。重做对白要检查是否混有旧人声，回贴不能改变已经生成的嘴型。

剪辑输出新版本 `exports/vNNN/`。verify 检查剪辑依据、复验音视频流并完整解码，通过后写 delivery.json。最终交付带声 MP4、审片和复盘记录。登记每步使用 `py -3 tools/novel_tasks.py step $id --id board --status completed --output drafts/board.json` 等，按流程换成实际成果，最后运行 `py -3 tools/novel_tasks.py validate $id`。技术通过不能替代导演判断。只试拍时到 pilot 为止，明确告知未做阶段。
