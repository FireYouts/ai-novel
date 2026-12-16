"""Bind trial, shot and final reviews to actual local files. No aesthetic auto-approval."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from handoff import load_handoff, need, unique

def read(path):
    data=json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
    need(isinstance(data,dict),f"需要 JSON 对象 {path}")
    return data

def write(path, data):
    with path.open('x',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write('\n')
    print('已生成待审记录，需实际核对后填写', path)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def relative(base,name):
    need(isinstance(name,str) and bool(name.strip()) and not Path(name).is_absolute(), f'请填写相对路径 {name}')
    return (base/name).resolve()

def note(value,label):
    need(isinstance(value,str) and value.strip().lower() not in {'','待审','待核','todo','ok','合格','通过','pass','无','n/a','-'},
         f'{label} 需要具体观察或依据')

def decision(row,label,fields):
    need(row.get('passed') is True, f'{label} 未通过复核')
    for k in fields:note(row.get(k),f'{label} {k}')

def video(path):
    proc=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file','-select_streams','V:0',
        '-count_frames','-show_entries','stream=nb_read_frames','-of','json',str(path)],capture_output=True)
    need(proc.returncode==0,f'无法解码 {path}')
    tracks=json.loads(proc.stdout)['streams']
    need(tracks and int(tracks[0]['nb_read_frames'])>=2, f'无连续视频帧 {path}')
    return int(tracks[0]['nb_read_frames'])

def source(base, row, kind, key):
    clip=relative(base,row['file'])
    route=row.get('route')
    allowed=('wan','alternative','supplied') if kind=='acting' else ('wan','insert','alternative','supplied')
    need(route in allowed, f'{key} 的 route 必须为 {allowed}')
    sig={'id':key,'route':route,'sha256':digest(clip)}
    if route=='wan':
        # Final lips, lettering or grading can be downstream of a raw silent Wan take.
        raw=relative(base,row['raw']) if row.get('raw') else clip
        log=raw.with_suffix('.wan.json')
        m=read(log)
        need(m['id']==key and m['sha256']==digest(raw) and m['frames']==video(raw),
             f'{key} 与原生成记录不匹配')
        sig.update(raw=m['sha256'],record=digest(log))
    else:
        note(row.get('basis'),f'{key} 交代素材来源、制作方式或选用理由')
        sig['basis']=row['basis']
    return sig

def trial_record(script, path, row=None):
    d=load_handoff(script)
    key=d['trial']
    shot=next(r for r in d['shots'] if r['id']==key)
    new=row is not None
    if not new: row=read(path)
    sig=source(path.parent,row,shot['kind'],key)
    sig.update(story=digest(script),frame_count=video(relative(path.parent,row['file'])))
    if new:
        write(path,dict(**row,binding=sig,goal=shot['must_show'],avoid=shot['avoid'],
                        movement='',continuity='',hook='',passed=False))
    else:
        need(row['binding']==sig,'试拍素材或交接版本有变化，请复验试镜')
        decision(row,'试镜 '+key,['movement','continuity','hook'])
    return sig

def check_review(plan,p,d,create=False):
    base=plan.parent
    story=relative(base,p['handoff'])
    need(all(p[k]==d[k] for k in ('width','height','fps','kind')), '正式画幅、帧率或类别与交接表不符')
    need([x['id'] for x in p['shots']]==[x['id'] for x in d['shots']], '镜头须与交接表逐镜对应且顺序相同')
    pilot=relative(base,p['trial_review'])
    trial=trial_record(story,pilot)
    report=relative(base,p['review'])
    shots=[]
    for item,ref in zip(p['shots'],d['shots']):
        sig=source(base,item,ref['kind'],item['id'])
        if ref['kind']=='acting' and sig['route'] in ('alternative','wan'):
            need(trial['route']==sig['route'], '更换表演路线后要为新路线单独试拍')
        shots.append(dict(binding=sig, goal=ref['must_show'], avoid=ref['avoid'],evidence='',passed=False))
    takes=[dict(id=line['id'],sha256=digest(relative(base,line['file'])),listening='',lip_sync='',passed=False)
           for line in p['lines']]
    recipe=dict(plan=digest(plan),story=digest(story),pilot=digest(pilot),
                beds=[digest(relative(base,b['file'])) for b in p.get('beds',[])])
    if create:
        write(report,dict(binding=recipe,shots=shots,takes=takes,independent_review='',passed=False))
        return
    review=read(report)
    need(review['binding']==recipe,'剪辑、底音、原稿或试拍记录已变，更新审片记录后再导出')
    for key,expected,criteria in [('shots',shots,['evidence']),('takes',takes,['listening','lip_sync'])]:
        actual=review[key]
        need(len(actual)==len(expected), '复核数量错误 '+key)
        for got,want in zip(actual,expected):
            ident=want['binding']['id'] if key=='shots' else want['id']
            need(all(got[k]==v for k,v in want.items() if k not in criteria+['passed']), f'{ident} 版本或复核内容不符')
            decision(got,ident,criteria)
    decision(review,'独立审片',['independent_review'])

def export_binding(plan,p,path):
    srt=path.with_suffix('.srt')
    need(not (p['lines'] and p.get('subtitles',True)) or srt.is_file(), '缺正式字幕文件')
    return dict(video=digest(path),plan=digest(plan),review=digest(relative(plan.parent,p['review'])),
                subtitles=digest(srt) if srt.exists() else None)

def final(plan,p,d,path,verify):
    check_review(plan,p,d)
    binding=export_binding(plan,p,path)
    need(binding==read(path.with_suffix('.export.json')), '请使用本版清单正式导出的原视频与字幕')
    proof=path.with_suffix('.qc.json')
    secs=sum(r['frames'] for r in p['shots'])/p['fps']
    cmd=[sys.executable,'-B',str(Path(__file__).with_name('check_video.py')),str(path),
        '--size',f"{p['width']}x{p['height']}",'--expected-seconds',str(secs)]
    if p['lines'] or p.get('beds'):cmd.append('--require-audio')
    result=subprocess.run(cmd,capture_output=True)
    info=json.loads(result.stdout)
    need(result.returncode==0 and info.get('ok'), '技术检查失败 '+str(info.get('errors')))
    need(video(path)==sum(r['frames'] for r in p['shots']),'最终视频帧数不符')
    if not verify:
        write(proof,dict(binding=binding,technical=info,playback='',silent_view='',audio='',cuts='',passed=False))
    else:
        doc=read(proof)
        need(doc['binding']==binding,'终片或审片材料有修改，请重新检查')
        decision(doc,'终片',['playback','silent_view','audio','cuts'])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    subs=ap.add_subparsers(dest='mode',required=True)
    for name in ('trial-new','trial-check'):
        a=subs.add_parser(name)
        a.add_argument('story',type=Path)
        a.add_argument('record',type=Path)
        if name=='trial-new':
            a.add_argument('clip',help='相对试拍记录的文件名')
            a.add_argument('--route',default='wan')
            a.add_argument('--basis',default='')
            a.add_argument('--raw',help='后期加工前的原始 Wan 片，相对试拍记录')
    for name in ('new','check','final-new','final-check'):
        a=subs.add_parser(name)
        a.add_argument('plan',type=Path)
        if name.startswith('final'):a.add_argument('movie',type=Path)
    a=ap.parse_args()
    if a.mode.startswith('trial'):
        row=dict(file=a.clip,route=a.route,basis=a.basis,raw=a.raw) if a.mode=='trial-new' else None
        trial_record(a.story.resolve(),a.record.resolve(),row)
    else:
        path=a.plan.resolve()
        p=read(path)
        d=load_handoff(relative(path.parent,p['handoff']))
        if a.mode.startswith('final'):final(path,p,d,a.movie.resolve(),a.mode=='final-check')
        else:check_review(path,p,d,create=a.mode=='new')
    if a.mode.endswith('check'):print('记录完整且版本一致。仍以实际看听结论为准。')

if __name__=='__main__':
    try:main()
    except (KeyError,TypeError,ValueError,OSError,AttributeError) as exc:sys.exit('复核未通过 '+str(exc))
