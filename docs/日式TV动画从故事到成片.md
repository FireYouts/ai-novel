# 日式 TV 动画 V3.18　从剧本到成片

V3.18 新任务需要设计分镜时由 Codex 依[导演系统](日式TV动画导演系统.md)逐组查证规则并排镜，再从[导演分镜与场景定色](日式TV动画导演分镜.md)入手。剧本入口先排场次和省略，再逐镜定观众看点、声音、动静与切点，随文字分镜导出导演分镜表。已有分镜直接登记原件，技术转录时补表。接着读[自然演出与动作连续性](日式TV动画自然演出.md)，执行逐镜选型、分类试拍、姿势与实投时点绑定、原速复审和试剪隔离。预演与摄影可用[定长骨架和分层工具](日式TV动画预演与分层.md)。旧任务按绑定快照执行。

[制片入口](../.agents/skills/jp-tv-anime/SKILL.md) · [摄影与交付](日式TV动画制作.md) · [旧版站台失物演练](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/revisions/plan/v002/index.html) · [演练记录](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/results/演练.md)

**给小说原文和漫剧剧本即可开工。** 第 0 步接收原稿，由 Codex 设计和复核文字分镜。已有分镜优先沿用。第 1 步仍交付人物三视图、关键场景和其他关键素材实图。

全片共用一个 `jp-tv-anime` 任务。作者可贴文字或提供文档、表格、图片，无需整理 JSON。小说和剧本按原稿制作，旧片按任务快照与断点续做。只委托部分阶段时，交到指定范围即停。

## 第 0 步　接收作者原稿

保留原始文件、镜号、页码和版本。聊天中直接给出的内容按原文保存到任务的 `inputs/`。在 `brief.md` 写明采用的版本、交付范围、画幅、已有素材及不可改动的要求。合并文件可标记各部分位置，不要求作者拆开提交。

| 作者材料 | 用于核对 |
|---|---|
| 短篇小说 | 人物身份、时代、关系、场所、服装与道具细节。 |
| 剧本 | 人物状态、台词原词、说话人、声音和动作发生的条件。 |
| 作者分镜（如有） | 原镜号和镜序、景别、构图、机位、动作、时长，以及每镜实际可见的素材。 |
| 已选图、原画或声音 | 核对版本和适用镜号，能用的直接沿用。 |

## 接稿后　确定本片分镜（storyboard）

- **小说和漫剧剧本。** Codex 对照小说核实细节，按剧本设计镜头，按[AI 分镜与审稿](../.agents/skills/jp-tv-anime/references/ai-storyboard.md)在 `drafts/剧集/EP001/` 保存 `剧本.md`、`视觉设定.md` 和 `分镜.md`。逐镜对照原稿，复核台词、调度、镜长和动作衔接。纠正问题并登记本版后继续，无需作者补交分镜或额外确认。只要分镜时在这里交稿。
- **已有分镜或原画。** 核对并登记作者指定的分镜原件或已有 `drafts/board.json`，保留原镜号、镜序和切口。作者定稿相互冲突时，标出原文位置、关联镜号和受影响的素材，先做其余有依据的部分。

## 第 1 步　制作与验收素材

参考[美术设定和关键姿势](../.agents/skills/jp-tv-anime/references/asset-poses.md)，逐镜列出实际入画的素材，关联镜号。相同状态集中制作一次，记录版本与复用范围。凭已复核的文字分镜和视觉设定，或作者分镜原件，即可开工并验收实图。此时可暂不建立技术工作板 `drafts/board.json`。

| 素材 | 制作与复核 |
|---|---|
| 人物三视图 | 主要角色默认制作正面、侧面、背面。并排检查身高、头身比、发型、服装层次和配饰位置。三面可在同一张母图上。只有局部入画的角色按实际范围补手部、袖口等细节，说明可见范围。 |
| 关键场景 | 按原机位建立角色落脚面、空间尺度、光向与固定物位置。正反打、开关灯等实际出现的角度和状态各自复核。 |
| 道具及其他关键素材 | 按分镜制作握持、开合、交接、损坏等适用状态和必要的服装、效果或关键视觉参考。对照角色尺寸确认能拿住、放下或穿过。 |
| 比例与画风 | 角色和背景合看，核对相对大小、线条、用色及阴影。需要统一标尺时制作比例总览，以最终导出图量测。 |

例如[站台试拆](../任务/jp-tv-anime/t-20261218-120956-7204097c/drafts/剧集/EP001/分镜.md)中，旅客只有手和袖口入画。先做站务员三视图、站台空景、蓝票夹及旅客手部与袖口，核对斜带方向、票夹宽度与伸手距离。两人同时握住票夹、站务员松手的具体帧位留给预演和原画。

逐张生成或绘制，保留实图、参考、提示词或绘制方法及选用依据。把选用图登记在 `drafts/production.json` 的 `assets` 数组中。每项填写 `id`、`kind`、`file` 和 `review`，人物、场景和道具另填 `scale`。三视图在 `views` 下填写 `front`、`side`、`back`，局部入画可用 `limited` 说明。可在每项的 `usage` 中用一句话记录原镜号和用途，供审阅页展示。相关文件路径均相对任务根。

