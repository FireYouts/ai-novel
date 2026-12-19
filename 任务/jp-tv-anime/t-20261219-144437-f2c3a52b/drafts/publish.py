"""Add source pointers to the Markdown projections. Keep the SAGE JSON unchanged."""
from build import LIB,P,get
d=LIB/'scenarios'
packs=get(d/'scenarios.json')
index=['# 导演情景包','', '[离线检索和三集对照](../../导演规则.html) · [数据范围](../../导演试验.md) · [片源和许可](../../../brief.md)',
       '', '只有标为三集试拆的条目经过十轮，其余可供比较与试拆。分组依据语义相似性，边界优先于分组。','',
       '|目录|条数|优先查什么|','|---|---:|---|']
for s in packs:
    title=f"{s['scenario_id']:02}　{s['label']}"
    index.append(f"|[{title}]({s['file']})|{s['rule_count']}|{s['description']}|")
    lines=['# '+title,'','[情景包目录](scenario_index.md)　·　[证据检索](../../导演规则.html)','',s['description'],'']
    for r in s['rules']:
        path=f"../../../../{P.name}/inputs/prose/{r['episode']}"
        stage='三集试拆' if r['cycles'] else '初提复核，待试拆'
        lines.extend([f"## {r['id']} · {r['dimension_name']} · {stage}",'',
            f"**{r['condition']}**",'',r['practice'],'',f"**边界**　{r['exclude']}",'',
            f"[剧本第 {r['script']} 行]({path}/script.md) · [导演镜 {r['director']}]({path}/reference.csv)",'',
            '> '+r['evidence'],''])
    (d/s['file']).write_text('\n'.join(lines),encoding='utf8')
(d/'scenario_index.md').write_text('\n'.join(index)+'\n',encoding='utf8')
