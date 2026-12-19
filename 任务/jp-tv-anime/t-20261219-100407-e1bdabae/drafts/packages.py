"""Native SAGE clustering and top-three inference, after the full episode batch."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import argparse
import threading
import json
import csv
import os
import time

from local_api import (CACHE, INPUT, OUT, RESULT, Local, service, cfg_for, log, save, read, load,
                       inference, sha, rt, yaml, PipelineConfig, api)
from sage_pipeline import clustering

EMBED8=rt.RT/"models/Qwen3-Embedding-8B-Q8_0.gguf"
DIGEST="d20ddc71e8a5c4344f2343481e242233a997dc5eaff442427a945836c97b4deb"


def rules_for(rows,n):
    sources=[]
    for r in rows:
        ep=OUT/"evolution"/r["id"]
        assert load(ep/"run_manifest.json")["rounds"]==10
        assert load(ep/"round-10/score.json")["review"] is not None
        for i in range(1,10):
            assert load(ep/f"round-{i:02d}/next_rules.json")==load(ep/f"round-{i+1:02d}/rules.json")
        sources.append(ep/f"round-{n:02d}/rules.json")
    assert len(sources)==68
    return sources


def cluster(rows,n):
    dest=RESULT/f"r{n:02d}"
    paths=rules_for(rows,n)
    log("clustering",n,sum(len(load(f)) for f in paths))
    cfg_file=rt.RT/"SAGE/configs/example.yaml"
    values=yaml.safe_load(read(cfg_file))
    values.update(api={},models=dict(generation=rt.CHAT.stem,scorer=rt.CHAT.stem,embedding=EMBED8.stem))
    cfg=PipelineConfig(cfg_file,values)
    # The two large models take turns on the GPU. All clustering decisions are upstream.
    mutex=threading.Lock()
    with ExitStack() as session:
        rt.EMBED=EMBED8
        url=session.enter_context(rt.server(EMBED8))
        vectors=api.ModelAPI(dict(base_url=url,api_key_env=None,retries=2,timeout_seconds=1200))
        chat=None

        class Labeler:
            def __init__(self,config):
                pass

            def embeddings(self,model,texts,batch_size):
                return vectors.embeddings(model,texts,batch_size)

            def chat(self,*args,**kwargs):
                nonlocal chat
                with mutex:
                    if chat is None:
                        session.close()
                        config=session.enter_context(service())
                        label=f"r{n:02d}"
                        chat=Local(cfg_for(config,label,"labels",CACHE/"labels"/label).api)
                return chat.chat(*args,**kwargs)
        clustering.ModelAPI=Labeler
        clustering.cluster_rule_corpus(cfg,paths,dest)
    packages=load(dest/"scenarios/scenarios.json")
    assert len(packages)>=3 and sum(len(p["rules"]) for p in packages)==load(dest/"cluster_summary.json")["rule_count"]
    log("packaged",n,len(packages))


def fish(conf,n,scene):
    name=f"r{n:02d}"
    root=RESULT/name
    label=f"SC{scene:02d}"
    dest=root/"fishing"/label
    source=INPUT/"fishing"/f"{label}.md"
    run=cfg_for(conf,label,"test",CACHE/"fishing"/name/label)
    # Only the supplied screenplay, vocabulary and clustered rules enter this call.
    inference.run_inference(run,source,INPUT/"vocabulary.md",root/"scenarios",dest,top_k=3)
    doc=read(source)
    assert "".join(g["script_content"] for g in load(dest/"groups.json"))==doc
    save(dest/"routing-reasons.json",load(CACHE/"fishing"/name/label/"r01/route.json")["output"])
    log("tested",name,label,load(dest/"run_manifest.json")["shot_count"])


def merge(n):
    root=RESULT/f"r{n:02d}"
    lookup={p["scenario_id"]:p for p in load(root/"scenarios/scenarios.json")}
    lines=[f"# 《钓一条就走》 · 第 {n} 轮知识库原始提案","",
           "输入为五场原工作剧本与训练词表。未向模型提供本片旧分镜。以下只统一镜号，保留候选稿中的错漏。",""]
    table=[]
    for s in range(1,6):
        label=f"SC{s:02d}"
        d=root/"fishing"/label
        inputs=load(d/"run_manifest.json")["inputs"]
        for key,f in (("scenario_set",root/"scenarios/scenarios.json"),("vocabulary",INPUT/"vocabulary.md"),
                      ("screenplay",INPUT/"fishing"/(label+".md"))):
            assert inputs[key]["sha256"]==rt.file_sha(f),key
        groups=load(d/"groups.json")
        assert all(g["script_content"].strip() for g in groups)
        routing=load(d/"routing.json")["routing"]
        results=load(d/"attribution.json")
        lines.extend([f"## 第 {s} 场","","[逐组原文](fishing/"+label+"/groups.json) · [原始归因](fishing/"+label+"/attribution.json)",""])
        for group,result in zip(groups,results,strict=True):
            gid=group["group_id"]
            assert gid==result["group_id"]
            selected=routing[str(gid)]
            assert len(set(selected))==len(selected)==3
            allowed={r["id"] for k in selected for r in lookup[k]["rules"]}
            uses={r["rule_id"] for r in result["adopted_rules"]}
            assert uses.issubset(allowed)
            lines.extend([f"### {label} · {gid}　{group['summary']}","",
                          "检索到 "+"、".join(f"[{k} {lookup[k]['label']}](scenarios/{lookup[k]['file']})" for k in selected),
                          "","模型归因　"+("、".join(sorted(uses)) or "无"),""])
            for shot in result["shots"]:
                i=len(table)+1
                table.append(dict(seq=i,source_scene=label,group=gid,**shot))
                lines.extend([f"**{i:03d}　{shot['shot_size']} · {shot['camera_angle']} · {shot['camera_movement']}**　{shot['visual']}",""])
                spoken=shot["dialogue_zh"] or shot["dialogue"]
                if spoken:lines.extend([f"声音　{shot['character']}　{spoken}",""])
    save(root/"fishing.json",table)
    (root/"钓一条就走.md").write_text("\n".join(lines),encoding="utf8")
    with (root/"钓一条就走.csv").open("w",newline="",encoding="utf-8-sig") as f:
        out=csv.DictWriter(f,fieldnames=list(table[0]),lineterminator="\n")
        out.writeheader()
        out.writerows(table)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stage",choices=["all","cluster","fish","merge"],default="all")
    p.add_argument("--rounds",nargs="+",type=int,default=[5,10])
    args=p.parse_args()
    corpus=load(INPUT/"corpus.json")
    if args.stage in ("all","cluster"):
        assert rt.file_sha(EMBED8)==DIGEST
        for n in args.rounds:
            cluster(corpus,n)
    if args.stage in ("all","fish"):
        inference.ModelAPI=Local
        with service() as cfg:
            for n in args.rounds:
                for s in range(1,6):fish(cfg,n,s)
    if args.stage in ("all","fish","merge"):
        for n in args.rounds:merge(n)
    log("finished",args.stage)