核对实际原图和本版审阅页后再登记。清单、提示词和空路径不能替代实图。整段确实无需独立素材时，使用 `"assets": []`，并在 `assets_note` 写明原因。只对确实不需要的范围这样记录，缺图时继续制作。

## 素材之后如何进入动画制作

1. **技术转录与配音试演。** 按[分镜转接说明](../.agents/skills/jp-tv-anime/references/ai-storyboard.md)或[作者分镜转录](../.agents/skills/jp-tv-anime/references/production-board.md)，将选定分镜按镜序接入 `drafts/board.json`，保留动作、机位、台词和已定切点。按 24 fps 补全格号、选段、素材编号、配音位置与每镜制作方式。逐镜对照原稿和实图。按[人物表演](日式TV动画人物表演.md)试听真实干声，标记视线、停顿和转面。对白长度包含气口和尾音，跨镜的画外音可用整片后配时间线。
2. **动态预演。** 用草图、姿势小样或三维预演检查分镜的时间、空间和动作因果。若人物还未看见道具就反应，检查视线和动作时机。若一句话说不完，先核对读法和时间换算。AI 设计的镜头需要调整时，保留旧版，修订后复核接点。涉及改动作者定稿时，列出具体影响交作者决定。
3. **关键姿势原画。** 先检查一组风险镜及相邻镜。核对人物与背景的光色、空间、比例和受力。转面补过渡角度，交接画接触和松开，静镜只画需要的姿势。预演发现缺少共用素材时，补做受影响项并更新选用记录。FL2VA 的首尾是源片端点，选段内动作可用 guides 精确定位。Ref2VA 的编号参考和分时引导分开。External 用实际渲染证据检查运动。
4. **试拍与逐镜复核。** 先试最难的动作，按[运动复核](日式TV动画运动复核.md)检查身份、关节、受力和轨迹。时长允许时保留选段外的源片余量。姿势不足就补图，轨迹和物体状态必须精确时可改用关节或程序渲染。每次返修保留对应的拍次、对照与选用记录。
5. **剪辑与交付。** 按选定分镜连看接点，核对动作和独立声音。按需[高清补画](日式TV动画高清补画.md)，再按[审片方法](日式TV动画审片.md)完整看听、验片并复盘。

## 制作命令和原生资料

由 Codex 在项目根执行。已有任务先读快照，已有 `production.json` 时从断点接续，避免重复初始化。

```powershell
$new = py -3 tools/novel_tasks.py new --scene jp-tv-anime --title "片名" | ConvertFrom-Json
$id = $new.id
New-Item -ItemType Directory -Path (Join-Path $new.task_path 'inputs') | Out-Null
# 保存原稿到任务 inputs/，核对版本与范围，填妥 brief.md。
py -3 tools/novel_tasks.py step $id --id intake --status completed --output brief.md
```

**按来稿选择以下一个入口。** 已知目标时长可以在 `init` 加 `--frames`，例如 30 秒对应 720 格。

**A　接收小说与漫剧剧本，由 Codex 设计分镜。** `init` 只建档。按[AI 分镜与审稿](../.agents/skills/jp-tv-anime/references/ai-storyboard.md)写完三份 Markdown、导演分镜表并自查，导出后执行四维评审和连戏复核。

```powershell
py -3 tools/tv_anime_plan.py init $id --entry script --novel inputs/小说.md --script inputs/漫剧剧本.md
# 在 drafts/剧集/EP001/ 完成工作剧本，再看建议。可跳过缺依赖或不适用的建议。
py -3 tools/tv_anime_sage.py lines $id
py -3 tools/tv_anime_sage.py library 接触 停顿
# 按导演系统文档复核并选用或放弃建议，完成视觉设定、分镜与审稿。
py -3 tools/tv_anime_directing.py $id --outline
# V3.18 由 Codex 据场次设计写 drafts/directing.json，读回并比较最简构图。
py -3 tools/tv_anime_directing.py $id
py -3 tools/tv_anime_plan.py check $id --through storyboard
$story = py -3 tools/tv_anime_plan.py sheet $id --through storyboard | ConvertFrom-Json
$story.page
# 读本版评审提示.txt，对照原稿，在同目录写 critic.json 和审查.md。通过后才登记。
$storyPlan = Join-Path (Split-Path $story.page -Parent) 'plan.json'
py -3 tools/novel_tasks.py step $id --id storyboard --status completed --output $storyPlan
```

**B　已有作者分镜。** `--source` 指向分镜原件，另有小说、剧本时可加 `--novel`、`--script`。合并稿含分镜时只传 `--source` 即可。

```powershell
py -3 tools/tv_anime_plan.py init $id --entry board --source inputs/分镜.md
py -3 tools/novel_tasks.py step $id --id storyboard --status completed --output inputs/分镜.md
```

