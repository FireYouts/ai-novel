# 日式 TV 动画 V3.12　从故事到成片

[制片入口](../.agents/skills/jp-tv-anime/SKILL.md) · [摄影与交付](日式TV动画制作.md) · [站台失物演练](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/revisions/plan/v002/index.html) · [演练记录](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/results/演练.md)

**建档算第 0 步。** 只有角色、点子或梗概时，第一步交完整小说正文，第二步从正文改编动画短剧本，第三步按剧本设计分镜。只要求第一步时，交正文后停下。

创作时先确定片尾观众能看懂的一件事。《站台失物》里，观众要看清站务员等旅客握住票夹才松手。这个选择决定了剧本的先后、手部镜的景别、票夹的尺寸、需要画的共持姿势，以及剪辑时不能丢掉的那一瞬间。

全片只用一个 `jp-tv-anime` 任务。导演负责创作、画面决策与验收。工具把同一场表演的文字、声音、姿势和实际摄影位置对起来，找出有冲突的地方。原有 24 fps、tv-cel/2、配音、试拍、剪辑、补画与审片工具都继续用。

## 从手头已有的内容进入

| 收到的材料 | 先做的创作工作 | 可省去的工作 |
|---|---|---|
| 角色、题材、梗概，`idea` | 预审构思，写成完整短篇小说，独立试读并精修后导出正文。 | 沿用短篇技能的小节大纲，无需另建小说任务。 |
| 现成故事或小说，`novel` | 读全本次范围，记录原文位置、事实、关系和不能改的内容。挑一条在片长内能兑现的变化。 | 原文直接保留，按需摘选，不重写小说。 |
| 已定剧本，`script` | 只拆表演节拍和读法，按角色试听，保留台词原词和顺序。 | 省去重新写故事和剧情。 |
| 已有分镜或选图，`board`、`keys` | 沿用原镜号和选段。检查时长、空间、缺失角度、关键姿势和文件用途。 | 省去上游文字创作。现有图够用就不重画。 |
| 旧片返修、单镜实验、只做一个阶段 | 保留旧快照，直接在原生板或该阶段继续。 | 不补历史材料，不要求初始化新资料。 |

保留有用的原稿、试拍和选择。任务步骤表示制作顺序，已有内容可引用原稿或简报，说明承接范围。只承接局部时按实际做过的阶段登记。新作以实际导出的 `正文.md` 和 `动画剧本.md` 登记对应步骤，工具在进入下一步时对照文件与制作资料。改稿后重新导出和登记，另行复核下游内容。只用原有镜头板就沿用 `tv_anime.py`，无需补录整套字段。独立写小说、做连载剧本或通用 AI 分镜依旧各有自己的入口。

## 一条表演怎样拍出来

### 1　写短篇小说

从[短篇工作流](../scenarios/short-write/workflow.json)调用项目内的 [story-short-write](../.agents/skills/story-short-write/SKILL.md)。以下适用于 V3.12 从 `idea` 新写的原创和二创。旧任务快照未启用 `reader_review` 时沿用原流程。文件格式见[动画短篇与二创核对](../.agents/skills/jp-tv-anime/references/short-fiction.md)。

1. **动笔前先试一遍人物的选择。** 二创先核实原作时点、剧情、人物关系、已知信息、说话习惯和能力边界。情节未定时至少比较两种构思，作者已定情节时记录原要求。想清楚刚发生了什么，人物为什么这样做，对方会怎样回应，接下来会有什么变化。日常轻喜剧可以靠两个人不同的反应逗笑读者，无需硬凑反转。把取舍写进 `drafts/short/预审.json`，与设定、小节大纲一起交给 `design` 检查。
2. **写完让新读者试读。** 写成初稿、开始精修时，只把 `reader` 返回的 `packet`（正文和七个中立问题）交给不了解创作过程的人或独立 AI。保留 `version` 供登记，别给读者看人物设定、预期笑点或旧稿反馈。在 `试读.json` 里如实注明读者类型，记录回答，对照正文逐条判断。比如读者以为主角故意让同伴难堪，就回头看她当时想做什么，同伴有没有机会表态。改了正文须重新独立试读。
3. **按本版交稿。** 二创逐人对照原作复核关键选择和台词，疑点解决后再交稿。`finish` 核对本版材料，将 `drafts/short/正文.md` 的正文同步至 `story.text`。试读、人物复核记录单独保存。

### 2　从正文改编动画短剧本

按[故事与演出剧本](../.agents/skills/jp-tv-anime/references/story-to-script.md)对照正文逐段写成 `script.beats`。改编时保留人物做决定的理由，检查删掉一句或一场会损失什么。把“他终于放心了”改成观众能看见的信号，如确认对方已握稳才松开拇指。需要停顿时给呼吸留格，不用固定对白占比和切镜频率。

### 3　从短剧本设计分镜

