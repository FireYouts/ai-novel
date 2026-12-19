"""Rebuild just the local shot index from the two reviewed Markdown tables."""
import json
from pathlib import Path
import re


def index(folder, which, end):
    doc = next(folder.glob(which + "-*.md")).read_text(encoding="utf-8-sig")
    rows = [[v.strip() for v in line.strip("|").split("|")] for line in doc.splitlines()
            if re.match(r"^\| (?:B)?[0-9]+ \|", line)]
    clips = []
    for n, (sid, tc, frame, subject, action, intent) in enumerate(rows, 1):
        if which == "A":
            assert sid == f"{n:02}"
            first, last = map(int, frame.split("–"))
            title = re.split("[。，；]", subject)[0][:18]
            body = f"{subject}　{action}　可试做法　{intent}"
        else:
            assert sid == f"B{n:03}"
            first = int(frame)
            last = int(rows[n][2]) if n < len(rows) else end
            def to_frame(code):
                m, s, f = map(int, code.split(":"))
                return (m * 60 + s) * 30 + f
            assert [first, last] == [to_frame(t) for t in tc.split("–")]
            title, body = subject, f"{action}　{intent}"
        assert first == (clips[-1][1] if clips else 0) and first < last
        clips.append([first, last, title, body])
    assert clips[-1][1] == end
    return clips


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "results"
    page = root / "导演拉片室.html"
    old = page.read_text(encoding="utf-8")
    tables = [index(root, "A", 6360), index(root, "B", 12709)]
    data = json.dumps(tables, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    new, count = re.subn("(?m)^const archive=.*?;$", lambda m: "const archive=" + data + ";", old)
    assert count == 1
    if new != old:
        page.write_text(new, encoding="utf-8", newline="\n")
    print([len(t) for t in tables])
