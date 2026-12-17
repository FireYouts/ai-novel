# 日式 TV 动画高清补画与关键姿势返修

[制片入口](日式TV动画制作.md) · [《风从海上来》转头计划](../.agents/skills/jp-tv-anime/assets/finish.json) · [对照片](../任务/jp-tv-anime/t-20261217-071349-579c0b20/results/regression/exports/v002/film.mp4) · [带接点的对照图](../任务/jp-tv-anime/t-20261217-071349-579c0b20/results/regression/exports/v002/compare-001.png)

## 先确定问题在哪一层

锁定已通过的剪辑、转头、眼神、衣发、口型和混音。用原片检查镜头起止与相邻姿势。错动作、缺中割、错误视线或台词没对齐，回到原镜、摄影表或混音修。画面结构正确但清晰度不齐时再进本阶段。

| 情况 | 做法 |
| --- | --- |
| 原版达标 | 新任务在 `finish` 写明原版编号及理由，直接审这版。已有任务沿用快照。 |
| 整片偏软，眼睑和轮廓正确 | 在任务的 `drafts/finish.json` 只填 `{"source":"v001"}`。Real-ESRGAN AnimeVideo-v3 全片处理，原生 4× 再缩至 2×。 |
| 仍有重瞳、断线、眉眼粘连 | 圈出受损区域。优先从 Topaz Artemis LQ 2× 参照取单格或四格。补画只覆盖指定区域，全片以 Real-ESRGAN 底片为准。 |
| 测试裁区、蒙版或构图 | `mode: "preview"` 用 FLUX.2 [klein] 9B 试画 4 步。定稿改回 `"final"`，另建工作版，用 Qwen Image 2.1 画 25 步。 |
| 本机反复画错关键姿势 | 先拆成单张、缩小裁区或重选参考。必要时按作者授权手工用 GPT Image 或手绘返修，填明来源。工具不自动调用远端。 |

## V3.8 多图参考修首尾姿势

首尾原画已经出现躯干缩短、坐点漂浮或面部轮廓变化时，先用本机 Qwen Image 2.1 单张返修。把该时刻的原画作为 `<image1>`，在提示词里明确哪些动作、表情和机位必须保留。逐张指定其余图片只提供的依据，例如 `<image2>` 的骨盆与凳面接触，`<image3>` 的同转角脸型。优先用核准设定或通过的同角度原画。

在项目根目录调用 [tv_anime_ink.py](../tools/tv_anime_ink.py)。示例里的任务 ID、文件名、画幅和提示词按实际镜头替换。只需预览节点时运行到 `ink.graph` 即可。`generate` 会在本机串行启动独立工作进程，一次只出一张，已有同名目标会拒绝写入。

```python
from pathlib import Path
import json
from tools import tv_anime_ink as ink

root = Path("任务/jp-tv-anime/任务ID")
keys = root / "inputs/keys"
refs = (keys / "seat.png", keys / "face.png")
dest = root / "revisions/keys/v001/end.png"
prompt = (
    "编辑<image1>，保留当前低机位、视线、笑容、指向和马尾的运动方向。"
    "只参考<image2>的腰背长度和臀部与凳面的接触，让两膝衔接自然。"
    "只参考<image3>的下颌轮廓、眼距与额饰。画面中保持一人一凳。"
)
args = ("qwen", prompt, 1024, 576, 87051)
plan = ink.graph(*args, reference_count=len(refs))
result = ink.generate(keys / "end.png", dest, *args, references=refs)
with dest.with_suffix(".json").open("x", encoding="utf-8") as out:
    json.dump(result, out, ensure_ascii=False, indent=2)
```

主图决定画幅，宽高填 32 的倍数，保持原构图比例。额外参考传有序列表或元组，单张也写成 `(path,)`。全部使用单帧 PNG。编码器按各自尺寸取整到 32 的倍数。主图以外可接 0 至 15 张，这是本机节点的接口上限。16 GB 显存先从一张辅助参考试起，按需要裁到有效区域，逐项加图。Klein 不接附加参考。结果中的 `input_sha256` 对应主图，`references_sha256` 在有附加图时按传入顺序记录摘要。控制图和蒙版另传，不占参考序号。

