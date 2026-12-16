# 游戏 Funk 双版本 · V3.2

两版都支持《原神》《绝区零》和其他游戏。按编辑方式选引擎，按任务确定片源、角色与游戏。

| 指定方式 | 场景与技能 | 选镜与输出 |
|---|---|---|
| A 版、Shotcut，例如“用 A 版剪绝区零” | [Shotcut MCP](../scenarios/genshin-shotcut/workflow.json) · [技能](../.agents/skills/genshin-shotcut-edit/SKILL.md) | 比较有声试剪，回读多轨工程，导出成片与可编辑 MLT |
| B 版、DIRECT-Claw，例如“用 B 版剪原神” | [DIRECT-Claw](../scenarios/genshin-direct-claw/workflow.json) · [技能](../.agents/skills/genshin-direct-claw-edit/SKILL.md) | 运行规划、检索和候选验证，按核准原片还原并精剪 |

未指定引擎的新任务仍沿用《原神》和《绝区零》各自的 V2.2。已有任务按 ID 和原快照续做。普通的两种剪法对比可在当前引擎内试剪。明确要 A、B 两版时分别建项，使用同一批授权素材和同一段配乐。

## 建项和续做

在仓库根目录运行。需要 Python 3.11+、NumPy、FFmpeg 和 FFprobe。下列示例可任意替换版本和游戏名。仅有音乐时可以省略角色、游戏和视频，先确认乐句。

```powershell
# A 版示例
$a = py -3 tools/funk_ab.py A start --game '绝区零' --character '角色名' --music 'D:/素材/配乐.wav' --video 'D:/素材/动画.mp4' | ConvertFrom-Json
$id = $a.task
py -3 tools/funk_ab.py A audition $id --from-s 8 --to-s 22

# B 版示例
$b = py -3 tools/funk_ab.py B start --game '原神' --character '角色名' --music 'D:/素材/配乐.wav' --video 'D:/素材/动画.mp4' | ConvertFrom-Json
$id = $b.task
py -3 tools/funk_ab.py B audition $id --from-s 8 --to-s 22

# 无 ID 时先按版本和游戏查找，再核对角色、歌曲、简报及状态
py -3 tools/funk_ab.py A list --game '原神'
py -3 tools/funk_ab.py B list --game '绝区零'
py -3 tools/novel_tasks.py show $id
```

`--game` 接受任意单行游戏名。已知游戏时用一致的名称，写入自动标题、简报及 `inputs/media.json` 的 `game` 字段。自定义标题保留原文。游戏待定时字段为 null，可用不带筛选的 `list` 找到。补片时可用 `py -3 tools/funk_ab.py A add $id 录屏.mp4 --kind capture --game 绝区零` 补记游戏名，B 版同理。查询按来源清单和快照筛选。列表跳过没有 intake 的维护任务。匹配多个时按标题、范围和状态让作者选定，禁止仅凭同名角色复用其他游戏的素材。

旧场景 ID、技能目录、已安装环境和命令中的 genshin 字样保留以兼容历史任务。旧版清单没有 game 时，查询按当时的场景快照识别游戏。先前的 `tools/genshin_shotcut.py`、`tools/genshin_direct_claw.py` 仍可直接使用。历史 MotionUI 项目见[原操作记录](原神Funk双版本.md)。

## 核准素材

每次先核对素材所属游戏和版本。剪《原神》时检查形态切换、服装和元素光效。剪《绝区零》时检查代理人造型、连携与收招、打击特效及界面。其他游戏以本次角色与片源要求为准。画风、招式特征和角色资料只在相应任务内使用。按成片要求选择实机、过场或二维镜段，核准后再进入时间线或检索库。

