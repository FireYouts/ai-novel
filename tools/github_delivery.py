#!/usr/bin/env python3
"""Verify that every meaningful project file is committed and on GitHub."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path, PurePosixPath


def run_git(root: Path, *args: str, check: bool = True, binary: bool = False):
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if check and result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(message or f"git {' '.join(args)} failed")
    if binary:
        return result.stdout
    return result.stdout.decode("utf-8", errors="replace").strip()


def nul_paths(raw: bytes) -> list[str]:
    return [part.decode("utf-8", errors="surrogateescape") for part in raw.split(b"\0") if part]


def is_allowed_ignored(path_text: str) -> bool:
    path = PurePosixPath(path_text.replace("\\", "/"))
    parts = path.parts
    if "__pycache__" in parts or path.suffix.lower() in {".pyc", ".pyo"}:
        return True
    if path.name == ".task.lock":
        return True
    if len(parts) >= 3 and parts[:2] == ("apps", "novel-viewer") and parts[2] in {"bin", "obj"}:
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="检查项目文件已提交，且当前分支与 GitHub origin 同步。"
    )
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Git 工作区，默认当前目录")
    parser.add_argument("--remote", default="origin", help="远端名称，默认 origin")
    parser.add_argument("--no-fetch", action="store_true", help="不刷新远端引用，仅检查本地记录")
    args = parser.parse_args()

    try:
        root = Path(run_git(args.root, "rev-parse", "--show-toplevel"))
        branch = run_git(root, "branch", "--show-current")
        if not branch:
            raise RuntimeError("当前处于 detached HEAD，无法确认交付分支")

        if not args.no_fetch:
            run_git(root, "fetch", args.remote, "--prune")

        errors: list[str] = []
        dirty = run_git(root, "status", "--porcelain=v1", "--untracked-files=all")
        if dirty:
            errors.append("工作区仍有未提交变化")

        untracked = nul_paths(
            run_git(root, "ls-files", "--others", "--exclude-standard", "-z", binary=True)
        )
        if untracked:
            errors.append(f"存在 {len(untracked)} 个未跟踪项目文件")

        ignored = nul_paths(
            run_git(root, "ls-files", "--others", "--ignored", "--exclude-standard", "-z", binary=True)
        )
        unexpected_ignored = [path for path in ignored if not is_allowed_ignored(path)]
        if unexpected_ignored:
            errors.append(f"存在 {len(unexpected_ignored)} 个不应被忽略的项目文件")

        remote_ref = f"refs/remotes/{args.remote}/{branch}"
        remote_check = subprocess.run(
            ["git", "-C", str(root), "show-ref", "--verify", "--quiet", remote_ref],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        local_head = run_git(root, "rev-parse", "HEAD")
        remote_head = ""
        if remote_check.returncode:
            errors.append(f"远端分支 {args.remote}/{branch} 不存在")
        else:
            remote_head = run_git(root, "rev-parse", f"{args.remote}/{branch}")
            if local_head != remote_head:
                errors.append(f"本地 HEAD 与 {args.remote}/{branch} 不一致")

        report = {
            "passed": not errors,
            "root": str(root),
            "branch": branch,
            "remote": args.remote,
            "local_head": local_head,
            "remote_head": remote_head,
            "dirty": bool(dirty),
            "untracked_count": len(untracked),
            "ignored_count": len(ignored),
            "unexpected_ignored_count": len(unexpected_ignored),
            "unexpected_ignored": unexpected_ignored[:50],
            "errors": errors,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if not errors else 1
    except (OSError, RuntimeError) as exc:
        print(json.dumps({"passed": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 2


if __name__ == "__main__":
    sys.exit(main())
