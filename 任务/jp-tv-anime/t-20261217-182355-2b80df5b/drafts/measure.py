"""Recalculate results from token_count fields only. No prompts or account records needed."""
import json
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / 'results'
runs = json.loads((folder / 'usage.json').read_text(encoding='utf8'))['runs']
assert set(runs) == {f'{arm}{n}' for arm in 'AB' for n in (1,2,3)}
rows = {}
for name, trial in runs.items():
    assert trial['media'][-1] == dict(images=2, audio=4, omitted=False)
    recs = trial['usage']
    assert len(recs) == 2*len(trial['media'])
    assert all(0 <= r['cached_input_tokens'] <= r['input_tokens'] and
               r['total_tokens']==r['input_tokens']+r['output_tokens'] for r in recs)
    row = {k:sum(r[k] for r in recs) for k in recs[0]}
    row['net'] = row['total_tokens'] - row['cached_input_tokens']
    rows[name] = row

for label, group in [('matched', [2,3]), ('including_retries', [1,2,3])]:
    for key in ['net', 'total_tokens']:
        a,b = [sum(rows[f'{letter}{i}'][key] for i in group) for letter in 'AB']
        print(label, key, 'sum',a,b,'mean',a/len(group),b/len(group),'saved',round(100*(1-b/a),2))
for name,r in rows.items():
    print(name, r['input_tokens'], r['cached_input_tokens'],r['output_tokens'],r['net'],r['total_tokens'])
