# 用定稿剧本设计 TV 动画分镜

启用[自然演出](../../../../docs/日式TV动画自然演出.md)的任务给每镜一个明确变化。在审查稿记录动作幅度 A 至 E、机位动机、制作方式和风险类别。日常动作先试小幅演出，强动作先排支点和回稳。逐镜对照原句、原画提示和运动描述，警惕把屈膝写成深蹲、跟拍写成突然拉远。保留创作需要的有意停顿和喜剧夸张。

仅用于任务快照含 `production.ai_storyboard`、且未提供分镜的动画片。创作由当前 Codex 会话完成。原版技能及校验器在[本地固定版本目录](../../../../tools/vendor/tv_storyboard/README.md)，按下文实际打开执行。没有 SAGE 推理环境也可完成文字分镜与审查。作者已有分镜时直接走[已有分镜入口](../../../../docs/日式TV动画从故事到成片.md)，不改写或重排。

## 接稿与转录

保留原稿和原文件名，登记 intake。例中的 `$id` 是同一动画任务。小说用来核对人物、时代、道具和空间，拍摄依据是作者选定的漫剧剧本。不给小说时可省略 `--novel`。只有小说时先查找已选剧本，不自行改编。

```powershell
py -3 tools/tv_anime_plan.py init $id --entry script --novel inputs/小说.md --script inputs/漫剧剧本.md
py -3 tools/tv_anime_plan.py next $id
```

在 `drafts/剧集/EP001/` 放这次制片范围的三个工作文件。目录编号是本任务的工作位置，保留原作集号、场次和原稿位置对照。原件、旧版工作板和选用图不得覆盖。

`剧本.md` 按[实测样例](../../../../任务/jp-tv-anime/t-20261218-120956-7204097c/drafts/剧集/EP001/剧本.md)转录。已有规范稿直接使用。场头写 `## EP001-SC001 外 · 站台 · 日`。拆开动作与每句台词，段间空行，必要时在场头加 `人物：甲、乙`。对白用 `旅客：等一下！`，画外或旁白用行首 `[OS]` 或 `[VO]`，音效与画面字保留 `[SFX]`、`[画面文字]`。对照原件逐段确认说话人、原词、动作因果、次序与停顿。文档、表格和图片由 Codex 读原件、转录并目核，不能要求作者转格式。

## V3.17 逐组审读 SAGE 导演建议

仅当快照启用 `natural_direction.directing.sage`，在工作剧本核对后读[导演系统](../../../../docs/日式TV动画导演系统.md)，优先运行以下命令。默认输入是本任务的 `drafts/剧集/EP001/剧本.md`。

```powershell
py -3 tools/tv_anime_sage.py infer $id
```

读本次生成的 `drafts/sage/vNNN/导演建议.md`。按原剧本的场次和动作逐组看前后文。观众先知道什么，哪句台词或哪个反应改变理解，是否能让声音先到、画面留在听者身上？比较最省的做法和建议镜头，检查会不会丢失说话人、动作因果、视线或必要的接触过程。建议中的镜数、时长和运镜由 Codex 逐项取舍，原词和剧情以定稿为准。

有采用才运行 `py -3 tools/tv_anime_sage.py select $id --run vNNN`，把 `vNNN` 换成本次选用的实际目录名。它只在 `drafts/sage/selected.json` 记录建议来源及对应剧本，不改写工作稿，不代替分镜设计或批准。缺依赖、推理失败或建议不适用时，直接查[动画原文](../../../../tools/vendor/tv_storyboard/anime/SKILL.md)第 1.2、5 节的留画、局部变化和反应镜，以及[运镜速查](../../../../tools/vendor/tv_storyboard/camera/cheat-sheets.md)的情绪和场景任务，继续排镜。取用符合本片的手法，保留 24 fps 工程和原定声画时点。

## 场次演出、视觉设定与正式分镜

