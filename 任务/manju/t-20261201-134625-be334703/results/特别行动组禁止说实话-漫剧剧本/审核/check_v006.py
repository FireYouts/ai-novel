"""EP001 v006 剧本独立复核。只检查下列可观察条件，不代替原 M 门。"""
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
ep = root / "ep-01.md"
outline = json.loads((root / "outline/ep-01.json").read_text(encoding="utf-8-sig"))
script = ep.read_text(encoding="utf-8-sig")
if ep.read_bytes() != (root / "特别行动组禁止说实话-剧本合集.md").read_bytes():
    raise ValueError("单集与合集不同步")
head, *scenes = script.split("## 场1-")
hooks = re.findall(r"【[^】]+钩子】", script)
target = round(outline["duration_min"] * 60)
if len(scenes) != len(outline["scenes"]) or len(hooks) < 4:
    raise ValueError("场次或钩子缺失")
if f"{target}s ｜ {len(scenes)} 场 ｜ {len(hooks)} 钩子" not in head:
    raise ValueError("题头与脚本不符")

def count(s):
    return len(re.findall("[一-鿿]", s))

total = words = seconds = 0
prev = None
for part, contract in zip(scenes, outline["scenes"], strict=True):
    title, cast, timing, *lines = part.splitlines()
    no, secs = contract["no"], contract["est_sec"]
    if not title.startswith(f"{no} {contract['in_out']} {contract['where']} 主要人物："):
        raise ValueError(title)
    people = title.split("：")[1].split("、")
    opening, closing = contract["cast_open"], contract["cast_close"]
    if cast != f"[在场] 开场：{'、'.join(opening)} ｜ 收场：{'、'.join(closing)}":
        raise ValueError(cast)
    if prev is not None and prev != opening or (set(opening) | set(closing)) - set(people):
        raise ValueError("在场不连续")
    prev = closing
    lengths = []
    acts = run = longest = 0
    for line in lines:
        if not line.strip():
            continue
        line = re.sub(r"【[^】]+钩子】", "", line)
        words += count(line)
        if line.startswith(("△", "[画面文字]", "[SFX]")):
            acts += int(line.startswith("△"))
            run = 0
            continue
        m = re.fullmatch(r"([一-鿿]+)(?:\([^)]*\))?：(.+)", line)
        if not m or m[1] not in people + ["电话男声"]:
            raise ValueError(line)
        lengths.append(count(m[2]))
        run += 1
        longest = max(run, longest)
        if lengths[-1] > 15 or run > 4:
            raise ValueError(line)
    n = sum(lengths)
    if timing != f"[时长] 台词 {n} 字 / {len(lengths)} 拍 ｜ 动作 {acts} 段 ｜ 预估 {secs}s":
        raise ValueError(timing)
    total += n
    seconds += secs
    print(f"1-{no}  台词{n}字  {len(lengths)}拍  动作{acts}段  最长{max(lengths)}字  连续{longest}句  预算{secs}s  {n/secs:.2f}字/s")
if seconds != target or not 0.8 <= total / seconds <= 2.6:
    raise ValueError("分场预算或对白密度超限")
if not 4 * target <= words <= 6 * target:
    raise ValueError("本版汉字计数超出参考带")
if len(hooks) != len(outline["hooks"]):
    raise ValueError("契约与钩子数不一致")
for line in ("我是诈骗犯！", "别给！治安官不收钱！"):
    if sum(("：" + line) in s for s in scenes) != 2:
        raise ValueError("缺少前后对应的台词 " + line)
# 走廊回放要有原声，前后文本一致。按动作和原声检查披露次序。
hall = scenes[2]
live = re.search(r"赛斯\(耳机里\)：(.+)", hall)
replay = re.search(r"赛斯\(回放\)：(.+)", hall)
if not live or not replay or live[1] != replay[1]:
    raise ValueError("走廊原声与回放不一致")
positions = [hall.index(v) for v in ("标记键", "耳机里", "取款人：卡！", "圈住", "您刚喊卡了呀", "取款人(回放)", "赛斯(回放)")]
if positions != sorted(positions) or "电话组" in hall[:positions[-2]]:
    raise ValueError("走廊揭底顺序错误")
print(f"正文汉字{words}，对白{total}字，{total/seconds:.2f}字/s，{len(hooks)}个钩子，合计预算{seconds}s。独立检查通过。")
