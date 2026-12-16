# 难镜、逐镜和终片的三次复核

程序核对文件、版本和记录完整性。是否像本人、动作是否成立、声音是否自然，必须以本版实际视频和声音为准。无条件看听时标明未审，禁止自行填写通过。只有记录者实际完成了对应检查才能设置 `passed` 为 true。无需把内部检查变成对用户的逐项审批请求。

## 一、先试最容易失败的一镜

按[本机流程](local-wan.md)生成单镜，以下示例使用[示例交接表](../assets/handoff.example.json)，试镜 S02，输出目录为 shots。目录和镜号换成本片的实际值。文件名相对记录所在目录，Windows PowerShell 用 UTF-8。

```powershell
$skill = 'D:\Tools\produce-cn-shorts'
$rev = 'D:\Shorts\本集\r01'
$review = "$skill\scripts\review.py"
$env:PYTHONUTF8 = '1'
Set-Location -LiteralPath $rev
python -B $review trial-new handoff.json trial.json shots/S02.mp4 --route wan
```

在原速下先播放，按需把所涉干声对齐试片试听，查看关键帧和前后数帧。可以用下列命令导出原尺寸帧、顺序索引和缩略拼图。帧号从零开始，按**当前输入片段**计数。下面示例假设视频至少有 65 帧。若还没确定动作在哪，先用[动作定位](render.md)。

```powershell
python -B "$skill\scripts\sample_frames.py" shots/S02.mp4 --frames 0,15,30,31,32,33,34,49,64 --out inspect/S02-v1
```

在 trial.json 分别填 `movement`（哪几帧起手、接触、收势）、`continuity`（身份、手别、道具和下镜衔接）、`hook`（观众在哪一刻懂了，是否提前露底，口型测试还要写实听结果）。只见到两张好看的起止画面不能放行。确认合格后设置 `passed`，再运行检查。未通过就记录原因，修一处主要变量再试，换新文件名并更新 edit.json 中的 trial_review。

```powershell
python -B $review trial-check handoff.json trial.json
if ($LASTEXITCODE -ne 0) { throw '先返修试镜再扩大制作' }
```

- `wan` 用于本机脚本的真实输出，和同名 .wan.json 对照。如做了后期处理，`file` 指处理后文件，在 edit.json 镜头行用 `raw` 指向原片。trial-new 则加 `--raw shots/S02.mp4`。保留原始文件和记录。
- `supplied` 只用于用户已提供的可用视频。`alternative` 用于约定的同等质量替代制作方式，必须先试同一路线。`insert` 只用于交接表已标记的纯插镜。非 Wan 路线用 `--basis` 和镜头行 `basis` 写清可追溯的依据。普通立绘不能算用户提供的表演视频。不可改标签绕过失败。
- 试镜原片可以比最终镜头短。冻结交接表或试镜文件变化要重新复核。整集多条生成路线分开试验，脚本单份正式清单支持一条主要表演制作路线加现有素材和物件镜。多个独立动画工程请用专业剪辑工程汇合，逐项保留同等复核记录。

## 二、实际看镜和听声

在[制作清单](render.md)中填入实际使用的相对文件路径、来源、帧数、时间和声源。先确认 `voice.py --inspect --edit` 所测的是同版实声。可以先用 `--draft` 合成整片，检查接缝与节奏，再创建本版审核表。

```powershell
python -B $review new edit.json
```

在 review.json 中逐项填写。每项通过才改该项的 `passed`。

- `shots[].evidence` 写镜号内的实际时间码、看到的变化、不能提前发生的动作、与相邻镜的接缝。留白或定格须明确其用意。若只有相机移动、人物没有起手过程，退回制作。
- `takes[].listening` 核对说话人、原句、语气、声源和句尾。`lip_sync` 记录入声、关键闭合、停顿及收口，或实述该句画外与对手的反应。禁止对没有露嘴的画面报已对口型。
- `independent_review` 记录独立看片结论、问题和复验情况。只具备分轮自审条件时如实说明。原速看完仍要解释笑点，回到最早漏掉的动作修。确认整版后再改最外层的 `passed`。

```powershell
python -B $review check edit.json
if ($LASTEXITCODE -ne 0) { throw '请核查对应镜头或对白的版本和审片记录' }
```

同一版的记录不得覆盖。更新 edit.json 前先为新表指定未使用的 review 文件名。保留旧版清单。变更素材、干声、底音、剪点或试镜记录后重新创建审核表，复核变化及相邻部分，复用其余有依据的观察。不要手填文件指纹。

## 三、核验正式导出文件

按[正式合成命令](render.md)导出。脚本另存同名 .export.json，关联清单、审片表、视频及字幕。只有本次正式导出可用这套终验。预演不能靠改名进入终验。

```powershell
python -B $review final-new edit.json movie.mp4
```

打开实际 movie.mp4 和 movie.qc.json。检查解码结果及技术警告，原速看完填 `playback`，静音辨认核心动作填 `silent_view`，闭眼逐句复听填 `audio`，慢放接触和接缝填 `cuts`。纯无声片也说明无声意图和复核结果。确认通过才改 `passed`。

```powershell
python -B $review final-check edit.json movie.mp4
```

任一处不符保留为待核或返修版。用不同文件名重新导出复验。文件指纹能发现常见的误用旧版，不能自动证明审片意见为真。
