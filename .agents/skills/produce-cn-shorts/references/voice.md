# 本机逐句配音和近景口型复核

先在项目里读 [交接表](handoff.md)，逐句确认谁说、说给谁、原文和表演目的。只使用用户有权在本片使用的对应角色样音和新录。样音、剪出的旧句、改名副本都不能进成品的任何声轨。缺声源或缺模型就标出待配句，继续其余工作。未经明确同意不用普通 TTS 替代。交付时注明哪些是本片新录，哪些是合成声。

## 建立角色表

将 [voices.example.json](../assets/voices.example.json) 复制到项目版本目录并改名为 `voices.json`，按交接表的角色名替换。示例两人都采用实录，可以在没有语音模型时预检。若只有阿夏用本机 IndexTTS 2，可改成下面的配置。文件使用 UTF-8，JSON 路径可用正斜线。

```json
{
  "actors": {
    "阿夏": {"mode": "indextts2", "ref": "refs/阿夏.wav"},
    "小雨": {"mode": "recorded"}
  },
  "voice_refs": ["refs/小雨试听.wav"]
}
```

- `ref` 是该角色本次合成用的授权样音。其余仅供参考的文件逐一列进 `voice_refs`，没有就填空数组。两者均相对 `voices.json`。样音单放在 `refs`，干声单放在 `vo`。按角色试听，排除串人、背景音乐、强混响及截断。
- `recorded` 使用为本片新录的完整干声。把原始录音留档，复制每句独立 WAV 到 `vo`，如小雨的第二句放在 `vo/D02.wav`。文件名只按交接编号。外部已合成的干声也能用 `--inspect` 核查，要保留其真实生成记录和对应样音。
- `indextts2` 只将 `text` 交给模型朗读。`delivery` 和 `listener` 用于导演及复听。表演不符就换合适的同角色授权参考或重录，不把情绪说明拼进台词。脚本不做自动辨人、转写或音素识别。

## Windows PowerShell

示例沿用已冻结的 r01。将目录换成本机实存路径。在同一个 PowerShell 窗口运行，使用 Python 3.9+ 和本地 FFmpeg。保持 [voice.py](../scripts/voice.py) 与 [handoff.py](../scripts/handoff.py) 同目录。相对命令行路径以当前工作目录为准。

```powershell
$skill = 'D:\Tools\produce-cn-shorts'
$rev = 'D:\Shorts\本集\r01'
$voice = "$skill\scripts\voice.py"
$job = @("$rev\handoff.json", "$rev\voices.json", '--out', "$rev\vo")
$env:PYTHONUTF8 = '1'
python -B $voice @job
```

不带操作开关只预检，检查台本、角色配置、FFmpeg 路径和样音。若有合成角色，还会查找本机推理入口及配置文件。预检不创建输出目录、不载入权重，也无法证明缓存完整。仅用实录或检查既有干声时可直接执行下一条，无需模型。

```powershell
python -B $voice @job --inspect
```

需要合成时，先核实本机可信的 IndexTTS 2 安装、配套解释器、权重及缓存。示例沿用曾用的便携版路径，模型目录应含 `config.yaml`。可省略 `INDEXTTS_MODEL`，脚本依次查找 `checkpoints_2` 和 `checkpoints`。先完成实录句的放置，再运行合成。

```powershell
$env:INDEXTTS_HOME = 'E:\Tool\index-tts-windows'
$env:INDEXTTS_MODEL = "$env:INDEXTTS_HOME\checkpoints"
$tts = "$env:INDEXTTS_HOME\.venv\Scripts\python.exe"
& $tts -B -s $voice --check-engine
if ($LASTEXITCODE -ne 0) { throw '配音环境未通过' }
& $tts -B $voice @job
if ($LASTEXITCODE -eq 0) { & $tts -B $voice @job --generate }
```

脚本启用模型离线设置并拦截进程内常见 Python 网络连接，不启动服务，不安装或下载模型。第三方原生库和子进程仍受本机网络环境影响。用可信的离线环境，禁止把台词、样音和工程外传。缺文件时核对路径及已有缓存，不切换到网络接口。

## 保留好句，单句重做

`--generate` 只合成配置为 `indextts2` 的句子，随后检查全稿。脚本保留每句 WAV 和同名 `.voice.json` 缓存记录。台词、角色、表演说明、参考音、推理脚本、模型配置及常用权重文件信息相符时复用。只改时间不会重配。手工换过的音轨和无记录的既有文件会阻止自动覆盖。需要明确重做阿夏第一句时单独运行下列命令。

```powershell
& $tts -B $voice @job --generate --redo D01
```

`--redo` 可重复指定，只合成点名的句子，仍会检查其他句子。新音频通过解码、静音和样音比对后，旧文件备份在 `vo/D01-backup-*`。单句超时仍保留新录便于判断。切回实录时一并归档旧 WAV 和缓存记录。不能把旧记录留给新文件。

## 用实声校正表演

1. 看 `vo/voice-report.json` 的 `errors` 和各句实测值。文件路径相对报告目录。`seconds` 含完整首尾静音，`wav_end` 是绝对结束秒数，`overrun` 是超出原时段的秒数。`head`、`tail` 是估测的头尾空隙。缺句、近静音、配置冲突或超时会返回非零状态。合成阶段失败时旧报告可能仍在，解决问题后重新检查。
2. 原速连续试听相邻问答，核对人声、原词、轻重音、气息和接话。脚本把声音解码为 48 kHz 单声道 PCM，比较完整样本及能精确匹配的片段。变调、混音或重编码可能漏检，必须按来源和实际听感复核。声音自然却放不下时，给动作和反应腾出时长，重排镜头与字幕。语气本身不对就重配。不要切句尾或整段加速。
3. 在 [制作清单](render.md) 里填实际帧数、`lines` 的 `at`、`end` 及对应完整文件，如 `vo/D01.wav`。登记全部样音到制作清单的 `voice_refs`，含角色 `ref`，路径相对该清单。更新声源说明。保持交接表不动。用下面的命令按最终帧率、剪点和对白时位重算。该操作要求制作清单指向同一份交接表，干声整句使用，省略 `from` 和 `seconds`。确需裁切时在剪辑工程按实际保留的波形另行复核。

```powershell
python -B $voice @job --inspect --edit "$rev\edit.json"
```

4. 打开 `vo/lip-review.csv`，另存带版本号的工作副本后填写。复测前旧表和报告自动备份在 vo/review-backup-*，当前表只反映新一次测量。全片帧号从 0 开始，含首帧、不含止帧。脚本按 10 毫秒窗口估计有声段，短于 80 毫秒的间隔合并。每段都列整句和相交的镜号。呼吸、底噪也可能入表，轻辅音可能漏掉。不能据此按字均分时长或直接用响度驱动嘴形。
5. 对近景逐句循环听，前后各多看几帧。在副本标出实际起音、重读元音、双唇闭合、停顿和收口帧。例如“偏”先看双唇合拢再放开，听清元音落在哪一帧。按实际演出在角色绑定或逐帧作画中调整唇形、下颌、脸颊和嘴角，或重做问题镜。脚本只给核对位置，不会修改画面。
6. 按原速看一遍，再逐帧看切点两侧。复核说话人开合、听者不跟读、画外声连贯、最后一个字说完才收势。记录镜号、时间码、修改和复看结果。把逐句听到和看到的依据分别填入 [审片记录](../scripts/review.py) 对应句的 `listening` 和 `lip_sync`。没有完成视听核对的近景标为待核。合成或剪辑变更后重跑检查，并回看最终编码。
