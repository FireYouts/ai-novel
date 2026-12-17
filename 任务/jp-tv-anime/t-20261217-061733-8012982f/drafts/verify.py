"""Check the viewing copy and the motion of separate regions on the final E cut."""
from pathlib import Path
import json
import hashlib
import subprocess as sp
import numpy as np
from audit_motion import FILES, FF, FRAMES, TASK, correlation
from compare import W, H, FPS, RATE, check

REGIONS = {
    "S01_face": [0, 54, 144,38,321,176],
    "S01_tips": [0, 54, 332,84,415,175],
    "S03_head": [177, 248, 102,74,201,162],
    "S03_right": [177, 248, 199,88,239,160],
    "S03_left": [177, 248, 70,100,115,176],
    "S03_scarf": [177, 248, 211,165,381,288]
}


def series(path):
    raw=sp.check_output([*FF,'-i',path,'-vf','scale=512:288:flags=area,format=yuv420p,extractplanes=y',
                         '-an','-f','rawvideo','-'])
    arr=np.frombuffer(raw,np.uint8).reshape(FRAMES,288,512)
    vals={}
    for name,(start,stop,x,y,x1,y1) in REGIONS.items():
        patch=arr[start:stop,y:y1,x:x1].astype(np.int16)
        vals[name]=np.abs(np.diff(patch,axis=0)).mean((1,2))
    return vals


def regions():
    series_by_key={k:series(FILES[k]) for k in 'ADE'}
    stats={}
    for key,(a,b,*_) in REGIONS.items():
        av,dv,ev=[series_by_key[v][key] for v in 'ADE']
        excess=int(np.argmax(ev-av))
        stats[key]=dict(r_A=correlation(ev,av),r_D=correlation(ev,dv),
                        peaks_A_D_E=[int(np.argmax(s))+a+1 for s in (av,dv,ev)],
                        new_pauses=(np.flatnonzero((av>1)&(ev<.1))+a+1).tolist(),
                        max_increase=dict(frame=excess+a+1, A=round(av[excess],4), E=round(ev[excess],4)))
    return stats


def sound(path):
    return np.frombuffer(sp.check_output([*FF,'-i',path,'-map','0:a:0','-ac','1',
        '-ar',str(RATE),'-f','f32le','-']),dtype='<f4')


def viewing_copy():
    path=TASK/'exports/compare.mp4'
    check(path,W,H,3*FRAMES,sound=True)
    sp.run([*FF,'-i',path,'-f','null','-'],check=True)
    pts=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                    'frame=best_effort_timestamp_time','-of','json',path]))['frames']
    times=np.array([float(f['best_effort_timestamp_time']) for f in pts])
    err=np.max(np.abs(times-np.arange(3*FRAMES)/FPS))
    assert err<.00001
    size=FRAMES*RATE//FPS
    av=sound(FILES['A'])[:size]
    c=sound(path)[:3*size].reshape(3,size)
    cc=[correlation(av,t) for t in c]
    assert min(cc)>.99
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), resolution=[W,H],
                frames=len(pts), max_pts_error_s=round(err,9), audio_samples_per_pass=size,
                audio_r_A=cc)


def main():
    stats=regions()
    master=json.loads((TASK/'results/motion.json').read_text(encoding='utf-8-sig'))['versions']
    for k,v in master.items():
        assert v['sha256']==hashlib.sha256(FILES[k].read_bytes()).hexdigest()
        assert v['same_aac_as_A'] and v['motion']['top2_match_expected_cuts']
    for s in master['E']['held'].values():
        assert s['peak']<.1, 'Recheck the overlay clock and hold positions'
    d=dict(viewing_copy=viewing_copy(), roi=REGIONS, results=stats,
           method='FFmpeg area 512×288 Y。区域参数为首帧、尾帧（不含）、左上和右下坐标（不含）。镜内连续帧亮度差绝对均值序列与 A、D 计算皮尔逊相关。另列 A 帧差大于 1 而 E 低于 0.1 的帧对，以筛查意外停帧。帧号为后一帧。对照片各遍与 A 解码单声道后比较采样相关。')
    dest=TASK/'results/verification.json'
    dest.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(d['viewing_copy'])
    for k,v in stats.items():
        print(k,v)


if __name__ == '__main__':
    main()
