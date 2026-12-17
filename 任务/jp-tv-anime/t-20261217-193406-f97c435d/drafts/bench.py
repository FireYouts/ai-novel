"""Run a local Comfy process with total machine (not per-task) Windows/NVML statistics."""
import json,sys,time,subprocess,ctypes
from pathlib import Path
import pynvml as nv
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent/'t-20261217-165543-d3a82dd2/drafts/film'))
from measure import Stat
nv.nvmlInit()
gpu=nv.nvmlDeviceGetHandleByIndex(0)
st=Stat()
st.length=ctypes.sizeof(st)
def sample():
 ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
 return [round(v/1048576) for v in (nv.nvmlDeviceGetMemoryInfo(gpu).used, st.total-st.free, st.uncommitted)]
s0=sample()
t=time.monotonic()
entry, tag=sys.argv[1:]
p=subprocess.Popen([sys.executable,'-B','-u','-X','utf8',str(root/'drafts'/entry),tag])
rows=[s0]
while p.poll() is None:
 rows.append(sample())
 time.sleep(.5)
result=dict(seconds=round(time.monotonic()-t,1),start_mib=s0,peak_gpu_mib=max(row[0] for row in rows),peak_ram_mib=max(row[1] for row in rows),min_commit_free_mib=min(row[2] for row in rows),device=nv.nvmlDeviceGetName(gpu),exit=p.returncode)
print(result)
if p.returncode==0:
 (root/'results'/('mem-'+tag+'.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
sys.exit(p.returncode)
