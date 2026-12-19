# 日式 TV 动画 V3.17 · 从剧本到导演建议

只在新任务需要设计分镜时使用。作者交来的分镜、已绑定快照的旧片按原流程续做。维护实测见[《蓝票夹》对照与取舍](../任务/jp-tv-anime/t-20261219-093857-6b321919/results/试跑与取舍.md)。

## 做一场戏

1. 在任务内完成[工作剧本](../.agents/skills/jp-tv-anime/references/ai-storyboard.md)的转录。读完整场，写清观众何时获得信息、谁的反应决定下一个切点，哪些动作必须让人亲眼看见。
2. 用原版 SAGE 对工作剧本做分组、检索和试拆。先看 `导演建议.md` 里的分组和检索结果，再看候选镜。按 `index.json` 用 D 编号查对应的原始条目，核对做法和不适用的情形。模型自报归因和实际采用的做法分开记录。
3. Codex 对照原稿逐组取舍。检查画外音与画内反应、持物状态、出入画方向、停顿和因果，尤其核对各组首末的动作。凡是镜头移动，写出移动后观众才知道的事。固定镜头也可有完整动作。若两组仅改变焦点，试着保留同一机位。只有在整段看得懂时才合镜。
4. 有实际借用才选用参考。按现有[导演分镜表](日式TV动画导演分镜.md)写清定格、单图摄影、局部表演或连续作画及其时点。照常编写工作分镜、镜头时长、视觉设定和审查稿。把采用和放弃的理由写进 `审查.md`，模型没有批准权。保留原配音和原脚本约束。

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

## 本地运行

工作区旁的 `TVAnimeDirectorRuntime` 放三个固定版本、隔离 Python 环境、缓存和聚类模型。已装好的机器平时只需 `doctor`。重建环境建议使用实测的 Python 3.12、Git、uv、兼容本机参数的 llama.cpp 及已有对话模型。首次 setup 联网取公开依赖。固定版本不符或外部检出有改动时停止，不覆盖本地文件。

```powershell
# 换机器时可覆盖这三项，使用当前机器的默认值时省略
$env:TV_SAGE_HOME = 'E:/AI/TVAnimeDirectorRuntime'
$env:TV_SAGE_SERVER = 'E:/AI/GenshinFunkRuntime/llama/llama-server.exe'
$env:TV_SAGE_MODEL = 'E:/VidoToStoryModel/models/Qwen3VL-4B-Instruct-Q4_K_M.gguf'
py -3 tools/tv_anime_sage.py setup --embedding
py -3 tools/tv_anime_sage.py doctor
```

生成与试评共用本机 4B 量化模型。只在聚类时启动 [Qwen3-Embedding-0.6B Q8](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF)。本地服务绑定回环地址，使用临时端口，正常结束或报错后关闭。没有发送工作剧本到外部推理服务。对话上下文 24576，分组串行，长稿按场试用。参数和模型与论文实验不同。

## 学习已有导演分镜

以下命令复用维护试验格式。使用配对文本与导演 CSV，剧集标识应唯一。只有成片时先保留来源和时间码，根据画面核实对白、动作、声音、镜头边界，区分人工还原稿与导演原稿。没有配对证据时可直接走上面的导演条目。

```powershell
py -3 tools/tv_anime_sage.py evolve $id --episode BTW11 --script inputs/prose-11.md --reference inputs/prose-11.csv --rounds 2
# 下面的版本号只适用于全新目录。选同一轮的规则，分集用不同 ID
py -3 tools/tv_anime_sage.py cluster $id --small --rules drafts/sage/v001/native/round-02/rules.json
py -3 tools/tv_anime_sage.py infer $id --scenarios drafts/sage/v002/native/scenarios
```

每轮查看实际镜头、原始评分、归因和规则差异。上游以同维度内的条件和做法去重，至少要剩四条。`--small` 只调整小样聚类搜索范围。试验评分采用论文的五维及本地简化说明，检查总分算术、维度编号和名称、规则的反例及迁移效果。试验包只经显式参数进入推理，始终与日常条目分开。当前没有训练或替换模型权重。
