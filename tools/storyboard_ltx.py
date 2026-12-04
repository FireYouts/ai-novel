"""Publish the LTX skill's bilingual groups into a finished storyboard package."""

import argparse
import base64
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import unquote, urlsplit

from novel_tasks import read_json, write_json


IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
OWNED_BLOCK = re.compile(r"<!-- LTX:(NAV|GROUP|FRAME|STYLE|SCRIPT):START -->.*?<!-- LTX:\1:END -->", re.S)
LANGUAGES = {"zh": "中文", "en": "英文"}


def identifier(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"无效的分组或镜头 ID：{value!r}")
    return value


def rows(data, field):
    value = data.get(field)
    if not isinstance(value, list) or not value or not all(isinstance(row, dict) for row in value):
        raise ValueError(f"{field} 必须是非空对象数组")
    return value


def required_text(data, field, label):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} 缺少 {field}")
    return value.strip()


def positive_number(value, label):
    if type(value) not in (int, float):
        raise ValueError(f"{label} 必须是正数")
    value = Decimal(str(value))
    if not value.is_finite() or value <= 0:
        raise ValueError(f"{label} 必须是有限正数")
    return value


def load_execution(package):
    source = read_json(package / "ltx-prompt-relay.json")
    if source.get("schema_version") != 1:
        raise ValueError("ltx-prompt-relay.json 需要 schema_version 1")
    fps = positive_number(source.get("fps"), "fps")
    shot_list = rows(read_json(package / "shot-list.json"), "shots")
    durations = {identifier(shot.get("id")): positive_number(shot.get("duration_seconds"), shot.get("id"))
                 for shot in shot_list}
    bindings = rows(read_json(package / "storyboard-image-bindings.json"), "shots")
    paths = {identifier(shot.get("id")): required_text(shot, "path", shot.get("id")) for shot in bindings}
    if len(durations) != len(shot_list) or len(paths) != len(bindings) or paths.keys() != durations.keys():
        raise ValueError("镜头表和正式关键帧绑定需要相同的唯一镜号")
    for shot_id in durations:
        raw = paths[shot_id]
        path = Path(raw)
        if path.is_absolute() or path.drive or path.root or not (package / path).is_file():
            raise ValueError(f"{shot_id} 的正式关键帧必须是可读的本地相对路径：{raw}")
        paths[shot_id] = path.as_posix()
    paths = {shot_id: paths[shot_id] for shot_id in durations}

    groups = []
    group_ids = set()
    ordered_shots = []
    for group in rows(source, "groups"):
        group_id = identifier(group.get("id"))
        if group_id.lower() in group_ids:
            raise ValueError(f"分组 ID 重复：{group_id}")
        group_ids.add(group_id.lower())
        title = required_text(group, "title", group_id)
        globals_by_language = {lang: required_text(group, f"global_prompt_{lang}", group_id)
                               for lang in LANGUAGES}
        frames = []
        texts = {lang: [] for lang in LANGUAGES}
        elapsed = Decimal(0)
        start = 0
        for frame in rows(group, "frames"):
            shot_id = identifier(frame.get("shot_id"))
            if shot_id not in durations:
                raise ValueError(f"{group_id} 引用了未知镜号：{shot_id}")
            ordered_shots.append(shot_id)
            elapsed += durations[shot_id]
            end = int((elapsed * fps).to_integral_value(rounding=ROUND_HALF_UP))
            if end <= start:
                raise ValueError(f"{shot_id} 在当前 FPS 下未分到时间帧")
            frames.append({"shot_id": shot_id, "start_frame": start, "frame_count": end - start,
                           "keyframe_path": paths[shot_id]})
            for lang in LANGUAGES:
                texts[lang].append(required_text(frame, f"prompt_{lang}", shot_id))
            start = end

        configs = {}
        for lang, prompts in texts.items():
            segments = [{"shot_id": frame["shot_id"], "start_frame": frame["start_frame"],
                         "frame_count": frame["frame_count"], "prompt": prompt}
                        for frame, prompt in zip(frames, prompts)]
            configs[lang] = {"global_prompt": globals_by_language[lang], "timeline_data": {"segments": segments},
                             "local_prompts": prompts, "segment_lengths": [frame["frame_count"] for frame in frames],
                             "max_frames": start, "fps": source["fps"], "time_units": "frames"}
        groups.append({"id": group_id, "title": title, "keyframes": frames, **configs})

    if ordered_shots != list(durations):
        raise ValueError("各组必须依照 shot-list.json 的顺序连续分组，且每镜恰好出现一次")
    return {"schema_version": 1, "timeline_kind": "planning", "groups": groups}, paths


