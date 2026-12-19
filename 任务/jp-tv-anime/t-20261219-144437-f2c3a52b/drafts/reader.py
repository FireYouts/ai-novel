"""Assemble an offline director's index. No services and no source-text uploads."""
from build import T,P,ROUND,LIB,OUT,get,read,md,DIMS
import json
R=get(LIB/'rules.json')
E=get(OUT/'evidence.json')
S=get(LIB/'scenarios/scenarios.json')
J=get(OUT/'rounds.json')
G=get(T/'drafts/sage/decisions.json')['groups']
for j in J:
    reviews={r[0]:r[1:] for r in md(ROUND/f"r{j['cycle']:02}/review.md",'BW014|HT020|MC016')}
    j['review']=reviews[j['episode']]
V={x['id']:g['label'] for g in S for x in g['rules']}
for r in R:r['pack']=V.get(r['id'],'去重前原条目')
payload=json.dumps([R,E,J,DIMS,G,[g['label'] for g in S]],ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
page=read(T/'drafts/reader.html').replace('/*CONTENT*/[]',payload)
(OUT/'导演规则.html').write_text(page,encoding='utf8')
