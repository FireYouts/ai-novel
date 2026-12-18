"""对实际展示片逐帧解码。排除时码栏，量测有效画幅，另比对临时轨和 AAC 的起止。"""
import json
import hashlib
import subprocess
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def pcm(path,*options):
    return subprocess.check_output(['ffmpeg','-loglevel','error','-xerror','-nostdin','-threads','3',
                                    '-i',str(path),*options,'pipe:1'])

def check(version='v003'):
    out=ROOT/'revisions/animatic'/version
    movie=out/'animatic.mp4'
    board=read(ROOT/'drafts/board.json')
    time=read(out/'timeline.json')
    assert hashlib.sha256(movie.read_bytes()).hexdigest()==time['media']['sha256']
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
                  'stream=codec_name,nb_frames,start_time,duration,sample_rate,channels,r_frame_rate',
                  '-of','json',str(movie)]))['streams']
    assert [s['codec_name'] for s in probe]==['h264','aac']
    assert all(float(s['start_time'])==0 and float(s['duration'])==160 for s in probe)
    assert probe[0]['r_frame_rate']=='24/1' and probe[1]['sample_rate']=='48000'
    video=pcm(movie,'-an','-vf','crop=1280:540:0:96,scale=160:68:flags=area','-pix_fmt','gray','-f','rawvideo')
    images=np.frombuffer(video,dtype=np.uint8).reshape((-1,68,160))
    assert len(images)==time['frames']==board['edit_frames']==3840
    black=np.where(images.max(axis=(1,2))<10)[0].tolist()
    assert black==[3836,3837,3838,3839],black
    audio=pcm(movie,'-vn','-ar','48000','-ac','2','-f','f32le')
    aac=np.frombuffer(audio,dtype='<f4').reshape((-1,2))
    with wave.open(str(ROOT/time['audio'][0]['file'])) as stream:
        assert stream.getnchannels()==2 and stream.getframerate()==48000
        original=np.frombuffer(stream.readframes(stream.getnframes()),dtype='<i2').reshape((-1,2))/32768.
    assert len(original)==len(aac)==160*48000
    def corr(a,b):
        x=original[a*2000:b*2000].ravel()
        y=aac[a*2000:b*2000].astype(float).ravel()
        return round(float(x@y/np.sqrt((x@x)*(y@y))),6)
    def change(a,b):
        section=images[a:b].astype(np.int16)
        return np.mean(np.abs(np.diff(section,axis=0)),axis=(1,2))
    assert len(board['shots'])==len(time['shots'])==82
    rows=[]
    prev=0
    for s,r in zip(board['shots'],time['shots']):
        assert s['edit_span']==r['edit'] and s['id']==r['id']
        a,b=r['edit']
        assert prev==a and s['use']==[0,b-a]
        part,=r['parts']
        assert part['kind']=='video' and part['source']==s['use']
        assert part['file']==s['animatic']['file']
        assert hashlib.sha256((ROOT/part['file']).read_bytes()).hexdigest()==time['sha256'][part['file']]
        delta=change(a,min(b,3836))
        rows.append(dict(shot=s['id'],frames=[a,b],source=part['file'],most_change_at=int(a+1+delta.argmax()),
                         max_delta=round(float(delta.max()),4),audio_correlation=corr(a,b)))
        prev=b
    speech=[dict(shot=d['shot'],frames=d['frames'],correlation=corr(*d['frames'])) for d in board['dub']]
    checks={f'{a}-{b}':round(float(change(a,b).max()),4) for a,b in
            [(208,220),(2736,2744),(2916,2940),(3018,3044),(3764,3766),(3793,3836)]}
    report=dict(movie=movie.relative_to(ROOT).as_posix(),sha256=time['media']['sha256'],streams=probe,
                frames=len(images),black_frames=black,audio_samples_per_channel=len(aac),
                audio_peak_dbfs=round(float(20*np.log10(np.abs(aac).max())),2),
                minimum_dialogue_correlation=min(d['correlation'] for d in speech),hold_max_delta=checks,
                measurement='灰度 160×68，去时码及黑边后统计相邻帧平均绝对差的最大值。音频按实际区间、双声道、零偏移与原混音做归一化内积。数值不代替看听。')
    print(report)
    print('Least movement',sorted((s['max_delta'],s['shot']) for s in rows)[:8])
    report.update(speech=speech,shots=rows)
    (ROOT/'results/预演校验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    assert all(s['max_delta']>.003 for s in rows)
    assert report['minimum_dialogue_correlation']>.95

if __name__=='__main__':
    check()
