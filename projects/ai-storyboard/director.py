"""Search the checked SAGE library and bind choices to physical screenplay lines."""
from pathlib import Path
import csv, hashlib, json, re

LIB=Path(__file__).resolve().parent/"library"

def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def codex_advice(text, decision, rules):
    """Verify ordered coverage and display the director's own choices with evidence."""
    script = text.splitlines()
    if not text.strip() or not isinstance(decision, dict) or decision.get("script_sha256") != digest(text):
        raise ValueError("工作剧本为空或与复核记录不符")
    groups = decision.get("groups")
    if not isinstance(groups, list) or not groups:
        raise ValueError("需要逐组复核")
    out = ["# Codex 导演取舍", "", "只作分镜参考。原文位置按工作剧本行号，首尾都计入。", ""]
    cursor = 1
    for pos, group in enumerate(groups, 1):
        if not isinstance(group, dict):
            raise ValueError("每组须提供原文范围与取舍")
        span = group.get("lines")
        if (not isinstance(span, list) or len(span) != 2 or any(type(x) is not int for x in span)
                or span[0] != cursor or span[1] < cursor or span[1] > len(script)
                or not any(line.strip() for line in script[cursor-1:span[1]])):
            raise ValueError(f"第 {pos} 组行号缺漏、重复或为空")
        cursor = span[1] + 1
        out.extend([f"## {pos} · 原稿第 {span[0]}–{span[1]} 行", ""])
        for key, name in (("event", "原事"), ("staging", "演出"), ("check", "复查")):
            value = group.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"第 {pos} 组缺少{name}")
            out.extend([f"**{name}**　{value.strip()}", ""])
        seen = set()
        for key, name in (("use", "借用"), ("reject", "舍弃")):
            choices = group.get(key, {})
            if not isinstance(choices, dict):
                raise ValueError(f"第 {pos} 组 {key} 需用规则 ID 对应理由")
            for rid, reason in choices.items():
                if rid not in rules or rid in seen or not isinstance(reason, str) or not reason.strip():
                    raise ValueError(f"第 {pos} 组的 {rid} 不存在、互相矛盾或未解释理由")
                seen.add(rid)
                r = rules[rid]
                stage = "首提待验" if not r["cycles"] else "三集迭代库"
                out.extend([f"- {name} {rid}（{stage}）　{reason.strip()}",
                            f"  - 适用　{r['condition']}。{r['practice']}",
                            f"  - 边界　{r['exclude']}",
                            f"  - 依据　{r['episode']} 原行 {r['script']}，导演镜 {r['director']}。{r['evidence']}"])
        if not seen:
            out.append("本组直接依剧本排镜，未引用规则。")
        out.append("")
    if cursor != len(script) + 1:
        raise ValueError("原文末尾没有复核")
    return "\n".join(out).rstrip() + "\n"


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def catalog():
    data = load(LIB / "rules.json")
    rules = {r['id']: r for r in data}
    packs = load(LIB / "packs.json")
    if len(rules) != len(data) or sorted(rules) != sorted(i for p in packs for i in p['ids']):
        raise ValueError('规则库与情景目录不一致')
    return rules, packs


def search(terms, iterated=False, pack=None):
    rules, packs = catalog()
    if not terms and not iterated and pack is None:
        for p in packs:
            print(f"{p['id']:2}  {p['label']}（{len(p['ids'])} 条）  {p['description']}")
        return
    if pack is not None and pack not in [p['id'] for p in packs]:
        raise ValueError('没有这个情景包，请用 rules 查看编号')
    count = 0
    for p in packs:
        if pack is not None and pack != p['id']:
            continue
        for rid in p['ids']:
            r = rules[rid]
            if iterated and not r['cycles']:
                continue
            if terms and not any(t.casefold() in " ".join(map(str,r.values())).casefold() for t in terms):
                continue
            count += 1
            print(f"{rid}  {p['label']}  {'三集试拆' if r['cycles'] else '候选'}  {r['condition']}")
            print(f"  {r['practice']}\n  边界　{r['exclude']}")
            print(f"  剧本 {r['script']} 行，导演镜 {r['director']}　{r['evidence']}")
    if not count:
        print("无匹配。按原稿设计，必要时查动作和摄影参考。")


def numbers(value):
    result = []
    for span in re.split('[,，、]', value):
        parts = list(map(int, re.split('[–—-]', span)))
        if len(parts) > 2 or not 1 <= parts[0] <= parts[-1]:
            raise ValueError(f"无效证据范围 {value}")
        result.extend(range(parts[0], parts[-1]+1))
    return result


def evidence(r, show=False):
    files = LIB / 'prose' / r['episode']
    lines = (files / 'script.md').read_text(encoding='utf-8-sig').splitlines()
    with (files / 'reference.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = {int(row[0]): row[1:] for row in list(csv.reader(f))[1:]}
    for n in numbers(r['script']):
        if n > len(lines):
            raise ValueError(f"{r['id']} 缺剧本行 {n}")
        if show and lines[n-1].strip():
            print(f"L{n}　{lines[n-1]}")
    for n in numbers(r['director']):
        if n not in rows:
            raise ValueError(f"{r['id']} 缺导演镜 {n}")
        if show:
            print(f"D{n}　" + ' · '.join(x.strip() for x in rows[n] if x.strip()))


def verify_library():
    rules, packs = catalog()
    episodes = load(LIB / 'corpus.json')
    if {r['episode'] for r in rules.values()} != {e['id'] for e in episodes}:
        raise ValueError('剧集目录不完整')
    for entry in episodes:
        for file, key in [('script.md','screenplay'), ('reference.csv','director')]:
            raw = LIB / 'prose' / entry['id'] / file
            if digest(raw.read_text(encoding='utf-8-sig')) != entry[key]:
                raise ValueError(f'原表有变动 {raw}')
    for rule in rules.values():
        evidence(rule)
    print(f"{len(episodes)} 集 · {len(rules)} 条（{sum(bool(r['cycles']) for r in rules.values())} 条来自十轮试拆）· {len(packs)} 个情景包，原稿摘要及引用通过")


def decisions(script, decision, shots):
    rules, _ = catalog()
    text = codex_advice(script, decision, rules)
    order = [shot['id'] for shot in shots]
    covered = set()
    previous = -1
    selected = {}
    for n, group in enumerate(decision['groups'], 1):
        ids = group.get('shots')
        if not isinstance(ids,list) or not ids or any(x not in order for x in ids):
            raise ValueError(f"第 {n} 组缺有效 shots 镜号")
        ranks = [order.index(x) for x in ids]
        if (ranks != list(range(ranks[0], ranks[-1]+1))
                or ranks[0] not in (previous, previous+1)):
            raise ValueError(f"第 {n} 组镜号重复或顺序与成稿不一致")
        previous = ranks[-1]
        covered.update(ids)
        prefix = f'## {n} · 原稿第 '
        text = text.replace(prefix, f"## {n} · {' / '.join(ids)} · 原稿第 ", 1)
        for key in ('use','reject'):
            for rid in group.get(key,{}):
                selected[rid] = rules[rid]
    if covered != set(order):
        raise ValueError("没有导演组对应的镜头 " + ", ".join(sorted(set(order)-covered)))
    for rule in selected.values():
        evidence(rule)
    return text, selected
