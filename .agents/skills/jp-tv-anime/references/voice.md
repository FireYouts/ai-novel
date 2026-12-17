# 本机普通话配音与站台拟音

新项目的角色配音默认用本机 **VoxCPM2 原声续读**。先看任务简报、已有分镜和声样的使用范围。已有核准对白可直接混音。旧项目按快照续做，作者另选方案时按本次要求执行。

## 准备角色声样

1. 作者只给录音时，由 Codex 在本机听写并复听校正。挑一段该角色单独说话、音质清楚、语气接近这场戏的完整短句。避开重复对白、长空白、配乐和串音，保留句内换气。每个角色单独准备一份声样和匹配的逐字稿，跨句沿用。
2. `--prompt-wav` 指向原录音，`--start` 和 `--end` 按秒选段。使用已选好的整段时省略这两个参数。`--prompt-text` 只写所选片段实际说出的字，核准语气词和停顿。`--text` 只写要生成的新台词。私人原音与临时裁片留在任务目录外的本机位置，不放进共享包。
3. 找不到可用声样时，先查该角色已核准的材料，仍缺时说明所需录音。模型或权重不可用时报告原因，保留原有音轨，不自动改用系统音色、其他引擎或外部服务。

## 单句原声续读

本机引擎位于 `E:/AI/AnimeVoiceLocal/VoxCPM2`，由项目脚本调用其中的 Python 环境和 `weights`。换位置可设置 `VOXCPM2_ROOT`。需要 FFmpeg 和 CUDA。直接打开旧安装目录的 `speak.cmd` 走的是音色参考模式，角色续读使用下方项目命令。

从仓库根目录运行 [tv_anime_voice.py](../../../../tools/tv_anime_voice.py)。示例对应作者选中的[菲欧妮第一条试音](../../../../任务/jp-tv-anime/t-20261217-111114-d8cc5196/exports/v1.wav)。换角色时替换声样、区间和逐字稿。例中的 1.66 至 6.12 秒只适用于这份录音。

```powershell
$audio = '任务/jp-tv-anime/实际任务ID/inputs/audio'
$sample = '本机声样目录/菲欧妮.wav'
$words = '我的眼睛？别担心，没有受伤哦。'
$line = '天气真好啊，咱们一起去打牌吧。'
py -3 tools/tv_anime_voice.py --prompt-wav $sample --prompt-text $words --start 1.66 --end 6.12 --text $line --check
if ($LASTEXITCODE -ne 0) { throw '先检查声样、选段和本机环境' }
py -3 tools/tv_anime_voice.py --prompt-wav $sample --prompt-text $words --start 1.66 --end 6.12 --text $line --out "$audio/D01.wav"
```

默认使用 `prompt_wav_path` 和 `prompt_text` 续读，`reference_wav_path` 为空，种子 1071。新台词不加情绪标签。与 H3 错峰运行，生成 48 kHz 单声道 16 位 PCM 干声和 `D01.source.json`。返修另取新文件名。选中后保存实际 WAV，重跑同一种子也可能有细微差异。

长对白按自然句和气口分条生成，逐句核对末字。保留原始干声，剪辑时再处理孤立的前导声。上一条试音的片头裁点只适用于那一条，其他句子重新听取首字位置。导入人物表演计划时按最终时码铺成全片等长干轨。

