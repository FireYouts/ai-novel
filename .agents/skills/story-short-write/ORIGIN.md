# 技能来源

本目录以 [oh-story-claudecode](https://github.com/zenstory-ai/oh-story-claudecode) 本机部署的 `story-short-write` 1.0.0 为基础，随附上游 [MIT 许可证](LICENSE)。

本项目为动画小说增加二创核对及 `scripts/check-phase2-contract.js --animation`，按整片非付费要求检查篇幅与分节。普通短篇仍走原平台契约。V3.12 增加日常轻喜剧、写前比较、因果核对和正文独立试读。更新上游时请保留这些适配，并分别复测两种模式。

## V3.12 的方法参考

下列文章与开源技能提供创作经验。这里仅归纳适合本项目的做法，未引入新的外部技能依赖。

- **把情节放回处境。** 参考[施艺的《直播》文末创作备忘录](https://m.sohu.com/a/862002945_121124729/)和[少数派的两次 AI 故事写作尝试](https://sspai.com/post/99070)。用人物当下想办的事筛选情节，舍弃需要旁人反常配合的冲突。
- **比较写法。** 参考[华东师大的微小说试写](https://m.thepaper.cn/newsDetail_forward_30927042)与 [ViavaCos 的逻辑检查](https://github.com/ViavaCos/novel-create-skill/blob/main/references/step-7-logic-check.md)。在未定的部分尝试不同选择，再核对因果和人物知道的信息。
- **分开检查故事与语言。** 参考 [Yunshiro 的写作与修订指南](https://github.com/Yunshiro/yunn-skills/blob/main/skills/novel-writer/references/writing-and-revision.md)、[huoren-write 的人物声音检查](https://github.com/laoguo2025/huoren-write/blob/main/references/character-voice.md)及 [short_novel_write 的完稿检查](https://github.com/gyyxs88/short_novel_write/blob/main/references/quality-checklist.md)。项目把读者的理解与写前意图对照，先修选择与关系，再读出声检查台词，保留能认出人物的细节。
