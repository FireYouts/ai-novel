#!/usr/bin/env python3
"""Build the offline storyboard HTML from the canonical shot list."""

from __future__ import annotations

import html
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "特别行动组禁止说实话-AI分镜"
SHOT_LIST = OUT / "shot-list.json"
ASSETS = OUT / "asset-prompts.md"
TARGET = OUT / "storyboard.html"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def lines(values: list[str]) -> str:
    return "<br>".join(esc(value) for value in values) if values else "—"


ASSET_GROUPS = {
    "统一比例母图": [
        ("D01 · 全素材统一比例总览", "assets/scale/D01-全素材统一比例总览.png"),
    ],
    "人物 / 服装变体": [
        ("A01 · 朱鸢", "assets/characters/A01-朱鸢-三视图.png"),
        ("A02 · 青衣", "assets/characters/A02-青衣-三视图.png"),
        ("A03 · 赛斯", "assets/characters/A03-赛斯-三视图.png"),
        ("A03-D · 赛斯骗子戏服", "assets/characters/A03-D-赛斯骗子戏服-三视图.png"),
        ("A04 · 取款人", "assets/characters/A04-取款人-三视图.png"),
        ("A05 · 宣传科人员", "assets/characters/A05-宣传科人员-三视图.png"),
    ],
    "场景": [
        ("B01 · 日间反诈宣传摄影棚", "assets/scenes/B01-日间反诈宣传摄影棚.png"),
        ("B02 · 夜间监视器区", "assets/scenes/B02-夜间监视器区.png"),
    ],
    "关键道具": [
        ("C01 · 双面诈骗话术提示牌", "assets/props/C01-双面诈骗话术提示牌.png"),
        ("C02 · 涉案手机", "assets/props/C02-涉案手机.png"),
        ("C03 · 牛皮纸信封与废剧本", "assets/props/C03-牛皮纸信封与废剧本.png"),
        ("C04 · 三盆塑料番茄植株", "assets/props/C04-三盆塑料番茄植株.png"),
        ("C05 · 摄影机与监视器", "assets/props/C05-摄影机与监视器.png"),
        ("C06 · 青衣保温杯", "assets/props/C06-青衣保温杯.png"),
    ],
}


data = json.loads(SHOT_LIST.read_text(encoding="utf-8"))
asset_text = ASSETS.read_text(encoding="utf-8")
shots = data["shots"]
total = sum(float(item["duration_seconds"]) for item in shots)

asset_groups_html: list[str] = []
for group, entries in ASSET_GROUPS.items():
    cards = ""
    for label, _path in entries:
        asset_id = label.split("·", 1)[0].strip()
        cards += (
            f'<figure class="asset-card"><div class="asset-visual" data-asset-id="{esc(asset_id)}">'
            f'<!-- EMBED_ASSET:{esc(asset_id)}:START --><!-- EMBED_ASSET:{esc(asset_id)}:END -->'
            f'</div><figcaption>{esc(label)}</figcaption></figure>'
        )
    asset_groups_html.append(f'<h3 class="asset-group-title">{esc(group)}</h3><div class="asset-grid">{cards}</div>')

summary_rows: list[str] = []
shot_cards: list[str] = []
for item in shots:
    sid = item["id"]
    anchor = sid.lower()
    duration = item["duration_seconds"]
    characters = "、".join(item.get("characters", [])) or "无"
    dialogue = item.get("dialogue", [])
    sfx = item.get("sfx", [])
    seedance_inputs = item.get("seedance_inputs", [])
    input_lines = [
        f"{entry['slot']}｜{entry['source_id']}｜{entry['role']}｜{entry.get('path', '路径待绑定')}"
        for entry in seedance_inputs
    ]
    summary_rows.append(
        f'<tr><td><a href="#{esc(anchor)}">{esc(sid)}</a></td>'
        f'<td>{esc(item["scene"])}</td><td>{esc(duration)} 秒</td>'
        f'<td>{esc(item["framing"])} / {esc(item["camera"])}</td>'
        f'<td>{esc(item["beat"])}</td></tr>'
    )
    shot_cards.append(
        f'''<article class="shot" id="{esc(anchor)}" data-duration="{esc(duration)}">
  <header class="shot-head">
    <div><span class="shot-no">{esc(sid)}</span><span class="scene-tag">{esc(item["scene"])}</span></div>
    <span class="shot-duration">{esc(duration)} 秒</span>
  </header>
  <h3>{esc(item["beat"])}</h3>
  <div class="facts">
    <div><b>景别 / 运镜</b><span>{esc(item["framing"])} / {esc(item["camera"])}</span></div>
    <div><b>出镜角色</b><span>{esc(characters)}</span></div>
    <div><b>对白</b><span>{lines(dialogue)}</span></div>
    <div><b>音效</b><span>{lines(sfx)}</span></div>
    <div class="wide"><b>剧本定位</b><span>{esc(item.get("source_lines", "—"))}</span></div>
  </div>
  <div class="shot-visual" data-shot-id="{esc(sid)}"><!-- EMBED_SHOT:{esc(sid)}:START --><!-- EMBED_SHOT:{esc(sid)}:END --></div>
  <section class="seedance-inputs prompt-block">
    <div class="prompt-title"><h4>Seedance 素材顺序与职责</h4></div>
    <pre>{esc(chr(10).join(input_lines))}</pre>
  </section>
  <section class="image-prompt prompt-block">
    <div class="prompt-title"><h4>AI 生图提示词</h4><button type="button" onclick="copyPrompt(this)">复制</button></div>
    <pre>{esc(item["image_prompt"])}</pre>
  </section>
  <section class="video-prompt prompt-block">
    <div class="prompt-title"><h4>Seedance 2.0 视频提示词</h4><button type="button" onclick="copyPrompt(this)">复制</button></div>
    <pre>{esc(item["video_prompt"])}</pre>
  </section>
  <section class="dialogue-panel prompt-block" data-shot-id="{esc(sid)}">
    <div class="prompt-title"><h4>对白</h4></div>
    <pre>{esc(chr(10).join(dialogue) if dialogue else '—')}</pre>
  </section>
</article>'''
    )

