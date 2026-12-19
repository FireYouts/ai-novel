"""Use the public SAGE consolidation/search/export with Qwen embeddings and Codex-authored labels."""
import sys,os,time,threading
from pathlib import Path
from build import T,OUT,LIB,get,dump,read,sha
sys.path.insert(0,str(T.parents[2]))
from tools import tv_anime_sage_runtime as rt
os.environ.update(NO_PROXY="127.0.0.1,localhost",no_proxy="127.0.0.1,localhost",OMP_NUM_THREADS="2",
                  NUMBA_NUM_THREADS="2",NUMBA_CACHE_DIR=str(rt.RT/"nc"))
rt.checkout('creDreams/SAGE',rt.PINS['creDreams/SAGE'])
sys.path.insert(0,str(rt.RT/'SAGE/src'))
from sage_pipeline import clustering
from sage_pipeline.config import PipelineConfig
import yaml
rt.LLAMA=rt.RT/'llama-cuda-12977/llama-server.exe'
rt.EMBED=rt.RT/'models/Qwen3-Embedding-8B-Q8_0.gguf'
assert rt.file_sha(rt.EMBED)=='d20ddc71e8a5c4344f2343481e242233a997dc5eaff442427a945836c97b4deb'
src=LIB/'rules.json'
config=rt.RT/'SAGE/configs/example.yaml'
cfg=yaml.safe_load(read(config))
cfg['models']=dict(generation='Codex (manual cluster review)',embedding=rt.EMBED.stem)
assign=LIB/'intermediate/cluster_assignments.json'
titles=T/'drafts/labels.json'
queue=rt.RT/T.name
queue.mkdir(exist_ok=True,parents=True)
ready=threading.Event()
lock=threading.Lock()
def name_group(api,model,cid,rules):
    # Give Codex all clusters at once. The embedding endpoint cannot generate or judge text.
    with lock:
        if not ready.is_set():
            labels=get(assign)['labels']
            items=[__import__('json').loads(x) for x in read(assign.with_name('deduped_rules.jsonl')).splitlines()]
            groups={str(g):[r for r,v in zip(items,labels,strict=True) if v==g] for g in sorted(set(labels))}
            dump(queue/'groups.json',dict(signature=sha(assign)+sha(src),groups=groups))
            print('Review',queue/'groups.json','then write',titles,flush=True)
            ready.set()
    for _ in range(1800):
        if titles.is_file():
            names=get(titles)
            if names['signature']!=sha(assign)+sha(src):raise ValueError('Cluster or source changes require a fresh review')
            label,description=names['by_cluster'][str(cid)]
            assert label and description and len(label)<25 and all(x['id'] for x in rules)
            return dict(cluster_id=cid,label=label,description=description)
        time.sleep(1)
    raise TimeoutError('Waiting for cluster labels')
clustering._label_cluster=name_group
with rt.server(rt.EMBED) as url:
    cfg['api']=dict(base_url=url,api_key_env=None,timeout_seconds=1200,retries=2)
    clustering.cluster_rule_corpus(PipelineConfig(config,cfg),[src],LIB)
print(get(LIB/'cluster_summary.json'))
