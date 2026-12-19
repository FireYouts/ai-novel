"""Build a compact review from verified episode logs, without calling the models."""
from statistics import mean,median
import csv
from verify import OUT, RESULT, INPUT, DIMS, get

with (RESULT/"演化明细.csv").open(encoding="utf-8-sig",newline="") as f:
    runs=list(csv.DictReader(f))
assert len(runs)==680
episodes=get(INPUT/"corpus.json")
titles={"BW":"Beyond the Wall","HT":"His Toyboy","MC":"My Cure"}

def entries(n,prefix=""):
    return {r["ep"]:r for r in runs if int(r["cycle"])==n and r["ep"].startswith(prefix)}

def grade(group,dim="score"):
    return mean(float(row[dim]) for row in group.values())

def total(group,field):
    return sum(int(row[field] or 0) for row in group.values())

def table(row):
    return "| "+" | ".join(map(str,row))+" |"

def compared(curr,prev):
    values=[round(float(curr[k]["score"])-float(v["score"]),2) for k,v in prev.items()]
    return " / ".join(str(sum(1 for x in values if test(x))) for test in (lambda x:x>0,lambda x:x==0,lambda x:x<0))

lines=["# 68 集规则演化记录","",
       "[原剧本与导演分镜](68集剧本与导演分镜.html) · [每集每轮记录](演化明细.csv) · [任务说明](../brief.md)","",
       "每集每轮重新生成一份分镜，与这一集的导演稿对照。同一台本机模型既生成又评分。总体分是五维的算术平均，各集等权。升平降按每集相对自身首轮统计。分数衡量该模型判断的文字接近度，不能说明成片自然、可拍或便宜。","",
       "## 同一批剧本的十轮表现","",table(["轮","规则","组内采纳¹","修改","退出","新增","镜数","均分",*DIMS]),
       table(["---"]*13)]
for n in range(1,11):
    group=entries(n)
    assert len(group)==68
    lines.append(table([n,total(group,"rules"),total(group,"adopted"),
        *([total(group,k) for k in ("revised","retired","added")] if n!=10 else ["—"]*3),total(group,"shots"),
        *[f"{grade(group,k):.2f}" for k in ["score",*DIMS]]]))
lines+=["","¹ 采纳为模型自报的规则 ID，每集内去重。修改、退出、新增指进入下一轮之前的变动。最后一轮只评分。","",
        "## 各剧对比","",table(["剧名","集数","导演记录","首轮","第 5 轮","第 10 轮","第 5 轮升 / 平 / 降","第 10 轮升 / 平 / 降"]),table(["---"]*8)]
for prefix,title in [*titles.items(),("","合计")]:
    a,b,c=[entries(i,prefix) for i in (1,5,10)]
    lines.append(table([title,len(a),sum(ep["records"] for ep in episodes if ep["id"].startswith(prefix)),
        *[f"{grade(j):.2f}" for j in (a,b,c)],compared(b,a),compared(c,a)]))
d=OUT/"evolution/BW001/round-01"
rid="BW001_1.1"
practice=lambda name:next(r["practice"] for r in get(d/name) if r["id"]==rid)
assert rid in get(d/"audit.json")["revised"]
lines+=["","## 一条规则如何被改写","",
        "以 [BW001 第 4 镜](../inputs/prose/BW001/reference.csv)为例。人物看到自己爬得更快，随即听见动静，笑容凝住。[首轮生成](../drafts/evolution/BW001/round-01/storyboard.csv)在第 3 镜给出微笑，第 4 镜直接让士兵喊话，没留出从得意到警觉的表情变化。","",
        "- [首轮规则](../drafts/evolution/BW001/round-01/rules.json)　"+practice("rules.json"),
        "- [第二轮规则](../drafts/evolution/BW001/round-01/next_rules.json)　"+practice("next_rules.json"),"",
        "[评分](../drafts/evolution/BW001/round-01/score.json)对应这一组的分镜节奏，[改写记录](../drafts/evolution/BW001/round-01/audit.json)表明这轮 5 条只改动 1 条。真正有用的提示是给表情转折留出时间。机械地停一秒或推镜没有依据。但[第二轮第 3–4 镜](../drafts/evolution/BW001/round-02/storyboard.csv)仍从微笑直接切到士兵喊话。模型换了景别和机位，依然漏掉听见动静后笑意消失的表演。","",
        "## 逐集追溯","",table(["集","原稿","导演稿","首轮","第 5 轮","第 10 轮","模型诊断"]),table(["---"]*7)]
for row in episodes:
    ep=row["id"]
    src=f"../inputs/prose/{ep}"
    path=f"../drafts/evolution/{ep}"
    lines.append(table([ep,f"[剧本]({src}/script.md)",f"[分镜]({src}/reference.csv)",
         *[f"[{entries(n)[ep]['score']}]({path}/round-{n:02d}/storyboard.csv)" for n in [1,5,10]],
         f"[第 10 轮评分]({path}/round-10/score.json)"]))
(RESULT/"演化概览.md").write_text("\n".join(lines)+"\n",encoding="utf8")
print("\n".join(lines[9:29]))
print({k:sum(int(r[k] or 0) for r in runs) for k in ["revised","retired","added","shots"]})