A、B 两个引擎各自只读写本场景的剪辑任务。默认横屏 1920×1080、60 fps、原皮、二维。按要求可调整。任务下 inputs/media.json 存路径、散列与媒体 ID。补充片源用 `add $id '片源路径' --kind official`，自录用 capture，reference 只供对照。每版在 drafts/vNNN/ 保存 edit.json 和制作记录。共用[字段约定和镜表示例](../.agents/skills/genshin-funk-edit/references/剪辑操作.md#镜表示例)，只借用字段，命令入口以此页为准。

1. 先听完整乐句再看起音提示。写清原曲入点、人声换气、重要动作和尾响。标明实听、实看、抽样与未确认的范围。
2. 按连续区间填写 approved，例如 `{"v1":{"style":"2d","skin":"原皮","ranges":[[120,239],[480,659]]}}`。区间含首尾。逐段查二维、渲染过场、实机、换装、光色、遮脸、UID 和界面。预合成与补镜需 evidence。禁止假设整条 PV 画风一致。
3. Shotcut 在首次试剪前填镜表，DIRECT-Claw 在候选回填时填。音乐从第零帧映射到原曲秒，beats 记录声音 frame、song_s、event 及可选的 action_frame。shots 的 first、last 含首尾，人物保留原速。用[声画复核规范](Funk短片V2声画复核.md)比较留镜和切镜。独立光效如需变速，注明理由和源帧映射。
4. 原曲保持原速与人声。先听纯音乐，再同画面比较动作音和环境音的取舍。剪接歌曲或加拟音需在锁表前写入 48 kHz 完整混音 mix 的项目相对路径，首样本对齐零帧。保留分轨、脚步或环境音取舍与接缝。锁后改动先另存新版。

## A 版 · Shotcut MCP

[Shotcut 26.11.15](https://github.com/mltframework/shotcut/releases/tag/v26.11.15) 搭配 [Shotcut MCP 2.1.0](https://github.com/matrodrigs/shotcut-mcp/tree/865e6377a0066edca9570e18d3a8d5abfc23fb6b)，工程由 MCP 创建，MLT 7.43.0 渲染。已在本机注册 Codex 全局服务 shotcut。项目命令直接以 stdio 调用同一服务器，无须等待客户端刷新。Shotcut GUI 只在 MCP 完成写入后打开，同一工程避免同时保存。

本机运行目录为 E:/AI/GenshinFunkRuntime，可用 GENSHIN_RUNTIME 指向同结构目录。Shotcut/shotcut.exe 和 melt.exe 来自官方 Windows 便携包。shotcut-mcp/scripts/shotcut_mcp_server.py 使用 venv/Scripts/python.exe，Python 3.12。beat/Scripts/python.exe 使用 Python 3.11、PyTorch、torchaudio、OpenCV、beat-this 1.1.0 和 scenedetect 0.7.4，本机复用已有 GPU 库。[Beat This!](https://github.com/CPJKU/beat_this) final0 位于 torch/hub/checkpoints。

```powershell
$root = 'E:/AI/GenshinFunkRuntime'
$env:SHOTCUT_PATH = "$root/Shotcut/shotcut.exe"
$env:SHOTCUT_MELT_PATH = "$root/Shotcut/melt.exe"
& "$root/venv/Scripts/python.exe" "$root/shotcut-mcp/scripts/shotcut_mcp_server.py" --check --human
py -3 tools/funk_ab.py A analyze $id
# 在草稿登记核准区间、取景、声音与动作。以下示例区间按实际片长调整。
py -3 tools/funk_ab.py A pilot $id --first 0 --end 720
py -3 tools/funk_ab.py A inspect $id
py -3 tools/funk_ab.py A check $id
py -3 tools/funk_ab.py A export $id
py -3 tools/funk_ab.py A review $id --master --external --focus
```

analyze 写出原曲节拍和源片切点候选，须实听实看取舍。pilot 在草稿下生成带签名的 .mlt 和有声预览，试剪区间从零开始，含首不含尾，最长 30 秒，可重复选择不同区间。改完镜表重做 pilot 再锁表。修改已锁版本用 revise。输入混音非整帧时先做好完整 48 kHz 混音。当前自动回读核对原速 V1、裁切、静音、A1、标记、工程帧率和时长，额外效果和轨道需另存工程并补充校验。资源使用本机绝对路径，异机打开需按 inputs/media.json 重链。

export 保存 readback.json、shotcut-export.json 和 external-master-qc.json，accept 可再次校验。所有操作都以磁盘上已保存的工程为准。原片 24/30 fps 使用工程时间基换算，升帧时按 MLT 最近帧采样的曝光起点取入点，frames.csv 用于源帧计划对照，实际曝光按成片复看。

[选用工程](../任务/genshin-shotcut/t-20261216-174844-57920f36/drafts/v002/Shotcut-1b5bed54508a.mlt) · [成片](../任务/genshin-shotcut/t-20261216-174844-57920f36/exports/v002/master.mp4) · [实测记录](../任务/genshin-shotcut/t-20261216-174844-57920f36/drafts/v002/制作记录.md)

## B 版 · DIRECT-Claw 检索

在外部仓库根按上游要求放置 [U-2-Net](https://github.com/xuebinqin/U-2-Net) 的 `U-2-Net/model/` 和 `U-2-Net/saved_models/u2net/u2net.pth`。工具只在临时副本适配无切点连续镜头和 Windows 文件 URI。镜头数不超过 17 时按单组送上游视觉摘要，避免小样本降维失败，其他素材仍走原聚类。检索结果的 run.json 记录 validation_fallbacks，非零说明有片段未通过常规验证便取了首选，必须复看并说明取舍。

[上游版本与环境](https://github.com/AK-DREAM/DIRECT-Claw/tree/57cae5e57e8e28fd481e67d3e3b1119dfa0f9385)使用独立 Python 3.12、CUDA、Torch、NATTEN、OpenCLIP、All-In-One 等。按上游要求在项目外部署，使用可信检出和隔离环境。configs/agent.yaml 放在外部检出中，配置可读本地文件的多模态后端。默认示例为 Qwen3-VL，Codex 账户不能直接代替该服务。不要把密钥、服务配置或原始请求日志提交到本仓库。先确认后端能读取临时目录中的候选视频，远端服务另需素材授权。片段太少时上游聚类可能失败，优先补足核准素材。

```powershell
py -3 tools/funk_ab.py B prepare $id --from-s 8 --to-s 22 --prompt '先保留转身抬眼，在主旋律展开处接动作特写，留出回望'
py -3 tools/funk_ab.py B run-direct $id --repo 'D:/AI/DIRECT-Claw' --python 'D:/envs/direct-claw/python.exe'
```

- prepare 将已登记游戏名与本次剪辑意图一同交给上游，根据本版 approved 逐段制作同时间基的 640×360 无声检索代理与选段 WAV，生成 direct-input/data/ranges.csv、task.yaml 和 ranges.json。原速帧映射与母版使用同一算法。区间或意图变化先 revise。
- run-direct 在隔离临时目录运行上游 src.main_preprocess 和 src.main_agent，在选中序列写入 tmp.mp4 时保存 EditResult。direct-result/ 下保留 rough.mp4、selection.json、proposal.json 和 run.json。输入、输出与版本相关联。外部环境凭据留在仓库外，制作记录另记实际模型、环境、配置变化与失败原因。
- selection 里的 start_frame、end_frame 含首尾。proposal 的 candidate 和 missing_ranges 为输出半开区间。零长黑场跳过，正长黑场必须补齐或重排。length_delta 表示还原完整源画格后的帧长差，cadence_changed 提示起始帧相位变化。核对目标总帧数和各处音乐偏移，按原片重新排镜，不直接截取粗样交片。按技能回填 shots 后听看。
- check 验证检索凭证与候选映射。仅改剪法或混音，复用同任务首版检索时，在新版 edit.json 顶层写 `"direct_version": 1` 并注明复用依据。重新检索后删除这个字段或改为当前版本号。

```powershell
py -3 tools/funk_ab.py B pilot $id
py -3 tools/funk_ab.py B check $id
py -3 tools/funk_ab.py B render $id --master
py -3 tools/funk_ab.py B verify $id --master
py -3 tools/funk_ab.py B review $id --master --focus
```

## 复核与交接

先独立听看正式版，再按 focus 清单复核关键动作与声音实际落点、原片前后帧、画风和遮挡，检查 AAC、单声道、尾响及循环。按需加 --seen 或 --against。技术检查不代表实看。以较优版执行 `revise $id --version 1 --stage edit --reason '提前入画保留抬眼'`，stage 指最早受影响阶段。新版本另存工程或引用已核准的上游结果，复核改动与全片。所有示例版本号按实际替换。

按场景快照逐项登记，输出为任务内已有文件。依赖未就绪记录 waiting 和恢复条件。封面用选用版实际画格，查缩图和标题出处。交付保留版本入口、复现命令、素材、引擎凭证、混音、审看片段、署名、反馈和未决项，按项目要求同步 GitHub，不代投稿。

```powershell
py -3 tools/novel_tasks.py step $id --id intake --status completed --output brief.md
py -3 tools/novel_tasks.py validate $id
```

## Windows 本机运行记录与 B 版本地模型

《原神》历史样例使用《一夜安眠》《破晓》和 LUNA BALA (Ultra Slowed)。可看[Shotcut 与 DIRECT-Claw 的同步对照](../任务/genshin-shotcut/t-20261216-174844-57920f36/exports/v002/AB-同步对照.mp4)和 [B 版制作记录](../任务/genshin-direct-claw/t-20261216-172001-7427b0ce/drafts/v001/制作记录.md)。换游戏时按新任务核准素材、节拍和角色。

本机 E:/AI/GenshinFunkRuntime 中的 DIRECT-Claw 固定在 57cae5e57e8e28fd481e67d3e3b1119dfa0f9385。gpu 环境用 Python 3.11 和 localgpu.pth 引用现有 ComfyUI 的 PyTorch 2.7 CUDA 12.8。OpenCLIP ViT-B-32 权重在运行目录 clip.safetensors，U²-Net 在 DIRECT-Claw/U-2-Net/saved_models/u2net，RAFT Large 在 torch/hub/checkpoints。llama.cpp b12977 Vulkan 加载 E:/VidoToStoryModel/models 中的 Qwen3-VL-4B Instruct Q4_K_M 和 Q8_0 投影。软件和模型保留在本机运行目录。

新任务先按上文 prepare，按选段复听并另写乐句文件，结构见[示例](../任务/genshin-direct-claw/t-20261216-172001-7427b0ce/drafts/v001/乐句.json)。beats 从片内 0 秒起，不写结束点，sections 末段 end 对齐音频时长。该配置替换 allin1 分段，保留原 RMS、规划、检索、编辑及验证。每次检索最长四拍，每条验证视频等距抽取至多八帧。仅使用自己生成的本机特征缓存。已出结果的任务勿原位重跑。

```powershell
$base = 'E:/AI/GenshinFunkRuntime'
$env:PYTHONUTF8 = '1'
$env:TORCH_HOME = "$base/torch"
$env:HF_HOME = "$base/hf"
$env:OMP_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '2'
$server = & ./tools/start_direct_qwen.ps1 -Runtime $base
$map = "任务/genshin-direct-claw/$id/drafts/v001/乐句.json"
py -3 tools/funk_ab.py B run-direct $id --repo "$base/DIRECT-Claw" --python "$base/gpu/Scripts/python.exe" --windows-runtime $base --music-map $map
if ($server -is [System.Diagnostics.Process] -and !$server.HasExited) { Stop-Process -InputObject $server }
```
