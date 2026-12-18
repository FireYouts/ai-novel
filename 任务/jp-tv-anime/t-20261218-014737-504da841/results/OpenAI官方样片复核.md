# GPT‑6.3 Astra 的官方短片，解决了哪些动画问题

[回看本片](样片对照.html) · [本片的四类问题](动画质量复盘.md) · [OpenAI 官方展厅](https://developers.openai.com/showcase/videos?model=gpt-6.3-astra)

**最值得学的是把运动中不能丢的关系，做成可以控制、也可以检查的东西。** 例如“手指因接触而弯曲”“拉环被扣住后才移动”“角色等待时摄影机停下来”。当程序只能控制整只手的平移时，模型再会审片也无法靠调这条平移曲线补出指节弯曲。

[模型说明](https://developers.openai.com/api/docs/models/gpt-6.3-astra)列出的输出模态为文本。[发布说明](https://openai.com/index/introducing-gpt-6-3-astra/)介绍了结合视觉推理、编程和反复渲染制作动画的能力。[动画指南](https://developers.openai.com/api/docs/guides/latest-model#code-driven-animation)特别要求描述运动方式，复查渲染后的帧间运动，例如承重脚在下一步前保持着地。Blender、WebGL 属于可选实现。不能由此推断所有作品都用同一套引擎或已有通用的解剖、物理保证。

## 先看三个最有辨别力的片段

片名链接为制作记录，时间链接为官方 WebM 选段。播放器不支持定点时可在展厅手动定位。

| 看什么 | 实际观察 | 能确认到哪里 |
|---|---|---|
| [The Bell Fishers](https://developers.openai.com/showcase/the-bell-fishers) · [32.25–33.5 秒](https://cdn.openai.com/devhub/showcase/the-bell-fishers/film-136cf6344342.webm#t=32.25,33.5) | 裸手接近拉环，指尖逐渐蜷曲，扣住后横向抽出插销，钟锤随即摆动。[约 12 秒](https://cdn.openai.com/devhub/showcase/the-bell-fishers/film-136cf6344342.webm#t=11.9,13)另一只手戴厚手套，开始时已握住推杆。 | 前一段能核实关节相对手掌发生变化，后一段主要展示手和推杆同步。前一段指尖弯入环内后受遮挡，无法逐指证明无穿插。本次未见和本片同样明显的固定手形平移。 |
| [Two Taps](https://developers.openai.com/showcase/two-taps) · [22–25 秒](https://cdn.openai.com/devhub/showcase/two-taps/film-16b75469e414.webm#t=22,25) | 小机器人失衡，大机器人放开篮子，伸臂接住。轮子遇到凸起，身体随之偏转，手臂从弯到伸。动作可连着看清。 | [约 76–82 秒](https://cdn.openai.com/devhub/showcase/two-taps/film-16b75469e414.webm#t=76,82)由局部切到双方，停下来等回应。官方记录先在 Blender 排机位和动作，再渲染。机器人可检查连杆和支点，不能代替人体样本。 |
| [Strata](https://developers.openai.com/showcase/strata) · [约 2 秒](https://cdn.openai.com/devhub/showcase/strata/flight-5f92b497f361.webm#t=1.75,2.25)、[6.5 秒](https://cdn.openai.com/devhub/showcase/strata/flight-5f92b497f361.webm#t=6.25,6.75)、[9 秒](https://cdn.openai.com/devhub/showcase/strata/flight-5f92b497f361.webm#t=8.75,9.25) | 官网可下载的 12 秒版，分别从粒子画面切到晶格、电路板切到机柜通道、通道切到园区。三个位置都能看到相邻画面直接换景。 | 页面目标是连续拉远。这个公开版本没有全程呈现连续的空间路径。它可能是展示剪辑，不能用它断言其他版本也这样。硬切与连续动作缺帧是两件事。 |

## 另外三片怎样处理物理与机位

- **[After the Rain](https://developers.openai.com/showcase/after-the-rain)**　[2.2–4 秒](https://cdn.openai.com/devhub/showcase/after-the-rain/film-v1.webm#t=2.2,4)水滴从叶尖拉长、脱离、下落，在碗沿摊开。[30–35 秒](https://cdn.openai.com/devhub/showcase/after-the-rain/film-v1.webm#t=30,35)鱼跃出时有水珠，身体从仰起转向下扎，入池后有水花和气泡。制作记录专门提出增加雨滴重量感、改善转场。说明他们也要处理同类风险。没有初版同段，无法量化修改幅度，也没证据表明用了完整流体求解器。
- **[The Little Door](https://developers.openai.com/showcase/the-little-door)**　[70–76 秒](https://cdn.openai.com/devhub/showcase/the-little-door/film-efd66a772a34.webm#t=70,76)小鱼、鲨鱼和狭窄入口依次成为注意中心。大小差异解释了谁能穿过。快速追逐局部贴边，初看有一会儿需要重新找鱼。[约 92–100 秒](https://cdn.openai.com/devhub/showcase/the-little-door/film-efd66a772a34.webm#t=92,100)视线随水面附近的鳐鱼上移，再交代岛屿。官方分开调整眼口时序、快慢和过切动作。是否全程按同一水流解算，提示词不能证明。
- **[Vesper House](https://developers.openai.com/showcase/vesper-house)**　[14–24 秒](https://cdn.openai.com/devhub/showcase/vesper-house/film-8add4ed4b96b.webm#t=14,24)由外部接近玻璃，雨滴变清楚、室内变虚，焦点随后落回沙发与桌面。清晰度的变化让人知道镜头经过了哪一层。全片还有其他切镜，只有指定段落在演示穿窗。

另查了《The Bell Fishers》[23.46 秒前后](https://cdn.openai.com/devhub/showcase/the-bell-fishers/film-136cf6344342.webm#t=23.1,23.9)和[28.96 秒前后](https://cdn.openai.com/devhub/showcase/the-bell-fishers/film-136cf6344342.webm#t=28.6,29.4)。水面先遮住主体，之后能重新辨认钟与缆绳，明暗确实突然改变。画面支持穿过水面这一解释，单凭亮度突变无法判定漏帧，也无法验证全程没有暗切。

## 为什么我们这次没有解决

| 问题 | 本片实际选择与后果 | 可以移过来的做法与复核 |
|---|---|---|
| 流畅性 | [摄影表](../drafts/timing.json)为去掉变形，把 25.875–26 秒排成源 42、46、46、50。姿势突然前进、停一格、再前进。[原复核](S08/v001/review.json)接受了短促转折。 | 借鉴《The Little Door》，单独复看动作怎样穿过切点。镜内缺姿势先补中间动作或重拍，镜间动作复位先换切口。同速连看前后，保持同一帧率再比较。 |
| 物理可信度 | [合成程序](../drafts/master.py)用物体位置反推指尖，能保证贴住，却没有独立表示指节如何受力。片尾[运动公式](../drafts/film.py)让两主体缩小、横向间距不变，若要等距远去就会像在分开。 | 学《The Bell Fishers》把同一动作的尺寸、速度、介质与机位一起排。先锁谁带动谁、支点在哪里、何时脱离，再看环境变化。比如接触前物体是否先动，脱离后还会不会被指尖带走。 |
| 运镜 | [人物试拍](../drafts/camera.py)主要用固定机位。后期 S06 的背景和主体位移在画幅中同向相加，峰值由固定机位估算的 26.26 增至 33.40 像素/帧。静物、窗框和灯塔都左移 264 像素，能表现平摇，难表达横移纵深。 | 学《Two Taps》先排主体与摄影机，保留等待时的静止。试一版锁机、一版移动，比较观众何时看到新信息、视线是否追得上。移动有代价，先说明它为这场戏带来了什么。 |
| 人体结构 | [手部绘制函数](../drafts/master.py)共用固定轮廓，只有整手位置、角度、比例等可调。4.71 和 19.04 秒的掌体、指根和屈指关系已经难读。换 H3 模型不影响这段程序画出来的手。 | 先在关键姿势上验掌块、指根、指节和遮挡。再看接近、触碰、受力、释放四个时刻。二维可以分姿势作画，三维可以关节驱动。两者都要在最终机位检查轮廓。 |

**手部最有用的源码证据来自社区。** OpenAI 展厅收录的 [Peter Gostev《Twelve Steps from the Sea》](https://developers.openai.com/showcase/twelve-steps-from-the-sea)有[制作笔记](https://github.com/petergpt/cpp-3d-styles/blob/main/films/twelve-steps-from-the-sea/PRODUCTION.md)和[拥抱段代码](https://github.com/petergpt/cpp-3d-styles/blob/main/films/twelve-steps-from-the-sea/tree/family.hx#L510-L648)。代码用肩、腕和两段骨长确定肘的位置，按变化的衣料表面放置手掌与指尖，给不同手指安排不同的长度和蜷曲开始时间。两边都有代码，区别在于哪些部位能相对运动、哪些接触必须保持。这部只核对制作资料与代码，不算入六部官方署名成片，也不能据此推断《The Bell Fishers》使用了相同实现。

**我们已有能用的办法。** [站台交接实测](../../t-20261217-041327-cd88f6af/results/对照复盘.md)中，同一镜加入连续运动参考后，交接顺序改善，手指仍有重影。直接按预排姿势渲染的候选保住了先抓稳再松开。只有一个镜头、一个种子，仍足以支持先做小段验证。下一轮建议固定 24 fps、角色、时长和切点，先单改姿势，再单改机位。动作丢失、关节接不起来或目标更难追，即使单帧更漂亮也退回。审核要区分画面是否符合计划和观众能否看懂。

## 这次怎样核对流畅性

同一方法扫描六部官网公开 WebM 和本片 v001。通过公开流读取画面，分时抽看全片，关键位置加密到逐格。未做七片全程实时连播，未评价音轨，也未进行盲测。只使用官网公开版本，原始工程与母版的曝光方式未知。

| 版本 | 时长约 | 帧率 | 本次扫描帧数 |
|---|---:|---:|---:|
| Two Taps | 90 秒 | 24 | 2160 |
| The Bell Fishers | 40 秒 | 24 | 960 |
| Strata | 12 秒 | 24 | 288 |
| Vesper House | 50 秒 | 24 | 1200 |
| After the Rain | 76 秒 | 60 | 4560 |
| The Little Door | 107 秒 | 60 | 6420 |
| 第二艘船 | 30 秒 | 24 | 720 |

为找出与本片相同的“突然变化、停一格、再突然变化”，把每帧缩至 224 × 112 灰度图，计算相邻帧像素绝对差的平均值，灰度范围 0–255。连续三个值中间小于 0.1、两边都大于 10 时标记。**本片 F621→624 的三次变化为 26.19、0.02、20.89，六部公开样片均未触发。** 两边阈值放宽到 5 结果相同。24 fps 的《Two Taps》也有长时间低变化画面，停留本身不代表卡顿。

这是针对已知现象设计的定位法，只有一项问题上的反例价值。它会漏掉局部手指变形、始终移动的背景下的人物停顿，也可能误报故意的一拍二。不同原生帧率直接比较变化量有局限，故以同为 24 fps 的四部为主要参考。[官方视频理解指南](https://developers.openai.com/api/docs/guides/tools-video-understanding)也以弹跳落在两个采样点之间为例，说明快速接触要缩小时间窗再看。以上没有测出某个模型的成功率，不能外推日式二维人物戏已解决。
