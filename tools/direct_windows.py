"""Windows profile for an isolated DIRECT-Claw run with a measured music map and local llama.cpp."""
import shutil


def adapt(root, music):
    """The Windows profile uses producer-approved bars instead of NATTEN/allin1."""
    agent = root / "src/agent"

    def replace(name, text, new):
        path = agent / name
        body = path.read_text(encoding="utf8")
        if body.count(text) != 1:
            raise ValueError(f"接口变化 {name}")
        path.write_text(body.replace(text, new), encoding="utf8")

    shutil.copyfile(music, root / "music-map.json")
    (root / "configs/agent.yaml").write_text(
        'openai_api_key: "local"\nopenai_base_url: "http://127.0.0.1:18269/v1"\n'
        'llm_model_name: "Qwen3VL-4B"\n', encoding="utf8")
    replace("planner.py", "import allin1", "")
    path = agent / "music_utils.py"
    body = path.read_text(encoding="utf8")
    methods = body[body.index("    def get_rms("):body.index("def analyze_music(")]
    info = body[body.index("def get_music_info("):]
    path.write_text('''from types import SimpleNamespace
import numpy as np
import json
import librosa
import soundfile as sf

class MusicResult:
    def __init__(self, path):
        self.y, self.sr = sf.read(path, dtype="float32")
        if self.y.ndim > 1:
            self.y = self.y.mean(axis=1)
        with open("music-map.json", encoding="utf8") as f:
            data = json.load(f)
        self.bpm = data["bpm"]
        self.segments = [SimpleNamespace(**row) for row in data["sections"]]
        self.beats = data["beats"]
        assert abs(len(self.y)/self.sr - self.segments[-1].end) < .001
        assert self.beats[0] >= 0 and self.beats[-1] < self.segments[-1].end
        assert all(b > a for a,b in zip(self.beats, self.beats[1:]))
        self.beat_positions = [i%4+1 for i in range(len(self.beats))]
        self.beats.append(len(self.y)/self.sr)
''' + methods + '''
def analyze_music(music_path):
    from ..utils.path import get_data_dir
    return MusicResult(get_data_dir()/music_path)
''' + info, encoding="utf8")
    # Video URLs are local to the client. Send chronological RGB samples to llama.cpp.
    p = agent / "llm_interface.py"
    body = p.read_text(encoding="utf8")
    p.write_text(body[:body.index("        self.content.append", body.index("    def add_video"))] + '''
        import cv2, numpy as np, base64
        from urllib.request import url2pathname
        from urllib.parse import urlsplit
        uri = urlsplit(video_path)
        if uri.scheme != "file" or uri.netloc:
            raise ValueError("需要本机候选视频")
        cap = cv2.VideoCapture(url2pathname(uri.path))
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if count <= 0:
            raise ValueError("无法读取候选片段")
        size = min(8, max(2, round(count*fps/cap.get(cv2.CAP_PROP_FPS))))
        for i in np.linspace(0, count-1, size, dtype=int):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
            ok, frame = cap.read()
            if not ok:
                raise ValueError("候选帧解码失败")
            jpg = cv2.imencode(".jpg", cv2.resize(frame, (256,144)))[1]
            self.add_image_base64(base64.b64encode(jpg).decode())
        cap.release()
        return self

''' + body[body.index("    def to_dict"):], encoding="utf8")
    replace("llm_interface.py", "data:image/png", "data:image/jpeg")
    replace("llm_interface.py", "messages=messages,", "messages=messages, max_tokens=850, temperature=0.2,")
    replace("planner_summary.py", "SHOTS_PER_CLUSTER = 16", "SHOTS_PER_CLUSTER = 12")
    replace("planner_summary.py", "Image.fromarray(frame_img)", "Image.fromarray(frame_img).resize((320,180))")
    replace("director.py", 'pacing_control = pacing_control_json.get("pacing_control", [])',
            '''pacing_control = pacing_control_json.get("pacing_control", [])
    if not pacing_control or any(type(n) is not int or n <= 0 for n in pacing_control):
        raise ValueError("导演未给出正拍数")
    # This bank has short performance clips. Preserve pulse counts, cap each search window.
    pacing_control = [part for n in pacing_control for part in ([4]*(n//4) + [n%4]) if part]''')
