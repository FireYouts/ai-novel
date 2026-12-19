"""Archive model outputs and input hashes. Excludes server configuration and weights."""
import argparse
import json
from zipfile import ZipFile,ZIP_DEFLATED
from pathlib import Path
from verify import TASK

def archive(root):
    target=TASK/"exports"/"原始模型响应.zip"
    target.parent.mkdir(exist_ok=True,parents=True)
    counts={}
    with ZipFile(target,"w",ZIP_DEFLATED,compresslevel=6) as bundle:
        for stage in ("train","audit","labels","fishing","failed-line-index"):
            paths=sorted((root/stage).rglob("*.json"))
            assert paths or stage=="failed-line-index",stage
            counts[stage]=len(paths)
            for path in paths:
                raw=path.read_bytes()
                obj=json.loads(raw)
                assert "raw" in obj and set(obj)<={"input","attempt","usage","raw","output","error"}
                bundle.writestr(path.relative_to(root).as_posix(),raw)
    with ZipFile(target) as verify:
        assert verify.testzip() is None
        assert len(verify.namelist())==sum(counts.values())
    print(counts,target.stat().st_size)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--root",type=Path,default=Path("E:/AI/TVAnimeDirectorRuntime")/TASK.name)
    archive(cli.parse_args().root)