按[人物表演指南](../../../../docs/日式TV动画人物表演.md)先听原声和新句，再听同样环境声下的表演。检查是否夹带原句、吞字、截尾、换气突兀或声线改变。需要其他读法时，先调整标点或种子，仍不合适再换同角色、情绪更接近的声样并重核逐字稿。对照试听只匹配整体响度，保留原速与音高。按选中的声音排口型，批量试读见[同一角色的多条试读](../../../../docs/日式TV动画人物表演.md#同一角色的多条试读)。

## 旧项目可选的 SAPI 与 IndexTTS 2

复测《站台失物》或作者指定这条路线时，显式加 `--engine index2`。Windows 桌面 SAPI 在内存中朗读 `--prompt-text` 作为合成底稿，IndexTTS 2 生成 `--text` 指定的台词。底稿音频不落盘。底稿文字、系统音色名与原台词会进来源文件，使用可以公开的文本。

本机使用 `Microsoft Huihui Desktop`、Windows PowerShell 的 System.Speech，以及 `E:\Tool\index-tts-windows` 下的 `.venv\Scripts\python.exe`、`indextts/infer_v2.py`、`checkpoints` 和 `LICENSE_ZH.txt`。换机器用 `--home` 指向同结构目录，或设置当前进程的 `INDEXTTS_HOME`。用 `--voice` 指定已安装的 zh-CN 桌面音色。若 SAPI 找不到音色，在 Windows PowerShell 中查看。

```powershell
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try { $speaker.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name } } finally { $speaker.Dispose() }
```

从仓库根目录运行。先执行轻量检查。它会实际读出底稿到内存并报告时长及摘要，检查部分文件是否存在，不加载大模型，不写文件。底稿以语气自然、清楚且约 5 至 10 秒为宜，本机构建会截断超过 15 秒的参考。

```powershell
$promptText = '哎，请等一下！我的票夹好像落在刚才那趟车上了。太好了，谢谢你！'
py -3 tools/tv_anime_voice.py --engine index2 --check --text '等一下！' --prompt-text $promptText
```

制作时将下例中的任务目录替换为实际路径。H3 与 TTS 错峰运行。本机 TTS 的 CPU 子进程也曾占约 12 GB 工作集，与 H3 并跑可能导致系统内存不足。每次只生成一句，子进程结束后再交给 H3。工具屏蔽 GPU，使用五个 Torch 线程，离线读取本地缓存。若缺少权重、缓存、模块或本机接口不同，查看报错，勿用外部服务自动补齐。

```powershell
$audio = '任务/jp-tv-anime/实际任务ID/inputs/audio'
py -3 tools/tv_anime_voice.py --engine index2 --text '等一下！' --prompt-text $promptText --out "$audio/D01.wav"
```

- 本例种子 1270，速度 1.0。默认情绪权重依次为高兴、愤怒、悲伤、害怕、厌恶、低落、惊讶、平静。换戏时按表演修改，例如 `--emotion 0.08 0 0 0 0 0 0.04 0.50`。同一角色跨句保持音色和底稿一致，再小幅调节 `--speed` 或 `--seed`。速度大于 1 会缩短发声。
- 程序保留完整 `D01.wav`，同时写 `D01.source.json` 和模型附带的许可。随衍生作品保留来源与许可。已存在的文件不会覆盖，返修另取 `D01-v2.wav`。样片早期手工运行记录见 [D01 声音来源](../../../../任务/jp-tv-anime/t-20261216-190552-d3714483/inputs/audio/声音来源.md)。
- 逐句实际听取是否读错、断尾、语气不合或声线偏移。先听干声，再听放进场景后的感觉。台词发声区间以裁掉首尾多余静音后的样本数确定，原始 WAV 时长包含静音。画外喊声不应让画内站务员张口。画内对白另查口型和首末音节。

## 原创站台混音

[tv_anime_sound.py](../../../../tools/tv_anime_sound.py) 是《站台失物》专用的 CPU 拟音工具，依赖 NumPy 和 SciPy。以下点位是示例，依所选镜头的实际画面调整。各帧号从成片零帧开始，按 24 fps 计。换算单镜素材的帧号时先减去选段入帧，再加前面各镜实际采用的总帧数。

```powershell
py -3 tools/tv_anime_sound.py mix $audio --frames 73 --call 8 --turn 33 --folder preview
py -3 tools/tv_anime_sound.py mix $audio --frames 218 --call 8 --turn 33 --reach 130 --handoff 156 --returning 189 --folder mix-v1
```

第一行只做画外声和转头，第二行增加伸手、交接和收回动作。可用 `--voice D01-v2.wav` 改选音轨。避免在对方接触前就出现交接声。试听微风、蝉鸣、列车与人物距离，确认拟音没有盖住语言。保存同起点的 48 kHz 立体声分轨和 `cues.json`。将 `mix-v1/mix.wav` 的任务相对路径写入整片 `mix.file`，用 `mode=replace`，在 `source` 中交代干声和拟音来源。核对混音时长、台词帧段和最终剪辑表。若重新剪短，按新点位重混并重听。