class StoryboardCards(HTMLParser):
    def __init__(self, document):
        super().__init__()
        self.lines = [0, *(match.end() for match in re.finditer("\n", document))]
        self.cards = {}
        self.current = None
        self.head_end = None
        self.body_end = None
        self.feed(document)
        self.close()
        if self.current is not None or self.head_end is None or self.body_end is None:
            raise ValueError("HTML 缺少完整镜头卡、head 或 body")

    def document_position(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article" and "shot" in (attrs.get("class") or "").split():
            html_id = identifier(attrs.get("id"))
            key = html_id.lower()
            if self.current is not None or key in self.cards:
                raise ValueError(f"HTML 镜头卡嵌套或重复：{html_id}")
            self.current = {"id": html_id, "start": self.document_position(), "images": []}
            self.cards[key] = self.current
        if tag == "img" and attrs.get("data-shot-id") and self.current is not None:
            self.current["images"].append((attrs["data-shot-id"], attrs.get("src") or ""))

    def handle_endtag(self, tag):
        if tag == "article" and self.current is not None:
            self.current["end"] = self.document_position()
            self.current = None
        if tag == "head":
            self.head_end = self.document_position()
        if tag == "body":
            self.body_end = self.document_position()


def matches_image(package, source, expected):
    if source.startswith("data:image/") and ";base64," in source:
        return base64.b64decode(source.partition(",")[2], validate=True) == (package / expected).read_bytes()
    url = urlsplit(source)
    return (bool(url.path) and not (url.scheme or url.netloc or url.query or url.fragment)
            and not Path(unquote(url.path)).anchor
            and (package / unquote(url.path)).resolve() == (package / expected).resolve())


STYLE = """<style>
.ltx-index,.ltx-group,.ltx-frame{padding:1rem;margin:1rem 0;border:1px solid #708b91;border-inline-start:4px solid #29727d;border-radius:.6rem}
.ltx-index h2,.ltx-group h3,.ltx-frame h4{margin:.1em 0 .5em}
.ltx-index ul,.ltx-members{display:flex;flex-wrap:wrap;gap:.35em 1em;margin:.5em 0;padding:0;list-style:none}
.ltx-prompts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.65rem}
.ltx-prompt{min-width:0;border:1px solid #708b91;border-radius:.4rem;padding:.6rem}
.ltx-prompt button{float:none;margin:0 0 0 .6em}
.ltx-prompt pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:.4em 0 0}
@media(max-width:680px){.ltx-prompts{grid-template-columns:1fr}}
</style>"""

SCRIPT = """<script>
document.addEventListener('click',async event=>{
  const button=event.target.closest('.ltx-copy');
  if(!button)return;
  event.stopPropagation();
  const prompt=button.nextElementSibling;
  try{await navigator.clipboard.writeText(prompt.textContent);button.textContent='已复制';}
  catch(error){const range=document.createRange();range.selectNodeContents(prompt);
    const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);
    button.textContent='已选中，请手动复制';}
  setTimeout(()=>{button.textContent='复制';},1600);
},true);
</script>"""


def block(kind, content):
    return f"<!-- LTX:{kind}:START -->\n{content}\n<!-- LTX:{kind}:END -->"


def prompt_panels(label, prompts):
    panels = []
    for lang, language_name in LANGUAGES.items():
        title = f"{label}（{language_name}）"
        panels.append(f'<div class="ltx-prompt"><strong>{title}</strong>'
                      f'<button class="ltx-copy" type="button" aria-label="复制{title}">复制</button>'
                      f'<pre lang="{lang}">{escape(prompts[lang])}</pre></div>')
    return '<div class="ltx-prompts">' + "".join(panels) + "</div>"


def render(package, document, execution, paths):
    clean = OWNED_BLOCK.sub("", document)
    cards = StoryboardCards(clean)
    if list(cards.cards) != [shot_id.lower() for shot_id in paths]:
        raise ValueError("HTML 镜头卡必须与镜头表保持相同镜序")
    for shot_id, path in paths.items():
        images = cards.cards[shot_id.lower()]["images"]
        if len(images) != 1 or images[0][0] != shot_id or not matches_image(package, images[0][1], path):
            raise ValueError(f"HTML 镜头卡缺少匹配的正式关键帧：{shot_id}")

    edits = {cards.head_end: block("STYLE", STYLE), cards.body_end: block("SCRIPT", SCRIPT)}
    links = []
    for group in execution["groups"]:
        group_id = "ltx-group-" + group["id"].lower()
        title = f'{group["id"]} · {escape(group["title"])}'
        fps = group["zh"]["fps"]
        count = group["zh"]["max_frames"]
        links.append(f'<li><a href="#{group_id}">{title}</a></li>')
        members = []
        for i, frame in enumerate(group["keyframes"]):
            shot_id = frame["shot_id"]
            card = cards.cards[shot_id.lower()]
            members.append(f'<li><a href="#{card["id"]}">{shot_id}</a></li>')
            prompts = prompt_panels("关键帧提示词", {lang: group[lang]["local_prompts"][i] for lang in LANGUAGES})
            edits[card["end"]] = block("FRAME", f'<section class="ltx-frame" data-ltx-shot="{shot_id}">'
                                       f'<h4>LTX 2.3 + PromptRelay</h4><p><a href="#{group_id}">{title}</a> · '
                                       f'组内起始帧 {frame["start_frame"]} · {frame["frame_count"]} 帧</p>{prompts}</section>')

        globals_markup = prompt_panels("全局提示词", {lang: group[lang]["global_prompt"] for lang in LANGUAGES})
        first = cards.cards[group["keyframes"][0]["shot_id"].lower()]["start"]
        edits[first] = block("GROUP", f'<section class="ltx-group" id="{group_id}">'
                             f'<h3>{title}</h3><p>{fps:g} FPS · {count} 帧</p>'
                             f'<ul class="ltx-members">{"".join(members)}</ul>{globals_markup}</section>')

    first = next(iter(cards.cards.values()))["start"]
    edits[first] = block("NAV", '<nav class="ltx-index" aria-label="LTX 分组目录">'
                         '<h2>LTX 2.3 + PromptRelay</h2><p>组内起始帧以 0 为起点，帧数为规划值。</p>'
                         f'<ul>{"".join(links)}</ul></nav>') + edits[first]
    for offset, markup in sorted(edits.items(), reverse=True):
        clean = clean[:offset] + markup + clean[offset:]
    return clean


def write_html(path, document):
    with NamedTemporaryFile(dir=path.parent, encoding="utf-8", newline="", mode="w", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(document)
            handle.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="含 storyboard.html 和 LTX 提示词 JSON 的正式制作包目录")
    parser.add_argument("--check", action="store_true", help="只校验 HTML 与时间轴配置")
    args = parser.parse_args()
    package = args.package.resolve()
    html_path = package / "storyboard.html"
    execution_path = package / "ltx-prompt-relay-execution.json"
    try:
        execution, paths = load_execution(package)
        document = html_path.read_bytes().decode("utf-8")
        updated = render(package, document, execution, paths)
        if args.check:
            if updated != document or execution != read_json(execution_path):
                raise ValueError("HTML 或时间轴与 LTX 提示词数据不一致，请重新回填")
        else:
            write_json(execution_path, execution)
            if updated != document:
                write_html(html_path, updated)
        print(json.dumps({"passed": True, "groups": len(execution["groups"]), "keyframes": len(paths)}))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"LTX 分镜处理失败：{exc}\n")


if __name__ == "__main__":
    main()