首尾各用自己的原画做主图，保持同一套人物和道具依据。两张返修稿先做[跨镜作画检查](日式TV动画作画检查.md)，检验同一人的脸型、服饰和骨架能否连起来，尤其留意参考图的姿态有没有盖掉原表演。通过后再送入 H3，检查转身中段和动作接点。额外参考只用于这次单张编辑，不会给视频添加帧，也不写进 `drafts/finish.json` 的 groups。

## 先保留运动和结构

逐帧比较补画和它自己的高清底片。比如第 3 帧脸宽 496 像素，第 4 帧原本是 498 像素。如果合成后从 494 变成 482，画面看起来缩了 12 像素。扣掉底片向外的 2 像素，这一步额外缩了 14 像素。不能把相邻两帧强行调成同宽，转头、透视和摄影机推进本来就会改变宽度。建筑看墙角、屋脊、窗框；车辆看车身、轮轴和透视线；人物看鼻、耳、下颌和眼口的相对位置。原底片已经有跳变时，回到动作或底片阶段检查。

1. **划出可画区**。先在同一镜头内按动作分格。裁区包含完整结构和一些周边参照，但只让有问题的部位通过蒙版。闭眼或睁眼的整个睑线和虹膜要一起处理。不要在瞳孔中间截断，也不要让补窗玻璃的笔触改到墙角。衣发穿过保护区、形状改变或强透视变化时，缩短这一格的覆盖帧数。
2. **给千问轮廓参考**。控制图由每格各自计算，Canny 为白线黑底，lineart 为 XDoG 黑线白底。两者都是本地预处理。它们能约束画稿位置，也可能把脏线和模糊一起留住。缺陷本身就在边缘时，先试小裁区。控制图可选，单独使用逐格蒙版和检查也有效。
3. **保留蒙版外的真实运动**。涂黑处始终透出当前时刻的底片，不把参考姿势的整个背景贴上去。灰色控制过渡，白色仍受原有裁区羽化约束。可先用同一画稿试不同蒙版，避免把重新抽样造成的差异归给蒙版。
4. **查两次**。原画稿与导图逐格比较，记录在每组的 `draw.json`。再将实际编码后的视频与底片逐帧对照，包括同镜进出点。判定依据为最终可见的变化。被黑区遮掉的画稿错误不影响最终结果。未通过时保留检查片与报告，不生成新的可交付版本。

### 轮廓控制与逐格蒙版

