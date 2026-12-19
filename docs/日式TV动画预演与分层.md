# 日式 TV 动画 V3.15 · 侧面预演与分层摄影

遇到落地、转移支点、踏上移动物体等动作，先用侧面简图检查脚接触了哪里、髋怎样下沉、膝往哪边弯、什么时候回稳。原画和拍次仍要在成片机位复查。遇到人物需要留格而背景、水花或道具还在动的镜头，可将实画的透明原画分层摄影，再经现有 `External` 入口试拍。

这两个工具互相独立，可按镜头选用。它们只读取绑定的任务，按命令写入新文件，均不改工作板、选片或审片结论。下文 `TASK` 替换为已有日式动画制片任务 ID。路径相对任务根目录，输出请使用新版本。全程 24 fps，镜内帧号从 0 开始，区间含入帧、不含出帧。

## 先排支点和关键时点

将下例保存为 `drafts/previz/S01/v001/pose.json`。十二帧内，台面向右移动 22 像素，升高 11 像素。两脚踩住台面，髋在 F5 降至最低，F11 回稳。想排第二人时，向 `actors` 增加另一位角色，引用同一个台面，按角色分别安排缓冲时点。

```json
{
  "schema": "tv-pose/1",
  "canvas": [320, 192],
  "frames": 12,
  "camera": [[0, 0, 0], [11, 11, 0]],
  "events": [[0, "接触"], [5, "缓冲"], [11, "回稳"]],
  "supports": {"deck": [[0, 0, 160], [11, 22, 149]]},
  "actors": [{
    "id": "A",
    "bones": [45, 43],
    "hip": [[0, 128, 74], [5, 138, 88], [11, 150, 64]],
    "legs": [
      {"id": "front", "knee": "right", "ankle": [[0, 145, 150]], "sole": [0, 10],
       "locks": [{"support": "deck", "range": [0, 12]}]},
      {"id": "rear", "knee": "right", "ankle": [[0, 110, 150]], "sole": [0, 10],
       "locks": [{"support": "deck", "range": [0, 12]}]}
    ]
  }]
}
```

```powershell
py -3 tools/tv_anime_pose.py TASK drafts/previz/S01/v001/pose.json --report drafts/previz/S01/v001/check.json --preview drafts/previz/S01/v001/pose.mp4
py -3 tools/tv_anime_pose.py TASK drafts/previz/S01/v001/pose.json --fixed --report drafts/previz/S01/v001/fixed.json --preview drafts/previz/S01/v001/fixed.mp4
```

省略 `--preview` 只算坐标，省略 `--report` 将报告打印到终端。`--fixed` 将观察位置固定在首帧，便于分辨是人动还是镜头动。骨架片标有 `POSE ONLY`、镜内帧号和事件序号，仅用于预演。绿点为锁住的鞋底，白点为膝，黄线为重心参考点最近半秒在场地里的轨迹。

| 数据 | 怎样使用 |
| --- | --- |
| `hip`、`ankle`、`supports`、`camera` | 轨迹点写成 `[帧,x,y]`，严格递增。世界坐标向右、向下为正，单位为像素。关键点之间线性移动，两端外维持最近的位置。画面坐标由世界坐标减去摄影机左上角位置得到。 |
| `bones`、`knee` | 依次给大腿长、小腿长。先定髋踝，再用两个定长圆的交点求膝。踝在髋正下方时，`right` 取向画右弯的解，`left` 取另一侧。每条腿可用 `hip_offset` 设置相对骨盆的二维偏移。 |
| `sole`、`locks` | `sole` 是踝到鞋底接触点的固定偏移，默认零。锁定期间保持第一帧相对台面的横向位置，鞋底跟随台面高度。腾空时不填锁定区间，按 `ankle` 排轨迹。写明落脚与离地两侧的踝位置，核对解锁时的速度。 |
| `center` | 可单独给出估计重心的轨迹。省略时以髋代替，报告标为 `hip_proxy`。报告的 `center_gap_x` 是参考点投影到各承重脚接触点横向区间的有符号间距。负数在左，正数在右，区间内为零，腾空为 `null`。单脚只有一个接触点。 |
| `events`、`deepest` | 手工标注接触、受力、制动、回稳等实际事件。报告独立找出髋或指定重心的最低帧 `lowest_center`、最高帧和每条腿屈膝最深的帧。伸直是 0 度，屈膝角随弯曲增大。对照时同时看事件前后和真实拍次。 |

本例 F5 前踝应在 `[155,145]`，两脚支撑点横坐标为 `[120,155]`。切换机位后，世界坐标和骨长应相同。若把第一个髋点高度从 74 改成 20，F0 髋踝间距超过两段骨长之和，报告会列出 `unsolved`，骨架保留红色端点并断开该腿。若锁定区间起点或明确写下的踝关键点与支点冲突，会出现 `lock_mismatch`，报告保留输入与锁定后的坐标。两种情况都在输出诊断后返回退出码 1。应先复查骨长、脚位和髋的轨迹。

此处只解二维侧面腿部和水平支撑面的平移。视角缩短、斜面旋转、躯干扭转和真实质量分布需要另用合适的侧视、三维预演或动作参考判断。`issues` 为空仅表示所给几何约束可解。重心短暂超出支点、屈膝角较大或特定留格都要结合受力和表演意图判断。

## 分开安排人物曝光与连续运动