先按短剧本准备演出和空间关系，再为每镜标明对应的剧本节拍 `beat_id`。

先做一次粗读和最难场面的空间试摆。对白长度含气口和尾音。按[动作分镜](../.agents/skills/jp-tv-anime/references/shot-design.md)选镜，镜头可以跨拍，一拍也可以拆镜。每个切口查动作阶段和信息增量。用正反打时保留说话人、声源、受话人和目光方向。留镜要有等待的对象或变化，运动机位交代跟谁、何时停。跨镜的画外音优先用整片后配时间线。

按[人物表演](日式TV动画人物表演.md)试听真实干声并校时。用草图、姿势小样或三维预演做带声动态分镜。若女孩还没看见道具就笑，返回视线和切点。若一句话说不完，回到剧本与选段，已有原词不擅改。若动作对了但重心不对，先修预演。拍摄时长可以长于剪进成片的时长。

### 4　让镜头需求决定设定和原画

按[设定与关键姿势](../.agents/skills/jp-tv-anime/references/asset-poses.md)分两轮作画。试排前先用关键视觉图定线色、身份和场景方向，早试最难的角度或动作。等构图与声音成立，再补齐跨镜复用的设定。

- 角色转身、换侧或反复出场时补正侧背、服装和局部结构。只露手的失主先画握法、袖口和相对尺寸。
- 正反打时补对应角度的场景和光向。道具有开合、握持、交接时画出实际状态。有硬比例要求才制作同一标尺总览，按最终图量测。
- 同一场的代表镜先放在一起看。空间、人物与背景的光色或表演强度有共性问题，先改共用设定。转面画过渡角度，交接画接触和松开，静镜只画有用的状态。关键视觉图、人物三视图、预演图和实际动作原画各有用途。
- 逐张生成或绘制，保留原图、参考用途、提示词或绘制方法与候选版本。后续按镜核对选图和实际模型输入。FL2VA 的首尾是源片端点，选段内动作可用 guides 精确定位。Ref2VA 的编号参考和分时引导分开。External 用实际渲染证据检查运动，纯程序镜无需伪造图片。

### 5　先试最危险的动作，再拍全片

把预演中最容易看错的事情列为试拍问题。逐格对照生成结果，角色身份对了还要看关节、受力和轨迹。姿势不足就补图，轨迹和物体状态必须精确时可改用关节或程序渲染。试拍失败可改模型、机位、节拍或剧本。按[运动复核](日式TV动画运动复核.md)和[审片方法](日式TV动画审片.md)连看相邻镜头，核对实际音轨。每个版本都沿用原生选片、出片与 verify。需高清时对准同帧底片再局部补画。

## 制作命令和原生资料

由 Codex 在项目根执行。用户只需说明作品、现有材料和目标。下例的 720 格对应 30 秒，片长未定可省略 `--frames`。

```powershell
py -3 tools/novel_tasks.py new --scene jp-tv-anime --title "片名"
# $id 取返回的真实任务 ID。新建时填好 brief.md，核实范围、来源和暂定规格，再登记第 0 步。
py -3 tools/novel_tasks.py step $id --id intake --status completed --output brief.md
# 已建档的任务跳过以上两步。已有 production.json 时也跳过 init。
$kind = 'original'  # 二创用 'fanwork'
py -3 tools/tv_anime_plan.py init $id --entry idea --kind $kind --frames 720
# 下方范例只展示制片字段。
py -3 tools/tv_anime_plan.py example
```

`init` 只定起点，已有文件不覆盖。`example` 在终端显示一份独立的 7 秒三拍范例，图片是计划位置，尚未核准。用已有稿件可在初始化时提供 `--entry script --source inputs/定稿.md`。指定的相对路径必须在任务里，已有书根也可只在简报引用。直接提供 UTF-8 的剧本 md 或 txt 时会按顺序比对拆出的原话。它不能判断是否漏掉未登记的情节，仍须对读原文。

| 项目文件 | 责任 |
|---|---|
| `brief.md`、`results/direction.md` | 已定范围和取舍，观众感受、表演和摄影意图。 |
| [drafts/production.json 示例](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/drafts/production.json) | 新作依次写 `story` 和 `script.beats`，预演后按需补 `assets`、`poses`，记录故事、演出、共用图与实际选图。 |
| [drafts/board.json 示例](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/drafts/board.json) | 唯一的镜头与选段表。增加节拍引用 `beat_id`、机位 `camera`、素材编号 `assets`、按需预排的姿势 `poses`。此处是画什么和发生在哪一格。制作资料中的选图回答哪幅图真正用在哪里。 |
| `drafts/acting.json`、原有动态分镜与拍次 | 实际试读、转面和表演轨迹，沿用动画原生工具及版本。 |

