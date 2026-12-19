"""Run with py -3 -B. No model, GPU or network is needed for these checks."""
from build import *
from copy import deepcopy
import sys,subprocess
sys.path.insert(0,str(T.parents[2]))
from tools import tv_anime_sage as sg, tv_anime_storyboard as sb
D=T/'drafts'
data=facts()
actual,_=pilots(data,10)
R=get(LIB/'rules.json')
E=get(OUT/'evidence.json')
S=get(LIB/'scenarios/scenarios.json')
J=get(OUT/'rounds.json')
assert actual==J and len(J)==30
groups={r[0]:set(span(r[1])) for r in md(ROUND/'groups.md','[BHM][0-9]+')}
for j in J:
    for sid,g,ls,cam,desc,ids in j['shots']:
        # A shot may bridge adjacent narrative groups.
        l=span(ls.replace('余拍',''))
        assert set(l)&groups[g] and max(l)<=len(data[j['episode']][0]) and len(cam.split('·'))>=3,(sid,g,ls,cam)
assert len(R)==381 and len(E['episodes'])==68 and len(S)==11
assert [x['id'] for x in E['exceptions']]==['MC025_X06']
assert len([r for r in R if r['cycles']==10])==30 and sum(j['count'] for j in J)==555
assert sum(len(j['changes']) for j in J if j['cycle']>1)==30
assert all(v['dimensions']==[1,2,3,4,5] for v in E['episodes'])
assert sum(v['referenced'] for v in E['episodes'])==1450 and sum(v['rows'] for v in E['episodes'])==2241
assert len(list((D/'evidence').glob('*.tsv')))==65
for ep in data:
    if ep in TEST.values():continue
    for n,ln in enumerate(read(D/f'evidence/{ep}.tsv').splitlines(),1):
        item=next(r for r in R+E['exceptions'] if r['id']==ep+f'_X{n:02}')
        assert [str(item[k]) for k in ('dimension','script','director','evidence','condition','practice','exclude')]==ln.strip().split('\t')
assert not any(re.search(r'\d+\s*秒',r['practice']+r['example']) for r in R)
old=[r for ep in data for r in get(P/f'drafts/evolution/{ep}/round-10/rules.json')]
assert len(old)==431 and sum(bool(re.search(r'\d+\s*秒',r['practice']+r['example'])) for r in old)==25
assert 'Bisola' in data['MC016'][1][8][2] and '树林' in data['MC016'][1][9][2]
print('All 68 sources, episode checks, 30 rounds and legacy sample counts OK')
import contextlib
capture=io.StringIO()
with contextlib.redirect_stdout(capture):
    sg.catalog([],iterated=True)
assert len(capture.getvalue().splitlines())==60 and '待试拆' not in capture.getvalue()
catalog=sg.catalog()
assert list(catalog.values())==R
assert get(D/'labels.json')['signature']==sha(LIB/'intermediate/cluster_assignments.json')+sha(LIB/'rules.json')
seen=[]
for s in S:
    assert len(s['rules'])==s['rule_count']
    doc=read(LIB/'scenarios'/s['file'])
    for r in s['rules']:
        assert r['id'] in doc and r['exclude'] in doc and r['evidence'] in doc
        assert {k:r[k] for k in catalog[r['id']]}==catalog[r['id']]
        seen.append(r['id'])
assert sorted(catalog)==sorted(seen)
print('Scenario packages 11, all rules preserved, missing/duplicate references 0')
text=read(T/sg.WORKING)
assert text==read(T/'inputs/剧本.md')
cast=list(sb._dialogue(text))
source=read(T/'inputs/钓一条就走_漫剧剧本.md').splitlines()
d=get(D/'sage/decisions.json')
assert len(d['groups'])==19
review=list(md(D/'迁移复核.md','[0-9]{2}'))
assert len(review)==len(cast)==27
for n,(row,c) in enumerate(zip(review,cast,strict=True),1):
    ix,g,pair,who,line,style,staging=row
    a,b=map(int,pair.split('／'))
    lo,hi=d['groups'][int(g[1:])-1]['lines']
    assert int(ix)==n and lo<=b<=hi and (who,line)==(c['speaker'],c['text']),row
    for raw in [source[a-1],text.splitlines()[b-1]]:
        assert who in raw.split('：')[0] and raw.split('：',1)[1].startswith(line),row
out={'sources':{}}
sb._sage(T,text,out)
assert out['sage']['folder']=='drafts/sage/v002'
v=T/out['sage']['folder']
meta=get(v/'source.json')
assert d==get(v/'decisions.json') and meta['author']=='Codex'
assert (sha(v/'decisions.json'),sha(sg.CATALOG))==(meta['decisions_sha256'],meta['catalog_sha256'])
assert sg.codex_advice(text,d,catalog)==out['sage']['advice']
def invalid(change):
    copy=deepcopy(d)
    change(copy)
    try:sg.codex_advice(text,copy,catalog)
    except ValueError:return
    raise AssertionError('Invalid advice accepted')
invalid(lambda x:x.update(script_sha256='wrong'))
invalid(lambda x:x['groups'][0]['lines'].__setitem__(1,17))
invalid(lambda x:x['groups'].pop())
invalid(lambda x:x['groups'][2].update(use={'bad-id':'错误引用'}))
invalid(lambda x:x['groups'][0].update(use=x['groups'][0]['reject']))
invalid(lambda x:x['groups'][-1].update(staging=' '))
print('Script coverage, 27 dialogue lines, native storyboard, 6 invalid inputs OK')
def media(f,w,h):
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames',
        '-show_entries','stream=width,height,nb_read_frames,avg_frame_rate,duration','-of','json',str(f)]))['streams'][0]
    assert (info['width'],info['height'],int(info['nb_read_frames']),info['avg_frame_rate'],float(info['duration']))==(w,h,144,'24/1',6)
    return subprocess.check_output(['ffmpeg','-v','error','-i',str(f),'-map','0:a:0','-c:a','copy','-f','hash','-'])
orig=media(T.parent/'t-20261219-073327-f59862d3/inputs/video/original-v314.mp4',1920,810)
assert orig==media(T/'exports/试片.mp4',1920,810)==media(T/'exports/新旧对照.mp4',1536,1416)
job=get(OUT/'S40/v001/render.json')['result']
assert (job['frames'],job['mode'],job['steps'],job['sampler'])==(39,'FL2VA',20,'standard')
print('6.00 s, 24 fps, 144 frames, identical AAC payloads and 39-frame S40 source OK')
