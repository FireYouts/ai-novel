# 立绘 PV · Remotion + Codex

把立绘发到对话里，附上角色背景或一句想表达的情绪。也可以给图片目录。比如「用这些图做立绘 PV。她在风暴里守了一夜，等到天亮才笑。镜头和转场你定。」指定配乐、比例、长度、顺序、禁裁区域、标题、参考片或停止点时以本次要求为准。无需写脚本或选模板。

Codex 在对话中查看素材、听音乐、编排镜头并检查样片。命令行负责登记、校验、渲染和交付。无需另装 ChatGPT 插件或配置 OpenAI API 密钥。项目 Git 规则也覆盖原图、音乐和导出。

## 环境与入口

从仓库根执行。使用 Python 3.11+、Pillow 10.1+、NumPy、Node.js 22 或 24、npm、FFmpeg/ffprobe、Chrome 或 Edge。自定义浏览器可设 `PV_BROWSER`。首次 doctor 或渲染用 npm ci 按 apps/portrait-pv/package-lock.json 安装至用户缓存 ai-novel-pv，后续使用本机缓存。渲染使用 Remotion、H.264 和可选的 AAC 音轨，预览为半分辨率，时间轴与正式版一致。

```powershell
py -3 tools/portrait_pv.py doctor
py -3 tools/portrait_pv.py start --title "守灯人" --story "守了一整夜，日出才笑" --images 'D:\素材\立绘' --music 'D:\素材\潮声.wav'
py -3 tools/portrait_pv.py list
```

`--images` 可列多个文件或目录，目录仅读首层 PNG、JPEG、WebP 静帧。按输入顺序、目录内文件名排序编号。图片和可选原曲复制进任务 inputs/。无音乐时省掉 --music，默认无音轨；如需自编声音，先制作音频再导入。给已有空任务补录时用 --task ID 代替 --title，--demo 仅用于验收样例。list 隐藏演示。没有 ID 时按片名和进度查找，多个匹配再让作者选。

## 编排

读任务的 inputs.json、brief.md、index.jpg 和原图。音乐 onsets 是按原曲秒数给出的能量突增候选。结合实听和故事选择开头、情绪转折、高潮与余韵。没有指定时以横屏 1920×1080、30 fps 起稿，按素材和意图调整。给不同图不同的镜长，挑出值得复用的局部。图是静帧，转身、眨眼等需要单独的动作素材。

编辑最新 drafts/vNNN/plan.json。保留 start 的顶层字段，shots 数组每项一镜。下例第二镜进入时第一镜额外延长 12 帧作为底图，总长仍为 150 帧。

```json
[
  {
    "image": "I001", "intent": "由全身推到眼神，向右留白",
    "frames": 60, "keys": [[0,0.5,0.5,1],[1,0.42,0.32,1.8]]
  },
  {
    "image": "I002", "intent": "沿视线擦入远景",
    "frames": 90, "enter": "wipe", "transition": 12,
    "keys": [[0,0.6,0.5,1.3],[1,0.5,0.5,1]], "fx": ["dust"]
  }
]
```

| 字段 | 含义 |
|---|---|
| width、height、fps、fade、color | 宽高为 4 的倍数，整数帧率 1–60，首尾淡化帧数，六位色值用于底色和淡化 |
| audio | 静音填 null。有配乐时 start 是原曲起秒，gain 是线性音量，源长度须覆盖全片。原速截取，首尾短淡化 |
| keys | 每点依次为镜内时间比例、原图焦点 x、y、倍率。前三项 0–1，时间从 0 严格递增到 1，倍率至少 1。静止用两个相同位置 |
| fit、ease | cover 默认铺满并限制边缘，等比例图倍率 1 时横移无效。contain 等比全图居中，非透明底自动铺模糊背景。缓动 soft、in、out、linear |
| enter、transition | 首镜和硬切为 cut，转场 0 帧。其他可用 dissolve、wipe、iris、shutter、flash，长度至少 2 帧且小于本镜。切点是新镜开始帧 |
| layers | 由后至前叠加的图层数组，每层有独立 image、keys，可选 fit、ease、opacity。背景与透明前景走不同轨迹产生视差 |
| fx、light | fx 数组可选 dust、snow、sweep、vignette。light 为画面坐标 [x,y] 的暖光，检查是否跟焦点冲突 |
| caption | text 主标题、可选 sub 副标题、x 和 y 为左上角画面比例，size 相对画面短边，可选 color。复看字体与边界 |

## 试剪与返修

```powershell
py -3 tools/portrait_pv.py check $id
py -3 tools/portrait_pv.py preview $id
# 如需修改，先另开下一版，再改新版 plan.json，重跑 check、preview
py -3 tools/portrait_pv.py revise $id --note "第二镜露出完整灯塔，减弱风雪"
# 通过复核的版本继续
py -3 tools/portrait_pv.py review $id --note "写入实际复核依据及限制"
py -3 tools/portrait_pv.py render $id
py -3 tools/portrait_pv.py finish $id --note "写入正式版复查结论和交接说明"
py -3 tools/novel_tasks.py validate $id
```

以实际 ID 设置 $id。check 核对源指纹与路径、时长和效果参数。先看 drafts/vNNN/preview.mp4 与 frames.jpg，再记录 review。试剪后不要原地改表，revise 复制最新镜头表并将下游标回待复查。保留旧版交付。重新导入整组素材或并行剪另一版可另建任务并在简报注明来源。

正式版看 exports/vNNN/film.mp4、frames.jpg、check.json。技术检查覆盖尺寸、帧率、解码帧数、编码、音轨和音频时长。重点复看首尾、切口、瞬间闪光、文字和乐句，记录实际检查范围后 finish。项目源码、依赖锁、任务输入、镜头表和版本一起保留。工作流登记与 GitHub 交付沿用[项目指南](项目工作流与任务.md)。
