"""Verify without GPU, local account or external model installations."""
from pathlib import Path
import argparse
import json
import collections
import csv
import io
import hashlib
from statistics import mean,median

TASK=Path(__file__).resolve().parents[1]
OUT=TASK/"drafts"
INPUT=TASK/"inputs"
RESULT=TASK/"results"
DIMS=["分镜节奏","画面描述","景别","拍摄角度","运镜"]


def read(p):
    return p.read_text(encoding="utf-8-sig")


def get(p):
    return json.loads(read(p))


def sha(p):
    return hashlib.sha256(read(p).encode("utf-8")).hexdigest()


def check_full(d,screenplay,packages=None):
    groups=get(d/"groups.json")
    attr=get(d/"attribution.json")
    assert all(g["script_content"].strip() for g in groups)
    assert "".join(g["script_content"] for g in groups)==read(screenplay),d
    shots=list(csv.DictReader(io.StringIO(read(d/"storyboard.csv"))))
    assert list(range(1,len(shots)+1))==[int(s["分镜号"]) for s in shots]
    if packages is None:
        rules=get(d/"rules.json")
        ids={r["id"] for r in rules}
        assert len(ids)==len(rules)>0
        assert all(DIMS[r["dimension"]-1]==r["dimension_name"] and r["condition"] and r["practice"] for r in rules)
    else:
        routing=get(d/"routing.json")["routing"]
        assert set(routing)=={str(g["group_id"]) for g in groups}
    cursor=1
    adopted=set()
    for g,a in zip(groups,attr,strict=True):
        assert g["group_id"]==a["group_id"] and a["shots"]
        assert a["shot_start"]==cursor and a["shot_end"]==cursor+len(a["shots"])-1
        assert [s["shot_id"] for s in a["shots"]]==list(range(cursor,a["shot_end"]+1))
        if packages is not None:
            picked=routing[str(g["group_id"])]
            assert len(set(picked))==len(picked)==3
            ids={r["id"] for sid in picked for r in packages[sid]["rules"]}
        used={r["rule_id"] for r in a["adopted_rules"]}
        assert used<=ids,d
        adopted|=used
        cursor+=len(a["shots"])
    assert cursor==len(shots)+1
    return len(groups),len(shots),adopted


def verify_input(rows):
    assert len(rows)==68 and len({r["id"] for r in rows})==68
    assert sum(r["raw_rows"] for r in rows)==2245
    assert sum(r["records"] for r in rows)==2241
    for r in rows:
        root=INPUT/"prose"/r["id"]
        assert sha(root/"script.md")==r["screenplay"] and sha(root/"reference.csv")==r["director"]
        data=get(OUT/"initial"/(r["id"]+".json"))
        assert data["rules"] and data["mapping"]
    assert read(INPUT/"fishing/剧本.md")=="".join(read(INPUT/f"fishing/SC{i:02d}.md") for i in range(1,6))
    audit=get(RESULT/"mapping-audit.json")
    assert len(audit)==68 and sum(x["in_ranges"] for x in audit)==2072
    for row in audit:
        supplement=set()
        for name in row["followup"]:
            for entry in get(OUT/"supplement"/(name+".json"))["mapping"]:
                supplement.update(range(entry["shot_start"],entry["shot_end"]+1))
        assert supplement==set(row["missing"])
    print("inputs",len(rows),"valid records",sum(r["records"] for r in rows),
          "rules",sum(x["initial_rules"] for x in audit),"supplemental spans",sum(len(x["followup"]) for x in audit))


