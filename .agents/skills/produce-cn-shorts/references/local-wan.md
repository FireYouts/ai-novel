# 本机动画试拍与分批生成

## 先找能真正出连续动作的工具

- 按当前项目和用户设备核对。先看现有工作流、随包 Python、模型根目录、显存余量、临时空间与 FFmpeg，再看单独的视频服务。只查与制作有关的目录。不扫描无关资料，不把媒体发给外部服务、不改系统安装、不停其他作业。已有占用时降低批量并给系统留空间。需要新增付费、上传或重大环境改动时再说明影响。
- 本机曾用 `E:\ComfyUI-aki-v1\ComfyUI-aki-v1.7`，其下 `ComfyUI` 含 nodes.py、models，`python\python.exe` 是对应解释器。IndexTTS 曾位于 `E:\Tool\index-tts-windows`。这些是查找线索，每次确认实存。其他电脑改用实际路径。便携版可能多嵌一层，必要时核对 extra_model_paths.yaml。下面的脚本只读取给定根下的 models，外接模型布局可改用已验证的原生工作流，不要复制几十 GB 的模型。
- 若工具包只读，将 scripts 整个目录复制到独立工作目录。项目素材、缓存和输出都另存，保持用户原安装不变。检查模型文件和导入能否通过，再做短采样。只发现文件不能说模型可用。版本警告要结合实际失败点处理。

## 选首帧或首尾帧

- 明确的起止姿态如抬手指路，使用同景别同轴线的两张独立原画。先比背景、视线、手别、道具和比例，差距过大先修关键帧或拆镜。把动作路径和接触次序写进正向提示。两张图都不能含字幕、拼图边线或其他镜头。
- 表情可先固定机位，给低头的起点和刚有笑意的终点。眼神、闭眼、下颌、嘴角按先后动，避免全脸同步开关。首图和尾图都在笑时，模型无法替你决定转折。
- 写字、签卡等尾态不确定的动作可先用单首帧。若人物转脸后异色瞳丢失，优先修正身份参照、姿态和提示。剧情允许时保持原侧脸，目光跟道具走。需要露脸就补准确角度重做。必须读懂的名字、数量和笔迹用可控图层跟踪卡面透视、遮挡和笔尖，或接手部特写。不能用看不见名字的镜头声称已签给某人。
- 提示词描述连续事件，按「构图与风格、谁看见什么、动作先后及物理接触、听者变化、收势与保持项」写。固定和移动分清，单镜仅一个主要动作意图。锁住不能变的细节，避免长串风格词挤掉动作。快速档以正向叙述为主。

## 本地调用

[wan_local.py](../scripts/wan_local.py) 直接调用本机 ComfyUI 原生节点，不启动服务。以下为单镜 `pilot-job.json` 范例。镜号延续剧本，图片路径相对任务文件。先选难镜试拍，按实测干声及动作所需时间填写 `seconds`。同一任务的镜头共用画幅、帧率、模型和采样档。

```json
{
  "stage":"trial", "width":768, "height":432, "fps":16, "reserve_gb":3.4, "fast":true,
  "shots":[
    {"id":"S02","start":"keys/S02-a.png","end":"keys/S02-b.png","seconds":4,"seed":519406,
     "prompt":"日式二维赛璐璐动画，同侧固定双人中近景。蓝衣女孩握伞，伞沿偏向左边。橙衣女孩抬眼，蓝衣女孩嘴角微翘。橙衣女孩先靠近半步，再伸左手握住伞柄下半段。两只手握稳后伞才回正，人物停在伞下，雨还在下。"}
  ]
}
```

宽高用 16 的倍数。先按 768×432 和 16 fps 试拍。帧数向上取满足时长的最小 `4n+1`，至少 5 帧。16 fps 下，4 秒取 65 帧，实长 4.0625 秒。4.1 秒须取 69 帧，实长 4.3125 秒。剪辑只裁掉收势后的余量，保留接触和反应，别截对白或靠重复帧抬高帧率。

### 从任务检查到试拍

在技能根目录打开 PowerShell。用 [prepare.py](../scripts/prepare.py) 创建的任务直接替换下方示例。检查画幅、风格、镜内时间、提示词、源图和实测干声。只有首帧时省略 end。修改路径以匹配实际机器，项目放在技能和 ComfyUI 安装目录之外。只看帧数和批次可用普通 Python 运行 `--plan`，它只查任务字段与图片路径，不解码图片、不写文件，也不需要 CUDA。若没有 `py` 启动器，改用已找到的 Python 解释器。

```powershell
$wan = (Resolve-Path -LiteralPath '.\scripts\wan_local.py').Path
$project = 'D:\Shorts\本集\r01'
$job = Join-Path $project 'pilot-job.json'
$out = Join-Path $project 'shots'
py -3 -B $wan $job --plan --batch-size 2
```

