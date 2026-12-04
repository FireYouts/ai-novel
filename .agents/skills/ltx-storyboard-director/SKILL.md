---
name: ltx-storyboard-director
description: 为 LTX 2.3 + PromptRelay 设计分组式视频分镜，编写逐组双语全局提示词和逐镜双语提示词。适用于由故事、文案或参考图设计新分镜，以及对已确认镜头表和正式选用关键帧进行连续分组、补充全局和关键帧提示词。
---

# LTX Storyboard Director

为 LTX 2.3 + PromptRelay 设计可执行的双语视频提示词。先判断是从内容设计新分镜，还是为已经完成的分镜制作包补充 LTX 提示词。

## 新分镜

输入为故事、文案或参考图时，按[导演原始指南](references/directing-guide.md)完成整体设计、分组、组级全局提示词、逐镜提示词、参考图锚点、按语言独立的 PromptRelay 规划和质检。具体节点字段、图片引导能力和可导入配置以实际提供的工作流版本为准。帧数换算用于时间轴规划。

## 剧本转分镜工作流接入

收到已完成的制作包时采用本节的输入、顺序和输出合同。使用[导演原始指南](references/directing-guide.md)第三至第六节和第九节的分组、双语提示词及连续性准则。由本技能完成分组、全局提示词和关键帧提示词三项创作。

1. 读取 `production-brief.md`、`shot-list.json` 和 `storyboard-image-bindings.json`。需要补充视觉条件或表演尺度时，再查看资产提示词、动画设计及对应的正式关键帧。逐镜检查正式关键帧，用它确认起始构图、姿态、服装、道具、光照或画内空间关系。镜号、顺序、时长、对白和可见动作以 `shot-list.json` 为准，参考图以图片绑定中同一镜号的正式选用文件为准。上游材料缺失、引用不可读或互相矛盾时，定位具体镜号并请主工作流解决后再完成该组。
2. 按 `shot-list.json` 原序划分连续的镜头组。镜头表每镜的一张正式选用关键帧对应这里的一项 `frames`，按原镜头顺序各收录一次。按场景、时间、光线、视觉条件、连续动作和叙事阶段确定组界；场景相同但状态明显变化时可以分组。反打、同场插入镜与反应镜按其叙事衔接归组。已确认每组时长或参考图数量上限时，在可衔接的镜头边界分组。每组给一个描述内容的标题，依次编号 `LTX-01`、`LTX-02`。
3. 为每组独立编写中英文全局提示词。根据实际画面写持续的美术质感、人物辨识特征和服装、场景布局、道具、光照、色彩及摄影风格。描述人物出现时应保持的特征和位置关系，避免让全局提示词强制每镜出现全部角色。镜头专属动作、对白和落点放入对应的关键帧提示词。
4. 为每张正式关键帧编写一对 LTX 视频局部提示词。以该图的可见状态为起点，写清主体和画内布局、单一机位或运镜、动作变化和可见终态，按需补充表情、视线、道具轨迹、可见反应或静止停顿。继承已确认的说话人、受话人、声音来源、口型和后期配音策略。已确认台词保持原词，英文版用自然英文描述画面，可原样保留需要照读的中文对白。各语言完整表达同一组视觉和动作要求。`图片N`、`视频N`、`音频N` 等 Seedance 输入标签和内部资产 ID 留在原工作流，使用自然语言指称参考图中可见的主体和状态。
5. 检查组界、镜号覆盖、原序、图像与局部提示词对应关系、双语语义和同组连续性。把工作流输入写到制作包根目录的 `ltx-prompt-relay.json`。已确认 FPS 时沿用，缺省用 24 FPS 作为规划基准。由制作包工具根据原镜头时长、FPS 和图片绑定生成时间轴，并同步 HTML。模型可接受帧数、引导锚点的行为及节点直导配置以所用工作流实测为准。

### 制作包数据

保持以下字段，数组顺序即播放顺序。示例展示字段形状，交付时写入当前制作包的完整分组和提示词。

```json
{
  "schema_version": 1,
  "fps": 24,
  "groups": [
    {
      "id": "LTX-01",
      "title": "雨夜的站台",
      "global_prompt_zh": "雨夜站台采用手绘二维动画。上方冷白顶灯照亮湿润的站台地砖，雨幕从站台边缘垂下。主角穿深蓝雨衣。",
      "global_prompt_en": "Hand-drawn 2D animation on a rainy night platform. Cool white overhead lights illuminate the wet tiles, and rain falls beyond the platform edge. The protagonist wears a navy raincoat.",
      "frames": [
        {
          "shot_id": "SHOT-001",
          "prompt_zh": "固定侧面中景。深蓝雨衣的主角站在站台灯下，右手握着闭合的雨伞。她缓慢转头望向画面右侧的轨道，最后视线停在轨道尽头，雨伞仍然垂在身侧。",
          "prompt_en": "Locked side-on medium shot. The protagonist in a navy raincoat stands beneath a platform light with a closed umbrella in her right hand. She slowly turns toward the tracks on frame right, ending with her gaze fixed on their far end and the umbrella hanging at her side."
        }
      ]
    }
  ]
}
```
