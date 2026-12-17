# 本机普通话配音与站台拟音

适用于原创成年普通话角色。先看当前任务简报、`drafts/board.json` 和拟用素材的声音权限。使用核准录音的项目可以直接混音。下文的台词、情绪和拟音只为《站台失物》示范。

## 人物试读

V3.1 可用[批量试读工具](../../../../tools/tv_anime_audition.py)对同一段有授权的合成底稿安排多种读法。先写谁在跟谁说、哪一字开始松口气、哪里想说又停下，再调语速、种子和八项情绪。按[人物表演指南](../../../../docs/日式TV动画人物表演.md)分别试听干声与等环境混音，保留选中读法的来源、起止样本和停顿，按实际声音画嘴。对比时排除单纯响度变化的影响。下文 SAPI 单句法仍可独立使用。

## 用合成底稿生成单句干声

[tv_anime_voice.py](../../../../tools/tv_anime_voice.py) 用 Windows 桌面 SAPI 在内存中读一段普通话，作为 IndexTTS 2 的合成底稿。实际生成的文字由 `--text` 单独决定。工具不读取私人声样、角色录音或音色库；合成底稿不落盘。底稿文字、系统音色名与原台词会进来源文件，使用可以公开的文本。

本机使用 `Microsoft Huihui Desktop`、Windows PowerShell 的 System.Speech，以及 `E:\Tool\index-tts-windows` 下的 `.venv\Scripts\python.exe`、`indextts/infer_v2.py`、`checkpoints` 和 `LICENSE_ZH.txt`。换机器用 `--home` 指向同结构目录，或设置当前进程的 `INDEXTTS_HOME`。用 `--voice` 指定已安装的 zh-CN 桌面音色。若 SAPI 找不到音色，在 Windows PowerShell 中查看。

```powershell
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try { $speaker.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name } } finally { $speaker.Dispose() }
```

从仓库根目录运行。先执行轻量检查。它会实际读出底稿到内存并报告时长及摘要，检查部分文件是否存在，不加载大模型，不写文件。底稿以语气自然、清楚且约 5 至 10 秒为宜，本机构建会截断超过 15 秒的参考。

```powershell
$promptText = '哎，请等一下！我的票夹好像落在刚才那趟车上了。太好了，谢谢你！'
py -3 tools/tv_anime_voice.py --check --text '等一下！' --prompt-text $promptText
```

制作时将下例中的任务目录替换为实际路径。H3 与 TTS 错峰运行。本机 TTS 的 CPU 子进程也曾占约 12 GB 工作集，与 H3 并跑可能导致系统内存不足。每次只生成一句，子进程结束后再交给 H3。工具屏蔽 GPU，使用五个 Torch 线程，离线读取本地缓存。若缺少权重、缓存、模块或本机接口不同，查看报错，勿用外部服务自动补齐。

```powershell
$audio = '任务/jp-tv-anime/实际任务ID/inputs/audio'
py -3 tools/tv_anime_voice.py --text '等一下！' --prompt-text $promptText --out "$audio/D01.wav"
```

- 本例种子 1270，速度 1.0。默认情绪权重依次为高兴、愤怒、悲伤、害怕、厌恶、低落、惊讶、平静。换戏时按表演修改，例如 `--emotion 0.08 0 0 0 0 0 0.04 0.50`。同一角色跨句保持音色和底稿一致，再小幅调节 `--speed` 或 `--seed`。速度大于 1 会缩短发声。
- 程序保留完整 `D01.wav`，同时写 `D01.source.json` 和模型附带的许可。随衍生作品保留来源与许可。已存在的文件不会覆盖，返修另取 `D01-v2.wav`。样片早期手工运行记录见 [D01 声音来源](../../../../任务/jp-tv-anime/t-20261216-190552-d3714483/inputs/audio/声音来源.md)。
- 逐句实际听取是否读错、断尾、语气不合或声线偏移。先听干声，再听放进场景后的感觉。台词发声区间以裁掉首尾多余静音后的样本数确定，原始 WAV 时长包含静音。画外喊声不应让画内站务员张口。画内对白另查口型和首末音节。

## 原创站台混音

[tv_anime_sound.py](../../../../tools/tv_anime_sound.py) 是本场专用的 CPU 拟音工具，依赖 NumPy 和 SciPy。以下点位是示例，依所选镜头的实际画面调整。各帧号从成片零帧开始，按 24 fps 计；换算单镜素材的帧号时先减去选段入帧，再加前面各镜实际采用的总帧数。

```powershell
py -3 tools/tv_anime_sound.py mix $audio --frames 73 --call 8 --turn 33 --folder preview
py -3 tools/tv_anime_sound.py mix $audio --frames 218 --call 8 --turn 33 --reach 130 --handoff 156 --returning 189 --folder mix-v1
```

第一行只做画外声和转头，第二行增加伸手、交接和收回动作。可用 `--voice D01-v2.wav` 改选音轨。避免在对方接触前就出现交接声。试听微风、蝉鸣、列车与人物距离，确认拟音没有盖住语言。保存同起点的 48 kHz 立体声分轨和 `cues.json`。将 `mix-v1/mix.wav` 的任务相对路径写入整片 `mix.file`，用 `mode=replace`，在 `source` 中交代干声和拟音来源。核对混音时长、台词帧段和最终剪辑表；若重新剪短，按新点位重混并重听。
