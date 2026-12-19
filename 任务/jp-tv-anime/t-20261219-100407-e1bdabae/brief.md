# SAGE · PROSE 全 68 集演化与《钓一条就走》分镜对照

## 任务目标

在现有本机推理环境用 SAGE 原始管线对 68 对剧本与导演分镜逐集提取、演化和聚类。用独立的《钓一条就走》剧本试拆，核对旧版。保留原片。

## 实验范围

以[公开代码 1035887](https://github.com/creDreams/SAGE/tree/103588720b7e44752abafb72c62358c0594b3a2e)的调用顺序为准。按委托全 68 集入库，无留出。按[论文 §3、§4 与附录 C](https://arxiv.org/html/2608.17468v1)预先指定第 5 轮作为主对照，第 10 轮为终轮对照。本地不以分数回选轮次。先核对整场因果与台词、画外音和笑点顺序，再读镜头与运动。五场都比较，重点看旧版 S38–40。没有视频制作或改动在制片的授权范围。

## 输入和许可

- [PROSE 数据源 0b33135](https://github.com/creDreams/PROSE/tree/0b33135d4731876c2619b898ac51557bb2f69225) © 2026 The PROSE Authors，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[数据清单](inputs/corpus.json)列各集来源、摘要和原稿定位。BW、HT、MC 对应 Beyond the Wall、His Toyboy、My Cure。工作输入提取各集正文，去掉重复的全剧设定与梗概。CSV 去除空行、空尾列，按有效记录顺序统一九栏镜号。保留 MC013 只写场景的一行。PROSE 改编材料保留上述署名及许可，模型结果未经原作者认可。
- [原项目](../t-20261218-125013-dbf32f11/brief.md)保留原样，[五场工作稿](inputs/fishing/剧本.md)源自该项目 v004。测试只输入工作剧本、词表及该轮情景包。本片旧分镜、音轨、画面时点、上次导演建议和 DirectorSkills 均不进入候选生成。以既有作者文件为本次文字分镜对比来源。

## 复核入口

脚本保存在 [drafts](drafts)。在仓库根目录使用 `py -3 -B 任务/jp-tv-anime/t-20261219-100407-e1bdabae/drafts/progress.py` 可只读核对已落盘的回合。每轮的评分、原始分镜及跨轮改写独立保存。核对进展时以文件为准，不将仅发出的请求计为完成。
