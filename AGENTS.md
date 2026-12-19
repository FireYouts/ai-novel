# 小说项目工作区

按作者的意图选择入口。仅询问功能、讨论想法或查看项目时直接回答。实际写作、整理、分析或改编时读取目标场景的 `workflow.json`，再加载其中声明的对应技能。清单用于任务登记和交接，技能负责具体方法、原生格式、顺序、质量检查及作者确认点。

| 作者意图 | 场景 |
| --- | --- |
| 长篇开书、设定、大纲、续写、重写章节 | `scenarios/long-write/` |
| 短篇构思、创作和精修 | `scenarios/short-write/` |
| 导入已有小说并准备续写 | `scenarios/import/` |
| 拆书、黄金三章、对标、长短篇拆文 | `scenarios/analyze/` |
| 长短篇扫榜、选题与题材趋势 | `scenarios/market-scan/` |
| 多视角审稿、结构和一致性检查 | `scenarios/review/` |
| 去 AI 味、表达和叙事修订 | `scenarios/polish/` |
| 小说封面、封面提示词 | `scenarios/cover/` |
| 整理已建立的世界观、人物或设定资料 | `scenarios/worldbuilding/` |
| 整理平台书名、笔名、简介、标签和封面信息 | `scenarios/publish/` |
| 经作者授权的番茄长篇建卷、上传、续传和核对 | `scenarios/fanqie-upload/` |
| 小说改编漫剧、切集或诊断已有剧本 | `scenarios/manju/` |
| 提供立绘、插画集和背景信息制作角色 PV、静止画 MAD、动态海报，或续剪返修 | [立绘 PV](scenarios/portrait-pv/workflow.json) · [Remotion + Codex](.agents/skills/portrait-pv/SKILL.md) |
| 日式 AI 动画、现代日系 TV 赛璐璐短片，用小说和漫剧剧本设计分镜，或沿用作者分镜，接续三视图、场景、原画、试拍和成片 | [日式动画 V3.17](scenarios/jp-tv-anime/workflow.json) · [制片技能](.agents/skills/jp-tv-anime/SKILL.md) |
| 《绝区零》剧情动画短视频，从角色创意或批准稿到分镜、配音、试拍、成片和返修 | [动画短视频](scenarios/zzz-shorts/workflow.json) · [统一技能](.agents/skills/zzz-animation-shorts/SKILL.md) |
| 任意游戏音乐剪辑指定 A 版或 Shotcut，包括《原神》《绝区零》 | [游戏 Funk A 版](scenarios/genshin-shotcut/workflow.json) · [项目技能](.agents/skills/genshin-shotcut-edit/SKILL.md) |
| 任意游戏音乐剪辑指定 B 版或 DIRECT-Claw，包括《原神》《绝区零》 | [游戏 Funk B 版](scenarios/genshin-direct-claw/workflow.json) · [项目技能](.agents/skills/genshin-direct-claw-edit/SKILL.md) |
| 未指定 A/B 引擎的《绝区零》放克二创、角色 GMV，续剪、返修、混音或配套封面标题 | [绝区零放克短片](scenarios/zzz-funk/workflow.json) · [项目技能](.agents/skills/zzz-funk-edit/SKILL.md) |
| 未指定 A/B 引擎的《原神》Funk、Phonk、放克卡点短片或角色 GMV，续剪、返修、混音或配套封面标题 | [原神放克短片](scenarios/genshin-funk/workflow.json) · [项目技能](.agents/skills/genshin-funk-edit/SKILL.md) |
| 独立委托剧本转 AI 分镜、人物三视图、场景资产或 Seedance 提示词 | `scenarios/storyboard/` |
| 已有镜头表和选用资产，实际生成、返修并验收每镜关键帧 | `scenarios/storyboard-keyframes/` |
| 独立制作或整理视觉素材、修订素材画风、核对原作尺寸、制作全素材比例总览 | `scenarios/storyboard-assets/` |

作者记忆、多书切换、角色和进度查询、原生 Dashboard、技能更新和项目环境维护，按已安装的 `story` 路由与 `story-setup` 处理。首次从零开书按原路由检查项目部署。导入旧稿保留技能自己的环境检查与串行入口。只要一个封面提示词、简单诊断、扫榜或讨论一段结构时，沿技能对应入口直接交付即可。

