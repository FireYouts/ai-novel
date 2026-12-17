"""Resumable download of a pinned public LoRA, into the local model cache only."""
import os,time,tempfile,sys,hashlib,urllib.request,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from shoot import h3,V4,V4SHA,sha
URL='https://huggingface.co/larryvrh/MiniMax-H3-Turbo-Lora/resolve/43a74557ac3f6539db8e0f2a959d03feb7a81480/minimax_h3_turbo_v4_step600_ema.safetensors'
SIZE=779849816
CHUNK=8*1024**2
cache=Path(tempfile.gettempdir())/'turbo-v4-parts'
dest=h3.COMFY/'models/loras'/V4
def fetch(i):
    lo=i*CHUNK;hi=min(lo+CHUNK,SIZE)-1
    file=cache/f'{i:05}.bin'
    if file.exists() and file.stat().st_size==hi+1-lo:return file
    for a in range(8):
        try:
            req=urllib.request.Request(URL+'?download=true',headers={'Range':f'bytes={lo}-{hi}','Accept-Encoding':'identity'})
            with urllib.request.urlopen(req,timeout=45) as resp:
                if resp.getheader('Content-Range')!=f'bytes {lo}-{hi}/{SIZE}':raise ValueError('range not served')
                with file.open('wb') as fd:shutil.copyfileobj(resp,fd,262144)
            if file.stat().st_size!=hi+1-lo:raise ValueError('partial')
            print('verified length',i,flush=True)
            return file
        except Exception as e:
            print('retry',i,type(e).__name__,getattr(e,'code',''),flush=True)
            time.sleep(a+1)
    raise RuntimeError(f'part {i} unavailable')
if __name__=='__main__':
    if dest.exists():
        assert sha(dest)==V4SHA
        print('Already installed',dest)
        sys.exit(0)
    cache.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(5) as p:
        paths=list(p.map(fetch,range((SIZE+CHUNK-1)//CHUNK)))
    tmp=cache/(V4+'.assembling')
    with tmp.open('wb') as out:
        for path in paths:
            with path.open('rb') as part:shutil.copyfileobj(part,out)
    assert sha(tmp)==V4SHA
    if not dest.exists():tmp.rename(dest)
    assert sha(dest)==V4SHA
    print('Verified',dest,V4SHA)
