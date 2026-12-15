"""Exact 30 Hz source-to-60 Hz edit. Every output frame is based on one supplied 2D drawing."""
import csv
import json
from pathlib import Path
from verify import ROOT, FPS, FRAMES, START_MS, OUT, frame

SRC = ROOT/'inputs/日陨之前.mp4'
MP4 = ROOT/'exports/挽昼-全程2D-横屏.mp4'
EDL = OUT/'全程2D剪辑表.json'
MAP = OUT/'全程2D逐帧来源.csv'
CHECK = OUT/'全程2D核验.json'
SHEET = OUT/'全程2D抽帧.jpg'
COVER = OUT/'全程2D封面.jpg'
shots = []

def take(ms,name,a,b,left=148,full=False):
    start=frame(ms)
    if shots:
        assert start>shots[-1]['start']
        shots[-1]['end']=start
    crop=[left,138,1624,712] if not full else [52,138,1816,796]
    shots.append(dict(id=len(shots)+1, title=name, start=start, end=FRAMES,
                      first=a,last=b,rect=crop))

# All source indices inclusive. Internal boundaries can be timing marks within a single take.
take(0,    '睁眼',                    5013,5043,192)
take(585,  '林德薇恩俯身',             5044,5065,55)
take(1170, '两人视线相接',             5110,5132,178)
take(1755, '转身',                    5133,5153,178)
take(2345, '牵起手奔跑',               5154,5177,178)
take(2930, '蓝瞳占满画面',             5178,5203,178)
take(3515, '德蕾琪娜与林德薇恩打开门', 5204,5234,146)
take(4100, '迎光出门',                5280,5310,147)
take(4685, '剪影由蓝转金',             5739,5772,142)
take(5270, '同伴从身边跑过',           5806,5840,148)
take(5855, '艾尔妲察觉异样',           6227,6244,140)
take(6440, '身后红影浮现',             6245,6266,78)
take(7035, '红影近景',                6316,6327)
take(7325, '逆光回头',                6611,6645,163)
take(8205, '瞳孔收紧',                6646,6676,172)
take(8790, '提步，低音留空',           6695,6720,154)

# The first hint of blue is the anticipation at 561. The white impact lands at 562.
# From the step to the explosion this is one continuous run, with no source time jumps.
take(9370, '踏地，蓝白笔触破开',       6721,6750,154)
take(10540,'发丝掠过画面',             6751,6765,167)
take(11125,'从暗面转身',               6766,6793,102)
take(11715,'侧身站定，光点汇聚',        6794,6827,55)
take(12885,'星芒收束',                6828,6856,55)
take(14055,'黑白冲击帧',              6857,6865,55)
take(14350,'蓝焰展开',                6866,6898,55)
take(15520,'蓝焰横扫',                6899,6933,55)
take(16395,'红潮取代蓝焰',             6934,6967)
take(17270,'红影冲来',                6968,7004)
take(18005,'两色相遇',                7005,7041)
take(18740,'从红潮中突围',             7042,7055)
take(19325,'目光抬起',                7056,7077)
take(20495,'瞳孔由金转白',             7078,7096)
take(21085,'光线落下',                7097,7108)
take(21375,'地面一亮',                7109,7125,full=True)
take(21960,'红影裂开',                7126,7151,full=True)
take(22840,'回到蓝色剪影',             7152,7166,full=True)
take(23425,'黑白反相',                7167,7176,full=True)
take(23720,'蓝光从脚下迸开',           7177,7210,full=True)
take(24890,'碎片向外散开',             7211,7242,full=True)

# Return to the two waiting characters, then the answering smile.
take(25770,'光中回望同伴',             6371,6405,132)
take(26355,'同伴回首',                 6406,6466,150)
take(27820,'微笑，挽昼题字',           5946,6040,6)

def source_index(q,n):
    out=q['end']-q['start']-1
    return q['first']+((n-q['start'])*(q['last']-q['first'])+out//2)//out

def write_plan(shots, edl, ledger):
    assert shots[0]['start']==0 and shots[-1]['end']==FRAMES
    assert all(4965<=s['first']<=s['last']<=7242 for s in shots)
    data=dict(video=SRC.relative_to(ROOT).as_posix(),music='inputs/FUNK MANDALA.m4a',
              fps=FPS,frames=FRAMES,music_offset_ms=START_MS,source_fps=30,
              convention='帧号从零起。输出 start 含、end 不含，输入 first、last 均含。rect 为图像区的 x、y、宽、高。',
              shots=shots)
    edl.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    with ledger.open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['输出帧','成片秒','段号','源片','源帧','源片秒','原曲秒'])
        for s in shots:
            for i in range(s['start'],s['end']):
                k=source_index(s,i)
                out.writerow([i,f'{i/60:.6f}',s['id'],SRC.name,k,f'{k/30:.6f}',f'{START_MS/1000+i/60:.6f}'])

def plan():
    write_plan(shots, EDL, MAP)

if __name__=='__main__':
    plan()
