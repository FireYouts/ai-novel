"""Local H3 FL2VA original animation takes. Run in sequence, no concurrent GPU jobs."""
import sys, json, time, argparse, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT.parents[2]))
from tools import tv_anime as tv, tv_anime_h3 as h3

ink="One uninterrupted high-end hand-drawn Japanese 2D cel anime cut. Precise thin colored linework, stable costumes, sharp clean eyes. Bright warm palace gallery in winter. "
def shoot(tag):
    plan=json.loads((Path(__file__).with_name('cuts.json')).read_text(encoding='utf8'))[tag]
    first,last,n,seed,story=plan[:5]
    key=lambda k: ROOT/'inputs'/'keys'/(k+'.png') if k else None
    guides=[dict(frame=i,file=key(k)) for i,k in (plan[5] if len(plan)>5 else [])]
    path=ROOT/'inputs'/'h3'/(tag+'.mp4')
    report=path.with_suffix('.json')
    if path.exists() and report.exists():
        print('HAVE',tag); return
    shot=dict(last=last,frames=n,description=ink+story+" No subtitles or text. Single continuous shot.",
              soundscape="Light cloth and air movement, soft interior ambience.")
    print(time.strftime('%H:%M:%S'), 'BEGIN',tag,n,flush=True)
    data=h3.render(first=key(first),last=key(last),guides=guides,prompt=tv.prompt(shot),output=path,
                   width=864,height=480,frames=n,steps=6,seed=seed)
    data.update(plan=plan,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(time.strftime('%H:%M:%S'), 'TAKE',tag,data['elapsed_seconds'],flush=True)
if __name__=="__main__":
    for tag in sys.argv[1:]: shoot(tag)