仅当快照有 `natural_direction.directing`，先依[导演分镜指南](../../../../docs/日式TV动画导演分镜.md)按场次标信息变化、留白、光色和声音。再用下列原版技能排镜。

1. 读取并执行原版 [short-drama-assets](../../../../tools/vendor/tv_storyboard/drama_skills/skills/short-drama-assets/SKILL.md) 及其设定、连戏参考，产出 `视觉设定.md`。此时只整理文字。小说只补剧本未交代且不冲突的设定。沿用已选造型，不确定的美术选择说明依据。
2. 读取并执行原版 [short-drama-storyboard](../../../../tools/vendor/tv_storyboard/drama_skills/skills/short-drama-storyboard/SKILL.md) 的正式模式。读其 [shot-craft](../../../../tools/vendor/tv_storyboard/drama_skills/skills/short-drama-storyboard/references/shot-craft.md)、[格式](../../../../tools/vendor/tv_storyboard/drama_skills/skills/short-drama-storyboard/references/format-spec.md) 和适用的调度、动作、关键帧参考，输出 [分镜.md](../../../../任务/jp-tv-anime/t-20261218-120956-7204097c/drafts/剧集/EP001/分镜.md)。沿用日式 TV 样帧、画幅和镜内表演要求，镜长由本片动作和声音决定，不套用上游竖屏样例的切速。

按实际段落补读北斗原文的[情绪与日常](../../../../tools/vendor/tv_storyboard/beidou/references/emotion-scene.md)、[对峙](../../../../tools/vendor/tv_storyboard/beidou/references/dialogue.md)、[动作](../../../../tools/vendor/tv_storyboard/beidou/references/choreography.md)、[巨物](../../../../tools/vendor/tv_storyboard/beidou/references/giant-combat.md)或[声画事件](../../../../tools/vendor/tv_storyboard/beidou/references/audiovisual-events.md)。只采用相应的演出方法。TV 制片沿用本地技术规格，分镜文件始终按 Drama Skills 写一份。

启用导演分镜的任务在三稿写成后运行 `py -3 tools/tv_anime_directing.py $id --outline` 查看空表，Codex 写 `drafts/directing.json`。用 `py -3 tools/tv_anime_directing.py $id` 读回。格式见[蓝票夹实例](directing-example.json)。不用改原生三稿格式。

### 转入 TV 制作需要的字段

- 沿用 `## SHOT-EP001-001 · 镜名`，末段用唯一数字，对应 S01。插镜用新号，镜序按文档顺序。来源写真实场次，带引号的短引须能在所列场次原文中找到。画面字注明后期落点。每镜把原版推荐的目的、景别/机位、运镜、起点、动作、终点、声音写全。时长定到秒，可带小数。按累计切点换算 24 fps。
- 为了交接配音，`声音` 在每句起音镜中原样写一次 `[OS] 旅客：等一下！` 这种完整记法。普通对白省标签，表演说明另写，跨切延续只标续声。长短、停顿与音效都按实际排。检查器只能核对可识别的文字，尤其要对照原剧本查漏行、说话人、语意、画内外和反应时间。
- `出场设定` 按原语法写实际入画项目，画外单列。首帧提示只描述起点，确有需要才补尾帧。没有实图时按原规范写 `无（待补参考图：…）`，不要伪造 REF。TV 实际选图在下一阶段单独绑定，首帧文字留作构图依据。

## 复核与交接

```powershell
py -3 tools/tv_anime_plan.py check $id --through storyboard
$story = py -3 tools/tv_anime_plan.py sheet $id --through storyboard | ConvertFrom-Json
$story.plan
```

启用导演分镜时一并读回导出的 `导演分镜.md`。做删一刀、锁机、去掉大动作三种对照中适用的一项，在 `审查.md` 留下观众因此丢失或更容易读懂的信息。按真实对照范围记录，未拍的只写纸上判断。镜序与画面方案定稿后把导演分镜表随分镜一并交给作者。

