# 《特别行动组禁止说实话》EP001 会演的来了

按作者要求，使用 v007 全集四场、49 句对白。日式二维有限动画，横屏 1280 × 720，每秒 24 帧，时长 150 秒。本轮重新设计画面，未使用先前的关键帧或样片画面。

- [剧本](../../../任务/manju/t-20261201-134625-be334703/results/特别行动组禁止说实话-漫剧剧本/ep-01.md)
- [角色三视图](../../../任务/storyboard-assets/t-20261201-171943-4b74ae1b/results/特别行动组禁止说实话-视觉素材/assets/characters/)中的赛斯骗子戏服、朱鸢、青衣、取款人及宣传科人员
- [新绘制的分格原画](inputs/art/)和[对白录音](inputs/voice/)
- [中英镜头表及逐帧对白定位](results/cut.json)
- [影片](exports/EP001.mp4)、[字幕](exports/EP001.srt)、[混音](results/mix.flac)

## 制作方法

参照 [OpenAI 介绍的编程制作与视听回看方式](https://openai.com/index/introducing-gpt-6-3-astra/)，将剧本拆成镜头，设计表演、道具、声音和摄影，再渲染、检查与返修。具体工具和画面形式由本片选定。

1. 新画的 18 组四格原画依照左上、右上、左下、右下编号。A 至 C 负责棚内，D 至 I 负责门外与拆穿，J 和 Q 负责剪辑室，K 至 P 提供道具与补镜，R 和 S 分别为敬礼与挡镜姿态。角色台词由本地 Kokoro 中文语音合成，音效和配乐由程序合成。
2. 以台词起止为锚点，四场切点为第 0、600、1200、3072 帧。stage.py 管理人物姿势、口型、眼神与前景动作，props.py 负责场记板、排班、视频通话、番茄数量变化及监视器。mix.py 组合对白、电话滤波、拨弦乐、房间底噪和拟音。
3. 在本任务目录以 Python 3.12 运行 timeline.py、mix.py、render.py check、render.py。需要 NumPy、SciPy、SoundFile、OpenCV、Pillow、微软雅黑及 FFmpeg。现有音频可直接使用。另行配音时可运行 voice.py，需 sherpa-onnx，环境变量 KOKORO_ZH 指向 kokoro-int8-multi-lang-v1_1 模型目录，短句需复听。
4. 片中已压制字幕，独立 SRT 用于剪辑。视频时间轴从 0 起算，结束帧不含在镜头内。

## 配音第二版

本轮按作者提供的青衣、赛斯和朱鸢参考录音重新制作全片对白，更新口型与混音，保留首版。[新版视频](exports/EP001-v2.mp4) · [三人试听](exports/voices-v2.wav) · [选录与回看](results/配音第二版.md)
