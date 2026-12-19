# 日式 TV 动画 V3.0　动态分镜与逐镜制片

V3.15 新任务先读[自然演出与动作连续性](日式TV动画自然演出.md)，执行逐镜选型、分类试拍、姿势与实投时点绑定、原速复审和试剪隔离。预演与摄影可用[定长骨架和分层工具](日式TV动画预演与分层.md)。旧任务按绑定快照执行。

[操作总览](日式TV动画制作.md) · [技能](../.agents/skills/jp-tv-anime/SKILL.md) · [本轮试验](../任务/jp-tv-anime/t-20261217-041327-cd88f6af/results/对照复盘.md)

V3 调整制片顺序和工具，板格式仍为 `tv-cel/2`。旧任务读取各自的快照，不需要修改任务或重新选片。下文的 $id 代表已经登记的任务 ID，命令从项目根 PowerShell 执行。分镜练习只做请求的步骤，正式制作则先确定整片的时间，再逐镜换成实拍。

## 先看故事能不能讲清楚

| 画面问题 | 优先尝试 | 先看什么 |
| --- | --- | --- |
| 听见呼唤后转头 | FL2VA，起幅与方向明确时先用少量原画 | 眼神先动，头肩跟随，发梢晚停 |
| 双手交接、奔跑、绕拍 | Ref2VA，姿势图定外观，预演片定动作 | 接触瞬间、重心和道具最后位置 |
| 机械、光效或必须按指定轨迹运动的物体 | Blender 或代码直接渲染，External 入轨 | 结构、透视、轮廓、运动起止和碰撞 |
| 只在几帧出错 | 比较前后两端，再按[摄影表](日式TV动画制作.md#局部修正与摄影表)修正 | 维持连续运动，遮挡和翻面不得靠补帧猜测 |

先把停顿与反应放进分镜。给 `shots` 的单镜添加 `animatic`，顶层 `animatic_audio` 放临时对白、环境声和动作音。例如下列单镜共有 124 帧。

```json
{
  "animatic_audio": [
    {"file":"inputs/platform.wav","frames":[0,124],"gain_db":0}
  ],
  "shots": [
    {"animatic":{"method":"Blender 预演 + H3","file":"inputs/handoff.mp4"}}
  ]
}
```

这只是新增字段，完整示例见 [A 版](../任务/jp-tv-anime/t-20261217-041327-cd88f6af/drafts/A.json) 和 [B 版](../任务/jp-tv-anime/t-20261217-041327-cd88f6af/drafts/B.json)。新项目使用自己的原画、节拍和授权声音。

```powershell
py -3 tools/tv_anime.py check $id
py -3 tools/tv_anime_animatic.py $id
py -3 tools/tv_anime_director.py next $id
```

- `animatic.file` 是恒定 24 fps 的干净视频，源帧零点对齐原始镜头。按 `use` 截取。没有视频时就近切换首、中、尾原画，缺姿势时回退到首张编号参考图或第一段视频。角色表不宜充当构图，推荐提供单幅原画。外部渲染镜默认显示 `source`。
- 临时声从文件起点读，按成片帧号放置，含起始帧、不含结束帧。短音补静音，长音截尾。多轨可重叠，试听检查峰值。未列音轨时全静音。预演视频内嵌声不参与混音。
- `revisions/animatic/vNNN/` 有带底栏的 MP4、时间表和五项待审单。底栏含镜号、技术路线、源帧、整片帧、时码。核对全片节奏再记录意见。换分镜可用 `--board drafts/B.json` 保留并行版本。主板对应的 `next` 结果 `animatic.state` 为 matched、render 或 missing_input，匹配仅说明输入和视频对应。是否通过由审片者决定。
- 预演、H3 输入与成片分开。给 H3 的是干净的预演源视频。给成片的声音按选段重新打点，在 `mix` 声明。板内的 `refs` 只说明查阅目的。

## 三维预演与 H3 多参考

复跑票夹动作练习可执行以下命令，换新任务目录或新文件名以保留历史版本。这是专门为站务员交接设计的动作，其他动作要重做模型和表演。

```powershell
$root = "任务/jp-tv-anime/$id"
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P tools/tv_anime_hand_blocking.py -- --video "$root/inputs/handoff.mp4" --blend "$root/drafts/handoff.blend"
```

用 3D 手掌、手指关节和袖子排出交接时间。票夹作为单一刚体网格按键帧改变位置和角度。动作由作者排定，未使用物理碰撞求解。预演底色便于核对比例，连续检查指尖、斜带和站台是否相对滑动。快速动作要逐帧看。不同姿势之间有变化时，动作方向和握点比关键帧数量更重要。

```json
{
  "engine": {"mode":"Ref2VA","sampler":"standard","steps":20},
  "frames":124,
  "ref_images":["inputs/S02-grip.png"],
  "ref_videos":["inputs/handoff.mp4"],
  "guides":[
    {"frame":0,"file":"inputs/S02.png"},
    {"frame":64,"file":"inputs/S02-grip.png"},
    {"frame":123,"file":"inputs/S02-away.png"}
  ]
}
```

在六段提示中说明 `<Picture 1>` 决定造型、色彩、场景，`<Video 1>` 只给动作路径、握点、时序。引导帧不另占编号。每一项都是条件，不能保证逐帧照搬。用 `prepare` 核对真正参与的帧数，过短时先修预演。详见[输入规范和资源](../.agents/skills/jp-tv-anime/references/h3-backend.md)。

```powershell
$env:TV_ANIME_RESERVE_GIB='6.5'
py -3 tools/tv_anime.py doctor --mode Ref2VA --nodes
nvidia-smi
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory,FreeVirtualMemory
py -3 tools/tv_anime.py prepare $id S01
py -3 tools/tv_anime.py shoot $id S01
py -3 tools/tv_anime_director.py pack $id S01 v001 --focus 72 96
```

每次拍完单镜先实看实听，逐帧查接触处，填本版 review.json。要测试加运动参考的效果，先以 A 板拍摄，再保存副本，将 B 板作为当前分镜、复看动态分镜与 prepare，按下列命令复核差异。使用实际版本号。

```powershell
py -3 tools/tv_anime_director.py retake $id S01 v001 --change '增加动作预演及其用途说明' --keep '三张姿势、外观、种子、档位、时长、机位'
# 核对差异，再在同一条命令的末尾加入 --run 拍一次。审听 B 后比较
py -3 tools/tv_anime_director.py compare $id S01 v001 v002
```

## 程序渲染入轨

例如用同一布景的空景图做独立渲染，输入须为已获准的 16∶9 空景 PNG。

```powershell
& $blender -b --factory-startup --python-exit-code 1 -P tools/tv_anime_hand_blocking.py -- --finish --width 1536 --plate "$root/inputs/platform.png" --video "$root/inputs/finish.mp4" --blend "$root/drafts/finish.blend"
```

这条路线不调用 H3。给单镜设置 `"engine":{"mode":"External"}` 和 `"source":"inputs/finish.mp4"`。保留镜号、布局、入出状态、参考说明、`frames`、`use`、`description`、`soundscape`、`lines` 与原画审查。描述可写中文。移除 seed、first、last、guides、ref_images、ref_videos、ref_audios。源片要与工作画幅相同，或用 master 和单镜 canvas 声明同宽高比的源分辨率。帧数是实际正整数，无 17 帧步长限制。

仅导入 MP4 或 MOV，画面恒定 24 fps，至多一个音轨。没有声轨时补静音并在 render.json 标明 silence。要独立配音或拟音，使用成片 mix.replace 或事先将同步声混入源片。带声时核对声画等长。拍摄入口只读取视频，绝不执行板中指定的源代码。原片和输入摘要保留，按常规 prepare、shoot、pack、select、cut、verify 流程审看与验片。源片改变后，旧选片失效。

## 参考依据

- [日本作者 manac 的片头复盘](https://note.com/m4n4c/n/ned58fc1cc369)记录逐镜区分原画、H3、Blender 和代码特效的做法。
- [MIRAICHI 动作预演](https://note.com/miraichi_ai/n/n56c47dfd325a)演示将三维运动与人物、背景分开提供给 H3。
- [秋山翔的五秒镜头实验](https://akiyamasho.com/en/blog/directing-the-reference-part-2/)比较大量静帧与稀疏原画加动作草稿，原实验使用 Seedance。应用于 H3 时需要另行验证。
- [ComfyUI 多帧参考](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)说明了参考编号与指定帧引导的关系。
