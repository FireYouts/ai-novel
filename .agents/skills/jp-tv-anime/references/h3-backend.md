# 本机 MiniMax H3 选档与实拍

从[制片指南](../../../../docs/日式TV动画制作.md)建项、选版、返修和交片。在 `tv-cel/2` 的每个镜头上写 `engine` 和 `seed`。旧版 `tv-cel/1` 保留首帧或首尾帧、Turbo 6 步的原行为。下表是这个项目接入的组合。

| 镜头任务 | engine | 实际输入与采样 |
|---|---|---|
| **V3.6 正式横屏 · 方案 C** | `{"mode":"FL2VA","sampler":"standard","steps":20}` | 1344 × 768、24 fps、W4A8、ClipProj 4B，移除 Turbo LoRA 和偏移节点。首帧必填，尾帧和中间姿势可选 |
| 预演，先看表演 | `{"mode":"FL2VA","sampler":"turbo","steps":6}` | `first` 必填，`last` 可选，指定中间原画用 [guides](../../../../docs/日式TV动画制作.md#避免对话和交物拍成换图)。W4A8、Turbo ckpt500、音画偏移 12/3 |
| 同一镜头复查转头拖影、发束闪动 | `{"mode":"FL2VA","sampler":"turbo","steps":8}` | 固定种子和原画，只改步数 |
| 分别指定人物、空间、表演或声源 | `{"mode":"Ref2VA","sampler":"standard","steps":20}` | 独立 Ref2VA 主模型和多参考节点。此档不接 `first` 或 `last`，V3 可用 `guides` 覆盖首尾及中间姿势 |

两个常规档沿用本机 ComfyUI 的 `video_minimax_h3_i2v.json` 和 `video_minimax_h3_r2v.json` 模板中的 `res_multistep`、`simple`、BasicGuider 和 24 fps。6、8、20 步用于受控比较，不承诺画质随步数上升。换种子时保持原画、提示、画幅和档位相同，再换步数。比较同一动作区间的虹膜、脸型、颌下影、接触、声音和耗时。原画失误或动作因果不清时先改原画，必要时在原镜内分段生成。

## 多参考镜头

V3 支持将 `MiniMaxH3ReferenceToVideo` 的正向条件传给连续的 `MiniMaxH3AddGuide`，每次使用同一目标 latent 和视频 VAE。`guides` 按源帧号递增，Ref2VA 可用 0 到 frames−1，FL2VA 只用中间帧。每项仍是 `{"frame":64,"file":"inputs/grip.png"}`。条件图不会自动占用 `<Picture N>`。若要在文字里引用这张图，将它也列到 `ref_images`。保留至少一项编号输入。参考 [ComfyUI 多帧模板](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)。

每段参考的 `prepare` 输出和 `render.json` 显示 `source_frames`、`used_frames`、`dropped_frames`。例如目标 124 帧，120 帧视频会只用 107 帧。为保留最后一次松指，预演也拍 124 帧。视频只给运动，无声画面和角色图各司其职。多参和引导都是近似约束，复核时逐帧看手指遮挡和道具材质。

把下列字段并入一条完整分镜。原有 `refs` 仍给作画和审片使用，只有 `ref_images`、`ref_videos`、`ref_audios` 列出的文件会进入 Ref2VA。各类按数组顺序独立从 1 编号，每个标签都要写明用途。多参考镜头中即使把某张图描述成第一帧，也无法保证像素级对齐。

```json
{
  "engine": {"mode":"Ref2VA","sampler":"standard","steps":20},
  "seed": 7321,
  "frames": 124,
  "ref_images": ["inputs/role.png", "inputs/hall.png"],
  "ref_videos": ["inputs/turn.mp4"],
  "ref_audios": ["inputs/bell.wav"],
  "subject_definitions": "<Subject 1> is the clerk in <Picture 1>. <Picture 2> sets the hall layout. <Video 1> guides the turn only. <Audio 1> supplies the door chime.",
  "summary": "[reference generation] The clerk hears the chime and turns toward the door.",
  "retention_analysis": "Keep the clerk's short fringe, jacket seams and iris highlights. Preserve the door on screen left. Use the timing of the turn without copying the performer's face.",
  "description": "Modern 2D TV anime with fine colored contours, flat cel colors and a crisp shadow below the chin. Locked medium shot. At the chime, <Subject 1> glances left. The head follows, then the shoulders. The fringe settles as the clerk holds eye contact.",
  "soundscape": "Quiet hall ambience. A single door chime from <Audio 1> precedes the glance.",
  "lines": []
}
```

脚本用 `description` 生成 `detailed_description`，并补齐声场和无配乐标记。标签写法与保留项见 [MiniMax Ref2VA 提示指南](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/.agents/skills/h3-prompt-writing/references/ref-en.txt)。首尾帧档使用[关键帧提示指南](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/.agents/skills/h3-prompt-writing/references/base-en.txt)，由脚本添加图像与时间对齐行。

- 按 [MiniMax H3 输入规格](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/README.md)，图片最多 9 张，视频最多 3 段，音频最多 3 段，合计 1–12 件。视频与音频每段 2–15 秒，每一类总计各不超过 15 秒。用有权使用的素材。
- 先试一两张干净的单幅 RGB 图。节点使用 `ref_image_size=match`，长边过大时按目标面积缩小。多参考会增加各步的计算量。避免色卡、注释、异角度拼贴进入主体图。
- 本地视频输入用恒定 24 fps MP4。原生节点最多取目标镜头帧数，再向下取 17k+5 帧。2 秒的 48 帧仅保留前 39 帧，重要动作放在截点前。可在 `render.json` 的 `reference_media` 查使用帧数。节点仅连视频画面，想保留参考声需单列音频文件与 `<Audio N>`。录音不保证逐字复现，精确对白按成片时间线后配。

## 预检和资源

项目根下运行。各项命令只验证本机文件、工具和节点，不加载大模型采样。

```powershell
py -3 tools/tv_anime.py doctor --nodes
py -3 tools/tv_anime.py doctor --nodes --steps 8
py -3 tools/tv_anime.py doctor --nodes --sampler turbo --steps 6
py -3 tools/tv_anime.py doctor --ref-inputs
py -3 tools/tv_anime.py doctor --mode Ref2VA --nodes
```

`--ref-inputs` 用临时图片、视频和声音测试参考条件分支，`input_nodes_ok=true` 仅代表输入端通过，整体 `ok` 保持 false。完整预检要求对应的 DiT 权重、编码器、音画 VAE、Triton 和 ComfyUI 节点都可解析。模型缺失或指纹不匹配时阻断该档，保留原始镜头计划。切换成首尾帧需另做原画并在新版本中明确改档。

本机 16 GiB 显卡建议只运行一个生成进程。先查 `nvidia-smi` 和 `Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory,FreeVirtualMemory`，后两项单位为 KiB。默认 Ref2VA 采用 [W6A8](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/diffusion_models/minimax_h3_ref2va_pruned_w6a8.safetensors) 与流式 Qwen3-VL 4B INT4、ClipProj v3.1 MLP。投影可能影响参考细节和非英语台词，先拍 512×288、124 帧的小样检查。显存不足先关掉并行作业、减少输入、降低画幅。提高 `TV_ANIME_RESERVE_GIB` 会增大系统内存负担。不要自动改动虚拟内存或全局配置。

Windows 上标准 FL2VA 子进程沿用[本机 C 试验](../../../../任务/jp-tv-anime/t-20261217-160012-865180a2/results/实测结论.md)的只读 DiT 映射。默认启用，在 `doctor` 与 `render.json` 中核对 `fl_mmap`。如果映射库不可用且系统内存提交余量允许，可在当前会话设 `$env:TV_ANIME_FL_MMAP='0'`，结束后用 `Remove-Item Env:TV_ANIME_FL_MMAP -ErrorAction SilentlyContinue` 恢复。Turbo 的旧加载方式不变。FL2VA 与 Ref2VA 分别控制映射开关。

`tv_anime.py doctor` 默认检查 C。指定 `--steps 6` 或 `--steps 8` 会走 Turbo。拍摄时显式画幅、采样与步数优先，不能混用 Turbo 采样器和 20 步。只写 FL2VA 模式时，V3.6 取快照中的标准 20 步，V3.5 及更早的快照仍为 Turbo 6 步。旧任务请用与原镜头匹配的 doctor 参数。若走 `External` 带入上游动画，保留实际生成图和原片映射。

Windows 上 Ref2VA 子进程默认用 ComfyUI 内置 `load_safetensors` 只读映射 DiT，以降低内存提交量。保留常规 ModelPatcher。若本机缺少映射库，可在系统可用提交量充足时设 `$env:TV_ANIME_REF_MMAP='0'` 改走原生 UNETLoader 默认读取路径。核对 `render.json` 的 `ref_mmap`、`graph` 和 `ref_dit_sha256`，用同一构建复现。单独的 `--ref-inputs` 不会打开 DiT。

已安装 [INT8 ConvRot 主模型](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors) 或原生 32B 编码器时可分别显式切换。两者合用仅权重与 VAE 就约 48 GiB，内存紧张时不要同时换。只在当前会话设置，恢复默认时清掉本次设置。

```powershell
$env:TV_ANIME_REF_DIT = 'minimax_h3_ref2va_pruned_int8_convrot.safetensors'
$env:TV_ANIME_REF_ENCODER = 'native32b'
py -3 tools/tv_anime.py doctor --mode Ref2VA --nodes
Remove-Item Env:TV_ANIME_REF_DIT,Env:TV_ANIME_REF_ENCODER -ErrorAction SilentlyContinue
```

## 权重来源及恢复

只有在明确需要安装时运行下载命令。模型保留在 ComfyUI 的 `models/diffusion_models`。不带参数只打印来源、字节数、散列和路径。`--download` 仅从 Comfy-Org 的 Hugging Face 仓库下载 W6A8，共 15,983,746,636 字节。中断后确认前一次进程退出，再用 `--resume` 接续同一命令留下的 `.part`。完整 SHA256 符合后才命名，不覆盖现有成品。预检、试拍和返修不会自动联网下载。

```powershell
py -3 tools/tv_anime_weights.py
py -3 tools/tv_anime_weights.py --download
```

文件头检查只能确认形状和长度。Ref2VA 的完整节点校验与实际运行还会核对主模型散列。官方原名文件采用上述两个来源公布的 SHA256。其他兼容构建需用 `TV_ANIME_REF_DIT` 传入模型目录内带 ref2va 的相对文件名，并用 `TV_ANIME_REF_SHA256` 提供发布方核实过的值。不要把 FL2VA 改名冒充多参考模型。现有模型和节点能力可参照 [ComfyUI MiniMax H3 指南](https://docs.comfy.org/tutorials/video/minimax/minimax-h3)。