实际预检使用 ComfyUI 对应的 Python，确保 `ffmpeg` 和 `ffprobe` 在该进程的 PATH 中。只求预检时到此为止。`--check` 检查关键帧、模型文件头和加载路径、CUDA、节点接口及编解码工具，不采样，也不创建输出目录。

```powershell
$root = 'E:\ComfyUI-aki-v1\ComfyUI-aki-v1.7'
$py = Join-Path $root 'python\python.exe'
$comfy = Join-Path $root 'ComfyUI'
& $py -B -s $wan $job --comfy $comfy --out $out --check
```

先生成单镜。首次生成使用尚不存在的目录，保存无声 MP4 和同名记录。

```powershell
& $py -B -s $wan $job --comfy $comfy --out $out --batch-size 2
```

### 通过试镜后再继续

按[试拍复核](review.md)创建 trial.json，实际看过并通过后再继续。若只有一个镜头，直接进入后期。其余镜头使用 `stage` 为 `production` 的 batch-job.json，包含下列两个参数，哪怕只剩一镜也一样。脚本在正式运行前核实同一版的 Wan 试拍。未标阶段的旧任务多于一镜也按正式批次检查。预检和只读计划不启动采样。

```powershell
$batch = Join-Path $project 'batch-job.json'
$approval = @('--handoff', "$project\handoff.json", '--trial-review', "$project\trial.json")
& $py -B -s $wan $batch --comfy $comfy --out $out --check --resume
if ($LASTEXITCODE -ne 0) { throw '批次预检未通过' }
& $py -B -s $wan $batch --comfy $comfy --out $out --resume --batch-size 2 @approval
```

以上沿用试镜输出目录。默认每批两镜，批内共用文本编码器和两段模型加载，批末释放。若正式批次改用新目录，去掉两条命令的 `--resume` 并同步更新 edit.json 中的素材路径。设置变更影响表演路线时先重做难镜验证。

### 中断、返修和复核

- 首次生成保存 `render.json`。每镜编码后用 FFprobe 解码计帧，核对 H.264 单视频流、无声、画幅、帧率和时长。检查通过才写出配套的 `S02.wan.json`。其中 `id`、`file`、`sha256`、`frames`、`fps` 和 `seconds` 对应实际视频。`recipe` 是可单独另存执行的单镜任务，`inputs`、`models`、`sampling`、`versions` 记录关键帧与权重哈希、采样参数、脚本和环境版本。首次任务清单保持不变，返修以逐镜记录为准。
- 保留原目录，修复出错项后加 `--resume`。它会重读权重计算 SHA-256，大模型需等待读盘。只有单镜配方、种子、输入路径和内容、模型、脚本、环境与视频哈希均匹配，且视频重新解码通过才复用。改动其他镜头或批量大小不影响本镜。缺记录、文件坏、改参或同名换图都会重算相应镜头。旧版保留，重名时用 `S02-v2.mp4` 与 `S02-v2.wan.json` 等新文件。按本次日志中的文件名送审，勿凭修改时间选片。
- 以下命令针对试拍单镜。只想查看可复用项时运行第一行。继续生成时运行第二行。正式批次续跑仍用上面的 $batch 和 @approval。断点以完成并通过检查的单镜为单位，未完成的镜头从采样起点重算。

```powershell
& $py -B -s $wan $job --comfy $comfy --out $out --check --resume
& $py -B -s $wan $job --comfy $comfy --out $out --resume --batch-size 1
```

- 技术检查无法判断表演。若镜头文件完好但动作不对，先记下失败帧、接触与收势问题，针对该镜调整首尾图、动作提示或种子再续跑。相同配方会直接复用。重看接缝、口型和整句干声。
- 显存紧张时用 `--batch-size 1`，错开视频与 TTS，给系统留余量。单镜仍超限时，单独拆出该镜缩短动作段或降低试拍分辨率。记录具体报错，核对模型、节点和驱动，尝试已验证的本机流程。未经授权不改安装。

### 采样设置

本流程用 Wan 2.2 I2V 14B 高低噪声双模型，配 Wan 2.1 VAE 和 UMT5。高噪段加噪并保留余噪，低噪段承接且不再加噪。两档均用 Euler/simple。

| 档位 | 步数与切换 | CFG | shift | 条件 |
| --- | --- | --- | --- | --- |
| `fast=true` | 4 步，第 2 步后切换 | 1 | 5 | 各段使用对应 I2V 加速 LoRA，正向提示 |
| `fast=false` | 20 步，第 10 步后切换 | 4 | 8 | 不加载加速 LoRA，可逐镜填 `negative`，须另行试拍 |

可在任务顶层用 `models` 覆盖文件名。`high`、`low` 相对 `models/diffusion_models`，`vae` 相对 `models/vae`，`text` 相对 `models/text_encoders`，`lora_high`、`lora_low` 相对 `models/loras`。用真实的 I2V 权重，核对高低噪对应关系。找到文件或通过预检都不能证明已经完成推理。
