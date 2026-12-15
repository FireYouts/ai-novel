"""Verify the saved movie and stems with independent decodes, including both song excerpts."""
import csv
import json
import sys
from pathlib import Path
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'t-20261215-125232-d97945df'))
import verify_backlight as base
import verify_eclipse as video
import verify_sound as sound
from verify_afterglow import expected_luma
from verify_flat import SRC, SOURCE, ORIGINAL, digest, samples

EX, OUT=ROOT/'exports',ROOT/'results'
MOVIE=EX/'挽昼-逆光-21秒短剪.mp4'
EDL=OUT/'剪辑表.json'
FRAMES=1307
N=FRAMES*800
HITS=[317,458,598,879,1143]


def ledger(layout,checks):
    edl=json.loads(EDL.read_text(encoding='utf8'))
    with (OUT/'逐帧来源.csv').open(encoding='utf-8-sig',newline='') as file:
        rows=list(csv.DictReader(file))
    assert len(rows)==FRAMES==edl['frames'] and edl['source_fps']==30 and edl['fps']==60
    assert (ROOT/edl['video']).resolve()==SRC and (ROOT/edl['music']).resolve()==SOURCE
    markers=[]
    keys=[]
    natural=0
    for q,s in zip(edl['shots'],layout,strict=True):
        a,b,first,last=q['start'],q['end'],q['first'],q['last']
        assert q['type']=='source' and 4965<=first<=last<=7242
        x,y,w,h=q['rect']
        # The subtitle-free finale uses the taller drawing area below the usual text limit.
        assert 0<=x<x+w<=1920 and 119<=y<y+h<=(934 if 7109<=first<=last<=7242 else 850)
        assert b-a>=2*(last-first+1)
        if q['natural']:
            assert b-a==2*(last-first+1)
            natural+=b-a
        for i in range(a,b):
            r=rows[i]
            k=first+int((i-a)*(last-first)/(b-a-1)+.5)
            timestamp=(3823600+800*i+(224882 if i>=599 else 0))/48000
            assert (int(r['输出帧']),int(r['段号']),r['源片'],int(r['源帧']))==(i,s['镜号'],SRC.name,k)
            assert max(abs(float(r['成片秒'])-i/60),abs(float(r['源片秒'])-k/30),
                       abs(float(r['原曲秒'])-timestamp))<1e-6
            if q['natural']:
                assert k==first+(i-a)//2
            keys.append(k)
            markers.append({'镜号':i,'抽帧':i,'源片抽帧':k,'源片裁切':q['rect']})
    orig=samples(SRC,30,markers,True)
    export=samples(MOVIE,60,markers,False)
    errors=[]
    for i,k in enumerate(keys):
        x=68 if i>=1143 else 0
        errors.append(float(np.mean(abs(expected_luma(orig[i][:,x:],i,k)-(export[i][:,x:]-16.)))))
    for q in layout:
        i=q['抽帧']
        x=68 if i>=1143 else 0
        q['中点相关']=round(float(np.corrcoef(orig[i][:,x:].ravel(),export[i][:,x:].ravel())[0,1]),6)
    checks['原始上传画面']=digest(SRC)==ORIGINAL
    checks['画面逐帧比对']=len(keys)==FRAMES and max(errors)<12 and min(q['中点相关'] for q in layout)>.85
    for name,a,b,first in [('开场',0,36,7054),('牵手',70,176,5123),('踏地',265,317,6695),
                           ('推门',686,740,5209),('回望行走',1021,1091,6371),('微笑',1143,1307,5946)]:
        checks[name+'原速']=np.array_equal(keys[a:b],first+np.arange(b-a)//2)
    return dict(帧数=len(keys),原速帧数=natural,画面最大平均灰阶差=round(max(errors),4),
                逐帧平均灰阶差=round(float(np.mean(errors)),4),加速片段数=0)


def pictures(layout,checks):
    initial=video.accents
    def hit_check(gray,pts,segments):
        source=[84.945,87.2875,94.315,99.,103.395]
        times=[round((t-(3823600+(224882 if idx>=2 else 0))/48000)*1000) for idx,t in enumerate(source)]
        with patch.multiple(video,BEATS=times,START_MS=0):
            items=initial(gray,pts,segments)
        for i,t in zip(items,source):
            i['原曲秒']=t
        return items
    with patch.object(video,'accents',hit_check),patch.multiple(base,MOVIE=MOVIE,OUT=OUT,HITS=HITS,FRAMES=FRAMES):
        report=base.pictures(layout,checks)
    checks['五处画面峰值对拍']=all(x['局部峰值偏差帧']==0 for x in report['主切点'])
    checks['眨眼结尾无黑帧']=not report['全黑帧号']
    return report


def tracks(checks):
    paths=[EX/f'逆光短剪-{t}.flac' for t in ['混音','配乐','音效']]+[MOVIE]
    with patch.object(sound,'SAMPLES',N):
        raw=[sound.pcm(p) for p in paths]
    with patch.object(sound,'SAMPLES',N+224882):
        song=sound.pcm(SOURCE,3823600)
    info=[sound.inspect_track(p,x) for p,x in zip(paths,raw)]
    master,music,fx,aac=raw
    a,b=478352,478928
    # Align parts on their own, excluding the twelve millisecond crossfade.
    offsets=[sound.alignment(music[:a],song[:a]),sound.alignment(music[b:],song[b+224882:]),
             sound.alignment(aac,master)]
    x,y=song[a:b],song[a+224882:b+224882]
    w=(.5-.5*np.cos(np.linspace(0,np.pi,576)))[:,None]
    ref=x*(1-w)+y*w
    stitch=float(np.corrcoef(ref.ravel(),music[a:b].ravel())[0,1])
    span=music[a-480:b+480]
    delta=float(abs(np.diff(span,axis=0)).max())
    err=float(abs(master.astype(float)-music-fx).max())
    checks.update({'成片与分轨音频规格': all(s['采样率']==48000 and s['声道数']==2 and s['音轨起点秒']==0
                      and abs(s['容器样本数_每声道']-N)<=1 for s in info) and info[-1]['编码']=='aac'
                      and all(s['位深']==24 for s in info[:3]),
                   '无损分轨相加还原混音':err<=2**-22 and sound.rms_db(fx)>-80,
                   '片头片尾配乐与成片同步':all(abs(t['偏移样本'])<=1 and min(t['左右相关系数'])>.97 for t in offsets),
                   '拼接处淡变吻合':stitch>.995 and delta<.45,'真峰值余量':info[-1]['真峰值dBTP']<=-1})
    return dict(各轨=info,前段对原曲=offsets[0],后段对原曲=offsets[1],编码对混音=offsets[2],
                交叉区波形相关=stitch,交叉区最大相邻采样差=delta,分轨相加误差=err)


if __name__=='__main__':
    with patch.multiple(video,FRAMES=FRAMES,EDL=EDL):
        layout=video.read_layout()
    checks={}
    frames=ledger(layout,checks)
    visual=pictures(layout,checks)
    sound_stats=tracks(checks)
    report=dict(通过=all(checks.values()),文件=MOVIE.name,sha256=digest(MOVIE),检查=checks,
                来源比对=frames,视频=visual,音频=sound_stats,分段抽帧=layout)
    (OUT/'核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print([k for k,x in checks.items() if not x] or '通过',frames,sound_stats['各轨'][-1])
    raise SystemExit(int(not report['通过']))
