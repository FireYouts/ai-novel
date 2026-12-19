"""Portable, versioned storyboard workflow. Run 'python storyboard.py -h'."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from tempfile import TemporaryDirectory

import director
import native
from native.core import asset, require

BASE = Path(__file__).resolve().parent
EP = Path(native.EPISODE)
DECISIONS = Path('drafts/sage/decisions.json')
SCHEMA = 'ai-storyboard/1'
LABELS = {'novel':'小说', 'script':'剧本'}


def read(f):
    text = f.read_text(encoding='utf-8-sig')
    require(text.strip(), f'{f} 为空')
    return text


def write(f, content):
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False, indent=2)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content.rstrip()+'\n', encoding='utf-8', newline='\n')


def fingerprint(data):
    return director.digest(json.dumps(data, ensure_ascii=False, sort_keys=True))


def file_hash(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def manifest(root, title, inputs, brief='', frames=None):
    meta = dict(schema=SCHEMA, title=title, fps=24, brief=brief, frames=frames, inputs=inputs)
    write(root/'project.json', meta)
    return meta


def create(root, novel=None, script=None, title=None, brief='', seconds=None):
    require(novel or script, '至少提供 --novel 或 --script')
    require(not root.exists(), f'已有目录 {root}，请用原任务续做或指定新目录')
    frames = None
    if seconds is not None:
        require(seconds.is_finite() and seconds > 0, '--seconds 应为正数')
        frames = int((seconds * 24).to_integral_value(rounding=ROUND_HALF_UP))
        require(frames, '时长不足一帧')
    submitted = {}
    for kind, f in [('novel', novel), ('script', script)]:
        if f is None:
            continue
        require(f.is_file() and f.stat().st_size, f'输入缺失或为空 {f}')
        name = f'inputs/{LABELS[kind]}{f.suffix.lower()}'
        submitted[kind] = dict(file=name, original=f.name, sha256=file_hash(f))
    root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as temp:
        staged = Path(temp)/'new'
        for kind, info in submitted.items():
            target = staged/info['file']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(novel if kind=='novel' else script, target)
        manifest(staged, title or root.name, submitted, brief, frames)
        (staged/EP).mkdir(parents=True)
        (staged/DECISIONS.parent).mkdir(parents=True)
        staged.rename(root)
    print(f"已建档 {root} · " + ('沿用剧本' if script else '从小说改编'))


def intake(root):
    data = director.load(root/'project.json')
    require(data.get('schema') == SCHEMA and data.get('fps') == 24, '不支持的工作版本或帧率')
    inputs = data['inputs']
    require(inputs and set(inputs) <= set(LABELS), '未登记小说或剧本')
    for kind, info in inputs.items():
        f = asset(root, info['file'])
        require(f.parent == (root/'inputs').resolve() and f.is_file(), '原件须保存在 inputs 下')
        require(file_hash(f) == info['sha256'], f'{LABELS[kind]}原件已变更，请新建版本')
    require(data['frames'] is None or type(data['frames']) is int and data['frames']>0, '约定帧数无效')
    return data


def inspect(root, final=False):
    meta = intake(root)
    text = read(asset(root, EP/'剧本.md'))
    source = meta['inputs'].get('script',{}).get('file')
    report = native.check(root, script_source=source, frames=meta['frames'])
    choices = director.load(asset(root, DECISIONS))
    advice, rules = director.decisions(text, choices, report['shots'])
    adaptation = read(asset(root,'drafts/改编.md')) if 'novel' in meta['inputs'] and not source else ''
    report.update(title=meta['title'], choices=choices, rules=rules, project=meta,
                  adaptation=adaptation, advice=advice)
    # Fingerprint only the work under review. Review comments and paths are not creative inputs.
    report['version'] = fingerprint(dict(project=meta, choices=choices, rules=rules, adaptation=adaptation,
        texts=[read(asset(root, EP/name)) for name in native.DOCS], directing=report['directing']))[:16]
    if final:
        read(asset(root,'drafts/复核.md'))
        report['review'] = native.review(root/'drafts')
        review_text = read(asset(root,'drafts/审查.md'))
        ids = re.findall(r'(?m)^- 版本：[ \t]*([a-f0-9]{16})[ \t]*$',review_text)
        require(ids == [report['version']], '审查稿与当前版本不符。请用 check 查看版本，复核实际修改后更新审查稿。')
    return report


def summary(r):
    n = r['frames']
    print(f"{r['title']} · {len(r['shots'])} 镜 · {n} 格 / {n/24:.3f} 秒 · {len(r['speech'])} 句对白")
    print(f"- 版本：{r['version']}")
    for message in r['warnings']:
        print('请复查　'+str(message))


def export(root):
    import output
    report = inspect(root, final=True)
    parent = asset(root,'exports')
    parent.mkdir(exist_ok=True)
    seq = 1 + max([int(f.name[1:]) for f in parent.iterdir() if re.fullmatch(r'v[0-9]+',f.name)] or [0])
    dest = parent / f'v{seq:03}'
    with TemporaryDirectory(dir=parent) as temp:
        draft = Path(temp)/'draft'
        output.build(root, draft, report)
        # Do not deliver a mixture of files if the board changed while rendering.
        require(inspect(root, final=True) == report, '导出时稿件发生变化，请复核')
        draft.rename(dest)
    summary(report)
    print('已导出',dest/'分镜审阅.html')
    return dest


def main():
    parser = argparse.ArgumentParser(description='小说、剧本 → 导演处理 → 可审阅的文字分镜与分镜脚本')
    p = parser.add_subparsers(dest='command',required=True)
    for name, desc in [('new','接收小说、剧本或两者'),('generate','在单独的临时目录调用已登录的 Codex CLI 制作新稿'),
                       ('lines','工作剧本原行及摘要'),('outline','从分镜生成导演表空稿'),
                       ('check','检查三稿、取舍和导演表'),('export','验证审查结论，导出下一版')]:
        cmd = p.add_parser(name, help=desc)
        cmd.add_argument('root', type=Path, help='任务目录')
        if name == 'new':
            cmd.add_argument('--novel', type=Path)
            cmd.add_argument('--script', type=Path)
            cmd.add_argument('--title')
            cmd.add_argument('--brief',default='')
            cmd.add_argument('--seconds', type=Decimal,help='只有要求锁定片长时才指定')
        if name == 'check':
            cmd.add_argument('--final',action='store_true',help='连同复核记录和审查结论一并检查')
            cmd.add_argument('--prompt',action='store_true',help='打印四维评审稿')
    q=p.add_parser('rules',help='查情景、规则、原镜或验库')
    q.add_argument('terms',nargs='*')
    q.add_argument('--pack',type=int)
    q.add_argument('--iterated',action='store_true')
    q.add_argument('--evidence',metavar='规则ID')
    q.add_argument('--verify',action='store_true')
    a=parser.parse_args()
    if a.command=='rules':
        if a.verify:
            return director.verify_library()
        if a.evidence:
            rule = director.catalog()[0].get(a.evidence)
            require(rule is not None, '规则编号无效')
            return director.evidence(rule,show=True)
        return director.search(a.terms,a.iterated,a.pack)
    root=a.root.resolve()
    if a.command=='new':
        create(root,a.novel,a.script,a.title,a.brief,a.seconds)
    elif a.command=='generate':
        from generate import generate
        generate(root, intake(root))
        export(root)
    elif a.command=='export':
        export(root)
    elif a.command=='check':
        r=inspect(root,final=a.final)
        summary(r)
        if a.prompt:
            print(native.critic(r,root))
    elif a.command=='outline':
        print(json.dumps(native.outline(root),ensure_ascii=False,indent=2))
    elif a.command=='lines':
        text=read(asset(root,EP/'剧本.md'))
        print('script_sha256', director.digest(text))
        for i,row in enumerate(text.splitlines(),1):
            print(i,row)


if __name__=='__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf8')
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as exc:
        sys.exit(f'分镜工作室　{exc}')
