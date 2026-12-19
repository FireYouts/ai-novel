# 动画导演与分镜脚本独立项目

从日式 TV V3.18 的剧本前期制作与小说改编提取独立 Codex 项目。主目录为 E:/AI/ai-storyboard。原制片入口、作者旧稿和旧任务都保留。独立版只做文字导演设计、分镜与审查，不生成图片和影片。

原入口说明限定只有小说时不自行改编，且检查器依赖工作区任务快照、制片模块、旧 SAGE 任务地址。拆出后用小说改编技能生成工作剧本，作者已有定稿时优先沿用。由独立项目保存规则、镜号依据、校验器和示例。见 [V3.18 原快照](inputs/tv-v318.json)。

在原仓库运行 py -3 -B -m unittest tools.tests.test_tv_anime_storyboard tools.tests.test_tv_anime_directing tools.tests.test_tv_anime_sage，23 项通过。它们只覆盖原制片入口。独立版另行测试。
