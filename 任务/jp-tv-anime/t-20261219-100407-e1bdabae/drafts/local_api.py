"""Structured local transport for the pinned SAGE functions. No edits to upstream."""
from __future__ import annotations

import ast
import csv
import io
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request

TASK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TASK.parents[2]))
from tools import tv_anime_sage_runtime as rt
rt.LLAMA = rt.RT / "llama-cuda-12977/llama-server.exe"

os.environ.update(NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost",
                  NUMBA_NUM_THREADS="2", OMP_NUM_THREADS="2", NUMBA_CACHE_DIR=str(rt.RT/"nc"))
for project, pin in rt.PINS.items():
    if "creDreams" in project:
        rt.checkout(project, pin)
sys.path.insert(0, str(rt.RT/"SAGE/src"))
import httpx
import yaml
from sage_pipeline import evolution, inference, api
from sage_pipeline.config import PipelineConfig

CACHE = rt.RT / TASK.name
CACHE.mkdir(exist_ok=True)
LOG = CACHE / "progress.log"
OUT = TASK / "drafts"
INPUT = TASK / "inputs"
RESULT = TASK / "results"
SLOTS = int(os.getenv("SAGE_PARALLEL", "8"))
limit = threading.BoundedSemaphore(SLOTS)
lock = threading.Lock()
DIMS = ["分镜节奏", "画面描述", "景别", "拍摄角度", "运镜"]
DIRECTION = "你是专业分镜研究员。只输出紧凑、简明的中文 JSON，不重复，不编剧情。"
RULE_NOTE = ("五维编号为1分镜节奏、2画面描述、3景别、4拍摄角度、5运镜。id 必须互异。"
             "一条规则仅解决一类具体情景。适用条件、可执行做法、例子各用一个短句，不出现角色专名。")
S = {"type":"string","minLength":1}
Z = {"type":"string"}
I = {"type":"integer","minimum":1}


def obj(**kw):
    return dict(type="object",properties=kw,required=list(kw),additionalProperties=False)


def arr(item, minimum=1, maximum=None):
    a = dict(type="array", items=item, minItems=minimum)
    if maximum:
        a["maxItems"]=maximum
    return a


def read(p):
    return p.read_text(encoding="utf-8-sig")


