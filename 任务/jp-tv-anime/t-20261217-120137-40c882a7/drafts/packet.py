"""Build the two views of the same S01 audit. All data originate in project files."""
import argparse
import json
from pathlib import Path
import subprocess as sp
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / 't-20261217-094936-5c065774'
sys.path.insert(0, str(ROOT.parents[2]))
from tools.tv_anime_review import read, digest, continuity


def dossier(arm):
    full = arm == 'old'
    film = ROOT / 'exports' / f'{arm}.mp4'
    receipt = read(ROOT / 'results' / f'{arm}.json')
    sheet = read(SOURCE / 'inputs/source.json')
    data = read(SOURCE / 'results/continuity.json')
    baseline = SOURCE / 'inputs/source.mp4'
    src = continuity(data, 'source', baseline, full)
    dst = continuity(data, 'animesr', film, full)
    ref = data['routes']['animesr']
    audited = read(ROOT/'results/pixels.json')
    matches = [
        digest(SOURCE/'inputs/source.json') == receipt['source_json_sha256'],
        receipt['input_sha256'] == digest(baseline),
        receipt['sha256'] == digest(film),
        # Raw AAC and ADTS-framed AAC have different headers. Check like against like.
        audited['verified'] and audited['runs'][arm]['sha256'] == receipt['sha256'],
        receipt['aac_sha256'] == audited['runs'][arm]['aac'] == audited['source_audio_sha256'],
        ref['aac_adts'] == data['routes']['source']['aac_adts'],
        receipt['decoded_identical_to_previous'] == sheet['holds'] == ref['decoded_holds'],
        receipt['frames_processed'] == sheet['frames'],
    ]
    if not all(matches):
        raise ValueError("历史证据已失效，先检查源片、时间表、音轨和输出")
    if full:
        # Restrict the historical report to the actual source and B. No archived competitors.
        src['routes'].update(dst['routes'])
        return dict(timing=sheet, render=receipt, continuity=src)
    stream = receipt['streams'][0]
    return dict(shot=sheet['shot'], frames=sheet['frames'], fps=sheet['fps'],
                duration=sheet['duration'], canvas=[stream['width'],stream['height']],
                model=receipt['model'], precision=receipt['precision'], scale=receipt['scale'],
                decoded_holds_matched=len(ref['decoded_holds']), aac_matches_source=True,
                timing=ref['frame_pts'], source_regions=src['regions'], output=dst,
                expand='inputs/source.json, results/continuity.json (source, animesr), results/new.json')


def evidence():
    from PIL import Image, ImageDraw
    dest = ROOT/'results/evidence'
    dest.mkdir(exist_ok=True)
    a, b = [ROOT/'exports'/f'{s}.mp4' for s in ('old','new')]
    if not digest(a) == digest(b) == digest(SOURCE/'exports/animesr.mp4'):
        raise ValueError("Different movies require separate media reviews.")
    def decode(filters, w, h):
        buf=sp.check_output(['ffmpeg','-nostdin','-v','error','-i',a,'-an','-vf',filters,
                             '-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','-'])
        size=w*h*3
        if len(buf)!=54*size: raise ValueError('missing frames')
        return [Image.frombytes('RGB',(w,h),buf[i*size:(i+1)*size]) for i in range(54)]
    def grid(name, ids, frames, cols):
        w,h=frames[0].size
        im=Image.new('RGB',(cols*w,((len(ids)+cols-1)//cols)*(h+18)), '#102334')
        pen=ImageDraw.Draw(im)
        for i,n in enumerate(ids):
            x,y=(i%cols)*w,(i//cols)*(h+18)
            im.paste(frames[n],(x,y+18))
            pen.text((x+7,y+2),f'F{n:03}',fill='#e3f7f9')
        im.save(dest/name,quality=94,subsampling=0)
    frames=decode('scale=272:153:flags=lanczos',272,153)
    for i in range(3):
        grid(f'frames{i}.jpg',range(i*18,i*18+18),frames,6)
    grid('detail.png',[0,8,11,18,19,20,21,22],decode('crop=384:256:520:246',384,256),4)
    sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',a,'-vn','-ar','24000','-ac','1',
            '-t','2.25',str(dest/'sound.wav')],check=True)
    for arm in ('old','new'):
        s=json.dumps(dossier(arm),ensure_ascii=False,indent=2 if arm=='old' else None)
        (ROOT/'results'/f'{arm}-packet.json').write_bytes((s+'\n').encode('utf-8'))
        print(arm,len(s))
    manifest={p.name:digest(p) for p in sorted(dest.iterdir()) if p.name!='manifest.json'}
    (dest/'manifest.json').write_text(json.dumps(dict(film_sha256=digest(a),files=manifest),indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('action',choices=['build','old','new'])
    args=ap.parse_args()
    if args.action=='build':
        evidence()
    else:
        print(json.dumps(dossier(args.action),ensure_ascii=False,indent=2 if args.action=='old' else None))
