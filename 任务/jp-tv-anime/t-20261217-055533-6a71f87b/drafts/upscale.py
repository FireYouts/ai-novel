"""V3.1 original vs two local Topaz Video AI 5.3.1 passes. No model downloads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import time

TASK = Path(__file__).resolve().parents[1]
ORIGINAL = TASK.parent / 't-20261217-051727-bdc02b02/exports/v001/film.mp4'
SHA = '559764ce1d40a31e5182659669d5df68071aa306f02139502f651e83f9393a34'
APP = Path(os.environ.get('WIND_TOPAZ_APP', 'E:/Tool/TopazVideo'))
META = Path(os.environ.get('WIND_TOPAZ_META', 'C:/ProgramData/Topaz Labs LLC/Topaz Video AI/models'))
DATA = Path(os.environ.get('WIND_TOPAZ_DATA', str(APP / 'Topaz models')))
OPTIONS = {
    'lanczos': (None, 'scale=w=2048:h=1152:flags=lanczos'),
    'proteus': (APP, 'tvai_up=model=prob-4:scale=2:estimate=0:details=0.24:noise=0.12:blur=0.14:compression=0.18:preblur=-0.06:halo=0.10'),
    'artemis': (DATA, 'tvai_up=model=alq-13:scale=2'),
    'gaia': (DATA, 'tvai_up=model=gcg-5:scale=2'),
}


def digest(path):
    with path.open('rb') as fd:
        return hashlib.file_digest(fd, 'sha256').hexdigest()


def media(path):
    return json.loads(sp.check_output(['ffprobe', '-v', 'error', '-count_frames', '-show_entries',
        'stream=codec_name,width,height,pix_fmt,color_range,color_space,color_transfer,color_primaries,avg_frame_rate,nb_read_frames,sample_rate,channels,duration',
        '-of', 'json', path]))['streams']


def aac_digest(path):
    return hashlib.sha256(sp.check_output(['ffmpeg','-v','error','-i',path,'-map','0:a:0',
                                          '-c','copy','-f','adts','-'])).hexdigest()


def render(which, check=False):
    assert digest(ORIGINAL) == SHA, 'Source changed'
    folder, op = OPTIONS[which]
    out = TASK / 'results' / (which + '.mp4')
    assert check or not out.exists(), 'Use a fresh output name'
    env = os.environ.copy()
    env.update(TVAI_MODEL_DIR=str(META)+'\\', TVAI_MODEL_DATA_DIR=str(folder or APP)+'\\')
    if folder:
        op += ':device=0:vram=0.65:instances=1:download=0'
    # Use the same 16-bit RGB input and the same output matrix on both paths.
    vf = ','.join((['trim=end_frame=8'] if check else [])+[
        'scale=iw:ih:flags=bicubic:in_color_matrix=bt709:in_range=tv:out_range=full',
        'format=rgb48le', op, 'format=rgb48le',
        'scale=iw:ih:out_color_matrix=bt709:in_range=full:out_range=tv',
        'format=yuv420p'])
    cmd = [APP/'ffmpeg.exe','-hide_banner','-nostdin','-v','error','-i',ORIGINAL,
           '-an','-vf',vf,'-fps_mode','passthrough','-pix_fmt','yuv420p']
    if check:
        sp.run(cmd+['-f','null','-'], env=env, check=True)
        print('OK', which)
        return
    out.parent.mkdir(parents=True,exist_ok=True)
    cmd += ['-f','rawvideo','pipe:1']
    enc = ['ffmpeg','-hide_banner','-nostdin','-v','error','-n','-f','rawvideo',
           '-pix_fmt','yuv420p','-s','2048x1152','-framerate','24','-i','pipe:0',
           '-i',ORIGINAL,'-map','0:v:0','-map','1:a:0','-c:a','copy',
           '-c:v','libx264','-crf','13','-preset','medium','-pix_fmt','yuv420p',
           '-colorspace','bt709','-color_trc','iec61966-2-1','-color_primaries','bt709',
           '-color_range','tv','-movflags','+faststart',out]
    t=time.monotonic()
    with sp.Popen(cmd,env=env,stdout=sp.PIPE) as producer:
        proc=sp.Popen(enc,stdin=producer.stdout)
        producer.stdout.close()
        status=proc.wait()
        if producer.wait() or status:
            raise RuntimeError('Enhancement or H.264 encoding failed')
    seconds=round(time.monotonic()-t,2)
    streams=media(out)
    video, audio=streams
    assert (video['width'],video['height'],video['avg_frame_rate'],video['nb_read_frames'])==(2048,1152,'24/1','248')
    assert audio['sample_rate']=='48000' and audio['channels']==2 and abs(float(audio['duration'])-248/24)<.001
    sound=aac_digest(out)
    assert sound == aac_digest(ORIGINAL)
    result=dict(source=str(ORIGINAL.relative_to(TASK.parent).as_posix()),input_sha256=SHA,
                name=which, version='Topaz Video AI 5.3.1' if folder else 'Lanczos control',
                filter=vf, seconds=seconds, streams=streams, sha256=digest(out), aac_sha256=sound)
    with out.with_suffix('.json').open('x', encoding='utf8') as fd:
        json.dump(result,fd,ensure_ascii=False,indent=2)
        fd.write('\n')
    print(which,seconds,'s',out.stat().st_size,'bytes',result['sha256'],flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('method',choices=OPTIONS,nargs='+')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    for which in args.method:
        render(which, args.check)
