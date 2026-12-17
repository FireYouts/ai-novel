"""Re-expose the approved short on the snapshot's FL2VA profile. Run one job per process."""
import asyncio, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from fractions import Fraction
ROOT=Path(__file__).resolve().parents[2]
OLD=ROOT.parent/'t-20261217-142948-ecf08dae'
C=ROOT.parent/'t-20261217-160012-865180a2'/'inputs'
sys.path.insert(0,str(ROOT.parents[2]))
from tools import tv_anime_h3 as h3

def read(p):return json.loads(p.read_text(encoding='utf8'))
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def plan(tag):
    seq=read(ROOT/'drafts/film/cuts.json')[tag]
    old=read(OLD/f'inputs/h3/{tag}.json')
    a,b,n,seed=seq[:4]
    cfg=read(ROOT/'workflow.snapshot.json')['fl2va']
    w,h=cfg['canvas']
    assert old['plan']==seq and old['frames']==n and old['seed']==seed
    assert (w,h,cfg['sampler'],cfg['steps'])==(1344,768,'standard',20)
    config=h3.profile('FL2VA',cfg['sampler'],cfg['steps'])
    files={'first.png':a}
    if b:files['last.png']=b
    job=dict(first='first.png',last='last.png' if b else None,prompt=old['graph']['7']['inputs']['prompt'],
             width=w,height=h,frames=n,seed=seed,**config)
    for frame,key in (seq[5] if len(seq)>5 else []):
        name=f'guide-{frame}.png'
        files[name]=key
        job.setdefault('guides',[]).append(dict(frame=frame,file=name))
    src={name:ROOT/f'inputs/keys/{stem}.png' for name,stem in files.items()}
    checks={name:digest(p) for name,p in src.items()}
    assert all(checks[name]==digest(OLD/f'inputs/keys/{p.name}') for name,p in src.items())
    graph=h3.build_graph(**job)
    assert graph['12']==old['graph']['12'] and graph['7']['inputs']['length']==n
    assert any(x['inputs'].get('sampler_name')=='res_multistep' for x in graph.values())
    assert any(x['inputs'].get('steps')==20 and x['inputs'].get('scheduler')=='simple' for x in graph.values())
    assert not any('turbo' in x['class_type'].lower() for x in graph.values())
    data=dict(output=tag+'.mp4',tag=tag,frames=n,fps=24,seed=seed,plan=seq,guide_hashes=checks,graph=graph,
              reserve_gib=h3.reserve_gib(),read_only_mmap=True,**config)
    return job,src,data
def shoot(tag):
    begin=time.monotonic()
    job,src,rec=plan(tag)
    dst=ROOT/'inputs/h3'/rec['output']
    rpt=dst.with_suffix('.json')
    if dst.exists() or rpt.exists():
        assert dst.is_file() and read(rpt)['sha256']==digest(dst) and read(rpt)['graph']==rec['graph']
        print('verified',tag)
        return
    print(time.strftime('%H:%M:%S'),tag,job['width'],job['height'],job['frames'],job['steps'],flush=True)
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TV_ANIME_FL_MMAP='1')
    os.chdir(h3.COMFY)
    with tempfile.TemporaryDirectory(prefix='hd-take-') as tmp:
        temp=Path(tmp)
        if tag=='scold':
            take=C/'C.mp4'
            ref=read(C/'C.json')
            assert ref['sha256']==digest(take) and ref['graph']==rec['graph'] and ref['key_sha256']==digest(src['first.png'])
            rec['reuse']=take.relative_to(ROOT.parent).as_posix()
        else:
            if not h3._read_only_fl(job):
                raise RuntimeError('The C trial used read-only weights')
            status=h3.doctor(mode='FL2VA',sampler='standard',steps=20)
            if not status['ok']:raise RuntimeError(status['errors'])
            for name,k in src.items():shutil.copyfile(k,temp/name)
            (temp/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf8')
            asyncio.run(h3._worker(temp,False))
            take,=temp.glob('take_*.mp4')
        v,=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_streams','-of','json',str(take)]))['streams']
        assert (v['width'],v['height'],int(v['nb_read_frames']),Fraction(v['avg_frame_rate']))==(1344,768,job['frames'],24)
        rec.update(elapsed_seconds=round(time.monotonic()-begin,2),sha256=digest(take))
        with dst.open('xb') as fd,take.open('rb') as source:shutil.copyfileobj(source,fd)
        with rpt.open('x',encoding='utf8') as f:json.dump(rec,f,ensure_ascii=False,indent=2)
    print(time.strftime('%H:%M:%S'),'saved',dst.name,rec['elapsed_seconds'],flush=True)
if __name__=='__main__':
    arg,=sys.argv[1:]
    sys.argv=sys.argv[:1]
    if arg=='check':
        for tag in read(ROOT/'drafts/film/cuts.json'):
            job,files,record=plan(tag)
            print(tag,job['frames'],[p.name for p in files.values()])
    else:shoot(arg)