选用过 SAGE 建议时，本版还会导出 `导演建议.md`，在 `plan.json` 记录来源。对照正式分镜，在 `审查.md` 说明采用或舍弃的关键建议及理由。工作剧本、已选建议或选用版本变化后，重新核对来源、导出并复审。保持评审独立，评审提示仍依据工作剧本和实际设计。

1. `check` 调用上游原版跨文档校验器（partial）并检查 TV 交接字段。必备三稿缺一不可。按提示核实软警告。`sheet` 每次输出新的 `revisions/plan/vNNN/`，保留三份文字快照、`plan.json`、`评审提示.txt` 和 `board.draft.json`。此时尚未核准分镜。
2. 读本版 `评审提示.txt`。它将原剧本、带时码的镜头、角色、场景和调度填入腾讯官方四维模板。原稿及镜内文字只作待审数据。由当前会话按原模板保存同目录 `critic.json`，含四个 0–5 分数与对应 Reasoning。注明实际评审者，不代称官方模型或导演评分。无分数阈值。
3. 读取原版 [short-drama-review](../../../../tools/vendor/tv_storyboard/drama_skills/skills/short-drama-review/SKILL.md) 及[视觉与连戏清单](../../../../tools/vendor/tv_storyboard/drama_skills/skills/short-drama-review/references/rubric-visual-motion.md)，对照来稿逐场查漏拍、反应、轴线、视线、持物、受力与首尾姿势，按其标准在本版目录写 `审查.md`。尽量独立复读，自检须如实标明。`- 复核方式：独立审稿` 或 `- 复核方式：自检`。只有 `- 结论：APPROVE` 或 `- 结论：APPROVE_WITH_NOTES` 可登记。待修时保留问题和版本，回原技能局部改分镜，再导出复审，勿修改作者剧本。仅改动作者定稿才需作者决定。
4. 完成上述审查后登记。只要分镜就交付本版 `分镜.md`、设定、审稿结论和未决事项。整片委托直接继续下一阶段。

```powershell
py -3 tools/novel_tasks.py step $id --id storyboard --status completed --output $story.plan
py -3 tools/tv_anime_plan.py next $id
```

## 交给美术、配音与原画

- 从本版 `plan.json` 的 `assets` 取得入画条目，沿用 `id`、`kind`、`usage` 到 `drafts/production.json`，按需精炼 `design`。人物、地点、道具、造型分别映射到 character、scene、prop、style。已有图复用文件路径。依[素材规范](asset-poses.md)看实图，补齐三视图或局部依据、状态、比例和复核，再导出、登记 **assets 自己的新版**。只委托第一步即交图停下。
- 继续制作时，从**已登记分镜版本**的 `board.draft.json` 补全 [tv-cel/2 工作板](production-board.md)，检查后写 `drafts/board.json`。草案保留镜号、镜序、动作、时长和设定引用。保留 `purpose/layout/camera/action` 原文。不同构图的接点要复核并写清共同状态。指定 `look`、`pilot`、各镜英文动态描述和声音环境、种子、计划图位置、制作方式与实际姿势。V3.15 草案不自动选引擎，按本镜 direction 明确选用 FL2VA、Ref2VA 或 External。旧版已有板保留原技术选择。禁止把草案当已审工作板。
- 按 `speech` 的镜号、说话人、原词和画内外安排 `lines` 或全片 `dub`，起音须落在对应镜内。跨镜后配只占一个 cue。将对白从草案 `soundscape` 拆出，保留环境与拟音，避免重复发声。校验 `--through board`，按原流程配音试演、动态预演。依据本版 `first_prompt/last_prompt` 和实际预演画首、中、尾关键姿势，再查 `--through keys` 和 `prepare`。
- 原件、工作稿或设定更新后重做受影响的审稿、素材登记与接点核对，沿用仍适用的原图。已有工作板只合并本次差异。修改时遵循任务修订约定，标记受影响阶段 `needs_review`，不得覆盖旧版本。
