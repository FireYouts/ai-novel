# 日式 AI 动画制作 V3.18 · 现代日系 TV 动画赛璐璐

V3.18 新任务需要设计分镜时由 Codex 依[导演系统](日式TV动画导演系统.md)逐组查证规则并排镜，再从[导演分镜与场景定色](日式TV动画导演分镜.md)入手。剧本入口先排场次和省略，再逐镜定观众看点、声音、动静与切点，随文字分镜导出导演分镜表。已有分镜直接登记原件，技术转录时补表。接着读[自然演出与动作连续性](日式TV动画自然演出.md)，执行逐镜选型、分类试拍、姿势与实投时点绑定、原速复审和试剪隔离。预演与摄影可用[定长骨架和分层工具](日式TV动画预演与分层.md)。旧任务按绑定快照执行。

可以说「这是小说和漫剧剧本，用日式 TV 动画流程做分镜，一直做到成片」「按这份分镜和选好的素材继续做动画」「继续上次 jp-tv-anime，S02 票夹消失得太早，只重做这一镜」。明确调用用 `$jp-tv-anime`。本场景有自己的[清单](../scenarios/jp-tv-anime/workflow.json)、[制片技能](../.agents/skills/jp-tv-anime/SKILL.md)和工程。

新片按[从剧本到成片](日式TV动画从故事到成片.md)执行。第 0 步 `intake` 建档并保留原稿。随后进入 `storyboard`。已有作者分镜或原画时优先接用。只有小说和漫剧剧本时，Codex 直接[设计并复核 AI 文字分镜](../.agents/skills/jp-tv-anime/references/ai-storyboard.md)，不改写小说或剧本。作者无需补交分镜、整理 JSON 或另行确认。只要求分镜时交稿即停。

第 1 步 `assets` 按分镜制作[人物正侧背三视图、关键场景、道具及其他素材](../.agents/skills/jp-tv-anime/references/asset-poses.md)，复核已有图后可以沿用。只要求第一步就交付原图、选用记录和审阅页。继续制片时，由 Codex 将选定分镜接入技术工作板，接续配音试演、动态预演、关键姿势原画、试拍和正式制作。保留镜号对照、镜序、机位、动作和台词。若需改动作者定稿，先说明冲突及受影响镜头，未经授权保留原决定。

| S01 寻声转头 | S02 低头确认 |
|---|---|
| ![中景](../.agents/skills/jp-tv-anime/assets/S01-turn.png) | ![垂眼](../.agents/skills/jp-tv-anime/assets/look-down.png) |
| S03 对方抓稳 | S04 放开 |
| ![共持](../.agents/skills/jp-tv-anime/assets/S02-grip.png) | ![空手](../.agents/skills/jp-tv-anime/assets/S02-away.png) |

[逐轮导演复核](../.agents/skills/jp-tv-anime/references/director-loop.md) · [模型和档位](../.agents/skills/jp-tv-anime/references/h3-backend.md) · [普通话与混音](../.agents/skills/jp-tv-anime/references/voice.md) · [高清底片与局部补画](日式TV动画高清补画.md)

[作者样帧提炼与色指定](../.agents/skills/jp-tv-anime/references/look.md) · [作画、声音与返修](../.agents/skills/jp-tv-anime/references/cel-direction.md) · [原画生成提示词](../.agents/skills/jp-tv-anime/references/image-prompts.md) · [日本作者六次制作记录研究](日本作者H3动画制作研究.md)

## V3.8 按事件复核运动

按照[运动复核指南](日式TV动画运动复核.md)先排人体结构、支点、物体响应和机位，最难的连续动作先试拍。成片按正常速度先看事件，再定位源姿势与切点。返修中，局部改善若破坏主要表演，应退回重做。流程主版本仍为 3，原分镜、审片记录与历史任务均可沿用。

