"""Create and update local task records for the project's skill-based workflows."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import TemporaryDirectory, NamedTemporaryFile
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
SCENE_ROOT = ROOT / "scenarios"
TASK_ROOT = ROOT / "任务"
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
STEP_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")
STATES = ("pending", "running", "waiting", "completed", "needs_review", "failed")
WORK_BINDINGS = ("required", "optional", "none")


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def identifier(value):
    if not NAME.fullmatch(value):
        raise ValueError(f"无效标识：{value}")
    return value


def step_identifier(value):
    if not STEP_NAME.fullmatch(value):
        raise ValueError(f"无效步骤标识：{value}")
    return value


def local_path(root, candidate):
    relative = candidate.relative_to(root)
    current = root
    for part in relative.parts:
        if part in (".", ".."):
            raise ValueError("路径必须位于指定目录内")
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        if stat.S_ISLNK(info.st_mode) or reparse:
            raise ValueError(f"任务路径包含链接：{current}")
    return candidate


def read_json(path):
    with path.open(encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"需要 JSON 对象：{path}")
    return data


def write_json(path, data):
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                            suffix=".tmp", prefix=f".{path.stem}-", dir=path.parent,
                            delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            os.replace(temporary, path)
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def normalized_work_id(value):
    work_id = str(value or "").strip().replace("\\", "/")
    if not work_id:
        raise ValueError("作品 ID 不能为空")
    reference = Path(work_id)
    if reference.is_absolute() or reference.drive or reference.root or any(
            part in (".", "..") for part in reference.parts):
        raise ValueError(f"无效作品 ID：{value}")
    return work_id


def resolved_workspace_path(value):
    reference = Path(str(value).replace("\\", "/"))
    if reference.is_absolute() or reference.drive or reference.root:
        return None
    try:
        return local_path(ROOT, ROOT.joinpath(*reference.parts))
    except ValueError:
        return None


def native_work(path):
    try:
        relative = path.relative_to(ROOT)
    except ValueError:
        return False
    if len(relative.parts) == 2 and relative.parts[0] in ("长篇", "短篇"):
        return True
    return ((path / "设定.md").is_file() or (path / "正文.md").is_file() or
            any((path / name).is_dir() for name in ("设定", "大纲", "正文", "追踪")))


def registered_works():
    registry = ROOT / ".ai-novel" / "works"
    if not registry.is_dir():
        return []
    files = sorted(registry.glob("*.json"))
    files.extend(sorted(path / "work.json" for path in registry.iterdir() if path.is_dir()))
    works = []
    for manifest in files:
        if not manifest.is_file():
            continue
        data = read_json(manifest)
        raw_path = next((data.get(key) for key in
                         ("path", "book_root", "bookPath", "bookRoot", "work_root", "root")
                         if data.get(key)), None)
        path = resolved_workspace_path(raw_path) if raw_path else None
        if path is None or not path.is_dir():
            continue
        work_id = next((data.get(key) for key in ("id", "work_id", "workId") if data.get(key)), None)
        works.append((normalized_work_id(work_id) if work_id else path.relative_to(ROOT).as_posix(), path))
    return works


def resolve_work(work_id):
    requested = normalized_work_id(work_id)
    matches = []
    candidate = resolved_workspace_path(requested)
    if candidate is not None and candidate.is_dir() and native_work(candidate):
        matches.append(candidate)
    for registered_id, path in registered_works():
        relative = path.relative_to(ROOT).as_posix()
        if requested.casefold() in (registered_id.casefold(), relative.casefold()):
            matches.append(path)
    unique = list(dict.fromkeys(path.resolve() for path in matches))
    if len(unique) != 1:
        reason = "不存在" if not unique else "不唯一"
        raise ValueError(f"关联作品{reason}：{requested}")
    return requested, unique[0]


def workflow_binding(workflow):
    mode = str(workflow.get("work_binding", "optional")).strip().lower()
    if mode not in WORK_BINDINGS:
        raise ValueError(f"无效的 work_binding：{mode}")
    return mode


def task_workflow(path, task):
    manifest_name = task.get("workflow_manifest")
    if manifest_name:
        reference = Path(str(manifest_name))
        if not reference.is_absolute() and not reference.drive and not reference.root:
            manifest = local_path(path, path / reference)
            if manifest.is_file():
                workflow = read_json(manifest)
                if "work_binding" in workflow:
                    return workflow
    scene = identifier(str(task.get("scene_id", "")))
    return read_json(local_path(ROOT, SCENE_ROOT / scene / "workflow.json"))


def validate_work_binding(path, task):
    mode = workflow_binding(task_workflow(path, task))
    work_id = task.get("work_id")
    if mode == "required" and not work_id:
        raise ValueError("该工作流要求关联作品，请先使用 bind 命令登记 work_id")
    if mode == "none" and work_id:
        raise ValueError("该工作流不应关联作品")
    if work_id:
        normalized, work_path = resolve_work(work_id)
        return mode, normalized, work_path
    return mode, None, None


def validate_animation_step(path, task, step):
    if task.get("scene_id") != "jp-tv-anime" or "intake" not in task.get("steps", {}):
        return
    if step in ("story", "script", "storyboard", "board", "assets"):
        if __package__:
            from . import tv_anime_plan
        else:
            import tv_anime_plan
        tv_anime_plan.check_registration(path, task, step)
    # Legacy tasks may not name a manifest. Never upgrade them via the scene fallback.
    snapshot = local_path(path, path / "workflow.snapshot.json")
    if snapshot.is_file() and "natural_direction" in read_json(snapshot):
        if __package__:
            from . import tv_anime_natural
        else:
            import tv_anime_natural
        tv_anime_natural.register(path, task, step)


def validate_outputs(path, task):
    missing = []
    for step_id, entry in task.get("steps", {}).items():
        if entry.get("status") != "completed":
            continue
        output = entry.get("output")
        if not output:
            missing.append(f"{step_id}（未登记成果）")
            continue
        reference = Path(str(output))
        if reference.is_absolute() or reference.drive or reference.root:
            missing.append(f"{step_id}（成果路径不是任务相对路径）")
            continue
        target = local_path(path, path / reference)
        if not target.is_file() or target.stat().st_size == 0:
            missing.append(f"{step_id}（成果不存在：{output}）")
        else:
            validate_animation_step(path, task, step_id)
    if missing:
        raise ValueError("已完成步骤的成果无效：" + "、".join(missing))


def new_task(args):
    scene = identifier(args.scene)
    source = local_path(ROOT, SCENE_ROOT / scene / "workflow.json")
    workflow = read_json(source)
    title = " ".join(args.title.split())
    if not title:
        raise ValueError("任务标题不能为空")
    if workflow.get("id") != scene or not workflow.get("steps"):
        raise ValueError(f"工作流清单无效：{source}")
    binding = workflow_binding(workflow)
    if binding == "none" and args.work_id:
        raise ValueError("该工作流不应关联作品")

    now = timestamp()
    task_id = f"t-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid4().hex[:8]}"
    parent = local_path(ROOT, TASK_ROOT / scene)
    parent.mkdir(parents=True, exist_ok=True)
    destination = local_path(ROOT, parent / task_id)
    snapshot = "workflow.snapshot.json"
    data = {
        "schema_version": 1,
        "id": task_id,
        "title": title,
        "scene_id": scene,
        "created_at": now,
        "updated_at": now,
        "workflow_manifest": snapshot,
        "steps": {step_identifier(step["id"]): {"status": "pending"} for step in workflow["steps"]},
    }
    if args.work_id:
        data["work_id"] = resolve_work(args.work_id)[0]
    with TemporaryDirectory(prefix=".new-task-", dir=parent) as staging:
        partition = Path(staging) / task_id
        partition.mkdir()
        (partition / "brief.md").write_text(
            f"# {title}\n\n## 任务目标\n\n{args.goal or '待记录'}\n",
            encoding="utf-8",
        )
        write_json(partition / snapshot, workflow)
        write_json(partition / "task.json", data)
        partition.rename(destination)
    emit({**data, "task_path": str(destination.relative_to(ROOT))})


def task_directories(scene=None):
    root = local_path(ROOT, TASK_ROOT)
    if not root.is_dir():
        return
    candidates = [root / identifier(scene)] if scene else sorted(root.iterdir())
    for child in candidates:
        if not NAME.fullmatch(child.name):
            continue
        folder = local_path(ROOT, child)
        if not folder.is_dir():
            continue
        for item in sorted(folder.iterdir()):
            if not NAME.fullmatch(item.name):
                continue
            path = local_path(ROOT, item / "task.json")
            if path.is_file():
                yield item


def task_directory(task_id):
    identifier(task_id)
    matches = [path for path in task_directories() if path.name == task_id]
    if len(matches) != 1:
        raise ValueError(f"无法唯一定位任务：{task_id}")
    return matches[0]


def list_tasks(args):
    tasks = []
    for path in task_directories(args.scene):
        try:
            task = read_json(path / "task.json")
        except (OSError, ValueError) as error:
            print(f"跳过无法读取的任务 {path.name}：{error}", file=sys.stderr)
            continue
        if args.work_id and task.get("work_id") != args.work_id:
            continue
        tasks.append({
            **{key: task.get(key) for key in ("id", "title", "scene_id", "work_id", "updated_at", "steps")},
            "task_path": str(path.relative_to(ROOT)),
        })
    emit(sorted(tasks, key=lambda item: item["updated_at"] or "", reverse=True))


def show_task(args):
    path = task_directory(args.task)
    emit({**read_json(path / "task.json"), "task_path": str(path.relative_to(ROOT))})


def bind_work(args):
    path = task_directory(args.task)
    normalized, work_path = resolve_work(args.work_id)
    with edit_lock(path):
        manifest = path / "task.json"
        task = read_json(manifest)
        mode = workflow_binding(task_workflow(path, task))
        if mode == "none":
            raise ValueError("该工作流不应关联作品")
        existing = task.get("work_id")
        if existing and existing.replace("\\", "/").casefold() != normalized.casefold() and not args.replace:
            raise ValueError(f"任务已关联 {existing}；如需改绑请使用 --replace")
        task["work_id"] = normalized
        task["updated_at"] = timestamp()
        write_json(manifest, task)
    emit({"task_id": args.task, "work_id": normalized,
          "work_path": str(work_path.relative_to(ROOT)), "updated_at": task["updated_at"]})


def validate_task(args):
    path = task_directory(args.task)
    task = read_json(path / "task.json")
    mode, work_id, work_path = validate_work_binding(path, task)
    validate_outputs(path, task)
    emit({"task_id": args.task, "valid": True, "work_binding": mode,
          "work_id": work_id,
          "work_path": str(work_path.relative_to(ROOT)) if work_path else None})


@contextmanager
def edit_lock(path):
    lock = local_path(ROOT, path / ".task.lock")
    with lock.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def update_step(args):
    path = task_directory(args.task)
    with edit_lock(path):
        manifest = path / "task.json"
        task = read_json(manifest)
        if args.id not in task["steps"]:
            raise ValueError(f"任务没有步骤：{args.id}")
        entry = dict(task["steps"][args.id])
        if args.output:
            reference = Path(args.output)
            if reference.is_absolute() or reference.drive or reference.root:
                raise ValueError("成果路径必须相对于任务目录")
            output = local_path(path, path / reference)
            if not output.is_file() or output.stat().st_size == 0:
                raise ValueError(f"找不到有效的成果文件：{args.output}")
            entry["output"] = output.relative_to(path).as_posix()
        if args.status == "completed" and not args.output:
            raise ValueError("登记完成时须提供本轮已经核验的成果路径")
        if args.note is not None:
            entry["note"] = args.note
        entry["status"] = args.status
        entry["updated_at"] = timestamp()
        task["steps"][args.id] = entry
        task["updated_at"] = entry["updated_at"]
        if args.status == "completed":
            validate_animation_step(path, task, args.id)
        if all(item.get("status") == "completed" for item in task["steps"].values()):
            validate_work_binding(path, task)
            validate_outputs(path, task)
        write_json(manifest, task)
    emit({**entry, "task_id": args.task, "step_id": args.id})


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True)
    create = commands.add_parser("new", help="登记正式发起的任务")
    create.add_argument("--scene", required=True)
    create.add_argument("--title", required=True)
    create.add_argument("--goal")
    create.add_argument("--work-id")
    create.set_defaults(action=new_task)
    listing = commands.add_parser("list", help="列出已登记的任务")
    listing.add_argument("--scene")
    listing.add_argument("--work-id")
    listing.set_defaults(action=list_tasks)
    show = commands.add_parser("show", help="读取一个任务")
    show.add_argument("task")
    show.set_defaults(action=show_task)
    bind = commands.add_parser("bind", help="将任务关联到一个已存在作品")
    bind.add_argument("task")
    bind.add_argument("--work-id", required=True)
    bind.add_argument("--replace", action="store_true")
    bind.set_defaults(action=bind_work)
    validate = commands.add_parser("validate", help="校验任务成果与作品关联")
    validate.add_argument("task")
    validate.set_defaults(action=validate_task)
    step = commands.add_parser("step", help="保存一步的状态和已有成果")
    step.add_argument("task")
    step.add_argument("--id", required=True)
    step.add_argument("--status", choices=STATES, required=True)
    step.add_argument("--output")
    step.add_argument("--note")
    step.set_defaults(action=update_step)
    args = cli.parse_args()
    try:
        args.action(args)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"任务登记失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
