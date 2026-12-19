# 日式 TV 动画 V3.15 · 自然演出与动作连续性

V3.16 先读[导演分镜](日式TV动画导演分镜.md)。先决定要让观众看见什么、留住哪些部分，再在本页落实风险与技术路线。

适用范围以任务内 `workflow.snapshot.json` 的 `natural_direction.schema = tv-natural/1` 为准。旧任务保持原快照。验收优先核对人体、动作和连续性，随后是机位、表演、画面细节和效果。每镜只突出一件观众需要读懂的变化。剧情、台词、镜序、构图和已选用的创意沿用作者决定。本文中的制作记录由 Codex 填写，作者无需改格式或另填表格。

## 从剧本到技术板

1. 按[接稿与分镜](日式TV动画从故事到成片.md)原样登记来稿。已有分镜保留原件。只有剧本时，在分镜审查稿里说明主要动作、幅度、机位和制作方法。逐句对照原稿，尤其检查程度和先后关系。一个“屈膝”不能默认为“同步深蹲”。修改原设计时先标出受影响的镜号，沿用作者决定。
2. 只要分镜或三视图时仍在所委托阶段停止。继续制片时，导出的 `board.draft.json` 保留原剪辑时长和待决字段。转录时填写各镜 `direction`，确定技术路线，再补实际源格和输入。可用 `tools.tv_anime_staging.choose_route(shot, direction)` 生成工作副本。已有板保留原文件，在工作副本上补充判断。不要将未审核的示例当作正式选片。
3. 按[人物表演](日式TV动画人物表演.md)听对白，给眼神、转身、回应留出时间。日常对话优先固定机位，人物移动时尽量只沿一个方向平稳跟拍。机位移动必须说明揭示的信息和停点。人物动作和运镜同时复杂时比较同一动作的锁机版。

| direction 字段 | 拍摄决定 |
|---|---|
| intensity | A 眼神呼吸，B 日常抬手转头，C 起身奔跑等全身运动，D 跳跃跌落等大幅受力，E 有意夸张的喜剧表演。D、E 需另填 justification，说明剧本或演出依据 |
| focus、camera_reason | 主体从什么状态变到什么状态，机位为什么保持或移动 |
| risk | simple 基础，body 全身或承重，interaction 接触交接，camera 运镜或匹配剪辑，effect 道具和特效。选最需要验证的一类。若选其他类别仍有全身承重，加 weight_bearing 为 true |
| route、route_reason | FL2VA 适于首图及定时姿势，Ref2VA 可输入连续动作参考，External 可用于程序、三维或分层摄影。说明选法，同 engine.mode 一致。不要仅为多样性更换引擎 |
| pilot | 实际代表镜号。每个风险类别和路线组合选择同一代表。如组里有 D/E，代表也要覆盖大幅度动作。基础镜可沿用全片主试拍。各组代表填自己，工作板 pilot 指向主试拍 |
| cuts、cut_reason | 可选。镜内计划硬切按源帧列切后第一格，填写分镜依据。转场和位置要对得上，不要用它掩盖生成跳变 |

## 从预演到原画

先按动作的起因、接触、最大屈伸和回稳排节拍，运动可跨镜。全身受力或接触镜先看侧面与最终机位剪影。踝、膝、髋保持连接，躯干能解释支撑和拉力。需要时用[定长骨架和分层工具](日式TV动画预演与分层.md)。再独立做一次作画监督，按剪影、关节、重心和透视检查整个人，之后再修脸、手、服装和线色。大幅动作宜比较两至四种粗姿势。沿用作者指定画稿时记录原稿来源和局限。

在原有每镜 `key_review`、`keys_ok` 之外填写 `blocking`。以下是待审核的 S40 设计示例。文件为待制路径，须在最终板同时填写实际的 first 和 guides，保留原任务不变。

```json
{
  "direction": {
    "intensity":"D", "focus":"锚刃托住人，屈膝后回到迎浪高度",
    "camera_reason":"贴水跟随刃口，让落脚和浪向同框",
    "route":"FL2VA", "route_reason":"用定时姿势约束先后落脚与回稳",
    "risk":"body", "pilot":"S40", "justification":"锚由水下升起，两人由被拖行转为承重"
  },
  "blocking": {
    "approved":false, "silhouette":"", "camera_match":"", "joints":"", "support":"",
    "recovery":"", "previz_match":"", "art_prompt":"", "pose_choice":"",
    "events":[
      {"frame":0,"file":"inputs/S40/00.png","action":"提索，身体尚未承重"},
      {"frame":30,"file":"inputs/S40/30.png","action":"先落脚"},
      {"frame":35,"file":"inputs/S40/35.png","action":"第二人接触，第一人缓冲"},
      {"frame":40,"file":"inputs/S40/40.png","action":"第二人缓冲"},
      {"frame":48,"file":"inputs/S40/48.png","action":"回稳，接下一镜"}
    ]
  }
}
```

