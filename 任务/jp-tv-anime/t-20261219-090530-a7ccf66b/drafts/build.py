"""Build a self-contained local review page from curated notes and timestamps, without embedding either film."""
import sys
import re
import json
from audit import BASE, PROSE, TITLE
from curate import CARDS, build
root=BASE/'results'
episodes=json.loads((BASE/'inputs/PROSE-68.json').read_text(encoding='utf8'))
studies=json.loads((root/'scenarios.json').read_text(encoding='utf8'))
assert studies==build() and len(studies)==8 and len(episodes)==68
assert sum(e['rows'] for e in episodes)==2241
assert sum(len(e['hits']) for e in episodes)==334
assert sum(e['fixed'] for e in episodes)==848
prev=BASE.parent/'t-20261219-075754-dfa658f1/results'
archive=json.loads(re.search(r'(?m)^const archive=(.+);$',(prev/'导演拉片室.html').read_text('utf-8-sig'))[1])
assert [len(t) for t in archive]==[78,146]
def link(e,board,first=None,last=None):
    f='EP%03d'%e['ep']
    url=f"https://github.com/creDreams/PROSE/blob/{PROSE}/data/{e['name']}/"
    url+=f'storyboards-director/{f}_storyboard.csv' if board else f'episodes/{f}_script.md'
    if first:
        if board:first,last=e['range'][first-1][0],e['range'][last-1][1]
        else:assert e['begin']<=first<=last<=e['lines']
        url+=f'?plain=1#L{first}-L{last}'
    return url

for pack,card in zip(studies,CARDS,strict=True):
    label,desc,clip,start,end,method,topic,pairs,thought,basis,route=card
    timeline=archive["AB".index(clip)]
    fps=24 if clip=='A' else 30
    pack.update(clip=clip,ref=f'{clip}{start:03d}–{clip}{end:03d}' if start!=end else f'{clip}{start:03d}',
                span=[timeline[start-1][0],timeline[end-1][1]],fps=fps,method=method,topic=topic,
                practice=basis,route=route,evidence=[])
    for k,ep,s,t,i,j,source,choice in pairs:
        e=next(r for r in episodes if r['name']==TITLE[k] and r['ep']==ep)
        assert 1<=i<=j<=e['rows']
        pack['evidence'].append(dict(show=e['name'].replace('-',' ').title()+f' · EP{ep:03d}',
                 text=source,choice=choice,script=link(e,False,s,t),board=link(e,True,i,j),
                 location=f'L{s}–{t}',rows=f'记录 {i}–{j}'))
for e in episodes:
    e.update(script=link(e,False),board=link(e,True))
    del e['range'],e['sha256']
def inline(item):
    return json.dumps(item,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
page=(BASE/'drafts/review.html').read_text(encoding='utf8').replace('/*PACKS*/',inline(studies)).replace('/*ROWS*/',inline(episodes))
assert '/*PACKS*/' not in page and '/*ROWS*/' not in page
target=root/'导演研究台.html'
if '--write' in sys.argv:target.write_text(page,encoding='utf8')
else:assert target.read_text('utf8')==page
print('Verified',len(studies),'packs,',sum(len(s['rules']) for s in studies),'rules,',sum(len(s['evidence']) for s in studies),'pair annotations. Page',len(page),'characters.')
