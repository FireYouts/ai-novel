"""Read a pinned local PROSE checkout. No network or model inference."""
import csv
import hashlib
import difflib
import itertools
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
PROSE = '0b33135d4731876c2619b898ac51557bb2f69225'
TITLE = ['beyond-the-wall','his-toyboy','my-cure']
SAGE = '103588720b7e44752abafb72c62358c0594b3a2e'

def checkout(folder, sha):
    def git(*args):
        return subprocess.check_output(['git','-C',str(folder),*args],encoding='utf8').strip()
    if git('rev-parse','HEAD') != sha or git('status','--porcelain'):
        raise ValueError(f'Expected an unmodified checkout at {sha}')

def table(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        inp=csv.reader(f,strict=True)
        header=next(inp)
        assert header[1:6]==['场景','画面内容','景别','拍摄角度','运镜']
        n=inp.line_num
        for cells in inp:
            yield n+1,inp.line_num,[c.strip() for c in cells]
            n=inp.line_num

def grams(text):
    # Ignore punctuation. Keep the language boundary within each line.
    for line in text.splitlines():
        line=unicodedata.normalize('NFKC',line).lower().rsplit(':',1)[-1]
        for regex,span in [(r'[\u4e00-\u9fff]',8),(r'[a-z]',18)]:
            s=''.join(re.findall(regex,line))
            for i in range(len(s)+1-span):
                yield s[i:i+span]

def read_episode(series, ep, root):
    prefix=f'EP{ep:03d}'
    directory=root/'data'/series
    script=directory/'episodes'/(prefix+'_script.md')
    board=directory/'storyboards-director'/(prefix+'_storyboard.csv')
    text=script.read_text('utf-8-sig')
    h=re.search(r'(?m)^##\s*第(\d+)集', text)
    assert h and int(h[1])==ep
    body=text[h.end():]
    assert len(body.strip())>40
    src=[hashlib.sha256(f.read_bytes()).hexdigest() for f in [script,board]]
    return {'name':series,'ep':ep,'sha256':src,'lines':len(text.splitlines()),'begin':text[:h.start()].count('\n')+1},body,list(table(board))

def audit(root):
    checkout(root, PROSE)
    report=[]
    for series,count in zip(TITLE,[20,23,25]):
        bodies=[]
        episodes=[]
        for j in range(1,count+1):
            record,body,rows=read_episode(series,j,root)
            episodes.append((record,rows))
            bodies.append(set(grams(body)))
        for j,(rec,rows) in enumerate(episodes):
            usable=[]
            issues=[]
            for start,end,r in rows:
                if not any(r):
                    issues.append([start,'empty'])
                    continue
                assert len(r)>=8
                if not r[2] or r[2].casefold()=='zzz':
                    issues.append([start,'no-visual' if not r[2] else 'placeholder'])
                usable.append((start,end,r))
            moves=Counter(r[5] for _,_,r in usable)
            dialogue=[(i,r) for i,(_,_,r) in enumerate(usable,1) if any(r[7:9])]
            anchors={}
            for idx in [j,(j+1)%count]:
                anchors[idx]=[i for i,r in dialogue if set(grams('\n'.join(r[7:9]))) & bodies[idx]]
            fixed=[r for _,_,r in usable if r[5]=='固定']
            active=r'奔跑|冲向|撞|举起|扑向|抓住|挣扎|砸|猛地|跳下|摔倒|转身|站起|跪下|抬起|倒下|起身|挥动'
            def action(r):return bool(re.search(active,r[2]))
            rec.update(raw=len(rows),rows=len(usable),fixed=len(fixed),
                       handheld=moves['手持'],push=moves['缓推'],missing=moves[''],
                       fixed_action=sum(map(action,fixed)),action=sum(action(r) for _,_,r in usable),
                       dialogue=len(dialogue),hits=anchors[j],control=len(anchors[(j+1)%count]),
                       flags=issues,range=[[a,b] for a,b,_ in usable])
            report.append(rec)
    return report

def main():
    root=Path(sys.argv[1])
    data=audit(root)
    # Check all within-title pairs after removing recurrent front matter.
    for title in TITLE:
        eps=[r['ep'] for r in data if r['name']==title]
        bodies=[''.join(re.findall('[一-龥a-zA-Z]',read_episode(title,i,root)[1])) for i in eps]
        windows=[set(t[i:i+60] for i in range(len(t)-59)) for t in bodies]
        for i,j in itertools.combinations(range(len(eps)),2):
            if windows[i]&windows[j]:
                n=difflib.SequenceMatcher(None,bodies[i],bodies[j],autojunk=False).find_longest_match().size
                print('overlap',title,eps[i],eps[j],n,len(bodies[i]),len(bodies[j]))
    result=json.dumps(data,indent=None,ensure_ascii=False,separators=(',',':')).replace('},{','},\n{')+'\n'
    filename=BASE/'inputs/PROSE-68.json'
    if '--write' in sys.argv:
        filename.write_text(result,encoding='utf8')
    else:
        assert filename.read_text(encoding='utf8')==result
    for name in [*TITLE,None]:
        group=[r for r in data if not name or r['name']==name]
        totals={key:sum(r[key] for r in group) for key in 'raw rows fixed handheld push missing action fixed_action dialogue control'.split()}
        print(name or 'all',totals,'paired',sum(len(r['hits']) for r in group),'episodes with match',sum(bool(r['hits']) for r in group))
        if name: print('flags',[(r['ep'],r['flags']) for r in group if r['flags']])
if __name__=='__main__':
    main()
