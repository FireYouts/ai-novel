"""Targeted evidence audit, independent of the native training and its scoring."""
import csv
import io
import itertools
import json
import re
from local_api import (Local,CACHE,INPUT,OUT,RESULT,rt,load,save,read,evolution,arr,obj,S,I,RULE,RULE_NOTE)


class Evidence(Local):
    def chat(self,model,prompt,*,max_tokens,**kwargs):
        a,b=self.span
        spec=obj(mapping=arr(obj(group_id=I,script_summary=S,shot_start={"enum":[a]},
                      shot_end={"enum":[b]},evidence=S),1,1),rules=arr(RULE,1,3))
        note=RULE_NOTE+f"本次只核对整集中的一段。导演只给了第{a}至{b}镜。请以这一段作为一组归纳。"
        answer=self.request("span",prompt,spec,note,max_tokens,self.rules)
        return json.dumps(answer,ensure_ascii=False)


def spans(ids):
    for _,section in itertools.groupby(enumerate(sorted(ids)),key=lambda pair:pair[1]-pair[0]):
        items=[i for _,i in section]
        yield items[0],items[-1]


def audit():
    summary=[]
    for episode in load(INPUT/"corpus.json"):
        ep=episode["id"]
        data=load(OUT/"initial"/f"{ep}.json")
        ranges={j for m in data["mapping"] for j in range(m["shot_start"],m["shot_end"]+1)}
        expected=set(range(1,episode["records"]+1))
        covered=expected&ranges
        missing=expected-covered
        record=dict(ep=ep,initial_rules=len(data["rules"]),director_rows=len(expected),
                    in_ranges=len(covered),outside=sorted(ranges-expected),missing=sorted(missing),followup=[])
        d=INPUT/"prose"/ep
        board=list(csv.reader(io.StringIO(read(d/"reference.csv"))))
        for a,b in spans(missing):
            name=f"{ep}_{a:02d}-{b:02d}"
            path=OUT/"supplement"/(name+".json")
            if not path.is_file():
                config=load(CACHE/"server.json")
                assert re.fullmatch(r"http://127\.0\.0\.1:\d+",config["base"])
                transport=Evidence(dict(ep=name,stage="audit",cache=CACHE/"audit"/name,base_url=config["base"]+"/v1"))
                transport.span=a,b
                buffer=io.StringIO()
                csv.writer(buffer,lineterminator="\n").writerows([board[0],*board[a:b+1]])
                result=evolution.extract_initial_rules(transport,rt.CHAT.stem,name,read(d/"script.md"),
                                                       buffer.getvalue(),3000)
                save(path,result)
            entry=load(path)["mapping"][0]
            assert (entry["shot_start"],entry["shot_end"])==(a,b)
            record["followup"].append(name)
            covered.update(range(a,b+1))
        assert expected==covered
        summary.append(record)
    save(RESULT/"mapping-audit.json",summary)
    print("pairs",len(summary),"record union",sum(r["director_rows"] for r in summary),
          "unmapped before follow-up",sum(len(r["missing"]) for r in summary),
          "additional ranges",sum(len(r["followup"]) for r in summary))


if __name__=="__main__": audit()
