# TV 动画分镜上游原件

这些文件供 [jp-tv-anime](../../../.agents/skills/jp-tv-anime/references/ai-storyboard.md) 按需读取，不注册全局技能。下表中的上游原件均按各自 MIT 许可随附，保持原文，例外仅为下列目录映射与字符串提取。TV 对接代码在 [tv_anime_storyboard.py](../../tv_anime_storyboard.py)。

| 项目与固定提交 | 原件与本地位置 | 实际使用范围 |
|---|---|---|
| [zenstory-ai/drama-skills](https://github.com/zenstory-ai/drama-skills/tree/9b25bffe7b40afc7b6f166fc6732cb63b7785ee1) · [许可](drama_skills/LICENSE) | `skills/short-drama-{assets,storyboard,review}/` 下的全部 Markdown 原样存入 `drama_skills/skills/`。`skills/short-drama/scripts/creator_markdown_check.py` 存为 [creator_markdown_check.py](drama_skills/creator_markdown_check.py) | 原版正式文档、审查规范、跨文档检查和解析函数。上游的部分内部函数也用于读取分镜，更新前须重跑回归。 |
| [chen-beidou/beidou-fenjing](https://github.com/chen-beidou/beidou-fenjing/tree/81aaf25e4c9ca94fc545ad062fd1e759f1ddf7b1) · [许可](beidou/LICENSE) | 五篇原文在 [beidou/references](beidou/references) | 情绪、对峙、动作、巨物、声画事件的分场演出参考。没有引入 Seedance 分包和生成程序。 |
| [generative-media-skills](https://github.com/calesthio/generative-media-skills/tree/8c85352d5d75d4dcbe58480bd138e37b9742bab1/skills/production/content-formats/anime-animation-production) · [许可](anime/LICENSE) | [anime/SKILL.md](anime/SKILL.md) | 读取第 1.2、5 节的有限动画和分镜参考。SAGE 词汇文件提取第 5 节 Cutting rhythm and shot types。 |
| [cinematic-skills](https://github.com/AustinZ21/cinematic-skills/tree/0e5b3fe575740cd022d9ffdec7b7568684c885a5/skills/shot-director/references) · [许可](camera/LICENSE) | [camera/cheat-sheets.md](camera/cheat-sheets.md) | 词汇文件提取克制情绪、独白、双人对话、场景建立和物件五行。 |
| [Tencent/DigitalHuman](https://github.com/Tencent/DigitalHuman/blob/989eb4c9d787f411abc0bbb68533f4f4a55f3f12/ScriptAgent/code/critic_agent_script.py#L226-L337) · [许可](script_agent/LICENSE.txt) | 用 Python `ast.parse` 定位顶层 `SCRIPT_EVALUATION_PROMPT`，用 `ast.literal_eval` 取字符串，按 UTF-8 不加换行保存到 [原评审模板](script_agent/SCRIPT_EVALUATION_PROMPT.txt)。SHA-256 为 `639968eba3db60008e0e8237807dbd4c36df7d62833dc812349fbc7040e37a52`。 | 填充原版四维评审提示，导出纯文本时去掉行尾空格。当前 Codex 会话做评审。没有安装、运行 7B 权重或远程裁判。 |

## 复验

在项目根运行。上游整套测试要在对应固定提交的独立检出目录运行，需设置 `$env:PYTHONUTF8=1`，保证 Windows 下子进程也用 UTF-8。

```powershell
py -3 -X utf8 tools/vendor/tv_storyboard/drama_skills/creator_markdown_check.py --partial 任务/jp-tv-anime/t-20261218-120956-7204097c/drafts/剧集/EP001
py -3 -X utf8 -m unittest tools.tests.test_tv_anime_storyboard
# 在上游 drama-skills 检出目录
py -3 -m unittest discover -s tests -p "test_creator*.py"
py -3 skills/short-drama/scripts/creator_markdown_check.py examples/creator-first/EP001
```

[试拆记录](../../../任务/jp-tv-anime/t-20261218-120956-7204097c/results/接入前试拆.md)保存了原始校验器能检出的错误和漏检案例。TV 的校验额外要求可交接的镜号、明确镜长、原话起音镜、入画素材和已审版本。没有用分数自动签发审查结论。

## 比较过但未启用的方案

- [COLINXIO/storyboard-AGENT](https://github.com/COLINXIO/storyboard-AGENT/tree/121b58b24e9f8f8eca0d92757d7ccc8698776cd1) 的九种修复依赖其专用结构与模型。单独测试本地规则后发现对固定机位内的人物走动也会告警。配套的[五阶段技能](https://github.com/COLINXIO/aigc-storyboard-pipeline-SKILL/tree/9cab64ffc7e64f9bf4502f55308fbb9d10ce69df)要求另一套分镜表。保留本项目已验证的单份分镜。
- [Camera Artist](https://arxiv.org/abs/2604.09195) 未核实可直接复现的官方实现。未自制同名流程。

## 外部运行库

[SAGE、PROSE 与 DirectorSkills 的固定版本、出处和用法](../../../docs/日式TV动画导演系统.md)。这些仓库留在外部环境，运行时仅把 DirectorSkills 的触发、步骤和适用边界作为模型输入。
