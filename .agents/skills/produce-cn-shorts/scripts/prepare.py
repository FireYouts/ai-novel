"""Create project templates beside a frozen handoff without overwriting work."""
import argparse
import hashlib
import json
import sys
import re
from pathlib import Path
from handoff import load_handoff, need


def local_times(text,shot):
    # In action prose, bare timestamps after separators mean absolute timeline cues.
    # Leave durations like 持续2秒 and timecodes outside this shot for editorial review.
    def sub(m):
        t=float(m[2])
        if not shot['at']<=t<=shot['end'] or m[3] in ('钟','后','内'):
            return m[0]
        value=f"{t-shot['at']:.4f}".rstrip('0').rstrip('.')
        return m[1]+'镜内第'+value+'秒'+m[3]
    return re.sub(r'(^|[，。！？、,；])([0-9]+(?:[.][0-9]+)?) *秒([钟后内]?)',sub,text)


def templates(d, name):
    fps=d['fps']
    edit={k:d[k] for k in ('kind','fps','width','height')}
    if d['kind']=='fan':
        edit.update(style_ref='',cast_ref='',location_ref='')
    edit.update(handoff=name,trial_review='trial.json',review='review.json',
                cast={},voice_refs=[],shots=[],lines=[],beds=[])
    voices=dict(actors={},voice_refs=[])
    for row in d['expected_lines']:
        actor=row['actor']
        edit['cast'][actor]=dict(type='canon' if d['kind']=='fan' else 'original',voice='pending',ref='')
        voices['actors'][actor]=dict(mode='recorded')
        item={k:row[k] for k in ('id','actor','text','at','end')}
        edit['lines'].append(dict(**item,file='vo/'+row['id']+'.wav'))
    w,h=d['width'],d['height']
    # The edit rejects aspect errors >= 0.5%. Prefer a close multiple of 16.
    sizes=[]
    for units in range(32,65):
        x,y=(max(1,round(n*units/max(w,h)))*16 for n in (w,h))
        error=abs((x/y)/(w/h)-1)
        sizes.append((error>=.005, abs(units-48) if error<.005 else error, error, x, y))
    warning,_,_,x,y=min(sizes)
    if warning:
        print("未找到同画幅试拍尺寸。制作前调整任务宽高并设计留边或重构，避免盲裁。",file=sys.stderr)
    settings=dict(width=x,height=y,fps=16,fast=True,reserve_gb=3.4)
    rows=[]
    for shot in d['shots']:
        key=shot['id']
        frames=round(shot['end']*fps)-round(shot['at']*fps)
        edit['shots'].append(dict(id=key,frames=frames,route='wan',file='shots/'+key+'.mp4'))
        seed=int(hashlib.sha256((d['title']+'/'+key).encode()).hexdigest()[:8],16)
        prompt=' '.join([d['location']]+[local_times(shot[k],shot) for k in ('start','action','finish')])
        rows.append(dict(id=key,start='keys/'+key+'-a.png',seconds=round(frames/fps+.15,5),
                         seed=seed,prompt=prompt))
    trial=[r for r in rows if r['id']==d['trial']]
    batch=[r for r in rows if r['id']!=d['trial']]
    result={'edit.json':edit,'voices.json':voices,'pilot-job.json':dict(**settings,stage='trial',shots=trial)}
    if batch:
        result['batch-job.json']=dict(**settings,stage='production',shots=batch)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('handoff',type=Path)
    a=ap.parse_args()
    path=a.handoff.resolve(strict=True)
    root=path.parent
    skill=Path(__file__).resolve().parents[1]
    need(not (skill/'SKILL.md').is_file() or (root!=skill and skill not in root.parents),
         '请在项目版本目录运行，勿向技能目录写入素材')
    d=load_handoff(path)
    items=templates(d,path.name)
    for name in items:
        need(not (root/name).exists(), f'{name} 已存在，保留该版，另建项目版本')
    for name in ('keys','refs','vo'):
        (root/name).mkdir(exist_ok=True)
    for name,obj in items.items():
        with (root/name).open('x',encoding='utf-8') as f:
            json.dump(obj,f,ensure_ascii=False,indent=2)
            f.write('\n')
    print(json.dumps(dict(project=str(root),created=list(items),trial=d['trial'],
          status='待核对声源、实测时间、画幅、画风、动作、关键帧和本机设置。尚未生成媒体。'),ensure_ascii=False))

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,TypeError) as exc:sys.exit('项目准备未完成 '+str(exc))
