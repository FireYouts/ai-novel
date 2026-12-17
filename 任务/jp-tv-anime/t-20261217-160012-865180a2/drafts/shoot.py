"""Reproduce three H3 motion tests with the same shot and prompt. ComfyUI Python, Windows."""
import asyncio,hashlib,json,os,sys,time,tempfile,shutil
from pathlib import Path
TASK=Path(__file__).resolve().parents[1]
SRC=TASK.parent/'t-20261217-142948-ecf08dae'
sys.path.insert(0,str(TASK.parents[2]))
from tools import tv_anime_h3 as h3
V4='minimax_h3_turbo_v4_step600_ema.safetensors'
V4SHA='5f3a626cd72c93a8b9318d6760c510bc5092d2ab13aaba1f932c5bab07a416d3'
def sha(path):
    with open(path,'rb') as fd:return hashlib.file_digest(fd,'sha256').hexdigest()
def run(tag):
    old=json.loads((SRC/'inputs/h3/scold.json').read_text(encoding='utf8'))
    fn=TASK/'inputs'/f'{tag}.mp4'
    if fn.exists() or fn.with_suffix('.json').exists():raise FileExistsError(fn)
    key=SRC/'inputs/keys/C0.png'
    assert sha(SRC/'inputs/h3/scold.mp4')==old['sha256']
    alt=tag in ('B','B480')
    if alt:
        assert sha(h3.COMFY/'models/loras'/V4)==V4SHA
        h3.MODELS['turbo']=('loras',V4,h3.MODELS['turbo'][2])
    if tag not in ('A','B','C','B480'):raise ValueError(tag)
    config=h3.profile('FL2VA','standard' if tag=='C' else 'turbo',20 if tag=='C' else 6)
    w,h=(864,480) if tag=='B480' else (1344,768)
    info=h3.doctor(**config)
    if not info['ok']:raise ValueError(info['errors'])
    job=dict(first='first.png',last=None,prompt=old['graph']['7']['inputs']['prompt'],
             width=w,height=h,frames=old['frames'],seed=old['seed'],**config)
    g=h3.build_graph(**job)
    assert g['7']['inputs']['length']==90 and g['12']==old['graph']['12']
    if tag=='A':
        import copy
        ref=copy.deepcopy(old['graph'])
        ref['7']['inputs'].update(width=w,height=h)
        assert ref==g
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    os.chdir(h3.COMFY)
    # Reuse the project's Comfy read-only mmap loader for FL2VA as well as Ref2VA.
    # Only this process uses the change. No model is re-quantized here.
    mmap=os.environ.get('HD_MMAP','1')=='1'
    if mmap:
        class Names(dict):
            def __missing__(self,k):
                if k=='ref_dit':return self['dit']
                raise KeyError(k)
        registry=h3._models
        h3._models=lambda cfg:Names(registry(cfg))
        h3._read_only_ref=lambda mode:True
    start=time.monotonic()
    print(tag,w,h,config,'mmap',mmap,'reserve',h3.reserve_gib(),flush=True)
    with tempfile.TemporaryDirectory(prefix='dan-hd-') as t:
        path=Path(t)
        shutil.copyfile(key,path/'first.png')
        (path/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf8')
        asyncio.run(h3._worker(path,False))
        [movie]=path.glob('take_*.mp4')
        assert movie.stat().st_size
        shutil.copyfile(movie,fn)
    data=dict(tag=tag,key_sha256=sha(key),graph=g,frames=90,fps=24,source_sha256=old['sha256'],
              sha256=sha(fn),seconds=round(time.monotonic()-start,2),reserve_gib=h3.reserve_gib(),mmap=mmap)
    if alt:data['v4_sha256']=V4SHA
    fn.with_suffix('.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Saved',fn,flush=True)

if __name__=='__main__':
    tag=sys.argv[1]
    sys.argv=sys.argv[:1]
    run(tag)
