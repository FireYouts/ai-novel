"""汇总《钓一条就走》第二批原画的实审记录，不改动作、镜序或已有选图。

首次在本机使用 --log 指向逐图生成记录。归档后可直接运行，按当时的底板重建清单。
接入仍需单独使用上级目录的 bind.py。
"""
from pathlib import Path
from hashlib import sha256
import argparse
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BATCH = ROOT / "inputs/keys/v003"
OLD = ROOT / "revisions/keys/v002/board.before.json"


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def write(file, data):
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def assemble(log):
    board = read(OLD if OLD.is_file() else ROOT / "drafts/board.json")
    expected = {s["id"] for s in board["shots"] if not s.get("keys_ok")}
    rows, prompts, used = {}, {}, {}
    points = HERE.parent / "右手位置.json"
    previous = read(points)
    wrists = {name: xy for name, xy in previous.items() if (ROOT / "inputs/keys/v002" / name).is_file()}
    for group in "ABCD":
        data = read(HERE / (group + ".json"))
        for row in data["shots"]:
            sid = row["id"]
            require(sid not in rows and sid in expected and row["keys_ok"] is True, sid)
            rows[sid] = row
            for key in row["keys"]:
                name = key["file"]
                path = ROOT / name
                require(path.parent == BATCH and path.is_file(), name)
                key["sha256"] = digest(path)
                used.setdefault(name, []).append([sid, key["frame"]])
        for item in data["prompts"]:
            name = item["file"]
            require(name not in prompts or prompts[name]["prompt"] == item["prompt"], name)
            prompts[name] = item
        for name, coords in data["wrists"].items():
            require("inputs/keys/v003/" + name in used, name)
            require(len(coords) == 2 and all(0 <= n <= 100 for n in coords), name)
            wrists[name] = coords
    require(len(rows) == 74 and expected == set(rows), str(expected.symmetric_difference(rows)))
    require(set(used) <= set(prompts), str(set(used)-set(prompts)))
    index = HERE / "prompts.json"
    stored = {m["file"]: m for m in read(index)} if index.is_file() else {}
    records = []
    for path in sorted(BATCH.glob("*.png")):
        file = path.relative_to(ROOT).as_posix()
        original = HERE / "originals" / path.name
        if log:
            item = read(log / (path.stem + ".json"))
            require(item["file"] == file and digest(Path(item["src"])) == digest(original), file)
        else:
            item = stored[file]
            require(digest(original) == item["original_sha256"] and digest(path) == item["sha256"], file)
        for ref in item["refs"]:
            require((ROOT / ref).is_file(), f"{file} 引用缺失 {ref}")
        if file in used:
            require(all(item[k] == prompts[file][k] for k in ["prompt", "refs"]), file)
        records.append(dict(name=path.stem, selected=file in used, positions=used.get(file, []),
                            original=original.relative_to(ROOT).as_posix(), original_sha256=digest(original),
                            file=file, sha256=digest(path), refs=item["refs"], prompt=item["prompt"]))
    write(index, records)
    write(points, dict(sorted(wrists.items())))
    write(HERE / "实审单.json", dict(pilot=board["pilot"], shots=[rows[s] for s in sorted(rows)]))
    print(len(rows), "镜", len(used), "张", sum(map(len, used.values())), "处", len(records)-len(used),
          "张未选底稿", len(wrists), "个全片右手定位")
    print("共用接点", {name: pos for name, pos in used.items() if len(pos) > 1})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path)
    assemble(parser.parse_args().log)
