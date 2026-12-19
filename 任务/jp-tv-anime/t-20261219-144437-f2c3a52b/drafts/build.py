"""Check the extraction ledger against the local PROSE release; never invent director decisions."""
from pathlib import Path
import csv,io,json,hashlib,re,collections,argparse

T=Path(__file__).resolve().parents[1]
P=T.parent/'t-20261219-100407-e1bdabae'
ROUND=T/'drafts/rounds'
OUT=T/'results'
LIB=OUT/'library'
DIMS=['分镜节奏','画面描述','景别','拍摄角度','运镜']
TEST={'B':'BW014','H':'HT020','M':'MC016'}
def read(f):return f.read_text(encoding='utf-8-sig')
def get(f):return json.loads(read(f))
def dump(f,o):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def sha(f):return hashlib.sha256(read(f).encode('utf8')).hexdigest()
def md(f,pattern):
    for ln in read(f).splitlines():
        if ln.strip().startswith('|'):
            cells=[x.strip() for x in ln.strip().strip('|').split('|')]
            if re.fullmatch(pattern,cells[0]):yield cells
def span(text):
    nums=[]
    for r in re.split('[,，、]',text):
        a,*b=map(int,re.split('[–—-]',r))
        assert len(b)<2 and 0<a<=(b or [a])[0],text
        nums+=range(a,(b or [a])[0]+1)
    assert len(nums)==len(set(nums))>0,text
    return nums
def facts():
    corpus=get(T/'inputs/corpus.json')
    index={}
    assert len(corpus)==68 and corpus==get(P/'inputs/corpus.json')
    for meta in corpus:
        ep=meta['id']
        d=P/'inputs/prose'/ep
        assert sha(d/'script.md')==meta['screenplay'] and sha(d/'reference.csv')==meta['director'],ep
        script=read(d/'script.md').splitlines()
        rows=list(csv.reader(io.StringIO(read(d/'reference.csv'))))[1:]
        assert len(rows)==meta['records'] and all(str(i)==r[0] for i,r in enumerate(rows,1)),ep
        index[ep]=(script,rows)
    return index

def pilots(data,num):
    log=[]
    rules={}
    groups={row[0]:span(row[1]) for row in md(ROUND/'groups.md','[BHM][0-9]+')}
    for tag,ep in TEST.items():
        assert [n for k,v in groups.items() if k[0]==tag for n in v]==list(range(1,len(data[ep][0])+1)),ep
    source={k:(g,s,e) for k,g,s,e in md(ROUND/'sources.md','[BHM][0-9]{2}')}
    for n in range(1,num+1):
        d=ROUND/f'r{n:02}'
        edits={k:[dim,c,a,x] for k,dim,c,a,x in md(d/'rules.md','[BHM][0-9]{2}')}
        changes=[k for k,v in edits.items() if rules.get(k)!=v]
        if n>1:
            assert set(edits)<=set(rules),changes
            for tag in TEST:assert sum(k[0]==tag for k in changes)<=3,(d,changes)
        rules.update(edits)
        assert set(rules)==set(source) and len(rules)==30
        if n==10:
            active={k:[dim,c,a,x] for k,dim,c,a,x in md(d/'active.md','[BHM][0-9]{2}')}
            assert rules==active,[k for k in rules if rules[k]!=active.get(k)]
        rows=list(md(d/'board.md','[BHM][0-9]{3}'))
        assert len(rows)==len({r[0] for r in rows}) and all(len(r)==6 and all(r) for r in rows),d
        grades={r[0]:[s.split(' ')[0] for s in r[1:]] for r in md(d/'review.md','BW014|HT020|MC016')}
        assert len(grades)==3 and all(len(x)==5 and all(y in ['A','B','C'] for y in x) for x in grades.values()),(d,grades)
        for tag,ep in TEST.items():
            part=[r for r in rows if r[0][0]==tag]
            uses=collections.defaultdict(list)
            covered=set()
            for shot,g,ls,cam,desc,ids in part:
                for r in re.findall(r'[BHM]\d\d',ids):
                    assert r in rules and r.startswith(tag),(d,shot,r)
                    uses[r].append(shot)
                covered.update(re.findall(r'[BHM]\d+',g))
            assert set(x for x in groups if x[0]==tag)==covered,(d,ep,covered)
            log.append(dict(episode=ep,cycle=n,count=len(part),grades=grades[ep],shots=part,
                            changes=[k for k in changes if k[0]==tag],uses=uses,
                            rules={k:v for k,v in rules.items() if k[0]==tag}))
    record={}
    for k,(dim,c,a,x) in rules.items():
        tag=k[0]
        g,ref,evidence=source[k]
        lines=','.join(f'{groups[tag+str(j)][0]}-{groups[tag+str(j)][-1]}' for j in span(g.replace(tag,'')))
        record.setdefault(TEST[tag],[]).append((k,DIMS.index(dim)+1,lines,ref,evidence,c,a,x))
    return log,record