- 全部镜填写 silhouette 和 camera_match，检查最终裁幅中的主体轮廓与运镜。非基础镜另填 previz_match、art_prompt 和控制时点。art_prompt 记录实际原画提示，已有稿或程序源填写对应的原图或渲染依据。发现动作或机位加重时，先还原分镜要求。确有创意依据或术语误报时，在 amplitude_check 留下原句和对照结果。文本检索仅提示部分风险词。
- 多轮原画有提示日志时，填 blocking.prompt_log 指向任务内 JSON 数组。逐项保留 file、prompt、refs 文件名列表和可选 sha256。系统从实际首尾图、guide 和参考图反向检查关联原画，避免最后一轮只改手指时漏掉初版动作。保留创作原始提示，原图变化后重新对照。
- body、interaction 和另标承重的镜头填写 joints、support、recovery。交接近景只检查入画的肩肘腕和交物先后。D/E 人体镜另填 pose_choice 说明比较结果。核准后才能写 approved 为 true。主动退回时保持 false。
- events 使用源格，严格递增且落在选段内。复杂人体镜至少三处不同动作依据，覆盖起势、受力或回应、回稳或出镜。简单镜可无事件。事件文件必须实际绑定该格的首、尾、guide，或实际送入的 ref_videos、External 源片。引用参考视频时 ref_frame 可记录对应参考帧，默认同源格，超出后端实际保留区间会退回。非定时参考图仍可用于造型。预演展示片含字幕栏，不能直接充当动作输入。
- 可在 blocking.pose_sheet 绑定侧面骨架表，时长等于选段，事件按选段内相对帧登记。prepare 会核算支点冲突、可达性和事件映射，变更骨架会使原选片失效。External 有同名 .layers.json 时会检查摄影表、底图和渲染片的来源。首次接入 Ref2VA 或 External 时仍按[既有原画登记](日式TV动画从故事到成片.md)在 production.poses 标注 study、render 或实际条件图。
- `tv_anime.py check` 看全片代表镜。逐镜 `prepare` 核对真实输入、时点与视频截断，再 `shoot`。正式横屏 FL2VA 仍用方案 C。主试拍选用之后可试各类代表。同类普通镜等待本组代表的正式选片。修改输入、选段或审片记录会使相应选用凭证失效。

## 原速复审与返修

先看实际版，未看导演意图时复述发生了什么，再与原剧本对比。按原速连续合看选段，静音检查运动、单听声音，结合前后镜复核整体。慢放和逐格用于找原因。可借助导演工具 pack、compare 和运动报告定位。只看到关键帧时不能代填原速记录。

| 记录 | 通过条件 |
|---|---|
| 原有 watched、listened、checks、evidence、use | 完整看听本版。每个 blocking.events 的源格都有实际所见、所闻。没有音效时照实写静音 |
| playback | speed 为 1，continuous 为 true，range 为镜头 use 或整片 [0,帧数)，method 写实际工具或方式，observation 写可复述的播放感受。区间不含出帧 |
| supervision | 独立记录 drawing 全身与结构、motion 受力与连续性、direction 表演与机位。可在不同审看片段或轮次完成，不能把自动报告当成判断 |
| 修正镜 comparison、risk_review | 按接触、脱离或回应对齐原版与候选。给每个风险格填写观察，可将同一事件合写成一条 `{"frames":[38,42],"observation":"…"}`。检查人物、摄影机和背景有无一起停住再跳。更清楚却丢了受力过程的版本退回 |
| 成片 joins_seen、sequence_review | 按镜序复看每个接点，填后镜号列表，另记跨镜动作与声音。计划镜内切点前后两格填写全片帧 evidence，重排过的镜头逐项填 retimed |
| 成片 motion_review | 生成剪辑和补画版时自动从实际视频与归档曝光表提取 motion_flags。对停顿后大跳或疑似硬切，按全片帧填写观察，格式同 risk_review。verify 会重新计算。合理留格和刻意夸张可以保留 |

`pending` 保留待审。明确退回写 `repair`，需保留试剪写 `rough`，两者都记录 repair 和 return_to。drawing 回原画，motion 回预演，camera 回摄影，sound 回混音，render 重拍。两次同因返修无改善时换控制方式。只有清除待修项、原速复看成立后才能标 pass 和正式 select。数字校验只能检查证据、版本和矛盾，无法替人判断姿势或证明人实际观看。

```powershell
py -3 tools/tv_anime.py check $id
py -3 tools/tv_anime_director.py next $id
py -3 tools/tv_anime.py prepare $id S40
py -3 tools/tv_anime.py select $id S40 v002 --rough
py -3 tools/tv_anime.py cut $id --rough
```

最后两行仅用于已有试剪记录。试剪用 rough.json，其他镜沿用正式选择。正式剪辑只读取 selected.json。未处理或状态过期的试剪版不能签发交付。修改其记录也无法把旧试剪导出改为正式版。需要原速连看片段时可在试剪前用已有试映、预演或对照工具。不要为完成登记虚构观看记录。

## 按实际委托阶段登记

用 `novel_tasks.py step` 登记当前步骤的真实成果，复检用 `novel_tasks.py validate`。维护任务不进制片流程。第 0 步只保存原稿也可独立交付。表演计划或时码变化须重新核对干声，改原画审批或最终混音不改变原表演节拍。

| 阶段 | 要留的依据 |
|---|---|
| intake / storyboard / assets | 保留原件。沿用作者原分镜，或登记已逐段审过的 plan.json。素材登记选用图与审阅页 |
| acting / animatic | 表演和声轨核对当前有效。确实无表演且无台词时用 --note 写原因。动态预演的时码与媒体匹配，并留实看记录 |
| keys / pilot / takes | 选段所需原画通过 prepare，各类代表镜依次实审选用，随后核对每个已选拍次。可先试代表，再补其余镜，登记完成时须符合本阶段全范围 |
| cut / finish / delivery | 分别登记 exports/vNNN 下的 edit.json、film.mp4、delivery.json。正式初剪可先待复审。保留原版时 finish 用 --note 记理由，高清版复核几何与补画。最终用 verify 检查原速复看及实际声画，签发对应版凭证 |

[按阶段复验与旧片对照](../任务/jp-tv-anime/t-20261219-070307-02f679b6/results/逐步验收.md) · [定长骨架和分层工具](日式TV动画预演与分层.md) · [运动复核](日式TV动画运动复核.md)
