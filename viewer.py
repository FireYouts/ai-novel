"""Publish one fully offline storyboard reader. Manuscript data is never markup."""
import json
from pathlib import Path


def render(report):
    """Return a standalone HTML document; only referenced rules travel with it."""
    data = {key: report[key] for key in (
        "title", "version", "fps", "frames", "shots", "directing", "choices", "review"
    )}
    data["warnings"] = report.get("warnings", [])
    data["speech"] = report.get("speech", [])
    used = {rid for group in data["choices"]["groups"] for action in ("use", "reject")
            for rid in group.get(action, {})}
    data["rules"] = {rid: report["rules"][rid] for rid in sorted(used)}
    # Script data uses HTML raw-text parsing, so escape every potential start of a tag.
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    payload = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    template = (Path(__file__).parent / "templates/review.html").read_text(encoding="utf-8")
    return template.replace("/*STORYBOARD_DATA*/", payload)
