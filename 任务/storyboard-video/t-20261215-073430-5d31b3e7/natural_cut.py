"""Fifth cut. One source exposure always occupies exactly two frames in natural takes."""
import argparse
from pathlib import Path

from flat_cut import SRC, source_index, write_plan
from verify import FRAMES, ROOT, OUT

MP4 = ROOT / 'exports/挽昼-自然动作-横屏.mp4'
EDL = OUT / '自然动作剪辑表.json'
MAP = OUT / '自然动作逐帧来源.csv'
CHECK = OUT / '自然动作核验.json'
SHEET = OUT / '自然动作抽帧.jpg'
COVER = OUT / '自然动作封面.jpg'
SOFTEN = True
GAIN_DB = -3.5
shots = []


def take(name, a, b, left=148, *, until=None, wide=False):
    start = shots[-1]['end'] if shots else 0
    length = (b-a+1)*2
    end = start + length if until is None else until
    rect = [52,138,1816,796] if wide else [left,138,1624,712]
    assert start < end <= FRAMES and end-start >= b-a+1
    shots.append(dict(id=len(shots)+1, title=name, start=start, end=end, first=a,
                      last=b, rect=rect, natural=until is None, speed=round(length/(end-start),5)))


# The first clean closure after the greeting is frame 5061. A single continuous
# reverse angle then carries the handoff, run and iris, with no internal retime.
take('睁眼', 5014,5030,192)
take('俯身，闭口', 5045,5061,55)
take('对视，转身', 5117,5141,178)
take('牵手奔跑', 5142,5177,178)
take('蓝瞳', 5178,5187,178)
take('开门，暖光透入', 5217,5234,146)
take('门外冷光', 5286,5302,147)
take('同行剪影', 5748,5762,142)
take('同伴跑过前景', 5819,5838)
take('察觉异样', 6227,6244,140)
take('身后红影', 6245,6256,78)
take('红影近景', 6316,6324)
take('逆光回头', 6620,6645,163)
take('瞳孔收紧', 6646,6660,172)
take('提步，触地', 6695,6720,154)
assert shots[-1]['end'] == 562

# Continuous source motion through the action. Breathing room is taken from
# light, flame and graphic silhouettes. The turn and face play at 30 Hz.
take('蓝白笔触破开', 6721,6750,154)
take('发丝掠过', 6751,6765,167)
take('从暗面转身', 6766,6793,102)
take('侧身站定', 6794,6827,55)
take('星光收束', 6828,6856,55,until=843)
take('黑白冲击', 6857,6865,55)
take('蓝焰展开', 6866,6898,55)
take('蓝焰横扫', 6899,6933,55,until=979)
take('由蓝至红', 6934,6967,until=1028)
take('红潮', 6968,7004,until=1076)
take('两色相遇', 7005,7041,until=1124)
take('突围', 7042,7055)
take('抬眼', 7056,7077)
take('星光点亮虹膜', 7078,7096,until=1248)
take('落光', 7097,7108,until=1282)
take('光落地面', 7109,7125,wide=True)
take('红影裂开', 7126,7151,until=1371,wide=True)
take('蓝色剪影', 7152,7166,until=1406,wide=True)
take('反相', 7167,7176,wide=True)
take('蓝光迸开', 7177,7210,wide=True)
take('碎片散开', 7211,7242,until=1547,wide=True)

# Give the whole 35-frame walk to the wide shot, and borrow one beat from
# the following near-static reverse. Keep the title on the same musical hit.
take('光中回望，走向同伴', 6371,6405,132)
take('同伴回首', 6406,6431,150)
assert shots[-1]['end'] == 1669
take('微笑，挽昼题字', 5946,6027,6)


def plan():
    assert shots[-1]['end'] == FRAMES
    for s in shots:
        if s['natural']:
            for i in range(s['start'],s['end']):
                assert source_index(s,i) == s['first'] + (i-s['start'])//2
    write_plan(shots, EDL, MAP)


if __name__ == '__main__':
    import sys
    from flat_film import export
    parser = argparse.ArgumentParser()
    parser.add_argument('--proof', type=Path)
    parser.add_argument('--phase', type=float, default=.48)
    parser.add_argument('--cpu-encode', action='store_true')
    args = parser.parse_args()
    export(args.proof, args.phase, args.cpu_encode, cut=sys.modules[__name__])