## 登记和续做

- [立绘 PV](docs/立绘PV制作.md)独立使用 `portrait-pv`。静态立绘为主时即使角色来自游戏也按此入口。Codex 看图、理解背景并设计镜头，Remotion 渲染。仅给图片和背景即可开工，配乐可选。按 ID 和版本续做，无 ID 用 `py -3 tools/portrait_pv.py list` 排除演示任务。视频源 GMV、人物表演动画仍走原入口。

- [日式 TV 动画](docs/日式TV动画制作.md)新片用 `jp-tv-anime` V3.17，影片在同一任务里[从剧本到成片](docs/日式TV动画从故事到成片.md)。第 0 步 `intake` 原样保存来稿，登记版本与范围。接着完成 `storyboard`。作者已有分镜或原画时优先沿用。已有剧本、需要设计分镜时，Codex 按[AI 分镜与审稿](.agents/skills/jp-tv-anime/references/ai-storyboard.md)核对工作剧本，读[导演系统](docs/日式TV动画导演系统.md)，优先运行 SAGE，对照原稿和前后场逐组判断取舍。无可用建议时查随附的有限动画与机位参考，继续设计。由 Codex 按[导演分镜](docs/日式TV动画导演分镜.md)排场次、视线、声音、切点和色调，比较留画、单图摄影、局部表演与连续作画，复核剧情、动作和台词。无需作者补交分镜、填写 JSON 或另行确认。只要分镜时交稿即停。继续制作按[自然演出与动作连续性](docs/日式TV动画自然演出.md)逐镜选型、复核整人姿势和实投时点、分类试拍并原速连看。试剪单独保留。
- 第 1 步 `assets` 按选定分镜制作[人物正侧背三视图、关键场景与关键素材](.agents/skills/jp-tv-anime/references/asset-poses.md)，可沿用已选图。只要求第一步就交付实图与审阅页并停下。继续制片时由 Codex 将分镜接入 `tv-cel/2` 工作板，保留镜号对照、镜序、动作、机位和台词，接续配音试演、动态预演、原画与试拍。旧任务按快照续做。按[运动复核指南](docs/日式TV动画运动复核.md)先排关节与支点、动作和机位，再按事件检查实际动画的流畅性、物理可信度、运镜和人体结构。剪辑后多镜复核优先用 `tv_anime_batch.py` 合并重复说明，保留每镜声画和原始证据。正式横屏 H3 FL2VA 用 C 方案，原生 1344 × 768，标准 20 步，单镜串行。预演和正式镜分开，沿用已选原配音。新任务按[审片指南](docs/日式TV动画审片.md)精简回传，完整看听原片，保留原始报告与疑点逐帧复核。角色配音默认本机 VoxCPM2 原声续读，用各自声样和逐字稿。人物戏先按[人物表演指南](docs/日式TV动画人物表演.md)试听配音、排视线和转面姿势。动态分镜、三维预演、原画、H3 多参关键姿势试拍、程序渲染入轨、逐轮导演复核、摄影表和独立声音均沿该入口。剪辑后按需做[高清补画](docs/日式TV动画高清补画.md)，默认本机 Qwen Image 2.1 定稿，Klein 仅预览。以逐帧底片约束轮廓，按需用 Canny 或线稿控制生成，蒙版外留原片并复查接点。从任务快照续做，排除没有 intake 的维护任务。原画按样帧的明亮细彩线、平涂硬影和柔背景核对。只讨论画风或查看环境不建项。普通分镜、游戏剧情和音乐剪辑仍有各自入口。

- [游戏 Funk A/B 版](docs/游戏Funk双版本.md)共用 V3.2。先按已有任务 ID 续做或按指定版本选引擎，再按本次游戏、角色和片源建项。A 版用 Shotcut MCP，B 版用 DIRECT-Claw，均支持任意游戏。场景 ID 和目录中的 genshin 只为兼容历史任务。只有音乐时可暂不指定游戏。两版都要时分开建项，使用同一套核准片源和音乐段落。仅要求对比两种剪法时，保留当前引擎。历史 genshin-motionui 任务保留原快照，转入新 A 版时另建任务。
- 无 ID 续做 A/B 版用 `py -3 tools/funk_ab.py A list --game 绝区零` 等按对应引擎和游戏找任务，再核对角色、音乐和状态。只说“新版”且无法从上下文判定版本时请作者选择。

