# 日式 TV 动画 · 接入现成导演规则和 SAGE 本地推理

## 任务目标

优先复用上游导演知识和代码，在本机打通取规则、分镜推理、反馈修正和既有剧本分镜工作流。沿用现成素材做验证，不启动视频生成或替换已有镜头。

## 取用与范围

- 采用 [SAGE 原版运行库](https://github.com/creDreams/SAGE/tree/103588720b7e44752abafb72c62358c0594b3a2e) 和 [DirectorSkills 现有条目](https://github.com/geegl/directorskills/tree/57d2ef52de61b926bdcac13fe27d07c17bc36516)。范围比较、许可和本地运行方式见[工作流文档](../../../docs/日式TV动画导演系统.md)。运行库与模型在项目外，保留固定检出及校验配置，工作区交付对接程序和试验记录。
- [PROSE · Beyond the Wall EP011](https://github.com/creDreams/PROSE/tree/0b33135d4731876c2619b898ac51557bb2f69225/data/beyond-the-wall)，© 2026 The PROSE Authors，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[本次剧本](inputs/prose-11.md)截取原剧本第 47–73 行，[导演 CSV](inputs/prose-11.csv)取表头和前七条数据，按 CSV 重写换行。v001 演化、v002 聚类及 v006、v007 的推理试验基于该节选，衍生试验材料保留该署名和许可。评分与变体由本地模型产生，未经原作者认可。
- 《蓝票夹》原稿、工作剧本、视觉设定、旧四镜稿来自[已有试拆任务](../t-20261218-120956-7204097c/drafts/剧集/EP001/分镜.md)。复用资料只复制进此维护任务。[分段稿](inputs/蓝票夹分段.md)只加标题，[修订稿](drafts/剧集/EP001/分镜.md)沿用前两镜、合并后两镜，并按现行流程另排演出表。未创建影片生产任务或改动原件。
