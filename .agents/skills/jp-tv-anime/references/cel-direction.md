# 现代日系 TV 动画赛璐璐作画与演出

先定一张可供全组对照的戏内画面。把角色放回实际背景，用成片大小看脸、手和关键道具，再挑动作中段最容易画崩的角度验证。每次返修都把新结果和这组图并排看。以下画法是本工作流的美术选择。

## 让角色在运动中仍像同一张设定

- **轮廓。** 外轮廓稍重，眼睑、下颌转折和指节有轻重收笔。头发先分前发、侧束、后脑三大块，标清分缝与露耳侧。转头经过正面时检查眼线弧度、两眼间距、耳根与鼻底的相对位置。远景减掉睫毛、衣纹细线，留下认人的剪影。缩到四分之一仍要一眼读出朝向和持物手。
- **色指定。** 给皮肤、头发、外套和关键道具各留固有色与第一层阴影色。阴影以干净的硬边大块概括体积，局部深影留给领口、发束叠压和握点。鼻侧、指节只留必要的短线。皮肤保持平涂，发亮面随发束转折，限制镜面高光。侧逆光可在局部轮廓用邻近色描线。把影色单独调冷暖，再与背景合看。
- **美术与摄影。** 背景允许手绘笔触、天空渐变、空气远近层次。人物背后降低纹理对比，避开穿脸的柱线。分清画面内会移动的物体和固定透视线。固定机位检查远处窗棂、立柱和地平线，运动机位检查近远景视差。轻微辉光留给真正发光处，合成后复核角色线条和影界。出现蜡面皮肤、整脸渐变、发丝闪烁、厚涂笔触爬过五官或塑料反光时退回原画或对应镜段。