def load(p):
    return json.loads(read(p))


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def save(p, data):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name(p.name+f".{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    os.replace(tmp,p)


def log(*parts):
    line=time.strftime("%m-%d %H:%M:%S")+" "+" ".join(map(str,parts))
    with lock:
        with LOG.open("a",encoding="utf-8") as fp:
            fp.write(line+"\n")
        print(line,flush=True)


@contextmanager
def service():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    command=[str(rt.LLAMA),"-m",str(rt.CHAT),"--alias",rt.CHAT.stem,"--offline","--no-mmproj",
             "--host","127.0.0.1","--port",str(port),"-ngl","99","--reasoning","off",
             "--parallel",str(SLOTS),"-c",os.getenv("SAGE_POOL","65536"),"--kv-unified",
             "-fa","on","-ctk","q8_0","-ctv","q8_0","--cache-ram","1024","--no-context-shift",
             "--cont-batching","-b","2048","-ub","512","--seed","42"]
    with (CACHE/"server.log").open("ab") as stdout:
        p=subprocess.Popen(command,stdout=stdout,stderr=subprocess.STDOUT,cwd=rt.RT,
                           creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            for _ in range(180):
                if p.poll() is not None:
                    raise RuntimeError("llama-server failed, see server.log")
                try:
                    with urllib.request.urlopen(base+"/health",timeout=1) as res:
                        if res.status==200:break
                except OSError:
                    pass
                time.sleep(.5)
            else:raise RuntimeError("model startup timeout")
            cfgpath=rt.RT/"SAGE/configs/example.yaml"
            values=yaml.safe_load(read(cfgpath))
            values["models"]=dict(generation=rt.CHAT.stem,scorer=rt.CHAT.stem,embedding=rt.EMBED.stem)
            values["api"]=dict(base_url=base+"/v1",api_key_env=None,timeout_seconds=1200,retries=1)
            save(CACHE/"server.json",dict(pid=p.pid,runner=os.getpid(),base=base,command=command))
            log("ready",p.pid,base)
            yield PipelineConfig(cfgpath,values)
        finally:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=6)
                except subprocess.TimeoutExpired:p.kill();p.wait()


RULE=obj(id=S,dimension={"type":"integer","minimum":1,"maximum":5},
         dimension_name={"enum":DIMS},condition=S,practice=S,example=Z)
INITIAL=obj(mapping=arr(obj(group_id=I,script_summary=S,shot_start=I,shot_end=I,evidence=S),2,20),
            rules=arr(RULE,5,24))
UPDATE=obj(diagnosis=S,rules=arr(RULE))
SHOT=obj(scene=S,visual=S,shot_size=S,camera_angle=S,camera_movement=S,character=Z,dialogue=Z,dialogue_zh=Z)
GROUPS=obj(groups=arr(obj(group_id=I,scene=S,summary=S,split_reason=S,script_content=S)))
NUM=dict(type="integer",minimum=0,maximum=100)
SCORE=obj(dimension_scores=obj(**{d:NUM for d in DIMS}),overall_score=NUM,
          review=arr(obj(dimension={"enum":DIMS},issue=S,shot_ids=arr(I),evidence=S)))
LABEL=obj(label=S,description=S)


class Local(api.ModelAPI):
    """One transport for an episode. Keep raw model responses and identifiers."""
    def __init__(self, config):
        super().__init__(config)
        self.ep=config["ep"]
        self.round=0
        self.stage=config["stage"]
        self.pool=config["cache"]
        self.url=config["base_url"]+"/chat/completions"

    def request(self,kind,prompt,schema,note,ceiling,check=None,*,key=""):
        prefix=self.pool / (f"r{self.round:02d}" if self.round else "base")
        if self.stage=="test" and kind=="groups":
            prefix=CACHE/"fishing/shared"/self.ep
        path=prefix / (kind+key+".json")
        fingerprint=sha(json.dumps([rt.CHAT.name,prompt,note,schema],ensure_ascii=False))
        if path.is_file():
            saved=load(path)
            if saved["input"]==fingerprint:
                return saved["output"]
        last=None
        for retry in range(5):
            system=DIRECTION+note
            if retry:
                system+="\n避免重复和缺项，逐个核对。"
            body=dict(model=rt.CHAT.stem,temperature=0.2,seed=42+retry,max_tokens=ceiling,
                      messages=[dict(role="system",content=system),dict(role="user",content=prompt)],
                      json_schema=schema)
            if kind in {"shots","groups","score","revision"}:
                body["repeat_penalty"]=1.04
            raw=""
            try:
                with limit:
                    res=httpx.post(self.url,json=body,timeout=1400,trust_env=False)
                    if res.is_error:raise ValueError(str(res.status_code)+" "+res.text[:300])
                    response=res.json()
                raw=response["choices"][0]["message"]["content"]
                value=json.loads(raw)
                if check:check(value)
                save(path,dict(input=fingerprint,attempt=retry+1,usage=response.get("usage"),
                               raw=raw,output=value))
                log(self.ep,self.round,kind+key,response["usage"]["completion_tokens"])
                return value
            except Exception as exc:
                last=exc
                log("retry",self.ep,self.round,kind+key,retry,type(exc).__name__,str(exc)[:150])
                save(prefix/f"{kind}{key}.retry{retry}.json",dict(error=str(exc)[:300],raw=raw))
                time.sleep(2)
        raise RuntimeError(f"{self.ep} {kind} {key} failed: {last}")

    def rules(self,value):
        for idx,rule in enumerate(value["rules"],1):
            dim=DIMS.index(rule["dimension_name"])+1
            rule.update(dimension=dim,id=f"{self.ep}_{dim}.{idx}")
        if not value["rules"]:raise ValueError("no rules")

    def chat(self,model,prompt,*,max_tokens,**kw):
        if prompt.startswith("你负责 SAGE"):
            result=self.request("initial",prompt,INITIAL,RULE_NOTE+
                "按戏剧节拍从镜1连续覆盖到最后一镜。合并同一节拍的镜头。每个有依据的维度提炼一至三条，覆盖全片。例子用匿名人物。",max_tokens,self.rules)
        else:
            result=self.other(prompt,max_tokens)
        return json.dumps(result,ensure_ascii=False)


def cfg_for(config,ep,stage,cache):
    values=dict(config.values,api=dict(config.api,ep=ep,stage=stage,cache=cache))
    return PipelineConfig(config.path,values)


def between(prompt,start,end):
    return prompt.split(start+"\n",1)[1].rsplit("\n\n"+end,1)[0]


def parsed(prompt,start,end):
    return ast.literal_eval(between(prompt,start,end))


def grouping(self,prompt,ceiling):
    # SAGE groups depend only on the screenplay. Carry exactly the same beat boundaries
    # into each round, leaving the original dialogue and action lines intact.
    import difflib
    self.round+=1
    source=between(prompt,"剧本：","只返回 JSON")
    note="按完整节拍分组，通常每场含若干组。script_content 必须逐字复制对应的连续剧本原文，包含全部对白与动作，不能写成摘要。"
    def display(s):
        if self.ep!="MC025":return s
        # The model closed JSON strings mid-dialogue at escaped HTML quote entities.
        # Normalize them only for boundary prediction. All slices come from the original.
        import html
        return html.unescape(s.replace(chr(92),"")).replace(chr(34),"”")
    if self.ep=="MC025":
        prompt=prompt.replace(source,display(source))
        note+="全剧四场，25-1 客房、25-2 书房、25-3 花园、25-4 走廊。照抄原剧本英文，完整保留每句台词。"
    def restore(value):
        groups=value["groups"]
        def compact(s):
            return re.sub(r"[\W_]+","",display(s)).lower()
        original=compact(source)
        chunks=[compact(g["script_content"]) for g in groups]
        written="".join(chunks)
        match=difflib.SequenceMatcher(None,written,original,autojunk=False)
        value["copy_ratio"]=round(match.ratio(),5)
        if len(groups)>1 and value["copy_ratio"]<0.75:
            raise ValueError(f"original coverage {value['copy_ratio']}")
        anchor={i+k:j+k for i,j,n in match.get_matching_blocks() for k in range(n)}
        offsets=[(len(compact(source[:m.start()])),m.start()) for m in re.finditer(r"(?m)^[^\n]*\S",source)]
        cuts=[0]
        idx=0
        for chunk in chunks[:-1]:
            idx+=len(chunk)
            nearest=min(anchor,key=lambda x:abs(x-idx))
            boundary=anchor[nearest]+idx-nearest
            cut=min(offsets,key=lambda pair:abs(pair[0]-boundary))[1]
            if cut<=cuts[-1] or cut>=len(source):raise ValueError("bad boundary")
            cuts.append(cut)
        cuts.append(len(source))
        for no,g in enumerate(groups):
            g.update(group_id=no+1,script_content=source[cuts[no]:cuts[no+1]])
        if self.stage=="test" and any(not g["script_content"].strip() for g in groups):
            raise ValueError("whitespace-only beat")
        assert "".join(g["script_content"] for g in groups)==source
    if self.round==1:
        self.grouping=self.request("groups",prompt,GROUPS,note,ceiling,restore)
    return self.grouping

def make_shots(self,prompt,ceiling):
    trial="相关情景规则包：" in prompt
    if trial:
        group=parsed(prompt,"当前叙事组：","相关情景规则包：")
        packages=parsed(prompt,"相关情景规则包：","导演词汇参考")
        rules=[r for p in packages for r in p["rules"]]
    else:
        group=parsed(prompt,"叙事组：","导演词汇参考")
        rules=parsed(prompt,"当前集规则：","只返回 JSON")
    ids=[r["id"] for r in rules]
    spec=obj(shots=arr(SHOT,1,48),adopted_rules=arr(obj(rule_id={"enum":ids},reason=S),0,min(12,len(ids))))
    note="按原文先后拍全这一组的动作、对白和听者反应。只选直接影响了构图、切点、内容或运镜的规则。简述关联。"
    def check(v):
        if not v["shots"]:raise ValueError("empty group")
        seen=set()
        distinct=[]
        for rule in v["adopted_rules"]:
            if rule["rule_id"] not in seen:
                seen.add(rule["rule_id"])
                distinct.append(rule)
        v["adopted_rules"]=distinct
    return self.request("shots",prompt,spec,note,ceiling,check,key=f"-{group['group_id']:02d}")


def scoring(self,prompt,ceiling):
    def check(v):
        scores=v["dimension_scores"]
        v["overall_score"]=round(sum(scores[d] for d in DIMS)/5,2)
    table=between(prompt,"AI 分镜：","导演分镜：")
    n=len(list(csv.reader(io.StringIO(table))))-1
    spec=obj(dimension_scores=SCORE["properties"]["dimension_scores"],overall_score=NUM,
             review=arr(obj(dimension={"enum":DIMS},issue=S,shot_ids=arr({"enum":list(range(1,n+1))},1,4),evidence=S),1,6))
    return self.request("score",prompt,spec,"仅列有具体镜头证据的偏差，每维优先举一例。",ceiling,check)


def revision(self,prompt,ceiling):
    rules=parsed(prompt,"当前规则：","本轮逐组归因：")
    groups=parsed(prompt,"本轮逐组归因：","评分与反馈：")
    score=parsed(prompt,"评分与反馈：","只返回 JSON")
    used={a["rule_id"] for g in groups for a in g["adopted_rules"]}
    # Paper §3.3. Preserve all model proposals separately. Retirements and
    # new coverage are distinct from modifications to an existing rule.
    cap=len(rules)*3//10
    keep={r["id"]:r for r in rules if r["id"] in used}
    faults=set()
    gaps=set()
    for item in score["review"]:
        d=item["dimension"]
        for group in groups:
            if not any(group["shot_start"]<=i<=group["shot_end"] for i in item["shot_ids"]):continue
            credit={a["rule_id"] for a in group["adopted_rules"]
                    if keep[a["rule_id"]]["dimension_name"]==d}
            if credit:faults.update(credit)
            else:gaps.add(d)
    def apply(v):
        updated=dict(keep)
        added=set()
        changes=set()
        for rule in v["rules"]:
            d=rule["dimension_name"]
            k=rule["id"]
            if k in faults and k not in changes and len(changes)<cap and keep[k]["dimension_name"]==d:
                if any(rule[field]!=keep[k][field] for field in ["condition","practice"]):
                    updated[k]=dict(rule,dimension=DIMS.index(d)+1)
                    changes.add(k)
            elif k not in keep and d in gaps and d not in added:
                uid=f"{self.ep}_R{self.round+1:02d}_{DIMS.index(d)+1}"
                updated[uid]=dict(rule,dimension=DIMS.index(d)+1,id=uid)
                added.add(d)
        if not updated:raise ValueError("no attributable rule or grounded addition")
        v["rules"]=list(updated.values())
        v["audit"]=dict(cap=cap,retired=sorted(set(r["id"] for r in rules)-used),
                        adopted=sorted(used),faults=sorted(faults),gaps=sorted(gaps),
                        revised=sorted(changes),added=sorted(set(updated)-set(keep)))
    choices=sorted(faults)+["新增"]
    note=(RULE_NOTE+"使用差分输出。程序沿用已采纳而无需修改的条目，并清退未采纳项。"
          f"只给出改动建议与有证据的新规则。原规则至多改{cap}条，沿用原ID及维度，可修改{sorted(faults)}。"
          f"覆盖缺口{sorted(gaps)}可各添一条，id填新增。诊断写明反馈对应的规则。")
    spec=obj(diagnosis=S,rules=arr(obj(**dict(RULE["properties"],id={"enum":choices},
                   dimension_name={"enum":sorted(gaps) if not keep else DIMS})),0 if keep else 1,7))
    return self.request("revision",prompt,spec,note,ceiling,apply)


def route(self,prompt,ceiling):
    groups=parsed(prompt,"叙事组：","情景包索引：")
    packages=parsed(prompt,"情景包索引：","只返回 JSON")
    k=int(re.search(r"匹配的 (\d+) 个包",prompt)[1])
    allowed=[p["scenario_id"] for p in packages]
    spec=obj(routing=arr(obj(group_id=I,scenario_ids=arr(dict(enum=allowed),k,k),
                             reasons=arr(S,k,k)),len(groups),len(groups)))
    def fix(v):
        if sorted(x["group_id"] for x in v["routing"])!=sorted(x["group_id"] for x in groups):
            raise ValueError("routing IDs do not match")
        for row in v["routing"]:
            if len(set(row["scenario_ids"]))!=k:raise ValueError("non-unique routing")
    return self.request("route",prompt,spec,"依次逐组列出，按适用性排序，包号不重复。",ceiling,fix)


def other(self,prompt,ceiling):
    if prompt.startswith(("将剧本切分","将剧本按场景")):return grouping(self,prompt,ceiling)
    if prompt.startswith(("基于当前叙事组","只为当前")):return make_shots(self,prompt,ceiling)
    if prompt.startswith("按给定评分"):return scoring(self,prompt,ceiling)
    if prompt.startswith("根据自动评分"):return revision(self,prompt,ceiling)
    if prompt.startswith("对每个叙事组"):return route(self,prompt,ceiling)
    if prompt.startswith("阅读情景簇"):
        return self.request("label",prompt,LABEL,"标签限十二个汉字，不含人名。",ceiling,key="-"+sha(prompt)[:15])
    raise ValueError("unknown upstream template")
Local.other=other
