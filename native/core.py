"""Shared validation helpers. All task inputs stay inside the supplied root."""
from pathlib import Path
import hashlib
import json

FPS = 24


def require(ok, message):
    if not ok:
        raise ValueError(message)


def described(obj, keys, label):
    require(isinstance(obj, dict), f"{label} 需要 JSON 对象")
    for key in keys.split():
        val = obj.get(key)
        require(isinstance(val, str) and val.strip() and val.strip() not in {"待填", "TODO", "待核"},
                f"{label} 缺少 {key}")


def signature(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def asset(root, name):
    p = Path(name)
    require(not p.anchor and ".." not in p.parts and p.name, f"使用任务内相对路径 {name}")
    resolved = (root / p).resolve()
    require(resolved.is_relative_to(root.resolve()), f"文件不在本任务目录内 {name}")
    return resolved


def READ(path):
    require(path.is_file(), f"缺少 {path.name}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    require(isinstance(data, dict), f"{path.name} 需要 JSON 对象")
    return data
