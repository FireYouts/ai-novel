# 日式 TV 动画 V3.2 高清补画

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