- 《绝区零》剧情短片按[动画制作指南](docs/绝区零动画短视频.md)进入。只写剧本按 write-zzz-shorts 交稿。制片用 zzz-animation-shorts 接续 produce-cn-shorts，已有定稿不重写。续做只查 zzz-shorts 中含 intake 的任务。指定音乐的 GMV 按上表选择剪辑入口。

- 未指定 A/B 或引擎的《原神》和《绝区零》Funk 短片新任务使用 V2.2（主版本 2）。按[共用指南](docs/Funk短片V2声画复核.md)先听乐句，按观众看清连续动作所需的时间安排镜长，结合动势与音乐选择留镜或切换。两秒仅作例子。锁表前可用 `pilot` 试剪，正式版沿用 `review --focus`。续做保留原快照，跳过无 `intake` 的维护任务。
- 《绝区零》V2.2 音乐混剪按 [放克短片指南](docs/绝区零放克短片.md) 进入。沿用作者已表达的横屏、原皮、二维、自然表演偏好，具体要求以当次为准。只有音乐时也可以先定乐句，已有视频或封面任务保留原路径。只讨论标题、封面或思路时直接回答。
- 《原神》V2.2 音乐混剪按 [原神放克短片指南](docs/原神放克短片.md) 进入。默认横屏、原皮、二维、自然表演，本次指示优先。只有音乐时先定乐句，按镜段核对角色形态、元素光效和画风。V2.2 续剪只定位 `genshin-funk` 的剪辑任务，跳过工作流维护记录。只讨论标题、封面或思路时直接回答。

- 作者发起需要持续推进、留下文件或跨会话接力的任务时，按 [任务登记指南](docs/项目工作流与任务.md) 建立或定位任务。`任务/<场景>/<任务 ID>/` 中保存 `brief.md`、`task.json`、流程版本和本任务的交接产物。方案讨论、功能查询和查看软件均无需建立任务。
- 已有明确 ID 时按 ID 继续，读取任务绑定的流程快照、简报和对应的原生断点。按作品和场景只发现一个匹配的未完成任务时可直接继续。满足条件的任务有多个时列出标题、范围和当前状态，便于作者选定。平行交付另建任务，原任务修订保留历史记录。
- 正式作品保留各技能约定的原生路径。任务记录可保存提交凭证、明确的文件引用和版本。写正文、导入、追踪提交、资料补齐和审核沿用技能自身的原生入口。改编稿留在本任务内，沿用原生剧本相对结构。
- 步骤有可读成果并通过原技能检查后再登记完成。任务级阶段可汇总逐章、逐集或逐卷进度，执行顺序由技能决定。发布准备仅更新本地资料。番茄后台操作独立按原技能授权边界执行。

## GitHub 交付

- 本项目中所有有意义的文件都必须纳入 Git 并推送到 GitHub，包括源码、工作流、文档、正式作品、任务的 `inputs/`、`drafts/`、`results/`、`exports/`、`revisions/`、图片、音视频和可执行交付物。不得因文件较大、路径含中文或属于中间任务而擅自只留在本地。
- 仅允许忽略可再生缓存、编译中间目录和运行期锁：`__pycache__/`、`*.pyc`、`*.pyo`、`.task.lock`、`apps/novel-viewer/bin/`、`apps/novel-viewer/obj/`。如需新增忽略规则，必须先确认不会漏掉作品、素材、任务记录或交付物。
- 产生或修改文件的工作，只有在完成原技能检查、登记任务状态、提交 Git、成功推送当前分支到 `origin`，并确认远端提交与本地 `HEAD` 一致后，才能向作者报告“完成”。只完成本地保存或任务校验不得视为最终交付。
- 推送前先运行 `git status --short` 审查全部变化，使用 `git add -A` 纳入本轮所有有意义的新增、修改和删除；保留作者已有的无关改动，不得覆盖或丢弃。推送后运行 `py -3 tools/github_delivery.py`；若校验失败，明确报告未推送的文件、落后/超前状态或远端错误，不得声称已完成。
- 纯讨论、只读查看以及没有产生文件变化的检查无需创建空提交。需要提交时使用能说明本轮成果的提交信息，并在最终答复中给出提交哈希和远端分支。

