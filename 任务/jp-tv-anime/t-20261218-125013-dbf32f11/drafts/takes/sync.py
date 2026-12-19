"""根据实际选片校对无对白镜的定位声。保留初版混音和所有对白样本。"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "drafts"))
from audition_space import field, SR, SPF


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads((ROOT / file).read_text(encoding="utf-8-sig"))


def timed_field():
    rng = np.random.default_rng(251360)
    changes = {
        (2189, "轻碰"): (2193, 0),    # S51 F16 双柄落孔
        (2196, "轻碰"): (2198, -3),
        (2514, "浪涌"): (2523, 0),    # S59 浪峰与入水重音相合
        (2516, "轻碰"): (2536, -1),
        (3028, "轻碰"): (3018, -8),   # S68 F38 盒角抵住
    }

    def place(frame, kind, x):
        if (frame, kind) in changes:
            target, db = changes[frame, kind]
            return target, x * 10**(db / 20)
        if kind == "水滴敲篷":
            # 布面短促、闷，水点位置和疏密不变。独立随机流不改动其他镜。
            t = np.arange(len(x)) / SR
            hiss = sosfilt(butter(2, [260, 4100], fs=SR, btype="band", output="sos"),
                           rng.normal(size=len(x)))
            freq = rng.uniform(170, 285)
            impulse = np.sin(2*np.pi*freq*t*(1 - .85*t)) * np.exp(-t*81)
            noise = hiss * np.exp(-t*122)
            y = (1 - np.exp(-t*2700)) * (.63*impulse + 1.32*noise)
            return frame, y * np.max(np.abs(x)) * .86
        return frame, x

    sound, events = field(sync=place)
    return sound, events


def build():
    original = ROOT / "inputs/audio/v001"
    source = original / "preview.wav"
    assert sha(source) == read("drafts/takes/queue.json")["audio"]
    data, rate = sf.read(source, dtype="int16")
    dialog, voice_rate = sf.read(original / "dialogue.wav", dtype="int16")
    assert rate == SR == voice_rate and data.shape == (3840*SPF, 2)
    board = read("drafts/board.json")
    preview, _ = field()
    sound, events = timed_field()
    changed = np.zeros(len(data), dtype=bool)
    info = {}
    for shot in board["shots"]:
        sid = shot["id"]
        if sid not in ("S51", "S59", "S60", "S68"):
            continue
        a, z = shot["edit_span"]
        part = slice(a*SPF, z*SPF)
        assert not dialog[part].any()
        assert np.max(np.abs(preview[part]*32768 - data[part])) <= 1.01
        changed[part] = True
        selection = read(f"results/{sid}/selected.json")
        info[sid] = dict(version=selection["version"], sha256=selection["sha256"],
                         span=[a, z], cues=[[e[0]-a, e[-1]] for e in events if a <= e[0] < z])
    assert len(info) == 4 and np.array_equal(sound[~changed], preview[~changed])
    assert np.max(np.abs(sound[changed])) < .99
    data[changed] = np.floor(sound[changed]*32768).astype("int16")
    assert not data[3836*SPF:].any()
    folder = ROOT / "inputs/audio/v002"
    folder.mkdir(exist_ok=True)
    dest = folder / "takes.wav"
    if not dest.exists():
        sf.write(dest, data, SR, subtype="PCM_16")
    decoded, rate = sf.read(dest, dtype="int16")
    assert rate == SR and np.array_equal(data, decoded)
    record = dict(usage="供剪辑对时的临时声轨。四处无对白镜按选片微调，其他镜逐样本保留试演原声。",
                  original=sha(source), sha256=sha(dest), hz=SR, samples=len(data),
                  updated=info)
    meta = folder / "takes.json"
    if not meta.exists():
        meta.write_text(json.dumps(record, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    assert read(meta) == record
    print(dest, sha(dest))


if __name__ == "__main__":
    build()