def build(partial=False,num=10):
    data=facts()
    journal,spec=pilots(data,num) if num else ([],{})
    errors=[]
    for f in sorted((T/'drafts/evidence').glob('*.tsv')):
        assert f.stem in data and f.stem not in TEST.values()
        spec[f.stem]=[]
        for i,line in enumerate(read(f).splitlines(),1):
            if not line.strip():continue
            r=line.strip().split('\t')
            assert len(r)==7,(f,i,r)
            spec[f.stem].append((f'X{i:02d}',int(r[0]),*r[1:]))
    rules=[]
    exceptions=[]
    index=[]
    for ep in sorted(spec):
        script,rows=data[ep]
        chars=set()
        used=set()
        used_lines=set()
        first=len(rules)
        for key,dim,ls,ds,note,c,a,x in spec[ep]:
            rid=ep+'_'+key
            try:
                lines,refs=span(ls),span(ds)
                assert max(lines)<=len(script) and max(refs)<=len(rows)
                assert any(script[i-1].strip() for i in lines) and all(rows[i-1][2].strip() or any(rows[i-1][3:]) for i in refs)
                assert all(v.strip() for v in (note,c,a,x)) and dim in range(1,6)
            except (AssertionError,ValueError) as e:
                errors.append((rid,ls,ds,len(script),len(rows),str(e)))
                continue
            item=dict(id=rid,dimension=dim,dimension_name=DIMS[dim-1],condition=c,practice=a,
                      example='不适用边界　'+x,exclude=x,episode=ep,script=ls,director=ds,evidence=note,
                      cycles=num if ep in TEST.values() else 0)
            if rid=='MC025_X06':
                exceptions.append(item)
                continue
            rules.append(item)
            chars.add(dim)
            used.update(refs)
            used_lines.update(i for i in lines if script[i-1].strip())
        index.append(dict(episode=ep,count=len(rules)-first,dimensions=sorted(chars),rows=len(rows),
                          referenced=len(used),unreferenced=sorted(set(range(1,len(rows)+1))-used),
                          source_lines=sorted(used_lines)))
    assert not errors,errors
    assert len(rules)==len({r['id'] for r in rules})==len({(r['condition'],r['practice']) for r in rules})
    print('episodes',len(index),'rules',len(rules),'rounds',len(journal),'direct evidence rows',sum(i['referenced'] for i in index))
    print('Dimensions',collections.Counter(r['dimension_name'] for r in rules),'missing',[(v['episode'],v['dimensions']) for v in index if len(v['dimensions'])<5])
    if partial:return
    assert num==10 and set(spec)==set(data) and len(journal)==30
    dump(OUT/'rounds.json',journal)
    dump(OUT/'evidence.json',dict(episodes=index,exceptions=exceptions))
    dump(LIB/'rules.json',rules)

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--partial',action='store_true')
    arg.add_argument('--cycles',type=int,default=10)
    opts=arg.parse_args()
    build(opts.partial,opts.cycles)
