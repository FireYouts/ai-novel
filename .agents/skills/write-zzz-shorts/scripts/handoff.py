"""Validate the shared shorts/2 story and freeze it in a project directory."""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

def need(cond, msg):
    if not cond:
        raise ValueError(msg)

def unique(pairs):
    obj = {}
    for key, val in pairs:
        need(key not in obj, f"同一对象中重复的字段 {key}")
        obj[key] = val
    return obj

def field(row, k, label):
    v = row.get(k)
    need(isinstance(v, str) and v.strip() and v.strip()==v, f"{label} 需填写 {k}，去除首尾空白")
    return v

def idx(r, prefix, seen):
    key = field(r, 'id', prefix)
    need(re.fullmatch(prefix+r'[0-9]{2,}',key) and key not in seen, f"编号重复或格式错误 {key}")
    seen.add(key)
    return key

def interval(r, k):
    a,b = r.get('at'),r.get('end')
    need(all(type(x) in (int,float) and math.isfinite(x) for x in (a,b)) and 0<=a<b, f"{k} 起止时间错误")
    return a,b

def validate(d):
    need(isinstance(d,dict) and d.get('format')=='shorts/2', '需使用 shorts/2 交接表')
    for k in ('revision','title','hook','payoff','location'):
        field(d,k,'剧本')
    need(d.get('kind') in ('fan','original'), 'kind 应为 fan 或 original')
    for k in ('width','height','fps'):
        v=d.get(k)
        need(type(v) is int and v>0 and (v<=120 if k=='fps' else v%2==0), '请用正偶数宽高、1 到 120 的整数帧率')
    for k in ('cast','shots','expected_lines'):
        v=d.get(k)
        need(isinstance(v,list) and all(isinstance(x,dict) for x in v), f"{k} 必须为对象列表")
    roles=set()
    for r in d['cast']:
        name=field(r,'name','角色')
        need(name not in roles, '角色重复 '+name)
        roles.add(name)
        for k in ('look','acting'):field(r,k,name)
    shots=set()
    acting=set()
    last=0
    for r in d['shots']:
        key=idx(r,'S',shots)
        a,b=interval(r,key)
        need(abs(a-last)<.0001 and round(b*d['fps'])>round(a*d['fps']),f"{key} 镜头断开、重叠或不足一帧")
        last=b
        need(r.get('kind') in ('acting','insert'),f"{key} kind 应为 acting 或 insert")
        if r['kind']=='acting':acting.add(key)
        for k in ('start','action','finish','must_show','avoid','risk'):field(r,k,key)
    need(shots and d.get('trial') in (acting or shots), 'trial 需指向最高风险的表演镜头，纯物件片选关键插镜')
    need(not acting or roles,'表演镜头需提供角色信息')
    lines=set()
    prev=0
    for r in d['expected_lines']:
        key=idx(r,'D',lines)
        a,b=interval(r,key)
        need(a>=prev and b<=last+.0001, f"{key} 原文顺序颠倒或台词超出故事时长")
        prev=a
        need(field(r,'actor',key) in roles, f"{key} 说话人不在 cast 中")
        for k in ('listener','delivery','text'):field(r,k,key)
        need(not any(c in r['text'] for c in '\r\n'),f"{key} 正文一行，只保留可朗读的台词")
    return d

def load_handoff(path):
    return validate(json.loads(Path(path).read_text(encoding="utf-8-sig"),object_pairs_hook=unique))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--freeze',type=Path,help='写出新的交接表，不覆盖已有版本')
    args=p.parse_args()
    d=load_handoff(args.source)
    data=args.source.read_bytes()
    if args.freeze:
        data=(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
        args.freeze.parent.mkdir(parents=True,exist_ok=True)
        with args.freeze.open('xb') as f:f.write(data)
    print(json.dumps(dict(title=d['title'],revision=d['revision'],shots=len(d['shots']),lines=len(d['expected_lines']),
        trial=d['trial'],seconds=d['shots'][-1]['end'],sha256=hashlib.sha256(data).hexdigest()),ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except (ValueError,TypeError,OSError) as e:sys.exit('交接检查未通过 '+str(e))
