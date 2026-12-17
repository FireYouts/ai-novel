"""Sample total GPU usage (NVML), physical memory, process RSS and free commit on Windows."""
import sys,time,os,subprocess as sp,ctypes as C,psutil,json
from pathlib import Path
import pynvml as nv
TASK=Path(__file__).resolve().parents[1]
class Stat(C.Structure):
    _fields_=[('length',C.c_uint32),('load',C.c_uint32)]+[(n,C.c_uint64) for n in ('total','free','commit','uncommitted','virtual','free_virtual','ext')]
def main(tag):
    nv.nvmlInit()
    handle=nv.nvmlDeviceGetHandleByIndex(0)
    st=Stat()
    st.length=C.sizeof(st)
    m=nv.nvmlDeviceGetMemoryInfo(handle)
    C.windll.kernel32.GlobalMemoryStatusEx(C.byref(st))
    unit=1024**2
    t=time.monotonic()
    args=['wan.py','--run'] if tag=='D' else ['shoot.py',tag]
    entry=TASK/'drafts'/args[0]
    p=sp.Popen([sys.executable,'-B','-u','-X','utf8',str(entry),*args[1:]])
    rows=[]
    while p.poll() is None:
        C.windll.kernel32.GlobalMemoryStatusEx(C.byref(st))
        try:
            rss=psutil.Process(p.pid).memory_info().rss
        except psutil.NoSuchProcess:break
        rows.append([round(time.monotonic()-t,2),round(nv.nvmlDeviceGetMemoryInfo(handle).used/unit),round((st.total-st.free)/unit),round(st.uncommitted/unit),round(rss/unit)])
        time.sleep(.5)
    rc=p.wait()
    rec=dict(name=nv.nvmlDeviceGetName(handle),vram_total_mib=round(m.total/unit),ram_total_mib=round(st.total/unit),
             tag=tag,elapsed_s=round(time.monotonic()-t,2),exit=rc,columns=['second','gpu_used_MiB','ram_used_MiB','commit_free_MiB','process_rss_MiB'],start=rows[0],
             max_gpu=max(x[1] for x in rows),max_ram=max(x[2] for x in rows),min_commit_free=min(x[3] for x in rows),max_rss=max(x[4] for x in rows))
    print(rec,flush=True)
    name=tag if not rc else tag+'-attempt-'+str(int(time.time()))
    with (TASK/'results'/('mem-'+name+'.json')).open('x',encoding='utf8') as fd:
        json.dump(dict(rec,samples=rows),fd,ensure_ascii=False)
    sys.exit(rc)
if __name__=='__main__':main(sys.argv[1])
