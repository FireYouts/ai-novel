# 日式 TV 动画 V3.18 · 从剧本到导演建议

只在新任务需要设计分镜时使用。作者交来的分镜、已绑定快照的旧片按原流程续做。维护实测见[《蓝票夹》对照与取舍](../任务/jp-tv-anime/t-20261219-093857-6b321919/results/试跑与取舍.md)。

只需要从小说或剧本做到文字分镜时，可以直接打开[动画导演与分镜工作室](../projects/ai-storyboard/README.md)。它自带改编入口、规则出处、分镜检查和离线审阅页。需要继续做原画、配音和试拍时，仍从本项目的 TV 制片入口接续。

## 做一场戏

默认由 Codex 读剧本、排镜及评价。本机 4B 不参与这条路径。[本次实测](../任务/jp-tv-anime/t-20261219-144437-f2c3a52b/results/导演试验.md)单列三集迭代与其余各集的候选规则。[规则库](../任务/jp-tv-anime/t-20261219-144437-f2c3a52b/results/导演规则.html)可核对出处、做法和边界。规则用于提出备选，不能越过剧本或批准拍摄。

1. 按[工作剧本](../.agents/skills/jp-tv-anime/references/ai-storyboard.md)核对发话者、动作先后和画面字。把原文分成连续的叙事组。先想一个最少镜头的版本，标出哪一拍让观众改变判断。
2. 查[分组目录](../任务/jp-tv-anime/t-20261219-144437-f2c3a52b/results/library/scenarios/scenario_index.md)或按关键字读具体条文。优先看相似情境和不适用边界。除了本片的事件，再问是否需要呈现倾听反应、遮挡、交付过程或两次出现的同一个声音。原导演改了剧情时只借处理手段。不要自动套用相似的词。
3. 站在观众位置复述原剧本和候选分镜。比较行动者、受力对象、出入画、身体支撑、称呼、口气、声音与画外信息。把机位移动后才能看见的新信息写清楚。挑不出实际收益就守住原机位。
4. 确实用到规则才记录。由 Codex 在 `drafts/sage/decisions.json` 保存 `script_sha256` 和 `groups`。调用 `lines` 取工作稿摘要和行号。每组写 `lines`（含首尾两行编号，组间连续覆盖至最后一行）、`event`（剧本依据）、`staging`（演法与切点）、`check`（复核内容）、可选 `use` 和 `reject`（规则 ID 到理由的映射）。[完整工作示例](../任务/jp-tv-anime/t-20261219-144437-f2c3a52b/drafts/sage/decisions.json)包含放弃采用的情形。实际写稿用[导演分镜表](日式TV动画导演分镜.md)，逐组核对实际拍出的镜头。格式检查不证明判断正确。

```powershell
py -3 tools/tv_anime_sage.py lines $id
py -3 tools/tv_anime_sage.py library --iterated 接触 支撑
py -3 tools/tv_anime_sage.py library 交接 停顿
# Codex 写完 decisions.json 后才运行下一行。每次有独立版本，无需语言模型服务。
py -3 tools/tv_anime_sage.py record $id
# 阅读实际生成的导演建议.md，选用时以真实版本号替换 v001
py -3 tools/tv_anime_sage.py select $id --run v001
```

## 从新样本提取技巧

读同一集的剧本和导演镜头，用剧本物理行号与有效镜号分别定位。辨别一行多镜、复制台词、未给出旧镜的“沿用”和导演另改的剧情。每条须分别写原证据、适用场合、可拍做法、反例。只在一场见到的现象先算候选，不能把具体秒数、人物、剧情或机位当成普遍指令。

需要验证时，提取员只给可迁移条文，另一独立上下文仅看剧本和条文试拆。评审员凭证据按节奏、画面、景别、角度和运镜逐项指出出错镜头，先分清规则错误和执行偏差，再做有证据的局部改写。检查下一轮是否实际改变画面，并留出目标项目单独迁移。涉及术语、听者、动作和笑点时，必须核实前后场。不得把模型自报采纳当作实际效果。

## V3.17 旧任务及显式对照

以下 `infer`、`evolve`、`cluster` 为旧本地模型的实验路径。只有旧任务需要复现或作者明确要求时使用。当前任务禁用小模型时不走这一路径。其他命令 `consult`、`select`、`withdraw` 可以独立使用。

```powershell
# $id 为当前动画任务 ID。每次推理新建 drafts/sage/vNNN
py -3 tools/tv_anime_sage.py infer $id
# 查例子里的听者反应、静止与运动、连续性构图、视线剪切。consult 不起模型
py -3 tools/tv_anime_sage.py consult D031 D039 D072 D076
# 审读后如采用，把 v001 换为实际版本
py -3 tools/tv_anime_sage.py select $id --run v001
# 需要撤选才运行，旧记录归档，版本目录仍保留
py -3 tools/tv_anime_sage.py withdraw $id
```

当转折被吞掉、出现跨段抢动作时，可以给 SAGE 一份带节拍标题的副本。Codex 在原段前单独插入 `### 节拍 听见画外呼喊` 这样的标题和一个空行，正文逐字保留。用 `infer $id --beats inputs/分段.md` 重跑。程序验证去掉这些标题后与本次输入相同。剧本过长可用 `--script inputs/选段.md` 按场研究。选段与全稿不同，不能作为全稿直接选用。

