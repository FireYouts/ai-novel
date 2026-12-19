"""A human-readable view of the native packages and their actual retrieval in the trial."""
from collections import Counter
from verify import get, RESULT

def row(*items):
    return "| "+" | ".join(str(x).replace("|","／").replace("\n"," ") for x in items)+" |"

lines=["# 情景知识包与《钓一条就走》检索记录","",
       "[三栏分镜对照](钓一条就走分镜对照.html) · [演化概览](演化概览.md) · [试验结论](试验结论.md)","",
       "以下是本地运行 SAGE 得到的候选规则。情景名称和使用理由均由模型撰写。点击包名读完整做法。第 5 轮和第 10 轮单独建库，编号独立。","",
       "一个叙事组一次选三个包。入选次数以组为单位。采纳次数按该包有多少条规则被生成模型归因来计，同一条在多个组能重复计数。归因只能表明模型声称采用，需与具体画面核对。",""]
for n in (5,10):
    key=f"r{n:02d}"
    root=RESULT/key
    packages=get(root/"scenarios/scenarios.json")
    detail=get(root/"cluster_summary.json")
    raw=get(root/"run_manifest.json")
    rules={r["id"]:x["scenario_id"] for x in packages for r in x["rules"]}
    ids={x["scenario_id"]:x for x in packages}
    picked,used,adopted=Counter(),Counter(),Counter()
    routes=[]
    for i in range(1,6):
        d=root/"fishing"/f"SC{i:02d}"
        groups=get(d/"groups.json")
        routing=get(d/"routing.json")["routing"]
        attr=get(d/"attribution.json")
        for g,a in zip(groups,attr,strict=True):
            k=g["group_id"]
            choices=routing[str(k)]
            picked.update(choices)
            credit=[r["rule_id"] for r in a["adopted_rules"]]
            used.update(rules[r] for r in credit)
            adopted.update(credit)
            routes.append(row(f"[{i} · {k}]({key}/fishing/SC{i:02d}/routing-reasons.json)",
                          " → ".join(map(str,choices)),len(credit),g["summary"]))
    sizes=[len(x["rules"]) for x in packages]
    print(key,detail["rule_count"],len(packages),min(sizes),max(sizes),len(routes),len(picked),len(used),len(adopted),sum(adopted.values()))
    lines += [f"## 第 {n} 轮","",f"[结构化知识包]({key}/scenarios/scenarios.json) · [聚类参数与指标]({key}/cluster_summary.json) · [对应分镜]({key}/钓一条就走.md)","",
              f"共 {len(rules)} 条，分为 {len(packages)} 包，每包 {min(sizes)}–{max(sizes)} 条。测试 {len(routes)} 组，检索到 {len(picked)} 包，其中 {len(used)} 包有采纳记录。共归因 {sum(adopted.values())} 次，涉及 {len(adopted)} 条不同规则。","",
              row("包号","名称","规则数","入选次数","采纳次数","适用场合"),row(*(["---"]*6))]
    for x in packages:
        k=x["scenario_id"]
        lines.append(row(k,f"[{x['label']}]({key}/scenarios/{x['file']})",len(x["rules"]),picked[k],used[k],x["description"]))
    lines+=["","### 逐组检索","","点组号可读选择理由。剧情摘要沿用模型输出，按原文核对见[五场工作稿](../inputs/fishing/剧本.md)。","",
            row("场 · 组","包号顺序","归因条数","模型摘要"),row(*(["---"]*4)),*routes,""]
(RESULT/"情景知识包.md").write_text("\n".join(lines)+"\n",encoding="utf8")
