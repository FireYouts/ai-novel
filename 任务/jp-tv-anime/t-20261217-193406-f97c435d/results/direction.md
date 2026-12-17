# 作画与运动测试设计

[任务范围](../brief.md) · [原始摄影表](../../t-20261217-165543-d3a82dd2/drafts/film/timings.json) · [原始审片记录](../../t-20261217-165543-d3a82dd2/results/重制审片.md)

沿用 V3.7 原片、V3.6 H3 拍次与原始剪辑映射。仅测试问题段。刻意 Q 版和低机位缩短投影分别看待，不能比较坐高就推断绝对头身比。

| 内容 | 保持条件 | 候选及检查 |
|---|---|---|
| C1 指凳 | 金发、手套、手指朝下、茶桌在右 | 参考 C0 茶具，观察坐点、髋膝可读性、手指落点和器物数量。镜头拉远，属于改构图。 |
| E1 回身 | 原片倒坐向右、腿朝左、人物造型、窗景 | 参考 B0 腰背和坐点。先查胸腰朝向再拍。新旧 H3 对照固定模型、种子、指令、帧数和采样，仅换首图。观察姿势能保持多久，以及马尾、翅根、眼睛、手和脚。 |
| S02 训话 | 取 F104–125 的 22 个时间位置，首尾及闭眼姿势来自 scold 的 29、57、45 帧 | 两版重拍共用提示，首尾版与增加第 9 帧引导版互比。左栏放原剪辑同位置的未放大源帧。看眨眼、转头轨迹、收指和画风，独立重拍不沿用模型音轨。 |
| S02 与 S06 局部中割 | 时长与前后姿势固定 | 只替换两段各两格。比较运动补偿、RIFE 和局部合成。确认能保住头部之外的手指，分开评判开口时间、眼睑。 |
| 原生画面清晰度 | scold 源 20–30 和 back 源 0–20 共 32 帧，连续裁取两个固定区域 | 对比普通双三次放大、AnimeSR v2 与 Real-ESRGAN AnimeVideo-v3。看指尖和眼周，记录原始结构损伤是否修复。 |

## 检查依据

按 Toon Boom 的[关键姿势与中间姿势](https://docs.toonboom.com/help/harmony-20/advanced/paperless-animation/about-mark-drawing.html)及[物件尺度](https://docs.toonboom.com/help/game-studio-24/game-asset-editor/rigging/about-size-relation.html)检查运动、身体和道具。用[多图编辑](https://docs.comfy.org/tutorials/image/qwen/qwen-image-2-1)给原画增加姿势或道具参考。用 [H3 首尾帧](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-native)及[时间轴引导](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)控制中间动作。后者的公开示例用参考视频节点，本次使用本机项目已接入的 FL2VA 和 MiniMaxH3AddGuide 组合，效果以实测为准。

按[骨架叠图](pose/report.md)与[跨镜对照](layout/review.md)核查比例。手部穿帮、眼睛结构破损、同一器物变款、承重错误一律记录；大幅运动和亮度变化仅作定位依据。完整配音、动作入轨、全片审片和改默认流程均不属于本轮。