已有 `drafts/board.json` 可省略 `--source`，将 `storyboard` 的 `--output` 换为 `drafts/board.json`。已有原画和工作板、直接从原画核验续做时用 `--entry keys`，同样登记已有分镜，再按 `next` 返回的阶段继续。V3.18 继续制片时按作者镜序和选段转录，工作板有 `use` 后用 `py -3 tools/tv_anime_directing.py $id --outline` 列表，Codex 补齐 `drafts/directing.json`。拍摄和预演前先核对动静、光色和切点。

**素材制作与登记。** 按本次素材页的实际目录取 `plan.json`，不要沿用分镜页版号。

```powershell
py -3 tools/tv_anime_plan.py next $id
# 选用实图并填写 production.json 中的 assets 后执行。
py -3 tools/tv_anime_plan.py check $id --through assets
$art = py -3 tools/tv_anime_plan.py sheet $id --through assets | ConvertFrom-Json
$art.page
# 对照实图复核素材审阅页，再登记本版。
$artPlan = Join-Path (Split-Path $art.page -Parent) 'plan.json'
py -3 tools/novel_tasks.py step $id --id assets --status completed --output $artPlan
py -3 tools/novel_tasks.py validate $id
```

`check` 只读核对。文字分镜的审阅稿是 `分镜.md`。素材及后续阶段的 `sheet` 在 `revisions/plan/vNNN/` 导出本版 `index.html` 和 `plan.json`。前者供离线审阅，后者保存检查记录及文件指纹。网页引用版本图，换图时另存新文件。工具不会替作者核准图片。

**只要求第一步时交付实图、选用记录和审阅页，停在这里。** 继续制片时按选定分镜落实技术工作板，原生板已有的内容直接复用。后续命令按实际阶段分别运行。

| 项目文件 | 制作用途 |
|---|---|
| `drafts/production.json` | 保存作者原稿引用、`assets` 选用图、可选的 `scale_board` 和后续 `poses` 姿势。 |
| [drafts/board.json 格式示例](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/drafts/board.json) | 技术工作板按镜填写源格、选段、`camera` 机位、`assets` 素材编号和适用的 `poses` 姿势，原有 `layout` 已含机位时可沿用。 |
| `drafts/acting.json`、动态预演与拍次 | 记录实际试读、转面、表演轨迹及逐镜选用的结果。 |

```powershell
py -3 tools/tv_anime.py check $id
py -3 tools/tv_anime_plan.py check $id --through board
# 如需逐镜审阅页和作画清单，可执行 sheet --through board。
py -3 tools/tv_anime_acting.py $id
py -3 tools/tv_anime_animatic.py $id
# 复看预演后制作原画，需按显式 slot 装配时才运行 assemble，候选另存。
py -3 tools/tv_anime_plan.py assemble $id
py -3 tools/tv_anime_plan.py sheet $id --through keys
py -3 tools/tv_anime.py prepare $id S01
py -3 tools/tv_anime_director.py next $id
```

- 技术工作板就绪后，可用 `sheet --through board` 导出 [drawing.json](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/revisions/plan/v002/drawing.json)，按使用镜号整理设定、画幅、参考职责、单幅姿势和运动说明。素材条目里的 `design` 可用于生成对应作画要求。单幅提示按实际角度修订，运镜和动作仍在工作板。
- 选段 `[a,b)` 只剪入 a 至 b−1。姿势写选段相对格 f，对应源格 a+f，全片格为本镜开头加 f。选段外的参考图会列出。若前尾和后首是同一路径却都被剪掉，还会给出要连看的两个实际源帧。只报告条件图位置，真实姿势以成片为准。
- 原生板已经逐镜目检、明确写了首尾和引导图时，不必再抄一遍选图。省略制作资料的 `poses` 可按真实源帧推得选段内的绑定。没有明确时点的多参图、预演研究稿、直接渲染证据仍按实际用途填写。自动读取不会核准图片，也不会修改原板。
- 代表镜可先 `prepare` 和试拍，不等整片所有原画。拍次凭证包含该镜选用图的实际指纹。上游改图后只复核受影响的镜和接点。出片再核对全板，`cut` 和 `verify` 比对文字、原稿及图像依赖，防止沿用旧版验片结论。原生 `next` 在尚未有板时也能提示应先补的制作内容；结构齐备仍要核实表演和声音。

## 哪些经验改变了制作决定

[前期样片复核](../任务/jp-tv-anime/t-20261218-014737-504da841/results/OpenAI官方样片复核.md)和[日本作者实作记录](日本作者H3动画制作研究.md)给出了各自的适用范围。本项目把 [Two Taps](https://developers.openai.com/showcase/two-taps) 的等待与机位经验用于核对分镜和预演，参考 [The Little Door](https://developers.openai.com/showcase/the-little-door) 检查眼口和跨镜动作，结合 [The Bell Fishers](https://developers.openai.com/showcase/the-bell-fishers) 的空间约束核对物体和镜头轨迹。多角度参考、固定角色的关键特征、先剪后补和分镜试拍沿用先前实作经验。[《第二艘船》重制对照](../任务/jp-tv-anime/t-20261218-042223-5442179a/results/交付.md)显示整镜运动仍得看局部关节、眼线和遮挡。这里的字段、脚本与阈值由本项目实现。
