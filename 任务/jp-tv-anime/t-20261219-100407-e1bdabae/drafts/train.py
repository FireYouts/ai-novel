"""Run the public SAGE 10-round episode driver; reuse only identical completed requests."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import traceback
from local_api import (CACHE, INPUT, OUT, RESULT, Local, service, cfg_for, log, save, read, load,
                       evolution, SLOTS, sha, rt)
from extract import initial


def train(conf,row):
    ep=row["id"]
    d=INPUT/"prose"/ep
    assert row["screenplay"]==sha(read(d/"script.md")) and row["director"]==sha(read(d/"reference.csv"))
    conf=cfg_for(conf,ep,"learning",CACHE/"train"/ep)
    dest=OUT/"evolution"/ep
    log("START",ep)
    evolution.run_episode_evolution(conf,ep,d/"script.md",d/"reference.csv",
            INPUT/"vocabulary.md",INPUT/"align.md",dest,rounds=10)
    assert load(dest/"round-01/rules.json")==load(OUT/"initial"/(ep+".json"))["rules"]
    for r in range(1,10):
        sub=dest/f"round-{r:02d}"
        audit=load(CACHE/"train"/ep/f"r{r:02d}/revision.json")["output"]["audit"]
        assert len(audit["revised"])<=audit["cap"]
        assert load(sub/"next_rules.json")==load(dest/f"round-{r+1:02d}/rules.json")
        save(sub/"audit.json",audit)
    log("DONE",ep)


def group(conf,rows,fn,workers):
    errors=[]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        functions={pool.submit(fn,conf,row):row for row in rows}
        for f in as_completed(functions):
            if f.exception():
                ep=functions[f]["id"]
                errors.append(ep)
                log("ERROR",ep,repr(f.exception())[:200])
                (CACHE/f"{ep}-error.txt").write_text("".join(traceback.format_exception(f.exception())),encoding="utf8")
    return errors


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--only",nargs="*")
    a.add_argument("--workers",type=int,default=12)
    args=a.parse_args()
    rows=load(INPUT/"corpus.json")
    if args.only:rows=[r for r in rows if r["id"] in args.only]
    # Pass the pinned transport to upstream. The reference orchestrator, prompts,
    # independent group generation, scoring, update order and files remain upstream.
    evolution.ModelAPI=Local
    with service() as conf:
        failures=group(conf,rows,initial,SLOTS)
        assert not failures,failures
        log("initial verified",len(rows))
        remaining=group(conf,rows,train,args.workers)
        if remaining:
            remaining=group(conf,[r for r in rows if r["id"] in remaining],train,3)
        assert not remaining,remaining
    log("evolution complete",len(rows))
