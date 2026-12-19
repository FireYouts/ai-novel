"""All reading formats are derived from the same validated 24 fps shot list."""
import csv
import re

import native
import viewer
from storyboard import EP, DECISIONS, read, write

METHODS = native.directing.METHODS


def timecode(frame):
    seconds, sub = divmod(frame, 24)
    minutes, second = divmod(seconds, 60)
    return f'{minutes:02}:{second:02}:{sub:02}'


def csv_value(value):
    # Keep prose inert when opened in a spreadsheet.
    text = str(value)
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) else value


def export_links(text):
    # Exported reading copies sit in one folder. Never duplicate unpublished manuscripts.
    text = text.replace('](剧集/EP001/', '](').replace('](sage/decisions.json)', '](decisions.json)')
    return re.sub(r'\[([^\]]+)\]\(\.\./inputs/([^)]*)\)', r'\1（原件 \2）', text)


def build(root, folder, report):
    drafts = root/'drafts'
    folder.mkdir(parents=True, exist_ok=False)
    for doc in native.DOCS:
        write(folder/doc, read(root/EP/doc))
    for doc in ['复核.md','审查.md','directing.json','critic.json']:
        content = read(drafts/doc)
        write(folder/doc, export_links(content) if doc.endswith(".md") else content)
    if report['adaptation']:
        write(folder/'改编.md', export_links(report['adaptation']))
    write(folder/'导演分镜.md', native.notes(report))
    write(folder/'导演取舍.md', report['advice'])
    write(folder/'decisions.json', read(root/DECISIONS))
    write(folder/'分镜.json', report)
    write(folder/'分镜审阅.html', viewer.render(report))
    write(folder/'评审提示.txt', native.critic(report,root))
    shots, choices = report['shots'], report['choices']['groups']
    lines = [f"# {report['title']} · 分镜脚本", '',
             f"{len(shots)} 镜　{report['frames']} 格　{report['frames']/24:.3f} 秒　24 fps　版本 {report['version']}",'',
             '[交互审阅](分镜审阅.html) · [工作剧本](剧本.md) · [视觉设定](视觉设定.md) · '
             '[原生分镜与首尾帧提示](分镜.md) · [导演取舍](导演取舍.md) · [审查意见](审查.md)', '',
             '时码为分、秒、帧。出点不含在本镜内。节拍格号从镜内 0 起。','']
    for note in report['warnings']:
        lines += [f'> 复核提示　{note}', '']
    parts = iter(report['directing']['scenes'])
    scene = None
    with (folder/'分镜表.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        writer = csv.writer(stream)
        writer.writerow('镜号 原始镜号 来源 入点 出点不含 首格 末格不含 格数 秒数 演出方式 目的 视线焦点 景别与机位 运镜 起点 动作 终点 声音 画面字 保持不变 运动部位 镜内节拍 切点 声音安排 道具与人物 导演组'.split())
        for shot,d in zip(shots, report['directing']['shots'], strict=True):
            sid=shot['id']
            if scene is None:
                scene=next(parts)
                lines += [f"## {sid} 至 {scene['through']}　{scene['change']}",'',scene['omit'],'',scene['color'],'']
            if scene['through']==sid:
                scene=None
            groups='、'.join(str(i) for i,g in enumerate(choices,1) if sid in g['shots'])
            entry, exit_ = timecode(shot['start']), timecode(shot['end'])
            span=shot['end']-shot['start']
            beats=' / '.join(f'{at} 格 {value}' for at,value in d['beats'])
            fixed, moving = '、'.join(d['fixed']), '、'.join(d['moving']) or '无画内运动'
            assets='、'.join(shot['assets'])
            method=METHODS[d['method']]
            writer.writerow(map(csv_value,[sid,shot['storyboard_id'],shot['source'],entry,exit_,
                shot['start'],shot['end'],span,round(span/24,6),method,shot['purpose'],d['focus'],
                shot['layout'],shot['camera'],shot['entry'],shot['action'],shot['exit'],shot['sound'],
                shot['overlay'],fixed,moving,beats,d['cut'],d['sound'],assets,groups]))
            lines += [f"### {sid}　{entry} → {exit_}　{span} 格 · {method}",'',
                      f"*{shot['source']}　导演组 {groups}*",'']
            fields=[('意图',shot['purpose']),('先看',d['focus']),('构图',shot['layout']),('机位变化',shot['camera']),
                    ('起势',shot['entry']),('表演',shot['action']),('落点',shot['exit']),
                    ('原声与对白',shot['sound']),('画面字',shot['overlay']),('稳定部分',fixed),
                    ('需要动的部分',moving),('理由',d.get('why') or d.get('reveal')),('镜内节拍',beats),
                    ('声音时机',d['sound']),('切点',d['cut']),('画面设定',assets)]
            for key,value in fields:
                if value:
                    lines += [f'- **{key}**　{value}']
            lines += ['']
    write(folder/'分镜脚本.md','\n'.join(lines))