使用本机 ComfyUI 的 `ModelPatchLoader` 和 `ZImageFunControlnet`。将 [Qwen Image 2.1 Fun ControlNet Union](https://huggingface.co/alibaba-pai/Qwen-Image-2.1-Fun-Controlnet-Union) 同名权重 `Qwen-Image-2.1-Fun-Controlnet-Union.safetensors` 放在 `models/model_patches/`。本次核验文件为 7,550,979,904 字节，SHA-256 为 `65d6b66d734da9e7ff5ef04e7db3a133553a52a3f29a7fcb3e9cce8fa21dcfcd`。运行 `doctor` 查看 `optional_control`，仅检查安装和权重头。脚本不自动下载模型。

在 `groups` 的对应组内按需加入以下字段。只查轮廓可单填 `"guard":true`。新任务由流程快照 `finish_geometry` 自动开启，旧快照不变。填 `control` 或 `matte` 也会开启检查。

```json
{
  "guard": true,
  "control": "canny",
  "strength": 0.85,
  "matte": "inputs/repair-mask.png",
  "inpaint": false
}
```

- `control` 仅限本地定稿千问，用 `canny` 或 `lineart`。强度默认 0.85，是本次试拍起点。保持提示词、采样种子和尺寸不变，再比较不同条件。可选 `inpaint:true` 需要同时指定控制图类型与逐格蒙版，会额外把蒙版和原图作为模型条件。无论是否启用，最终合成都应用逐格蒙版。
- `matte` 使用 8 位灰度 PNG，格序和原始导图一致。每格尺寸等于 `crop` 前两项。四格各 624×592 时，整张蒙版为 1248×1184。可单独给普通画稿或外部返修使用。原有 `mask` 仍是每格共用的中心与半径，二者同时设置时取透明度乘积。对照[人物蒙版](../任务/jp-tv-anime/t-20261217-084954-0e5fdc77/revisions/face/mask.png)和[建筑蒙版](../任务/jp-tv-anime/t-20261217-084954-0e5fdc77/inputs/building/mask.png)。
- `geometry.json` 中每组的 `first` 是第一个检查帧，`end` 不含末帧。将组内序号加上 `first` 得到片中帧号。横纵位移分别以裁区宽、高为单位。缩到 256×256 计算亮度梯度，用局部相关匹配估算整体平移、位移的 90 与 10 百分位差、相邻块共同出现的局部变形。相邻帧比较这些偏差的变化。当前将超过裁区 1% 的新增整体或相邻局部位移标为异常。阈值是本地试验值，不能保证识别所有微小变化。
- `insufficient_edges` 或 `insufficient_matches` 表示证据不足，先把裁区扩大到有结构的位置。拒收片保存在工作版的 `checks/vNNN/`。优先缩小白区、增加姿势或改用底片，保留失败结果再建工作版。过检后仍需看眼神、线条、肤色、重影、遮挡与动态，纯色、细线、遮挡和重复格窗尤其容易误判。

蒙版要与羽化裁区重叠，并且跟踪后仍有可画部分落在画内。`inpaint:true` 时每格都要有灰度达到 128 的有效像素。二值蒙版用 0 和 255。极细的白线可能在模型缩图时消失。合成后还会对蒙版内有足够结构的连通区域单独匹配，详见 `details`。分数低、可见面积过小或没有足够纹理时，不据此断定局部稳定，放大实看。已指定重复曝光的帧用同样停留的底片作基准。

复用已有清稿时，如果小区域清晰但位置略偏，可搭配 `matte` 加 `"shifts":[[1,2],[10,2],[2,6],[9,7]]`。每格一个整数位移，向右、向下为正，单位为底片像素。先按这一格的原图对齐，再叠加原有逐帧跟踪。此处数值对应[片头 D3 眼部试验](../任务/jp-tv-anime/t-20261217-084954-0e5fdc77/results/复核.md)及其[逐格蒙版](../任务/jp-tv-anime/t-20261217-084954-0e5fdc77/revisions/face/lineart-eyelid.png)，不能用整体移动修复脸宽或建筑缩放。蒙版也会随之平移，复核时要检查刘海、睫毛和窗框是否误入白区。

## 操作顺序

在仓库根目录执行。先完成普通 `tv_anime.py cut`。把 `$id` 设为制片任务 ID。工作版和成片版独立编号，每次以命令返回值为准。

```powershell
py -3 tools/tv_anime_finish.py doctor
py -3 tools/tv_anime_finish.py plan $id
py -3 tools/tv_anime_finish.py prepare $id
# 假设返回 revisions/finish/v001
py -3 tools/tv_anime_finish.py draw $id v001 --group 1
py -3 tools/tv_anime_finish.py draw $id v001
py -3 tools/tv_anime_finish.py compose $id v001
# 假设原剪辑为 v001，新成片为 v002，以下窗口仅适用于示例
py -3 tools/tv_anime.py inspect $id film v002 --focus 201 217
py -3 tools/tv_anime_director.py compare $id film v001 v002
# 实看、实听并填写 exports/v002/review.json 后
py -3 tools/tv_anime.py verify $id v002
```

- `doctor` 检查文件及依赖，不采样。主 Python 需 Pillow、NumPy 和 SciPy，PATH 中需可用的 ffmpeg 与 ffprobe，本机以 FFmpeg 9 验证。模型端使用带 CUDA、Torch 和 OpenCV 的 ComfyUI Python。可用 `TV_ANIME_COMFY_DIR`、`TV_ANIME_COMFY_PYTHON`、`TV_ANIME_UPSCALE_CACHE`、`WIND_TOPAZ_APP`、`WIND_TOPAZ_META`、`WIND_TOPAZ_DATA` 指定本机安装。缺可选模型只影响使用它的路线。
- `plan` 核对当前板、已选镜、混音和剪辑哈希，展示帧表、提示词与节点图。必须从普通剪辑版出发，禁止把补画版再次放大。已有高分辨率母片可选 `"base":"source"` 按原尺寸修补并用原片取参照。省略 `reference` 时带补画的双倍版使用 Topaz，指定 `"reference":"base"` 可直接从底片取图。
- `prepare` 生成独立工作版、底片、参照、每组的 `guide.png` 和逐帧位移。先看导图格序与姿势。组号从 1 开始。只做全片超分时跳过两条 `draw`。否则可先试一组，再不带组号续画剩余部分。脚本离线串行运行，不用开启网页服务，保留本组图稿、节点图和输入输出校验值。
- `compose` 将画稿按原曝光贴回，保持 24 fps、帧数和原 48 kHz 双声道 AAC 码流。新片、对照图、依据和待审表写入新 `exports/vNNN`。换计划、底片、画稿或剪辑时新建工作版。若要复核旧版，须恢复该版的计划和原剪辑依据。工作版 `plan.json` 包括展开后的设置和节点图，同目录 `finish.json` 保存原计划副本便于复核。

## 每组怎么填

[示例](../.agents/skills/jp-tv-anime/assets/finish.json)是 248 帧原片在 2048×1152 底片上的一个闭眼段。示例中的帧号、坐标、停留表只适合该剪辑。其他片从自己的摄影表填写。

- `crop` 为宽、高、左、上，均用底片像素和偶数。可选 `mask` 为相对裁区的中心 x、y 和两个半径，边缘羽化，避开耳坠、嘴和快速穿过的发束。多组按列表顺序覆盖。必要时拆组。只有局部平移时才用 `track` 在给定像素半径内逐帧对齐，填 0 关闭。角度或口型变化时另画新姿势。
- `cells` 按单格或四格横向阅读顺序填写。每格 `span` 用成片从 0 起算的帧号，包含起帧、不含止帧。`frame` 是区间内取样帧。四格区间必须连续且属于同镜。`eyes` 逐格填 `open`、`half`、`closed` 或 `keep`。闭眼仅画睫毛线。不要给整张四格统一加补瞳指令。
- `prompt` 写清角色、允许改的线、视线与光源。可选 `seed` 和 `size`，尺寸指整张图，建议约百万像素，宽高均取 32 的倍数。四格中的一个坏姿势可单独成组。外部返修时在组内另填 `"replacement":"inputs/fix.png","artist":"GPT Image","reason":"闭眼仍漏出虹膜"`，交入与导图格序、比例一致的单张 PNG，限定稿。
- `holds` 仅补充已在上游烘焙、需要整帧重复的帧号。例如填 204 表示第 204 帧沿用第 203 帧的完整合成。板上 `correction` 的连续同源曝光会按入出帧自动映射。禁止跨切点、拆开连续停留，或仅因脸不动就冻结仍在运动的围巾、海面和头发。

## 验收

先看每组 `compare-NNN.png`，上排底片，下排合成。列号见 `composite.json` 的 `comparisons[].frames`，含同镜前后接点。再原速看整片，逐帧放大风险段，静音看表演、只听混音、合看口型。对照原片填常规检查，并填写下表。每个补画组至少记录一条区间内的实看实听证据。仅超分时按实际情况说明哪些检查不涉及补画。

| review.json 检查 | 放大核查 |
| --- | --- |
| `eyelids` | 半睁虹膜被眼皮遮住，闭眼无瞳孔残留，视线和开闭时点保持原意。 |
| `skin` | 进出补画段时脸、耳、颈的色温、红晕和硬影连贯。 |
| `registration` | 发际、耳根、下颌、口型和衣领无漂移、重线或贴片边。 |
| `holds` | 重复帧时长正确，连续动作里没有新增停顿，发梢和衣物运动未被面部画稿遮住。 |

有跳变先把修补范围扩至自然姿势分界，或缩到只修眼睑。单帧好看仍需过接点复核。哈希与时间戳只能核对素材、声音和时序，不能代替画面验收。
