"""Recompute the S01 token table from de-identified counters. No API or log access."""
import hashlib
import json
from pathlib import Path
from statistics import mean

R = Path(__file__).resolve().parents[1] / 'results'


def read(name):
    return json.loads((R/name).read_text(encoding='utf-8-sig'))


def require(value, msg):
    if not value:
        raise ValueError(msg)


def check_evidence():
    index, audit, evidence = read('exposures/index.json'), read('pixels.json'), read('evidence/manifest.json')
    require(audit['verified'] and evidence['film_sha256'] == index['sha256'], 'film')
    for name in ('old', 'new'):
        arm = audit['runs'][name]
        require(arm['sha256'] == index['sha256'] and
                arm['decoded_yuv420p_frame_sha256'] == index['decoded_sha256'], 'frame hashes')
    require(index['range'] == [0, 54] and [i for a,b in index['spans'] for i in range(a,b)] == list(range(54)), 'range')
    holds = [i for a,b in index['spans'] for i in range(a+1,b)]
    hashes = index['decoded_sha256']
    require(holds == audit['planned_holds'] == [i for i in range(1,54) if hashes[i-1]==hashes[i]], 'holds')
    for folder, files in [('evidence', evidence['files']), ('exposures', index['pages'])]:
        for name, value in files.items():
            require(hashlib.sha256((R/folder/name).read_bytes()).hexdigest() == value, name)


def summarize():
    check_evidence()
    data = read('usage.json')
    require(data['columns'] == ['input_tokens','cached_input_tokens','output_tokens','total_tokens'], 'column order')
    groups = {k: [] for k in ('old', 'brief', 'new')}
    excluded = []
    detail, audio, report, grid = set(), set(), {}, {}
    for t in data['trials']:
        rows, total, arm = t['calls'], t['total'], t['arm']
        require(len(rows) == 3 and list(map(sum,zip(*rows))) == total, 'sum')
        for inp, cached, out, raw in rows:
            require(inp+out == raw and 0 <= cached <= inp and out >= 0, 'counter')
        hashes = t['tool_content_sha256']
        require(len(hashes) == t['tool_images']+2 == (5 if arm=='new' else 6), 'assets')
        media = 'merged' if arm=='new' else 'all'
        view = 'full' if arm=='old' else 'compact'
        require(grid.setdefault(media, hashes[:-3]) == hashes[:-3], 'grids')
        require(report.setdefault(view, hashes[-1]) == hashes[-1], 'report')
        detail.add(hashes[-3])
        require(bool(hashes[-2]) == t['audio_received'], 'audio flag')
        if not t['audio_received']:
            excluded.append(t['order'])
            continue
        audio.add(hashes[-2])
        groups[arm].append(total)
    require(len(detail)==len(audio)==1, 'matched sound and detail')
    result = {}
    for arm, rows in groups.items():
        require(len(rows)==2, 'complete trials')
        net = [raw-cached for _,cached,_,raw in rows]
        result[arm] = dict(n=len(rows), uncached_plus_output=net, mean=mean(net),
                           mean_including_cache=mean(r[-1] for r in rows))
        for col in ('mean','mean_including_cache'):
            result[arm]['saving_pct_'+col] = round(100*(1-result[arm][col]/result['old'][col]), 2)
    result['excluded_missing_audio'] = excluded
    for arm in groups:
        attempts = [t['total'] for t in data['trials'] if t['arm']==arm]
        result[arm]['spent_including_retries'] = sum(raw-cached for _,cached,_,raw in attempts)
        result[arm]['gross_including_retries'] = sum(t[-1] for t in attempts)
    return result


if __name__ == '__main__':
    print(json.dumps(summarize(), indent=2))
