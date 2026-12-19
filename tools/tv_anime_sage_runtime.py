"""Isolated local executables and pinned external checkouts for tv_anime_sage."""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import hashlib
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RT = Path(os.getenv("TV_SAGE_HOME", ROOT.parent / "TVAnimeDirectorRuntime")).resolve()
PYTHON = RT / ("env/Scripts/python.exe" if os.name == "nt" else "env/bin/python")
LLAMA = Path(os.getenv("TV_SAGE_SERVER", ROOT.parent / "GenshinFunkRuntime/llama/llama-server.exe"))
CHAT = Path(os.getenv("TV_SAGE_MODEL", "E:/VidoToStoryModel/models/Qwen3VL-4B-Instruct-Q4_K_M.gguf"))
EMBED = RT / "models/Qwen3-Embedding-0.6B-Q8_0.gguf"
EMBED_SHA = "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439"
PINS = {
    "creDreams/SAGE": "103588720b7e44752abafb72c62358c0594b3a2e",
    "geegl/directorskills": "57d2ef52de61b926bdcac13fe27d07c17bc36516",
    "creDreams/PROSE": "0b33135d4731876c2619b898ac51557bb2f69225",
}


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checkout(repo, rev, install=False):
    dest = RT / repo.split("/")[1]
    if install and not dest.exists():
        subprocess.run(["git", "-c", "core.autocrlf=false", "clone", "--no-checkout",
                        f"https://github.com/{repo}.git", str(dest)], check=True)
        subprocess.run(["git", "-C", str(dest), "checkout", "--detach", rev], check=True)
    if not (dest / ".git").exists():
        raise ValueError(f"缺少 {repo}，先运行 setup")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(dest), *args]).strip()
    if git("rev-parse", "HEAD").decode() != rev or git("status", "--porcelain"):
        raise ValueError(f"{repo} 与固定版本不同或有本地修改。请保留修改，在新的 TV_SAGE_HOME 安装。")


def setup(with_embedding):
    RT.mkdir(exist_ok=True, parents=True)
    for repo, rev in PINS.items():
        checkout(repo, rev, True)
    os.environ["UV_CACHE_DIR"] = str(RT / "uv")
    if not PYTHON.exists():
        subprocess.run(["uv", "venv", "--python", sys.executable, "--system-site-packages",
                        str(RT / "env")], check=True)
    dependencies = ["httpx==0.28.1", "numpy==2.5.3", "PyYAML==6.0.3", "python-dotenv==1.2.4",
                    "scikit-learn==1.9.1", "umap-learn==0.6.1", "pynndescent==0.8.1"]
    probe = ("import sys,importlib.metadata as m; "
             "sys.exit(any(m.version(k)!=v for k,v in (s.split('==') for s in sys.argv[1:])))")
    if subprocess.run([str(PYTHON), "-B", "-c", probe, *dependencies],
                      stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["uv", "pip", "install", "--python", str(PYTHON), *dependencies], check=True)
    if with_embedding and not EMBED.exists():
        EMBED.parent.mkdir(exist_ok=True)
        url = ("https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/"
               "370f27d7550e0def9b39c1f16d3fbaa13aa67728/" + EMBED.name)
        with tempfile.TemporaryDirectory(dir=EMBED.parent) as tmp:
            part = Path(tmp) / EMBED.name
            with urllib.request.urlopen(url, timeout=120) as src, part.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            if file_sha(part) != EMBED_SHA:
                raise ValueError("向量模型校验失败")
            part.rename(EMBED)
    print(f"环境已安装到 {RT}。请用 doctor 核对本机模型和 llama-server。")


def prepare(mode):
    if not PYTHON.is_file():
        raise ValueError("缺少本地 SAGE 环境，先运行 setup")
    if Path(sys.prefix).resolve() != (RT / "env").resolve():
        raise SystemExit(subprocess.call([str(PYTHON), "-B", *sys.argv]))
    sys.dont_write_bytecode = True
    for key in ("no_proxy", "NO_PROXY"):
        os.environ[key] = "127.0.0.1,localhost"
    os.environ.update(NUMBA_CACHE_DIR=str(RT / "nc"), NUMBA_NUM_THREADS="2", OMP_NUM_THREADS="2")
    for repo, rev in PINS.items():
        if mode == "doctor" or repo.endswith("SAGE") or mode == "infer" and repo.endswith("directorskills"):
            checkout(repo, rev)
    for path in (LLAMA, CHAT):
        if not path.is_file():
            raise ValueError(f"缺少 {path}，检查 TV_SAGE_SERVER 和 TV_SAGE_MODEL")
    if mode == "cluster" or mode == "doctor" and EMBED.exists():
        if not EMBED.exists() or file_sha(EMBED) != EMBED_SHA:
            raise ValueError("缺少正确的向量模型，检查 setup --embedding")
    sys.path.insert(0, str(RT / "SAGE/src"))
    if mode == "doctor":
        from sage_pipeline import inference, evolution, clustering  # noqa: F401
        print(f"固定版本与依赖通过，生成模型 {CHAT.name}，聚类模型 {EMBED.name if EMBED.exists() else '未装'}")
        print("PROSE 配对集数", sum((f.parents[1] / 'storyboards-director' /
                                f.name.replace('_script.md', '_storyboard.csv')).exists()
                                for f in (RT / 'PROSE/data').glob('*/episodes/*_script.md')))


@contextmanager
def server(model):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    args = [str(LLAMA), "-m", str(model), "--alias", model.stem, "--offline", "--no-mmproj",
            "--host", "127.0.0.1", "--port", str(port), "--parallel", "1", "-ngl", "99"]
    if model == EMBED:
        args.extend(["--embedding", "--pooling", "last", "-c", "8192", "-b", "8192", "-ub", "8192"])
    else:
        args.extend(["-c", "24576", "--reasoning", "off", "--seed", "42",
                     "--json-schema", '{"type":"object"}'])
    with tempfile.TemporaryFile(dir=RT) as log:
        process = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, cwd=RT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            for _ in range(180):
                if process.poll() is not None:
                    log.seek(0)
                    raise ValueError(log.read().decode(errors="replace")[-1300:])
                try:
                    with urllib.request.urlopen(url + "/health", timeout=2) as response:
                        if response.status == 200:
                            break
                except OSError:
                    pass
                time.sleep(.5)
            else:
                raise ValueError(f"{model.name} 启动超时")
            yield url + "/v1"
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


@contextmanager
def config(clustering=False, small=False):
    import yaml
    from sage_pipeline.config import PipelineConfig
    path = RT / "SAGE/configs/example.yaml"
    values = yaml.safe_load(path.read_text(encoding="utf-8"))
    with ExitStack() as stack:
        base = stack.enter_context(server(CHAT))
        values["api"] = dict(base_url=base, api_key_env=None, timeout_seconds=420, retries=1)
        values["models"] = dict(generation=CHAT.stem, scorer=CHAT.stem, embedding=EMBED.stem)
        for section in ("inference", "evolution"):
            values[section]["group_workers"] = 1
            for key in values[section]:
                if key.endswith("max_tokens"):
                    values[section][key] = 6144
        if clustering:
            values["api"]["model_settings"] = {EMBED.stem: dict(base_url=stack.enter_context(server(EMBED)))}
            values["clustering"]["embedding_batch_size"] = 4
            if small:
                values["clustering"].update(umap_component_candidates=[2], umap_neighbor_candidates=[3],
                                            target_cluster_size_min=2, target_cluster_size_max=5)
        yield PipelineConfig(path, values)
