"""Build pairs from the pinned PROSE checkout, use the official extractor for all 68."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import io
import re
from local_api import (rt, CACHE, INPUT, OUT, TASK, RESULT, Local, service, cfg_for, log,
                       save, read, load, evolution, SLOTS, sha)


def prepare():
    root=rt.RT/"PROSE/data"
    corpus=[]
    for path in sorted(root.glob("*/episodes/EP*_script.md")):
        production=path.parents[1].name
        key={"my-cure":"MC","his-toyboy":"HT","beyond-the-wall":"BW"}[production]+path.name[2:5]
        ref=path.parents[1]/"storyboards-director"/path.name.replace("_script.md","_storyboard.csv")
        script=read(path)
        start=re.search(r"(?m)^## 第(\d+)集",script)
        assert int(start[1])==int(key[2:])
        body=script[start.start():]
        rows=list(csv.reader(io.StringIO(read(ref))))
        keep,blank=[],[]
        for i,row in enumerate(rows[1:],1):
            if not any(s.strip() for s in row):
                blank.append(i);continue
            assert not any(s.strip() for s in row[9:])
            keep.append([str(len(keep)+1)]+(row[1:9]+[""]*8)[:8])
        d=INPUT/"prose"/key
        d.mkdir(parents=True,exist_ok=True)
        (d/"script.md").write_text(body,encoding="utf8")
        with (d/"reference.csv").open("w",encoding="utf8",newline="") as fp:
            writer=csv.writer(fp,lineterminator="\n")
            writer.writerow("分镜号 场景 画面内容 景别 拍摄角度 运镜 角色 台词 中文台词".split())
            writer.writerows(keep)
        corpus.append(dict(id=key,source=production,script=path.name,reference=ref.name,
                           sha_script=rt.file_sha(path),sha_reference=rt.file_sha(ref),
                           source_start_line=script[:start.start()].count("\n")+1,
                           raw_rows=len(rows)-1,empty=blank,records=len(keep),
                           screenplay=sha(read(d/"script.md")),director=sha(read(d/"reference.csv"))))
    assert len(corpus)==68 and sum(r["records"] for r in corpus)==2241
    save(INPUT/"corpus.json",corpus)
    return corpus


def initial(conf,row):
    ep=row["id"]
    d=INPUT/"prose"/ep
    config=cfg_for(conf,ep,"learning",CACHE/"train"/ep)
    init=evolution.extract_initial_rules(Local(config.api),rt.CHAT.stem,ep,read(d/"script.md"),
            read(d/"reference.csv"),config.section("evolution")["update_max_tokens"])
    save(OUT/"initial"/(ep+".json"),init)


if __name__=="__main__":
    rows=prepare()
    with service() as cfg,ThreadPoolExecutor(max_workers=SLOTS) as pool:
        futures={pool.submit(initial,cfg,row):row["id"] for row in rows}
        for f in as_completed(futures):
            if f.exception():log("FAILED",futures[f],f.exception())
    assert len(list((OUT/"initial").glob("*.json")))==68
    log("all initial done")
