# 原版分镜与表演资料

随附上游原件及许可，供独立项目按需读取。项目工作流决定交件目录和顺序。

| 项目与固定提交 | 原件与本地位置 | 实际使用范围 |
|---|---|---|
| [zenstory-ai/drama-skills](https://github.com/zenstory-ai/drama-skills/tree/9b25bffe7b40afc7b6f166fc6732cb63b7785ee1) · [许可](drama_skills/LICENSE) | `skills/short-drama-{assets,storyboard,review}/` 下的全部 Markdown 原样存入 `drama_skills/skills/`。`skills/short-drama/scripts/creator_markdown_check.py` 存为 [creator_markdown_check.py](drama_skills/creator_markdown_check.py) | 原版正式文档、审查规范、跨文档检查和解析函数。上游的部分内部函数也用于读取分镜，更新前须重跑回归。 |
| [chen-beidou/beidou-fenjing](https://github.com/chen-beidou/beidou-fenjing/tree/81aaf25e4c9ca94fc545ad062fd1e759f1ddf7b1) · [许可](beidou/LICENSE) | 五篇原文在 [beidou/references](beidou/references) | 情绪、对峙、动作、巨物、声画事件的分场演出参考。没有引入 Seedance 分包和生成程序。 |
| [generative-media-skills](https://github.com/calesthio/generative-media-skills/tree/8c85352d5d75d4dcbe58480bd138e37b9742bab1/skills/production/content-formats/anime-animation-production) · [许可](anime/LICENSE) | [anime/SKILL.md](anime/SKILL.md) | 读取第 1.2、5 节的有限动画和分镜参考。SAGE 词汇文件提取第 5 节 Cutting rhythm and shot types。 |
| [cinematic-skills](https://github.com/AustinZ21/cinematic-skills/tree/0e5b3fe575740cd022d9ffdec7b7568684c885a5/skills/shot-director/references) · [许可](camera/LICENSE) | [camera/cheat-sheets.md](camera/cheat-sheets.md) | 词汇文件提取克制情绪、独白、双人对话、场景建立和物件五行。 |
| [Tencent/DigitalHuman](https://github.com/Tencent/DigitalHuman/blob/989eb4c9d787f411abc0bbb68533f4f4a55f3f12/ScriptAgent/code/critic_agent_script.py#L226-L337) · [许可](script_agent/LICENSE.txt) | 用 Python `ast.parse` 定位顶层 `SCRIPT_EVALUATION_PROMPT`，用 `ast.literal_eval` 取字符串，按 UTF-8 不加换行保存到 [原评审模板](script_agent/SCRIPT_EVALUATION_PROMPT.txt)。SHA-256 为 `639968eba3db60008e0e8237807dbd4c36df7d62833dc812349fbc7040e37a52`。 | 填充原版四维评审提示，导出纯文本时去掉行尾空格。当前 Codex 会话做评审。没有安装、运行 7B 权重或远程裁判。 |
