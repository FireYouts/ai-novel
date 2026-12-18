"""Index H3 cels at 24 fps, zero-based in both timelines, source times remain monotonic."""
from plan import cuts,root,save
import json
def expose(s,src,version,segments,omit=()):
 file=root/'drafts/timing.json'
 info=json.loads(file.read_text('utf8')) if file.exists() else {}
 idx=[]
 for a,b,dur in segments:
  keys=[x for x in range(a,b) if x not in omit]
  idx.extend(keys[min(len(keys)-1,int(i*len(keys)/dur))] for i in range(dur))
 assert len(idx)==cuts[s]-cuts[s-1] and idx==sorted(idx)
 info[str(s)]={'source':f'results/S{src}/v{version:03}/take.mp4','frames':idx}
 save('drafts/timing.json',info)
expose(3,31,2,[(0,14,31),(14,25,29),(25,28,10),(28,29,14)])
expose(5,31,2,[(32,45,14),(45,60,23),(60,66,9),(66,90,38)])

expose(4,41,1,[(1,47,72)])
expose(7,41,1,[(46,47,5),(48,51,7),(51,55,5),(55,72,33),(72,75,3),(75,90,31)])
expose(8,81,1,[(8,20,12),(20,22,3),(24,43,19),(46,47,2),(50,73,24)])
