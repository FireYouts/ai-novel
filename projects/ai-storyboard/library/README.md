# 导演规则和原始出处

[规则清单](rules.json) · [情景包与成员编号](packs.json) · [原稿文件索引](corpus.json)

项目内带 68 集 PROSE 剧本与专业导演分镜，分为 BW 20 集、HT 23 集、MC 25 集。381 条规则中，30 条来自 BW014、HT020、MC016 的十轮试拆，其余 351 条做过原稿交叉复核，仍为候选。初提与迭代都不能用作自动审片结论。规则由 Codex 从配对资料中归纳，借鉴 [SAGE 的提取和迭代方法](https://github.com/creDreams/SAGE/tree/103588720b7e44752abafb72c62358c0594b3a2e)。聚类时用过 SAGE 公开代码与 Qwen3-Embedding-8B，分成 11 组。项目只带归纳结果与出处，使用时不需要聚类或启动模型。此处未收录作者发布的成品规则包。

规则编号以剧集开头。condition 是情境，practice 是建议，exclude 是不适用边界，evidence 说明观察到什么以及原文与实拍设计的差别。script 对应本地剧本文本的物理行，director 对应 CSV 的镜号。cycles 表明该集是否做过十轮试拆。不要把专业导演对原故事的增删当成编剧指令。

```powershell
py -3 storyboard.py rules
py -3 storyboard.py rules --pack 5
py -3 storyboard.py rules --iterated 受力 交接
py -3 storyboard.py rules --evidence BW014_B03
py -3 storyboard.py rules --verify
```

**署名与变更**　[PROSE 数据源 0b33135](https://github.com/creDreams/PROSE/tree/0b33135d4731876c2619b898ac51557bb2f69225)，© 2026 The PROSE Authors，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。BW、HT、MC 对应 Beyond the Wall、His Toyboy、My Cure。剧本提取单集正文，省去重复的全剧简介。专业表去空行和空尾列，按有效记录次序统成九栏。MC013 中一条仅含场景的记录保留。见 [逐集原始摘要和工作摘要](corpus.json)。本项目对材料另作中文归纳、复核及情景索引，未获原作者背书。PROSE 改编材料保留上述署名和许可，示例和工具不据此获得相同许可。
