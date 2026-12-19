"""Assemble the comparison with verbatim fields next to separate editorial notes."""
import json
import re
from collections import Counter
from verify import get,read,TASK,INPUT,RESULT,OUT

base=get(INPUT/"fishing/baseline.json")
PAIR=("r05","r10")
names={"old":"原分镜 v004","r05":"SAGE 第 5 轮","r10":"SAGE 第 10 轮"}


def normal(text):
    return re.sub(r"[\s。，！？、…,.!?：:‘’“”\"'—\-]","",text)


def data():
    d={"names":names,"scenes":base["scenes"],"old":base["shots"],"sources":{},"rules":{},"summaries":{}}
    for sc in d["scenes"]:
        scid=sc["id"]
        d["sources"][scid]=read(INPUT/"fishing"/sc["file"])
        d["summaries"][scid]={"old":sc["camera_counts"]}
    for row in d["old"]:
        row["source_scene"]="SC"+row["source"][-2:]
        assert row["source_scene"] in d["sources"]
    for key in PAIR:
        d[key]=get(RESULT/key/"fishing.json")
        lookup={p["scenario_id"]:p for p in get(RESULT/key/"scenarios/scenarios.json")}
        d["rules"][key]={r["id"]:r for p in lookup.values() for r in p["rules"]}
        for sc in d["scenes"]:
            sid=sc["id"]
            root=RESULT/key/"fishing"/sid
            use={r["group_id"]:r["adopted_rules"] for r in get(root/"attribution.json")}
            route=get(root/"routing.json")["routing"]
            for item in (x for x in d[key] if x["source_scene"]==sid):
                group=item["group"]
                item["id"]=("A" if key=="r05" else "B")+f"{item['seq']:02d}"
                item["packages"]=[lookup[i]["label"] for i in route[str(group)]]
                item["adopted"]=use[group]
    return d


def dialogue(d,key):
    checks=[]
    for sc in d["scenes"]:
        exp=[x for x in base["speech"] if x["shot"] in sc["shot_ids"]]
        cand=[x for x in d[key] if x["source_scene"]==sc["id"]]
        for line in exp:
            target=normal(line["text"])
            exact=[];visual=[]
            for shot in cand:
                raw=shot["dialogue_zh"] or shot["dialogue"]
                speech=normal(re.sub(r"^(?:\[OS\]\s*)?(达妮卡|薇斯纳)(?:[（(][^）)]*[）)])?[：:]", "",raw.strip()))
                if speech==target:exact.append(shot)
                if target in normal(shot["visual"]):visual.append(shot)
            result=dict(id=line["id"],speaker=line["speaker"],text=line["text"],original=line["shot"],
                        same_text=[x["id"] for x in exact],
                        same_speaker=[x["id"] for x in exact if x["character"].strip()==line["speaker"]],
                        in_visual=[x["id"] for x in visual])
            checks.append(result)
    return checks


def details(d):
    for k in PAIR:
        rows=dialogue(d,k)
        print(k,len(d[k]),"single-line text",sum(bool(x["same_text"]) for x in rows),
              "same speaker",sum(bool(x["same_speaker"]) for x in rows))
        print("cameras",Counter(x["camera_movement"] for x in d[k]))
        print("gaps",[(x["id"],x["same_text"]) for x in rows if not x["same_speaker"]])
        for s in d["scenes"]:
            print(s["id"],len([x for x in d[k] if x["source_scene"]==s["id"]]))
        (RESULT/k/"台词核对.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


def write_page(d):
    notes=get(RESULT/"复核.json")
    d["notes"]=notes
    for k in PAIR:
        ids=[x for v in notes["modes"][k].values() for x in v]
        assert sorted(ids)==list(range(1,len(d[k])+1))
        for row in d[k]:
            choices=[mode for mode,ids in notes["modes"][k].items() if row["seq"] in ids]
            assert len(choices)==1,(k,row["seq"])
            row["camera_mode"]=choices[0]
        for sc in d["scenes"]:
            sid=sc["id"]
            d["summaries"][sid][k]=Counter(x["camera_mode"] for x in d[k] if x["source_scene"]==sid)
    (RESULT/"钓一条就走分镜对照.html").write_text(read(OUT/"viewer.html").replace("EMBEDDED_DATA",
        json.dumps(d,ensure_ascii=False).replace("<",r"\u003c")),encoding="utf8")


if __name__=="__main__":
    payload=data()
    details(payload)
    if (RESULT/"复核.json").is_file():write_page(payload)