document = f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(data["title"])}｜AI 制作分镜</title>
<style>
:root{{--ink:#17202a;--muted:#64748b;--paper:#f4f6f3;--card:#fff;--line:#d8e0dc;--teal:#126e65;--teal2:#e4f2ed;--amber:#e59b32;--night:#102c28}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;color:var(--ink);background:var(--paper);font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif;line-height:1.65}}
a{{color:var(--teal);text-decoration:none}}a:hover{{text-decoration:underline}}.wrap{{width:min(1180px,calc(100% - 32px));margin:auto}}
.hero{{background:linear-gradient(125deg,#0d2825 0%,#164c45 60%,#1c6d61 100%);color:#fff;padding:58px 0 48px;border-bottom:6px solid var(--amber)}}
.eyebrow{{letter-spacing:.16em;color:#b9ded4;font-size:13px;font-weight:700}}h1{{font-size:clamp(30px,5vw,58px);line-height:1.13;margin:10px 0 20px}}.lead{{max-width:820px;color:#d8ece7;font-size:17px}}
.stats{{display:flex;flex-wrap:wrap;gap:12px;margin-top:26px}}.stat{{background:#ffffff14;border:1px solid #ffffff30;border-radius:999px;padding:8px 14px}}
.toolbar{{position:sticky;top:0;z-index:20;background:#fffffff2;backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}}.toolbar .wrap{{display:flex;gap:18px;align-items:center;padding:11px 0;overflow:auto;white-space:nowrap;font-size:14px}}
main{{padding:32px 0 70px}}.panel,.shot{{background:var(--card);border:1px solid var(--line);border-radius:18px;box-shadow:0 8px 28px #173b3210}}
.panel{{padding:24px;margin-bottom:26px}}h2{{margin:0 0 15px;font-size:24px}}.note{{background:var(--teal2);border-left:5px solid var(--teal);padding:13px 16px;border-radius:8px}}
.table-wrap{{overflow:auto}}table{{border-collapse:collapse;width:100%;min-width:780px;font-size:14px}}th,td{{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top;text-align:left}}th{{background:#eef4f1;position:sticky;top:0}}
details summary{{cursor:pointer;font-weight:700;color:var(--teal)}}details pre{{max-height:520px}}
.asset-group-title{{margin:24px 0 12px;font-size:18px}}.asset-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}.asset-card{{margin:0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#f7f4f1}}.asset-card img{{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#eee8e3}}.asset-card figcaption{{padding:10px 12px;font-weight:700;font-size:14px}}
.shot-visual{{margin:16px 0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#eef1ef}}.shot-visual img{{display:block;width:100%;max-height:680px;object-fit:contain}}.seedance-inputs{{border-color:#d5b36a}}.seedance-inputs .prompt-title{{background:#fff1d8}}
.shot-grid{{display:grid;gap:24px}}.shot{{padding:24px;scroll-margin-top:66px;border-top:5px solid var(--teal)}}.shot-head{{display:flex;align-items:center;justify-content:space-between;gap:14px}}
.shot-no{{font-family:Consolas,monospace;background:var(--night);color:#fff;padding:5px 10px;border-radius:8px;font-weight:800}}.scene-tag{{margin-left:9px;color:var(--muted);font-size:13px}}.shot-duration{{background:#fff1d8;color:#8a5200;border:1px solid #f0cf97;padding:4px 10px;border-radius:999px;font-weight:700}}
.shot h3{{font-size:20px;margin:18px 0 12px}}.facts{{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:var(--line);border:1px solid var(--line);border-radius:12px;overflow:hidden;margin-bottom:16px}}.facts div{{background:#f9fbfa;padding:10px 12px;display:grid;gap:3px}}.facts b{{font-size:12px;color:var(--teal);letter-spacing:.04em}}.facts span{{font-size:14px}}.facts .wide{{grid-column:1/-1}}
.prompt-block{{border:1px solid var(--line);border-radius:12px;overflow:hidden;margin-top:14px}}.prompt-title{{display:flex;align-items:center;justify-content:space-between;padding:9px 12px;background:#eef4f1}}.prompt-title h4{{margin:0;font-size:14px}}button{{border:0;background:var(--teal);color:#fff;border-radius:7px;padding:6px 12px;cursor:pointer;font-weight:700}}button:hover{{background:#0e554f}}button.done{{background:#7b8c87}}
pre{{white-space:pre-wrap;word-break:break-word;margin:0;padding:14px 15px;background:#fbfcfb;color:#23332f;font-family:"Microsoft YaHei","PingFang SC",sans-serif;font-size:13.5px;line-height:1.7}}
.footer{{color:var(--muted);font-size:13px;margin-top:28px;text-align:center}}@media(max-width:720px){{.facts{{grid-template-columns:1fr}}.facts .wide{{grid-column:auto}}.shot,.panel{{padding:17px}}.asset-grid{{grid-template-columns:1fr}}}}
</style>
</head>
<body>
    <header class="hero"><div class="wrap"><div class="eyebrow">ZENLESS ZONE ZERO FAN STORY · AI STORYBOARD</div><h1>{esc(data["title"])}</h1><p class="lead">在日常反诈宣传片拍摄中，一通真正的诈骗电话把摆拍变成现场抓捕。v3 已按正式关键帧、逐镜素材职责、说话人与声源重建 Seedance 执行提示词。</p><div class="stats"><span class="stat">{len(shots)} 镜</span><span class="stat">总时长 {total:g} 秒</span><span class="stat">16:9 横屏</span><span class="stat">Seedance 2.0</span><span class="stat">单镜 ≤ {max(item['duration_seconds'] for item in shots):g} 秒</span></div></div></header>
<nav class="toolbar"><div class="wrap"><b>快速跳转</b><a href="#overview">制作总览</a><a href="#asset-gallery">实际资产图</a><a href="#assets">资产提示词</a><a href="#shot-index">镜头索引</a><a href="#shot-001">开始看分镜</a></div></nav>
<main class="wrap">
<section class="panel" id="overview"><h2>制作总览</h2><p class="note"><b>后期文字策略：</b>{esc(data["spec"]["post_text_strategy"])}。生成阶段统一要求“{esc(data["spec"]["required_video_phrase"])}”，保留现场对白与音效，不生成配乐。</p><p><b>视觉风格：</b>{esc(data["spec"]["style"])}</p><p><b>原剧本：</b>{esc(data["source"])}</p></section>
<section class="panel" id="asset-gallery"><h2>实际生成资产</h2><p class="note">共 14 组基础资产，另有 D01 统一比例母图。后续生成人物同框、人物持物和场景镜头时，必须同时参考 D01；官方角色外观与身高参照《绝区零》官方资料，场景与剧情专用配角、道具为本项目原创设计。</p>{''.join(asset_groups_html)}</section>
<section class="panel" id="assets"><h2>角色 / 场景 / 道具资产</h2><details><summary>展开完整资产提示词（含角色三视图）</summary><pre>{esc(asset_text)}</pre></details></section>
<section class="panel" id="shot-index"><h2>镜头索引</h2><div class="table-wrap"><table><thead><tr><th>镜号</th><th>场次</th><th>时长</th><th>摄影</th><th>叙事动作</th></tr></thead><tbody>{''.join(summary_rows)}</tbody></table></div></section>
<section class="shot-grid">{''.join(shot_cards)}</section>
    <p class="footer">镜头数据以 shot-list.json 为准；Seedance 素材顺序与最终提示词以 seedance-execution.json 为准。提示词专业化修订：2026-12-02。</p>
</main>
<script>
async function copyPrompt(button){{const pre=button.closest('.prompt-block').querySelector('pre');try{{await navigator.clipboard.writeText(pre.innerText);button.textContent='已复制';button.classList.add('done');setTimeout(()=>{{button.textContent='复制';button.classList.remove('done')}},1200)}}catch(e){{const r=document.createRange();r.selectNodeContents(pre);const s=getSelection();s.removeAllRanges();s.addRange(r);document.execCommand('copy');s.removeAllRanges();button.textContent='已复制'}}}}
</script>
</body>
</html>
'''

TARGET.write_text(document, encoding="utf-8")
print(f"WROTE {TARGET} shots={len(shots)} total={total:g}s")