def evolution(rows):
    history=[]
    for row in rows:
        ep=row["id"]
        home=OUT/"evolution"/ep
        assert get(home/"run_manifest.json")["rounds"]==10
        original=get(OUT/"initial"/(ep+".json"))
        assert get(home/"initial_mapping.json")==original["mapping"]
        for i in range(1,11):
            folder=home/f"round-{i:02d}"
            rules=get(folder/"rules.json")
            if i==1:assert rules==original["rules"]
            ng,ns,used=check_full(folder,INPUT/"prose"/ep/"script.md")
            score=get(folder/"score.json")
            dims=score["dimension_scores"]
            assert set(dims)==set(DIMS) and all(0<=x<=100 for x in dims.values()),folder
            assert abs(score["overall_score"]-mean(dims.values()))<1e-6
            assert all(1<=k<=ns for x in score["review"] for k in x["shot_ids"])
            line=dict(ep=ep,cycle=i,rules=len(rules),groups=ng,shots=ns,adopted=len(used),
                      score=score["overall_score"],**dims)
            if i<10:
                nxt=get(folder/"next_rules.json")
                assert nxt==get(home/f"round-{i+1:02d}/rules.json")
                assert get(folder/"diagnosis.json")["diagnosis"]
                audit=get(folder/"audit.json")
                before={x["id"]:x for x in rules}
                after={x["id"]:x for x in nxt}
                assert set(audit["adopted"])==used
                assert set(audit["retired"])==set(before)-used==set(before)-set(after)
                assert set(audit["added"])==set(after)-set(before)
                assert len(audit["revised"])<=len(before)*3//10
                assert set(audit["revised"])=={k for k in used if before[k]!=after[k]}
                assert set(audit["revised"])<=set(audit["faults"])<=used
                for k in ("revised","retired","added"):line[k]=len(audit[k])
            history.append(line)
    print("scored",len(history),"updates",sum("added" in x for x in history))
    return history


def packages(rows,n):
    d=RESULT/f"r{n:02d}"
    table=get(d/"scenarios/scenarios.json")
    entries=[r for pack in table for r in pack["rules"]]
    source={r["id"] for row in rows for r in get(OUT/"evolution"/row["id"]/f"round-{n:02d}"/"rules.json")}
    info=get(d/"cluster_summary.json")
    assert len(source)>=len(entries)==len(set(r["id"] for r in entries))==info["rule_count"]
    assert len(table)==info["cluster_count"]
    for r in entries:
        assert r["id"].removesuffix("_multi") in source
        if r["type"]=="multi":
            assert all(x["source_id"] in source for x in r["practices"])
    lookup={x["scenario_id"]:x for x in table}
    for x in table:assert (d/"scenarios"/x["file"]).exists()
    stats=[check_full(d/"fishing"/f"SC{s:02d}",INPUT/f"fishing/SC{s:02d}.md",lookup) for s in range(1,6)]
    assert sum(x[1] for x in stats)==len(get(d/"fishing.json"))
    for i in range(1,6):
        sub=f"fishing/SC{i:02d}"
        assert get(RESULT/"r05"/sub/"groups.json")==get(RESULT/"r10"/sub/"groups.json")
        routing=get(d/sub/"routing.json")["routing"]
        reasons=get(d/sub/"routing-reasons.json")["routing"]
        assert len(routing)==len(reasons)
        assert routing=={str(x["group_id"]):x["scenario_ids"] for x in reasons}
        assert all(len(x["reasons"])==3 for x in reasons)
    print("R",n,"raw",len(source),"consolidated",len(entries),"packages",len(table),
          "groups",sum(x[0] for x in stats),"shots",sum(x[1] for x in stats))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--to",choices=["inputs","training","all"],default="all")
    parser.add_argument("--export",action="store_true")
    args=parser.parse_args()
    rows=get(INPUT/"corpus.json")
    verify_input(rows)
    if args.to!="inputs":
        history=evolution(rows)
        if args.export:
            with (RESULT/"演化明细.csv").open("w",encoding="utf-8-sig",newline="") as stream:
                writer=csv.DictWriter(stream,fieldnames=list(history[0]),lineterminator="\n")
                writer.writeheader()
                writer.writerows(history)
    if args.to=="all":
        for n in (5,10):packages(rows,n)