给角色准备已核过姿势的 RGBA 透明原画，配上有余量的底图、独立道具层。将下例保存为 `drafts/layers/S01/v001/sheet.json`。示例底图最少 342 × 192，需要向左移动 22 像素后仍能铺满。人物可在相同的 192 × 160 透明画布上作画，脚底贴画布下沿，平台顶边对齐台面。制作时换成镜头实际画幅、姿势、帧数和画层。

```json
{
  "schema": "tv-layers/1",
  "canvas": [320, 192],
  "frames": 12,
  "camera": [[0, 0, 0], [11, 11, 0]],
  "layers": [
    {"id": "lake", "role": "background", "cells": [["inputs/plates/lake.png", 12]],
     "track": [[0, 0, 0], [11, -11, 0]]},
    {"id": "deck", "role": "prop", "cells": [["inputs/plates/deck.png", 12]],
     "track": [[0, 0, 160], [11, 22, 149]]},
    {"id": "A", "role": "character",
     "cells": [["inputs/plates/touch.png", 3], ["inputs/plates/load.png", 4], ["inputs/plates/rise.png", 5]],
     "track": [[0, 0, 0], [11, 22, -11]]}
  ]
}
```

- `layers` 从底到顶绘制。背景 `background` 可用 RGB 或 RGBA，人物 `character`、道具 `prop` 和特效 `effect` 需要带透明区域的 RGBA。所有图均为单张 PNG。画层 ID 不重复。
- `cells` 每项为 `[PNG,连续帧数]`，每层独立填满全镜。某段完全不出现可写 `[null,帧数]`。水花、衣摆或道具要逐帧改变轮廓时，按一帧一张排入实画序列。
- `track` 是图像左上角在场地中的平移轨迹。省略时固定在原点。`camera` 与预演格式相同。每帧分别计算各层位置，减去摄影机位置后取整，按原尺寸合成。多层模式不缩放、扭曲或补画人物关节，画面漏底会标明帧号。
- 例中 F3 和 F7 更换人物原画。平台和人物同步平移，背景继续移动。原画数量和曝光长度仅演示格式。原速看落脚、压低与回弹，若缺少受力过程，应补姿势或改拍。

```powershell
py -3 tools/tv_anime_layers.py TASK drafts/layers/S01/v001/sheet.json inputs/render/S01/v001.mp4
py -3 tools/tv_anime_layers.py TASK drafts/layers/S01/v001/sheet.json inputs/render/S01/v001.mp4 --verify
```

第一条命令用 CPU 编码 H.264 无声源片，核验画幅、帧数和 24 fps，并在同目录写 `v001.layers.json`，保留摄影表签名、素材哈希、层序、逐帧曝光与画面坐标、成片哈希。第二条命令重新计算并核对记录，不重拍。修改画层或摄影表时改用下一版路径。

接入 [tv-cel/2 工作板](../.agents/skills/jp-tv-anime/references/production-board.md) 时，保留本镜导演信息与参考资料，将 `engine` 设为 `{"mode":"External"}`，`source` 指向 `inputs/render/S01/v001.mp4`，核对镜头画幅与 `frames`，按实际选段设置 `use`。示例全用是 `[0,12]`。移除 H3 的 `seed`、`first`、`last`、`guides` 和模型参考组。

V3.15 新任务对应 `direction.route` 选 `External`。核对实片后，`blocking.events` 的 `file` 写入实际 MP4，`frame` 采用实片源格。本例可查看 F0、F5、F11，按实际所见记录。准备拍次时会复核同名分层记录和素材。另审对白和拟音，片源校验不会代替[运动复核](日式TV动画运动复核.md)。

## 一幅画内重新取景

[试验一](../任务/jp-tv-anime/t-20261219-075754-dfa658f1/results/谁在等她开口.mp4)与[试验二](../任务/jp-tv-anime/t-20261219-075754-dfa658f1/results/她在等谁.mp4)只改变起幅，后者先让观众看到等答案的人。两条片都是 72 格、24 fps 的无声构图试验，取自同一张已选工程的原画，未覆盖原镜。下例为试验一。

```json
{
  "schema":"tv-layers/1", "frames":72, "canvas":[896,512],
  "framing":[[0,763,254,896],[15,763,254,896],[47,0,0,1659]],
  "layers":[{"id":"layout","role":"background","cells":[["inputs/S16-24.png",72]]}]
}
```

- 在制片任务内用 `py -3 tools/tv_anime_layers.py TASK inputs/视线摄影表.json results/取景.mp4` 输出，追加 `--verify` 核对。任务里需有对应底图和摄影表。无声源片按 External 接到工作板，实际选图登记 `poses` 的 `slot=render`，同期声从原时码独立接回。
- `framing` 用 [镜内源格, 左, 上, 取景宽]，从 0 起按原图像素取景。高按成片比例推导，两点间平滑起停，相同框留画，末框保持到底。本例 F0–15 留住特写，F47 看见双人后留到 F71。底图需覆盖每个取景框，最小框不能小于输出。只支持单张完整底图，不同时使用 track 或 camera。多层表沿用原曝光与平移。
- 等比例取景不创造侧脸、视差或新的遮挡关系。人物转身、躯干受力或镜头绕到身后时，按剧情另做角度和作画。若推拉没有带来信息且抢走表演，改回固定镜。

## 用临时数据复验

```powershell
py -3 -m unittest tools.tests.test_tv_anime_pose_layers -v
```

测试使用临时目录中的几何坐标、透明色块和 FFmpeg 短片，检查定长、支点、不可达姿势、机位、逐层曝光、漏底、溯源和 `External` 实际导入。无需建制片任务、连接 GPU 或启动采样。