以上分工参考[东映动画的制作工序](https://recruit.toei-anim.co.jp/recruit_grad/production/)和[色彩设计师石黑圭谈背景与影色](https://realsound.jp/movie/2024/05/post-1670331_2.html)。

## 动作和声画节奏

1. 先画出决定情绪的姿势，在无声、只有轮廓的情况下检查动作能否读懂。写明先动的部位、重心怎么走、哪里停、什么随后才停。把相邻原画和临时声音剪成动态分镜，先听呼吸与停顿，再定镜长。
2. 以 24 fps 时间线为例，试着让犹豫时的肩膀保持一张画，眼神先切换。转头主体可一拍二，快速经过侧脸的部分可一拍一，末端发束可以一拍三后停住。按实际回放调疏密。拍数描述每张画的曝光时长，生成模型不会精确执行逐帧指令。避免全片等间隔丢帧、强制补帧或反复眨眼填空。
3. 对白按实录或定稿音轨标呼吸、重读和闭口点。画外音必须明确说话者，镜内听者可只用眼神回应。跨切点让环境底声连贯，单听检查复读、错读、人物音色和摩擦声时机。后配对白时替换原人声，有混入对白的底声就另铺干净环境轨。

演出依据见[森田修平谈轮廓与关键姿势](https://cgworld.jp/interview/short-peace.html)及[Orange 谈表情、口型和逐镜调拍](https://cgworld.jp/article/202304-triguns2.html)。这些访谈来自动画 CG 制作，此处借用其判断节奏的方法。

## 把六类参考落实成可拍的首尾帧

按[日本创作者的六类参考分工](https://note.com/zundoka/n/nf10d480651d5)选取本镜需要的证据。下表用原创练习《站台失物》说明如何把参考信息画进最终画面。先做首帧，再在同一机位画出尾帧。输入首帧模式时，末姿可以只给作画检查用。

| 参考 | 首帧中能看见什么 | 中途或尾帧要守住什么 |
|---|---|---|
| 角色 | 成年女站务员，栗棕齐颌短发，藏青外套白衬领 | 从另一侧脸核对发缝、领角和下颌 |
| 空间 | 晴天放学后，站台立柱在左，光从画左上来 | 人物转过光源，投影随体面移动，立柱与光源留在原位 |
| 构图 | 站务员居左，画右给失主留空 | 失主一直在右侧画外，近景保持同侧机位 |
| 动作 | 右拇指与食指捏蓝色票夹下角，票夹在腰前 | 手腕带动票夹，越过画右边框后才松开 |
| 状态 | 合拢的蓝色票夹，封面浅色斜带一条 | 交还前无增减，收回的右手空着 |
| 衔接 | 上镜选用末帧留出视线到手的路径 | 下镜按实际握点、角度和指间遮挡重构近景 |

FL2VA 的首尾图是两张完整、同尺寸的单幅镜头原画。设定表、拼图、字幕、色卡和姿势箭头留在画外。跨景别另起一镜。两端差异大时先做关键中间姿势验证，必要时分段生成，以免模型在两个构图之间直接变形。

## V1 双镜试拍历史

新片参照 [V2 四段分镜](../assets/station-v2.json)。下列旧镜号 S02 对应新版 S03、S04，旧制片记录保留用于故障对照。

按[样帧基准](look.md)确定色彩关系。示例色指定用 sRGB。栗棕发 `#674442 / #432E37`，制服 `#344869 / #202D49`，肤色 `#F6E9DE / #E3B5A4`，票夹 `#438FDE / #285AAB`。斜线前后依次为固有色与一影。票夹应从制服前清楚跳出。色值给原画和复核用，视频压缩后检查相对色差和跳色。

下列是试拍计划。实测问题与处理意见见[本机验证记录](../../../../任务/jp-tv-anime/t-20261216-181615-de91738e/results/验证记录.md)。每镜单独生成 124 帧，24 fps，提示词使用生成窗口 5.17 秒。剪辑帧号从 0 起，含入点、不含出点。单镜均从 `[Shot 1]` 开始。`S01` 是工程镜号，`(S1)` 是说话人。依据 [H3 原生关键帧提示词格式](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/.agents/skills/h3-prompt-writing/references/base-en.txt)，本机原生节点只需在正向文本中写一次对齐行。更改帧数后用有效帧数除以帧率，更新尾帧对齐时间。

### S01 被叫住 · 首帧

平视固定腰上中景。站务员身体略向左，脸朝左，画面下沿看得清右手和票夹。P01 从站台远处传来 D01「等一下！」，约 0.5–1.4 秒。P02 眼先向右，头追上，肩随后。P03 认出失主，闭口微笑，垂眼看票夹。预取源帧 [0,120)，在视线落到手上时切。

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] Modern Japanese 2D TV anime, fine tapered lines, flat cel colors and crisp shadow shapes. A locked eye-level waist-up shot frames an adult female station attendant on the left of a sunlit platform after school. Her chestnut bob has broken peach shine bands. Her blue eyes have cyan lower arcs and clear catchlights. Thin colored outlines, warm ivory skin, hard neck shadow and a soft background. She faces slightly left in a navy jacket and white collar. Her right hand holds the lower corner of a closed blue ticket wallet with a pale diagonal stripe at waist level. Half a second in, an adult traveler off screen right (S1) calls once in a clear, hurried Mandarin voice: <d>[Chinese] 等一下！</d> The attendant's eyes dart right. Her head turns, then her shoulders follow. Her hair tips settle against her cheek. She smiles with closed lips and lowers her gaze to the wallet, her grip steady.
overall_soundscape: Distant train wheels and a soft breeze underlie a brief rustle of her collar.
non_diegetic_music: N/A
```

### S02 递还 · 首尾帧

固定手部近景。P04 首帧按 S01 选段末端重画，右手从左下入画。P05 右臂伸向画右，票夹完整出框，有一拍交接停顿。P06 尾帧空手收回，手指松开，袖口仍可见。预取源帧 [4,124)，检查裁去的起始四帧没有带走握点信息。两镜暂排十秒，若交接显拖沓，按动作删减等待。

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 5.17-second mark of the target video.

integrated_multimodal_description: [Shot 1] Modern Japanese 2D TV anime with thin ink contours and hard-edged cel shading. A fixed close-up on the sunny platform shows the attendant's navy cuff entering from the lower left. Her right thumb and index finger hold the lower corner of a closed blue ticket wallet marked by one pale diagonal stripe. Sunlight falls from the upper left. After a brief hold, her forearm extends toward screen right, carrying the rigid wallet in one smooth arc. The entire wallet clears the right edge. Her hand pauses beyond the edge for the exchange. Her empty right hand returns to the lower left with relaxed fingers and comes to rest. The traveler stays outside the frame. The exchange is wordless.
overall_soundscape: A light breeze and distant train wheels continue. Her sleeve rustles as her arm extends, followed by a soft leather scuff off screen right.
non_diegetic_music: N/A
```

## 用具体证据决定返修

逐镜先原速听看，再踏看转正脸、手与票夹出框、跨镜接点。记录源镜号和版本、实际时间或帧号、看到或听到的异常、保留项、只改的一项和回看结果。以下是假设故障。

| 观察 | 首先调整 | 复核 |
|---|---|---|
| D01 时站务员也张嘴 | 保持原画，把第一镜台词移到独立画外声轨，生成正文改为 `She silently listens with her lips closed, then glances right.`，删掉原说话句和对白标签 | 看嘴部开合，听叫声只出现一次且先于反应 |
| 转头过正面时脸型变窄、鼻侧出现油亮渐变 | 补正面中间原画，校正下颌和影界，用作分段接点 | 前后各看一遍，接点无跳形、重复停顿或影色闪动 |
| 票夹在画内融掉 | 保留近景机位，先把尾帧改成只剩袖口、整手已出画，收手另接。替换动作句为 `The wallet and her gripping fingers leave together through the right edge. Only the navy sleeve remains visible.` | 逐帧找票夹最后可见处，确认被边框遮掉，握点此前稳定 |

### 由本机草样调整下一轮

[首帧转头试验](../../../../任务/jp-tv-anime/t-20261216-181615-de91738e/results/S01-test.mp4)中站务员转头后张嘴，画外 D01 没有清楚生成。先决定这句声音归属，画外声可单独录制或合成，按定稿回贴。画面改成闭口反应时保留台词原稿与后期时码，只从本镜生成文本和 lines 移走 D01。

[首尾帧试验](../../../../任务/jp-tv-anime/t-20261216-181615-de91738e/results/S02-test.mp4)末帧确实空手，但蓝票夹掉出了下边框。验收要能指出物体最后可见在哪条边、最后由谁持有、何时脱手。对这种终点相同而过程可能不同的动作，先把途中最关键的握点画成分段接点。可单独试第一段。

> Her navy cuff travels horizontally to the right at a steady height. Her fingers keep the bottom corner pinched. The closed wallet stays level, its stripe fixed. At the end, its right half has passed the right frame edge and the fingers still grip the visible corner.

为这段准备同机位的半出框尾图。等第一段通过，第二段再拍完全出框、交接停顿、空手收回。按实际使用帧段衔接。此方案仍需重拍验证。
