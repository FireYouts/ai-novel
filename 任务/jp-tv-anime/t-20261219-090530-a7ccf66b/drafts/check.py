"""Validate study-specific references without fetching data, altering the workflow, or scoring aesthetics."""
import json
import re
import subprocess
import sys
from pathlib import Path
from audit import BASE
from curate import build

def check():
    out=BASE/'results'
    for name in ['curate.py','build.py']:
        subprocess.run([sys.executable,'-B',str(BASE/'drafts'/name)],check=True)
    annotated=json.loads((out/'钓台选包试验.json').read_text('utf8'))
    before=json.loads((out/annotated['reference']).read_text('utf-8-sig'))
    shots=before['shots']
    assert [(s['id'],s['frames'],s['method']) for s in shots]==[('S38',50,'action'),('S39',42,'action'),('S40',52,'action')]
    rules={r['id']:p['scenario_id'] for p in build() for r in p['rules']}
    selected=set()
    for group, shot in zip(annotated['groups'],shots,strict=True):
        pool=group['candidates']
        assert len(pool)==len(set(pool)) and set(pool)<=set(rules.values())
        assert group['end'] and group['aim']
        veto={rid for rid,_ in group['rejected']}
        for rid,reason in group['rejected']:
            assert rules[rid] in pool and reason
        for rid,sid,frame,why in group['adopted']:
            assert rules[rid] in pool and rid not in veto and why.strip()
            assert sid==shot['id'] and frame in {t[0] for t in shot['beats']}
            selected.add((sid,frame))
    assert len(selected)==10
    print('Paper trial references OK:',sorted(selected))
    count=0
    for md in out.glob('*.md'):
        for path in re.findall(r'\]\(([^)]+)\)',md.read_text('utf8')):
            if not path.startswith('https://'):
                assert (out/path).is_file(),path
                count+=1
    print('Local Markdown links OK:',count)

if __name__=='__main__':
    check()
