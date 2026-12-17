"""Rebuild both editions using the eight approved takes. No generated reviews."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parents[1]
BASE = HERE.parent / 't-20261217-165543-d3a82dd2'
sys.path.insert(0, str(HERE.parents[2]))
from tools import tv_anime as tv, tv_anime_director as director, tv_anime_acting as acting


def publish_inputs(board):
    delivery = tv.verify(BASE, board, 'v001')
    missing = ('inputs/dialogue', 'inputs/sync', 'inputs/previs', 'inputs/mix.wav',
               'inputs/animated.mp4', 'drafts/film/timings.json',
               'drafts/board.json', 'drafts/acting.json', 'results/acting.json',
               'revisions/animatic', 'revisions/pilot')
    names = list(missing) + ['results/' + row['id'] for row in delivery['edit']['shots']]
    for name in names:
        src, dst = BASE / name, HERE / name
        if src.is_dir():
            if not dst.exists():
                shutil.copytree(src, dst)
        elif not dst.exists():
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, dst)
    tv.require(tv.READ(HERE/'drafts/board.json') == board, '分镜变化')
    tv.require(tv.digest(HERE/'inputs/animated.mp4') == tv.READ(HERE/'inputs/sync/split.json')['inputs']['video_sha256'],
               '合成母带与选片不符')
    tv.require(acting.status_for_board(HERE, board)['status']=='current', '表演资料失效')
    tv.require(tv.edl(HERE, board) == delivery['edit'], '拍次、审片、选段或声音变化')
    tv.WRITE(HERE / 'drafts/cuts.json', tv.READ(BASE/'results/finish.json')['history_reset'])
    return delivery


def replay():
    board = tv.READ(BASE / 'drafts/board.json')
    tv.check(board)
    ref = publish_inputs(board)
    stats = {}
    dest = HERE/'exports/V36'
    tv.require(not dest.exists() and not (HERE/'exports/v001').exists(), '请保留已有成片')
    with TemporaryDirectory() as folder:
        control = Path(folder)
        for name in ('inputs', 'results', 'drafts'):
            shutil.copytree(HERE/name, control/name)
        shutil.copyfile(BASE/'workflow.snapshot.json', control/'workflow.snapshot.json')
        for label, root in [('V36',control), ('V37',HERE)]:
            started = time.monotonic()
            out = tv.cut(root, board)
            path = Path(out['candidate']).parent
            tv.require(tv.READ(path/'edit.json') == ref['edit'], '剪辑依据变化')
            if label == 'V36':
                shutil.copytree(path, dest)
            stats[label] = dict(seconds=round(time.monotonic()-started,2), media=out['media'])
            print(label, stats[label], flush=True)
    tv.WRITE(HERE/'results/renders.json', dict(baseline=BASE.name, edits=ref['edit'], runs=stats))
    for shot in ref['edit']['shots']:
        director.pack(HERE, shot['id'], shot['version'])
    director.pack(HERE, 'film', 'v001')
    print('Inspect the new masters before signing any review.')


if __name__ == '__main__':
    replay()