导出后可用 `py -3 tools/tv_anime_dynamics.py $id v001 --out revisions/dynamics-v001.json` 查实际剪辑的停顿、突跳与全部切点。对照旧任务用 `--baseline 旧任务ID v001`，外部曝光表与镜内切点见指南。检查结果与试拍时确定的演出要求一起复核。

## V3.6 正式镜用方案 C

新片的横屏 FL2VA 默认从模型直接生成 **1344 × 768、24 fps**，用标准采样 20 步。对照[达妮卡举指镜头实测](../任务/jp-tv-anime/t-20261217-160012-865180a2/results/实测结论.md)和 [ComfyUI 的 H3 分辨率说明](https://docs.comfy.org/tutorials/video/minimax/minimax-h3#setting-the-output-resolution)。本机 90 帧试片用时约 9 分 9 秒，整卡显存峰值 14.90 GiB，整机物理内存峰值 46.26 GiB。镜长、缓存和并发占用都会改变开销。

1. 在 `tv-cel/2` 板顶层设 `"canvas": [1344, 768]`，每个正式 FL2VA 镜头写 `"engine": {"mode":"FL2VA","sampler":"standard","steps":20}`。用 W4A8、ClipProj 4B 和视频 INT8 VAE，BasicGuider 配 `res_multistep`、`simple`，不接 Turbo LoRA 和偏移节点。模型输出是 7∶4，要求精确 16∶9 时在构图阶段预留上下各 6 像素。按原比例从 1344 × 768 取 1344 × 756，再等比缩放。核对头饰和手势没有被切掉。可在入轨前按目标尺寸制成 External 源并保存原拍次、图和帧号对应关系，或在同比例母版剪完后统一裁切。
2. 执行 `doctor --nodes` 和 `prepare`，核对 `default_canvas`、分镜画布和 `resolved_engine`。实际生成以后再查 `render.json` 的 graph，确认节点 7 的宽、高，节点 11 的步数和调度，节点 13 的采样器。若从 External 入轨，检查对应上游 H3 原片与记录。首尾、引导和裁切都要复看，尤其是闭眼、转面、指节及道具接触。失真集中在过渡帧时先检查原拍次，按风险选择重拍、授权范围内的重切或摄影表修正，再做用户选定的高清处理。
3. 旧片升级时另建任务承接原分镜、原画和已选声音。对照版优先锁住总帧数与剪辑点，逐段核对原声与拟音。用同一音轨和时钟排两版，分别检查相同时间和相同手势。原画或种子相同仍可能改变动作时机。改用其他镜头、缩短动作或保留旧版区间时，写清帧号和理由。
4. 只做预演可另开 864 × 480 草稿，显式设 `turbo` 6 或 8 步，并准备对应比例的首尾图。正式镜回到 C。遇到显存、内存或加载问题，先排查占用、缓存和算子，再按镜头实际动作拆短。不得将低分辨率草稿放大后充作 C 的原生拍次。

## 本机和职责

Codex 负责理解剧本、演出、提示、文件管理与声画审查。适合用 GPT‑6.3 Astra 会话。实际看听需要会话能访问视频及声音，或在本机解码后逐段复看、实听。Python 不会替你选择会话模型、上传视频、自行评价美术或编造审批。示例原画用内置 imagegen 绘制，今后可用作者原画、本地或获准的生图工具。H3 负责本机实际视频推理。FFmpeg 负责解码、裁切、音轨处理和封装。

| 组件 | 本机配置 |
|---|---|
| 显卡与内存 | RTX 4070 Ti SUPER 16 GiB，系统内存约 64 GiB。一个子进程跑一镜，与其他生成任务错开。 |
| 控制端 | 项目根目录，Python 3.12，Pillow，PATH 中的 ffmpeg、ffprobe、libx264、AAC |
| 推理端 | `E:\ComfyUI-aki-v1\ComfyUI-aki-v1.7\ComfyUI`，同级 `python\python.exe`。可在当前会话设 `TV_ANIME_COMFY_DIR`、`TV_ANIME_COMFY_PYTHON`。 |
| 图与声音 | H3 FL2VA W4A8 ConvRot，视频 VAE INT8、音频 VAE FP32。ClipProj 流式 Qwen3-VL 4B INT4 和 v3.1 投影，默认标准 20 步。精确文件名见 doctor。 |
| 运行方式 | 本机子进程调用 ComfyUI 原生节点与 ComfyUI-ClipProj，显式改用 Turbo 才加载加速扩展。只加载所需扩展，不连接网页队列，不启动服务器，不改全局设置。开启 Triton，给临时计算和桌面预留 4.5 GiB。 |
| 多参 | 独立的 H3 Ref2VA W6A8 和 ClipProj 4B。图、视频、声音按类分别编号。Windows 默认只读映射多参主权重，保留原进程和系统设置。 |
| 配音 | 默认[本机 VoxCPM2 原声续读](../.agents/skills/jp-tv-anime/references/voice.md#单句原声续读)，使用 FFmpeg 和角色声样对应的逐字稿。已有核准录音可直接混音，配音和 H3 错峰。 |

```powershell
py -3 tools/tv_anime.py doctor --nodes
py -3 tools/tv_anime.py doctor --mode FL2VA --sampler turbo --steps 8 --nodes
py -3 tools/tv_anime.py doctor --mode FL2VA --sampler turbo --steps 6 --nodes
py -3 tools/tv_anime.py doctor --mode Ref2VA --nodes
py -3 tools/tv_anime.py example
```

以上均不采样。只查文件用 doctor。只查多参条件支路用 doctor --ref-inputs，返回 input_nodes_ok，整图 ok 仍为 false。Ref2VA 整图验图与实拍会核对主权重 SHA-256。环境变更后重验，本机权重的[来源、恢复和显存参数](../.agents/skills/jp-tv-anime/references/h3-backend.md)单列。执行 shoot 前用 nvidia-smi 和 `Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory,FreeVirtualMemory` 查看即时资源。冷读、编译、采样和解码均可能持续数分钟，先检查原进程再决定是否重试。

**本机试拍建议。** 16 GiB 显卡配 64 GiB 内存只跑一个生成进程。标准 FL2VA 在 Windows 默认启用只读映射，见[后端说明](../.agents/skills/jp-tv-anime/references/h3-backend.md#预检和资源)。仅当显存不足且系统提交余量充足时，可在当前 PowerShell 会话试用 `$env:TV_ANIME_RESERVE_GIB='6.5'`。预留提高会让更多权重留在系统内存，速度取决于当时负载。需要还原时用 `Remove-Item Env:TV_ANIME_RESERVE_GIB -ErrorAction SilentlyContinue` 恢复默认 4.5 GiB。保留高分辨率原画，改画幅后必须重新生成和选片，草样只查动作。遇显存不足先核对加速后端、是否多任务争用、桌面可用量。等待时看子进程采样进度，避免重复提交。[实测耗时与失败镜头](../任务/jp-tv-anime/t-20261216-181615-de91738e/results/验证记录.md)可供复核。

## 新片与可复跑的四段练习

项目根 PowerShell 中运行。新片用自己的片名，先按[制作命令](日式TV动画从故事到成片.md#制作命令和原生资料)接收原稿、登记分镜、制作并验收素材。下文的 `drafts/board.json` 字段供后续技术转录使用。只有明确要用随附的四段练习时执行 `sample`。

```powershell
$new = py -3 tools/novel_tasks.py new --scene jp-tv-anime --title '站台失物 · 四段练习' --goal '先试 S01，再按结果处理同轴接镜' | ConvertFrom-Json
$id = $new.id
py -3 tools/tv_anime.py sample $id
py -3 tools/tv_anime.py check $id
```

任务根是 `任务/jp-tv-anime/<ID>/`。在 `brief.md` 记录原稿位置、采用版本、范围与限制。练习保留未勾选的原画检查项。先将原画与人物和构图基准并排看，再在本任务板中写 `key_review` 并将 `keys_ok` 设为 true。例如 S01 可记录人物居左、看向画左、右手在腰前持票夹、斜带向右上、发束与蓝眼符合近景。S02 随实际 S01 选段再审。技术转录时尚未验收的原画保留未核准状态。

| 板字段 | 规则 |
|---|---|
| `schema/style/look` | 见[四段工作表](../.agents/skills/jp-tv-anime/assets/station-v2.json)。新板用 tv-cel/2 和固定风格名，model、line、palette、shadow、light 写本片具体基准。 |
| `canvas/pilot/edit_frames` | H3 工作画布宽高为 32 的倍数。新片的横屏 FL2VA 与 V3.8 练习使用 1344 × 768。指定最易失败的一镜和整片剪辑总帧数。 |
| `shots` | 按放映顺序。每镜唯一 id 如 S01，写 purpose、layout、start、action、end。上镜 end 与下镜 start 共用同一句交接说明。跳时写完整转场事件。 |
| `refs` | 每镜按需选 identity、space、layout、action、state、continuity。各项 use 说明约束，file 可选，路径相对任务根。 |
| `first/last` | FL2VA 首帧必填，可加尾帧。单张 RGB PNG，至少画布尺寸，V2 允许高度 2 像素取整差。Ref2VA 省略两项。画面不带字幕和色卡。 |
| `frames/use/seed` | 24 fps，常用 124、141、158…362，间隔 17 帧。V2 FL2VA 也允许本地实验短窗 56、73、90、107，较短者少于官方 4 秒起点，须先试动作。use 从零起，含入点、不含出点，例如 [4,124] 只取 120 帧。seed 记录每次尝试。 |
| `description/soundscape/lines` | 英文单镜正文显式包含 2D cel shading 或 2D 与 cel colors。声音另填。每句写说话者、`<d>[Chinese] 等一下！</d>` 等原文及对应 lines 的 speaker、text、源帧区间 frames。无对白用空列表。命令自动生成对齐行和三字段。配乐留在后期。 |
| `engine` | 逐镜指定 mode。FL2VA 正式镜用 standard 20 步，草稿可选 turbo 6 或 8 步。External 直接导入源片，Ref2VA 用 standard 20 步且可叠加 guides，多参字段与六段英文见[多参考配置示例](../.agents/skills/jp-tv-anime/references/h3-backend.md)。可选的 ref_images、ref_videos、ref_audios 各自从 1 编号，必须全部写入对应标签。 |
| `dub/mix` | 顶层 dub 是后配台词表。每条有 speaker、text、整片 frames，与源片 lines 分开。剪辑前配置 mix。变更选段后重定对白与拟音点位。 |

V1 快照仍取[双镜历史板](../.agents/skills/jp-tv-anime/assets/station.json)，用 example --v1 打印。`sample` 只向空位置写入未审板和练习原画，不采样。V3.6 起按任务快照覆盖历史练习板的采样和画布，首尾图按 7∶4 居中裁切工作副本，原资产保持不变。旧快照仍取原练习尺寸和参数。练习音频可取已生成的 [D01 与许可资料](../任务/jp-tv-anime/t-20261216-190552-d3714483/inputs/audio/)，也可按声音指南另制。新项目另选角色语音。若系统终端中文编码异常，在 py -3 后加 -X utf8。

## V3.7 审片回传

剪辑完成后复核多镜时，先读一次 `py -3 tools/tv_anime_batch.py 任务ID v001`。以实际剪辑版号替换 v001，逐镜和成片都要已有 pack。查看单镜、当前上下文已有全部依据或只需一个字段时，直接看对应证据。详见[审片指南](日式TV动画审片.md)。

## V3.5 审片回传

新任务默认精简命令输出。按[审片指南](日式TV动画审片.md)提取定位摘要、停留帧索引和疑点原图。保持原画、逐帧检测、选用区间、声音和放行条件。旧快照可显式选择精简回传。参见[《风从海上来》开头同段实测](../任务/jp-tv-anime/t-20261217-120137-40c882a7/results/对照报告.md)。

## V3 按镜选择制作方法

详见[动态分镜、三维预演和直接渲染](日式TV动画混合制片.md)。V3.18 保持任务主版本 3 和分镜格式 `tv-cel/2`，旧任务沿用原快照，无需补登记新增步骤。`sample` 仍是四镜练习。新片按 `intake → storyboard → assets` 依次接稿、落实分镜和验收实图。将分镜转录到 `drafts/board.json` 后，依次完成 `acting`、`animatic` 和 `keys`。人物戏先读[配音、视线与转面作画](日式TV动画人物表演.md)，只有角色声样时先选段并听写核对，用原声续读试配，按实听确定停顿和口型，用 `py -3 tools/tv_anime_acting.py $id` 核对适用的表演段落。无表演的镜头可注明不适用。之后在根目录执行 `py -3 tools/tv_anime_animatic.py $id`。复看动态分镜，再送试拍。

下面关于正文英文、采样、步数和图像引导的要求仅适用于 H3。`External` 镜从源文件读取整段画面，直接执行 prepare、shoot、复核和 select，无需加载 H3。

## 从试拍到交接

```powershell
py -3 tools/tv_anime.py prepare $id S01
py -3 tools/tv_anime.py shoot $id S01
py -3 tools/tv_anime.py inspect $id S01 v001
py -3 tools/tv_anime.py inspect $id S01 v001 --focus 35 51
```

`inspect` 在 revisions/inspect 内保存按行排列的图、源帧号与秒数索引、整段 WAV。默认抽看 16 帧，加 --focus 导出左闭右开区间内的每帧，最长 24 帧。整片可用 `inspect $id film v001`。截图只供定位疑点，仍需回放原片并听声音。

`prepare` 输出实际送入的文字和可追溯的图像摘要。先检查文字和图之间有没有矛盾。每次 `shoot` 新建 `results/S01/v001/` 等版本目录。检查 input.json、实际渲染图 render.json、take.mp4 和 media.json。失败版本保留，重试用新号。原速实看实听后填写该版 review.json。以下命令中版本均以实际输出为准。

- 每项 checks 写观察内容。单镜覆盖造型、线影、表演、接触、空间、对白与环境声音。没有接触或对白也要说清依据。整片复查接点、色彩、节奏、对白、混音、静音和单听。
- evidence 是数组，每条记录 `frame`（从 0 起的实看帧号）、`seen` 和 `heard`，聚焦动作、声音与跨镜风险。实看实听并记录实际覆盖范围后才将 watched、listened 设为 true。verdict 取 pass 或 repair。修订写 repair 和 revisions 下的前后对照。保留原始 sha256。
- `select` 核准这次取用的版本，其余镜只有在适用的试拍通过后才可采样。V3.15 逐类检查代表镜。只改剪辑范围可调整 use 与 edit_frames，复核后同步该版 review.json 的 use 再重选，无需重跑推理。选段变化时重看新边界。上游设定、源图、生成文字或种子变化将使相应选用失效。换图另存文件，改板前在 revisions 留副本。续做时读任务快照和这些版本文件。

```powershell
py -3 tools/tv_anime.py select $id S01 v001
py -3 tools/tv_anime.py prepare $id S02
py -3 tools/tv_anime.py shoot $id S02
# 复核 S02 并填写它自己的审片意见
py -3 tools/tv_anime.py select $id S02 v001
# 完成所有剩余镜头和混音，再剪辑
py -3 tools/tv_anime_director.py next $id
py -3 tools/tv_anime.py cut $id
# 在 finish 选定交付版本。这里以留用剪辑版为例
# 完整复核 exports/v001/film.mp4，填写同目录 review.json
py -3 tools/tv_anime.py verify $id v001
```

默认按选段保留原声，转成 48 kHz 双声道。可在板顶层加 `"mix": {"mode":"bed","file":"inputs/bgm.wav","source":"原创配乐","gain_db":-16}`。文件从成片零点对齐并覆盖全长。bed 叠加底声，replace 用完整混音替换原声。重做对白要检查是否混有旧人声，回贴不能改变已经生成的嘴型。

剪辑输出新版本 `exports/vNNN/`。verify 检查剪辑依据、复验音视频流并完整解码，通过后写 delivery.json。最终交付带声 MP4、审片和复盘记录。分镜页与素材页按[各次导出版号](日式TV动画从故事到成片.md#制作命令和原生资料)分别登记。最后运行 `py -3 tools/novel_tasks.py validate $id`。技术通过不能替代导演判断。只试拍时到 pilot 为止，明确告知未做阶段。

### 作者指定提前收尾时

保留原始工作板、总时长、选片和所有审片记录。在工作板顶层另写 `cut_plan`，`through` 指定最后一个纳入剪辑的镜号，`reason` 记录作者要求。仍用原来的 `cut`、`pack`、`tv_anime_batch.py` 与 `verify`。导演查询只列出剪入的镜头。未指定时沿用全板。

分段版直接解码已选母片，以独立的 `mix.mode=replace` 对时。按需填写 `crop_xywh` 和等比例的 `canvas`，与另一种 `master` 摄影方式分开使用。可选的 `exposures` 按镜号列出每格使用的源帧号，从 0 起算，须在选片区间内按时间顺序排列并保持镜长。可用 `titles` 指向 ASS 画面字、`subtitles` 指向 SRT 对白，均为任务内路径。实际示例见[《钓一条就走》剪辑表](../任务/jp-tv-anime/t-20261218-125013-dbf32f11/exports/v002/edit.json)。

## 剪辑后的高清底片与局部补画

V3.2 在 `cut` 与 `delivery` 之间增加 `finish`。先回看剪辑版。原画时序成立就锁定帧数、切点、摄影表停留、口型和原声。动作缺失或视线走错时，先回到对应镜修订。无需高清时，在 `finish` 记录留用的剪辑版和理由，直接复核该版。

需要高清时，按[高清补画指南](日式TV动画高清补画.md)和[计划示例](../.agents/skills/jp-tv-anime/assets/finish.json)写本任务的 `drafts/finish.json`。《风从海上来》开头沿用作者已选 B 版 AnimeSR v2。其他未指定方案的新片优先用 Real-ESRGAN AnimeVideo-v3 做全片 2× 底片，可另用 Topaz Artemis LQ 作干净参照。仅对仍有缺陷的局部补画。V3.3 对照同帧底片检查人物与场景轮廓、局部缩放和接点。需要时给千问加边缘或线稿引导，按逐格蒙版贴回底片。出现异常时先查检查记录，缩小补画范围或保留原底片。用 Qwen Image 2.1 定稿，FLUX.2 [klein] 9B 只做预览。困难帧可在获准后手动用 GPT Image 返修，脚本不自动外发。

```powershell
py -3 tools/tv_anime_finish.py doctor
py -3 tools/tv_anime_finish.py plan $id
py -3 tools/tv_anime_finish.py prepare $id
# 按 prepare 输出替换工作版本号。需要补画时执行 draw，可加 --group 1 只做第一组
py -3 tools/tv_anime_finish.py draw $id v001
py -3 tools/tv_anime_finish.py compose $id v001
```

`revisions/finish/v001/` 是本次处理的工作目录。按原帧号对照闭眼时有无虹膜漏出、肤色是否跳变、线条与底片是否配准、停留时长是否一致，再连看前后帧的发梢、衣物和口型。成片仍在 `exports/vNNN/`，以实际导出号为准。审看并填写该版 `review.json` 后运行 `py -3 tools/tv_anime.py verify $id vNNN`，将 `vNNN` 换为所选成片版本。

## 导演每轮实际做什么

V2、V3 配合当前 Codex 会话看图听音。先盲看说出动作因果，再给分镜和角色参考找破绽。术语、可复用的三轮提示与停止标准见[导演手册](../.agents/skills/jp-tv-anime/references/director-loop.md)。指定镜号与版本，自行找到当前任务下对应文件。

```powershell
py -3 tools/tv_anime_director.py next $id
py -3 tools/tv_anime_director.py pack $id S01 v002 --focus 24 44
# 真正看听该版后，填好 review.json。按返修假设只改一项生成条件，再核对差异
py -3 tools/tv_anime_director.py retake $id S01 v002 --change '仅加右向尾帧' --keep '种子、画幅、时长、首帧与文字'
# 追加 --run 执行一次有记录的重拍。实际版本按输出替换
py -3 tools/tv_anime_director.py compare $id S01 v002 v003 --anchors 30 9
```

pack 在 revisions/inspect 留下截图、连续音轨、提问、时间码及相邻帧变化峰值。峰值只定位动作。compare 从两版对应帧向前后取共同区间并排，声音分轨切换。review 里的 use 绑定实审源段。更换选段后更新对应审片证据再选。同种条件换文件名不会触发 retake。旧父版已合格时可拍对照组。为已有镜头准备独立试拍工作板后可用 `py -3 tools/tv_anime.py trial $id drafts/ref2va.json`，单镜分支板须用正式片以外的镜号。核对后追加 --run，真实试拍记录留在 results/对应镜号。草样不自动进入成片。

## 局部修正与摄影表

生成依据保持不变，在单镜追加 correction。parent 指同镜已审过的原始 H3 版。range 左闭右开，cells 按顺序指定原片帧号或一张新的整幅 PNG，以及拍几帧。每个窗口精确填满，未列出的帧仍用原片。补画的比例高度差容许 3 像素取整。可选 source_saturation 调整原片饱和度，默认 1，不作用于新画。

```json
{
  "correction": {
    "parent": "v001",
    "reason": "闭眼漏蓝，用同角度闭眼姿势替换，保留发梢收势。",
    "source_saturation": 0.8,
    "windows": [
      {"range": [9, 17], "cells": [[8, 1], ["inputs/look-blink.png", 4], [16, 3]]}
    ]
  }
}
```

运行 `py -3 tools/tv_anime_cels.py $id S02`。新版本保存曝光来源。普通修正只按表重新曝光，不叠化面部。首组图像和修正稿均须真实存在。重审动作、颜色和两端，select 后配合 replace 的独立混音。需要重新拍 H3 时从原输入移去 correction，另存旧表。

## 高分辨率摄影和固定机位

在分镜顶层可选填 `master`。先选镜，核对实际剪辑入点后再设最终摄影。

| 字段 | 用法 |
|---|---|
| `canvas` | 与工作画幅保持相同比例，宽高均为 32 至 4096 的偶数。修正镜按摄影表重新读原始 PNG 和 H3 源帧，保留高分辨率原画的细线。普通镜按目标尺寸缩放 |
| `source_rgb` | 可选，以镜号给连续 H3 片或修正镜的模型片段校色。RGB 各一行，每行依次填三个通道系数和按 8 位数值计算的偏移量。普通修正先调原片饱和度。矩阵混色和亮度偏移是两道 8 位滤镜，分别截断到 0–255。补画原色保留。换场次重测 |
| `static_areas` | 可选，以镜号给出一组矩形，每个用母版像素填 [左,上,右,下]，右、下边不含，坐标均为偶数。只在固定机位用。默认取入点作空景，也可在四个坐标后加第 5 项，填选段内从 0 起算的起帧。自该帧起稳定指定区域，边缘向内羽化。逐帧确认手、发梢和会动的影子都没进入，复核地平线与柱线。若有遮盖或接缝就缩小、撤掉或重画 |

## 避免对话和交物拍成换图

先放映整片，记录人物在每个切点之前还有什么动作没有结束。转头时试着让眼睛先动，头转过正面后发梢再回落。手持物的动作拆成接近、接住、松开、带走和收回。如果这些动作在同一机位可读，先试一次连续摄影。切近景时让表情继续发展，避免上一镜停完下一镜再等。

```json
{
  "canvas": [1536, 864],
  "guides": [
    {"frame": 13, "file": "inputs/turn-eyes.png"},
    {"frame": 21, "file": "inputs/turn-front.png"},
    {"frame": 30, "file": "inputs/S01-turn.png"}
  ]
}
```

以上为 16∶9 旧板的单镜示例。方案 C 已在板顶层设 1344 × 768 时省略镜头内的 canvas，按 7∶4 准备引导图。单镜画幅需要板顶层 master，须与工作画布同比例且边长是 32 的倍数。FL2VA 的 guides 使用片源帧号，从 0 起算，严格递增且位于首尾之间，同画幅单张 RGB PNG。给定缩放取整容差，原图须覆盖工作画布。prepare 会记录真实文件摘要，改图或改帧号后复核并 retake。用 doctor --nodes 检查本机节点。中间原画通过 MiniMaxH3AddGuide 写入视频条件，首尾图仍供文本编码，生成结果不会逐像素照搬每个姿势。先用少量确立运动方向的关键姿势，再检查眼睑、转面和握点。必要时用校色矩阵匹配参考，在短问题区间改曝光。保留动作过程，别为一张干净的原画删掉整个动作。

```powershell
py -3 -X utf8 tools/tv_anime_motion.py $id v001 v002 v003
```

可在版本号后再加其他实际导出的版本。工具从各版的剪辑记录和曝光表重建来源，合并跨接点同图，统计额外重复帧、最长保持帧和镜内亮度变化。它不依赖当前选片。来源不同不代表角色在动，背景噪点和亮度闪动同样能改变像素。必须复看长停顿前后的动作、远景和声音。

### 短动作缺帧和整片对照

同一机位已经有完整连续动作，只在少数帧出现跳位或拖影时，可以在上一节的 `correction` 里加短区间。例子取自站台的手部试验。

```json
{
  "parent": "v003",
  "reason": "松指时中间帧发虚，收腕时重影，改用两边的清楚轮廓。",
  "windows": [{"range":[64,66],"cells":[[63,1],[66,1]]}],
  "bridges": [[28,32],[32,34]],
  "bridge_scale": 0.5
}
```

先按 windows 重新曝光。bridges 两端用**重新曝光后**从 0 起算的帧号，保留首尾，只替换中间帧。上例先把 64、65 换成 63、66，再对 28 到 32 和 32 到 34 之间的 4 帧做运动估计。两端相隔 2 至 5 帧，源帧正向且相差最多 8 帧。区间可共用端点。只用同一条原始 H3 视频，不允许混入 PNG、跨切、倒放或另设饱和度。需要整镜统一校色时用 master.source_rgb。沿用 `tools/tv_anime_cels.py`，有 bridges 时实际占用 GPU。依赖本机 ComfyUI 的 comfyui-frame-interpolation 和现有 ckpts/rife/rife47.pth。使用 RIFE 4.7 ensemble，运动估计尺度默认 1，较大位移可试 0.5。输出仍为 24 fps。render.json 记录权重、模型代码摘要及 [源左帧, 源右帧, 分子, 分母]。

每个区间连同邻帧放大检查。眼皮遮住虹膜、手刚入画、手指互相遮挡或滑过物体时，常有两道边线或半透明指尖。撤掉问题区间，保留干净姿势，再看连贯性。关键动作本身缺失时优先改演出和原画引导重拍。

```powershell
py -3 tools/tv_anime_director.py compare $id film v001 v002
```

整片对照原速从头并排，左右分别用第 1、2 条音轨。短片结束的一边留空。在带 Segoe UI Bold 的 Windows 上方标记版本。指定 --anchors 时只取锚点两侧共有的时段。