```powershell
# 只运行当前需要的阶段。sheet 同时检查，check 只读。
py -3 tools/tv_anime_plan.py next $id
# 下列短篇命令只用于 V3.12 新写小说。续做时 $kind 取 production.json 的 story_kind。
# 二创先查证并写原作核对.json。
if ($kind -eq 'fanwork') { py -3 tools/tv_anime_short.py research $id }
# 写好预审.json、设定.md 和小节大纲.md。
py -3 tools/tv_anime_short.py design $id
# 初稿通过写作检查，补齐 production.json 中 story 的人物、情绪和保留项。
py -3 tools/tv_anime_short.py reader $id
# 对照独立试读反馈精修、复检。改文后重新执行 reader 并换读者试读，试读.json 对应最后一稿。
if ($kind -eq 'fanwork') { py -3 tools/tv_anime_short.py review $id }
# 二创逐人核对后写人物复核.json。
py -3 tools/tv_anime_short.py finish $id
py -3 tools/tv_anime_plan.py sheet $id --through story
# 回读本版 正文.md，按实际输出替换示例中的 v001。
py -3 tools/novel_tasks.py step $id --id story --status completed --output revisions/plan/v001/正文.md
py -3 tools/novel_tasks.py validate $id
# 仅执行第一步到此停止。选用小说并写好短剧本后才执行下列命令。
py -3 tools/tv_anime_plan.py sheet $id --through script
# 核对本版 动画剧本.md，登记 script 后再按节拍编写镜头板。
py -3 tools/tv_anime.py check $id
py -3 tools/tv_anime_plan.py sheet $id --through board
py -3 tools/tv_anime_acting.py $id
py -3 tools/tv_anime_animatic.py $id
py -3 tools/tv_anime_plan.py check $id --through assets
# 有显式 slot 且需装配才用，候选另存，不会覆盖主板。
py -3 tools/tv_anime_plan.py assemble $id
py -3 tools/tv_anime_plan.py sheet $id --through keys
py -3 tools/tv_anime.py prepare $id S01
py -3 tools/tv_anime_director.py next $id
```

- 从第一轮分镜起，`sheet` 在 `revisions/plan/vNNN/` 派生一份 [drawing.json](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/revisions/plan/v002/drawing.json)，按使用镜号整理设定、画幅、参考职责、单幅姿势和运动说明。在素材条目写 `design` 可生成对应的设定作画要求，没指定就提醒沿用或补设计。单幅提示供导演按实际角度修订，运镜和动作仍在镜头板。缺图时也能出文字分镜。
- 同目录的 `index.html` 供离线审阅，`plan.json` 留检查结果和文件指纹。剧本阶段起另有[可读剧本](../任务/jp-tv-anime/t-20261218-051048-4ed3f9b9/revisions/plan/v002/动画剧本.md)，`story.mode=novel` 同时导出干净的 `正文.md`。网页引用版本图，替换时换文件名，保留历史图。生成审阅页不修改任务审批和素材选择。
- 选段 `[a,b)` 只剪入 a 至 b−1。姿势写选段相对格 f，对应源格 a+f，全片格为本镜开头加 f。选段外的参考图会列出。若前尾和后首是同一路径却都被剪掉，还会给出要连看的两个实际源帧。只报告条件图位置，真实姿势以成片为准。
- 已有板从 `board` 或 `keys` 切入时可沿用写在 `layout` 里的机位。原生板已经逐镜目检、明确写了首尾和引导图时，不必再抄一遍选图。省略制作资料的 `poses` 可按真实源帧推得选段内的绑定。没有明确时点的多参图、预演研究稿、直接渲染证据仍按实际用途填写。自动读取不会核准图片，也不会修改原板。
- 代表镜可先 `prepare` 和试拍，不等整片所有原画。拍次凭证包含该镜选用图的实际指纹。上游改图后只复核受影响的镜和接点。出片再核对全板，`cut` 和 `verify` 比对文字、原稿及图像依赖，防止沿用旧版验片结论。原生 `next` 在尚未有板时也能提示应先补的制作内容；结构齐备仍要核实表演和声音。

## 哪些经验改变了制作决定

[前期样片复核](../任务/jp-tv-anime/t-20261218-014737-504da841/results/OpenAI官方样片复核.md)和[日本作者实作记录](日本作者H3动画制作研究.md)给出了各自的适用范围。本项目把 [Two Taps](https://developers.openai.com/showcase/two-taps) 的等待与机位选择前移到剧本和预演，参考 [The Little Door](https://developers.openai.com/showcase/the-little-door) 检查眼口和跨镜动作，结合 [The Bell Fishers](https://developers.openai.com/showcase/the-bell-fishers) 的空间约束设计物体和镜头轨迹。多角度参考、固定角色的关键特征、先剪后补和分镜试拍沿用先前实作经验。[《第二艘船》重制对照](../任务/jp-tv-anime/t-20261218-042223-5442179a/results/交付.md)显示整镜运动仍得看局部关节、眼线和遮挡。这里的字段、脚本与阈值由本项目实现。