推理目录有原生 `native/groups.json`、`routing.json`、`storyboard.csv`、`attribution.json`、`run_manifest.json`。查看 `source.json` 中的完成标记和问题清单。分组正文与原文不符、空组、缺镜头信息、可识别的台词原词、说话人、顺序或次数有误时，保留结果供诊断并拒绝选用。正文检查忽略标题、空白和常用强调符号。检查通过仍可能存在跨镜重复、跳过反应或把画外人拍进来。回看剧本和镜头的具体事件。

选用只写 `drafts/sage/selected.json`，与工作剧本及建议的 UTF-8 文本摘要绑定。正式导出把来源写入 `plan.json`，另存 `导演建议.md`。更换、撤选、改写选用稿或修改原剧本后要重新导出和复审。分镜检查和登记不启动模型。

## 采用的项目和边界

| 现成来源 | 实际使用 |
| --- | --- |
| [SAGE 参考实现](https://github.com/creDreams/SAGE/tree/103588720b7e44752abafb72c62358c0594b3a2e) · [论文](https://arxiv.org/abs/2608.17468) | 直接调用原版 `run_episode_evolution`、`cluster_rule_corpus`、`run_inference`。上游未随代码发布实验成品规则和情景包，仓库未见单独的代码许可。保留外部检出，仅作本地复现，未将源码并入本项目。 |
| [DirectorSkills](https://github.com/geegl/directorskills/tree/57d2ef52de61b926bdcac13fe27d07c17bc36516) | 98 个可供查阅的导演条目。只读取标题、触发条件 A2、执行步骤 E 和适用边界 B 相关内容，排除原书摘录段。默认挑选 16 个与分镜、表演、声画直接相关的条目，每条临时映射为一个可检索包，默认每组取 3 个。用 `--full` 可查全库。D 编号按固定版本的目录排序，情景号只在本次索引内有效。 |
| [PROSE](https://github.com/creDreams/PROSE/tree/0b33135d4731876c2619b898ac51557bb2f69225) | 三剧共 68 对公开剧本和导演分镜，用于配对学习及对照。样本截取与署名见[任务简报](../任务/jp-tv-anime/t-20261219-093857-6b321919/brief.md)。 |
| [动画和摄影原件](../tools/vendor/tv_storyboard/README.md) | 取 [anime §5](../tools/vendor/tv_storyboard/anime/SKILL.md) 的留画、反应镜与动作参考及[摄影速查](../tools/vendor/tv_storyboard/camera/cheat-sheets.md)的场景选择，作为 SAGE 词汇参考。缺模型或建议不适用时直接查原文。 |

同类项目中，[AI 漫剧视觉导演](https://github.com/ruijiaang-lab/ai-manju-visual-director)可提供场景卡和镜头卡，[director-skills](https://github.com/kangarooking/director-skills)偏向视频提示与表演描述。已有 Drama Skills 负责正式文档，这轮没有另装一套镜头表。项目侧只负责输入适配、范围选择、调用本地模型、结果检查、文档与选用交接。

## 旧版对照的本地运行

工作区旁的 `TVAnimeDirectorRuntime` 放三个固定版本、隔离 Python 环境、缓存和聚类模型。已装好的机器平时只需 `doctor`。重建环境建议使用实测的 Python 3.12、Git、uv、兼容本机参数的 llama.cpp 及已有对话模型。首次 setup 联网取公开依赖。固定版本不符或外部检出有改动时停止，不覆盖本地文件。

```powershell
# 换机器时可覆盖这三项，使用当前机器的默认值时省略
$env:TV_SAGE_HOME = 'E:/AI/TVAnimeDirectorRuntime'
$env:TV_SAGE_SERVER = 'E:/AI/GenshinFunkRuntime/llama/llama-server.exe'
$env:TV_SAGE_MODEL = 'E:/VidoToStoryModel/models/Qwen3VL-4B-Instruct-Q4_K_M.gguf'
py -3 tools/tv_anime_sage.py setup --embedding
py -3 tools/tv_anime_sage.py doctor
```

旧命令的生成与试评共用本机 4B 量化模型。只在聚类时启动 [Qwen3-Embedding-0.6B Q8](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF)。本地服务绑定回环地址，使用临时端口，正常结束或报错后关闭。没有发送工作剧本到外部推理服务。对话上下文 24576，分组串行，长稿按场试用。参数和模型与论文实验不同。

## 旧版对照的自动学习

以下命令复用维护试验格式。使用配对文本与导演 CSV，剧集标识应唯一。只有成片时先保留来源和时间码，根据画面核实对白、动作、声音、镜头边界，区分人工还原稿与导演原稿。没有配对证据时可直接走上面的导演条目。

```powershell
py -3 tools/tv_anime_sage.py evolve $id --episode BTW11 --script inputs/prose-11.md --reference inputs/prose-11.csv --rounds 2
# 下面的版本号只适用于全新目录。选同一轮的规则，分集用不同 ID
py -3 tools/tv_anime_sage.py cluster $id --small --rules drafts/sage/v001/native/round-02/rules.json
py -3 tools/tv_anime_sage.py infer $id --scenarios drafts/sage/v002/native/scenarios
```

每轮查看实际镜头、原始评分、归因和规则差异。上游以同维度内的条件和做法去重，至少要剩四条。`--small` 只调整小样聚类搜索范围。试验评分采用论文的五维及本地简化说明，检查总分算术、维度编号和名称、规则的反例及迁移效果。试验包只经显式参数进入推理，始终与日常条目分开。当前没有训练或替换模型权重。
