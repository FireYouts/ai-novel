"""Author-supplied manuscripts and storyboard. Art can be reviewed before camera setup."""
from __future__ import annotations

if __package__:
    from . import tv_anime as tv, tv_anime_art as art
else:
    import tv_anime as tv
    import tv_anime_art as art


INTAKE = "接收作者的小说、剧本、分镜和参考图，保存原件。用 init --entry board --source 原分镜路径 登记。"
ASSETS = "第一步按作者分镜制作人物正侧背三视图、关键场景和道具素材，核对选用图后导出并登记素材页的 plan.json。"
TRANSFER = "按作者分镜转录 drafts/board.json，核对镜号、对白、时码和素材引用，保留原镜序与构图。"


def example():
    """Show an unreviewed art manifest, without inventing the user's text or camera decisions."""
    turn = "inputs/站务员三视图.png"
    return dict(production=dict(
        entry="board", source="inputs/分镜.md", novel_source="inputs/小说.md", script_source="inputs/剧本.md",
        assets=[
            dict(id="clerk", kind="character", file=turn, views=dict(front=turn, side=turn, back=turn),
                 usage="S01、S02 站务员转身", scale="与窗口台面同平面核对腰线", review=""),
            dict(id="station", kind="scene", file="inputs/站台.png", usage="S01 窗口与站台",
                 scale="以同框人物身高核对窗口高度", review=""),
            dict(id="ticket", kind="prop", file="inputs/票夹.png", usage="S02 交接",
                 scale="单手可持，宽约一掌", review=""),
        ]))


def sources(root, data):
    """Record references without interpreting opaque documents as text or executable boards."""
    ai = data.get("entry") == "script" and tv.planning().ai_storyboard(root)
    tv.require(ai or data.get("entry") in ("board", "keys"), "本片从作者分镜或已有原画进入，请保留作者原稿")
    if ai:
        tv.require(data.get("script_source") and "source" not in data, "无作者分镜时请提供 --script 剧本原稿")
    result = {}
    for key, role in (("source", "board"), ("novel_source", "novel"), ("script_source", "script")):
        if key not in data:
            continue
        tv.described(data, key, "作者原稿")
        path = tv.asset(root, data[key])
        tv.require(path.is_file() and path.stat().st_size, f"作者原稿为空或不存在：{data[key]}")
        if path.suffix.lower() in (".md", ".txt", ".json", ".csv"):
            # Text checkouts may use LF or CRLF. Preserve non-UTF-8 originals as binary.
            try:
                content = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                digest = tv.digest(path)
            else:
                tv.require(content.strip(), f"作者原稿为空：{data[key]}")
                digest = tv.signature(content)
        else:
            digest = tv.digest(path)
        result[role] = dict(file=data[key], signature=digest)
    if not ai and "board" not in result:
        # A pre-existing native board is mutable working data, not a second author copy.
        path = tv.asset(root, "drafts/board.json")
        tv.require(path.is_file(), "请用 --source 指定作者分镜，或沿用已有 drafts/board.json")
        board = tv.READ(path)
        tv.require(isinstance(board, dict) and board.get("schema") == "tv-cel/2"
                   and isinstance(board.get("shots"), list) and board["shots"], "已有原生分镜缺少镜头")
        result["board"] = dict(file="drafts/board.json", native=True)
    return result


def asset_report(root, data, originals):
    """Bind just the supplied material and selected art, independent of later acting and poses."""
    if not data.get("assets"):
        tv.described(data, "assets_note", "请登记实际素材，无需单独制图时填写依据")
    selected = art.check_assets(root, data)
    for row in data["assets"]:
        if "usage" in row:
            tv.described(row, "usage", "素材镜号与用途")
    files = {name: tv.digest(tv.asset(root, name)) for name in selected["files"]}
    signature = tv.signature([originals, data["assets"], data.get("scale_board"), data.get("assets_note"), files])
    return dict(art=selected, files=files, asset_signature=signature)


def check_registration(root, step, report):
    tv.require(step.get("status") == "completed" and step.get("output"), ASSETS)
    path = tv.asset(root, step["output"])
    tv.require(path.name == "plan.json" and path.is_file(), "请登记本版素材审阅页的 plan.json")
    saved = tv.READ(path)
    tv.require(saved.get("through") == "assets" and
               all(saved.get(k) == report[k] for k in ("sources", "art", "files", "asset_signature")),
               "原稿、素材或选用记录已变，请复核后重新导出并登记素材页")


def status(root, data, board):
    """Before a technical board exists, guide the artist without requesting new writing."""
    plan = tv.planning()
    intake = ("有剧本无分镜用 init --entry script --script 原稿路径，可加 --novel。已有分镜沿用 board 或 keys。"
              if plan.ai_storyboard(root) else INTAKE)
    if data is None:
        return dict(next="intake", action=intake)
    task = tv.READ(root / "task.json")
    steps = task["steps"]
    try:
        inputs = sources(root, data)
    except (ValueError, OSError, LookupError, TypeError) as exc:
        return dict(next="intake", action=intake, reason=str(exc))
    ai = data["entry"] == "script"
    # Only share the read-only design inside this one status call. Revalidate on prepare/cut.
    design = None
    if plan.ai_storyboard(root):
        try:
            design = plan.check_storyboard(root, task, data)
        except (ValueError, OSError, LookupError, TypeError) as exc:
            hint = plan.storyboard.ACTION if ai else "沿用并登记已有分镜：" + inputs["board"]["file"]
            return dict(next="storyboard", action=hint, reason=str(exc))
    ready_keys = data["entry"] == "keys"
    if not ready_keys:
        try:
            check_registration(root, steps["assets"], plan.inspect(root, "assets", data=data, _checked=design))
        except (ValueError, OSError, LookupError, TypeError) as exc:
            hint = "按已审分镜 plan.json 的 assets 逐项制作、复核并登记实图和素材页。" if ai else ASSETS
            return dict(next="assets", action=hint, reason=str(exc))
    stage = "keys" if ready_keys else "acting"
    try:
        plan.inspect(root, "board", data=data, board=board, _checked=design)
    except (ValueError, OSError, LookupError, TypeError) as exc:
        hint = "用本版 board.draft.json 补全技术板并核对台词、时码与素材。" if ai else TRANSFER
        return dict(next=stage, action=hint, reason=str(exc), needs_transfer=True)
    if not ready_keys:
        for key, hint in (("acting", "按原台词配音试演，核对视线、转面与停顿。"),
                          ("animatic", "按原分镜预演，核对声画、动作与切点。")):
            if steps[key]["status"] != "completed":
                return dict(next=key, action=hint)
    try:
        report = plan.inspect(root, "keys", data=data, board=board, _checked=design)
    except (ValueError, OSError, LookupError, TypeError) as exc:
        return dict(next="keys", action="按既定镜头和表演补齐原画，核对接触和摄影输入。", reason=str(exc))
    return dict(next="pilot", action="核对代表镜原画，按既有制片流程试拍并复看。", **plan.summary(report))
