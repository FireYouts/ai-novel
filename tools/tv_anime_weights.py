"""Explicit, resumable install of the pinned Comfy-Org H3 Ref2VA W6A8 weight only."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
from http.client import HTTPException
import os
from pathlib import Path
import shutil
import time
from urllib.request import Request, urlopen

if __package__:
    from . import tv_anime_h3 as h3
else:
    import tv_anime_h3 as h3

NAME = "minimax_h3_ref2va_pruned_w6a8.safetensors"
SHA256 = h3.REF_DIGESTS[NAME]
URL = "https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main/diffusion_models/" + NAME
SIZE = 15_983_746_636
BLOCK = 16 * 1024 * 1024
WORKERS = 8


def _fetch(offset):
    end = min(offset + BLOCK, SIZE) - 1
    request = Request(URL, headers={"Range": f"bytes={offset}-{end}", "Accept-Encoding": "identity"})
    for attempt in range(6):
        try:
            with urlopen(request, timeout=75) as response:
                if (response.status != 206 or response.getheader("Content-Range") != f"bytes {offset}-{end}/{SIZE}"
                        or not response.url.startswith("https://")):
                    raise OSError(f"unexpected response for bytes {offset}-{end}")
                data = response.read(end - offset + 2)
                if len(data) != end - offset + 1:
                    raise OSError("incomplete range")
                return data
        except (OSError, HTTPException) as exc:
            if attempt == 5:
                raise RuntimeError(f"range {offset}-{end} failed, retry with --resume") from exc
            time.sleep(2 ** attempt)


def _hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for data in iter(lambda: file.read(4 * 1024 * 1024), b""):
            digest.update(data)
    return digest.hexdigest()


def install(directory, *, resume=False):
    target = directory / NAME
    part = directory / (NAME + ".part")
    if not directory.is_dir() or target.exists() or target.is_symlink() or part.is_symlink():
        raise FileExistsError(f"need an existing model folder and a new destination: {target}")
    if resume and not part.is_file():
        raise FileNotFoundError(part)
    if part.exists() and not resume:
        raise FileExistsError(f"{part} already exists. Only resume an earlier download from this command.")
    start = part.stat().st_size if resume else 0
    if start > SIZE:
        raise ValueError("partial file exceeds the published size")
    if shutil.disk_usage(directory).free < SIZE - start:
        raise OSError("not enough space for the remaining weight data")
    print(f"{target}  {start}/{SIZE} bytes", flush=True)
    began = time.monotonic()
    # Append ordered ranges. Only eight futures retain data at any point.
    with part.open("ab" if resume else "xb") as dest, ThreadPoolExecutor(WORKERS) as pool:
        offsets = range(start, SIZE, BLOCK)
        pending = {i: pool.submit(_fetch, i) for i in offsets[:WORKERS]}
        for index, offset in enumerate(offsets):
            data = pending.pop(offset).result()
            if dest.tell() != offset:
                raise RuntimeError("unexpected change to partial file")
            dest.write(data)
            dest.flush()
            if index + WORKERS < len(offsets):
                following = offsets[index + WORKERS]
                pending[following] = pool.submit(_fetch, following)
            if index % 16 == 0 or dest.tell() == SIZE:
                speed = (dest.tell() - start) / 1048576 / max(0.001, time.monotonic() - began)
                print(f"{dest.tell()/SIZE:6.2%} {speed:5.2f} MiB/s", flush=True)
        os.fsync(dest.fileno())
    print("Verifying SHA256", flush=True)
    if part.stat().st_size != SIZE or _hash(part) != SHA256:
        raise ValueError("size or SHA256 mismatch. Partial file retained without installation.")
    if os.name == "nt":
        part.rename(target)  # On Windows rename fails if the destination already exists.
    else:
        os.link(part, target)
        part.unlink()
    print(f"{SHA256}  {target}", flush=True)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--download", action="store_true", help="start a new 14.89 GiB download")
    group.add_argument("--resume", action="store_true", help="resume this command's .part")
    args = parser.parse_args()
    directory = Path(os.environ.get("TV_ANIME_COMFY_DIR", h3.COMFY)) / "models/diffusion_models"
    if not (args.download or args.resume):
        print(URL, SIZE, SHA256, directory / NAME, sep="\n")
        return
    install(directory, resume=args.resume)


if __name__ == "__main__":
    main()
