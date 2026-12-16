"""Stack two 1080p60 cuts in lockstep. Copy only the V2.2 AAC track."""
import json
import os, sys
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 't-20261216-113602-2d904798/exports/挽昼-逆光-V2.1定剪.mp4'
NEW = HERE / 'exports/挽昼-逆光-V2.2.mp4'
OUT = HERE / 'exports/逆光-V2.1与V2.2同屏.mp4'
if '--first' not in sys.argv:
    NEW = HERE / 'exports/挽昼-逆光-V2.2定剪.mp4'
    OUT = HERE / 'exports/逆光-V2.1对V2.2定剪.mp4'
FONTS = Path(os.environ['WINDIR']) / 'Fonts'


def background(file):
    """Place all type in the margins. Never write on the movies."""
    bg = Image.new('RGB', (1920, 1080), '#0c1016')
    draw = ImageDraw.Draw(bg)
    cool, warm, muted, text = '#accce0', '#f3c684', '#98a8bb', '#ecece3'

    def write(x, y, s, face, size, ink):
        font = ImageFont.truetype(str(FONTS / face), size)
        if face.startswith('Noto'):
            font.set_variation_by_axes([690])
        box = font.getbbox(s)
        draw.text((x - (box[0]+box[2])//2, y - (box[1]+box[3])//2), s, fill=ink, font=font)

    def star(x, y, r, color):
        draw.polygon([(x-r,y),(x-2,y-2),(x,y-r*2),(x+2,y-2),
                      (x+r,y),(x+2,y+2),(x,y+r*2),(x-2,y+2)], fill=color)

    for cy, name, subtitle, color in [(270, 'V2.1', '定  剪', cool), (810, 'V2.2', '重  剪', warm)]:
        write(177, cy-22, name, 'arialbd.ttf', 62, color)
        write(177, cy+43, subtitle, 'msyh.ttc', 29, text)
        draw.rectangle((346, cy-54, 349, cy+54), color)
    for cx in (177, 1742):
        draw.line((cx-116, 540, cx+116, 540), '#303b49', 2)
    star(177, 540, 9, muted)
    write(1742, 240, '逆光', 'NotoSerifSC-VF.ttf', 77, text)
    star(1837, 195, 9, warm)
    write(1742, 323, '挽  昼', 'msyh.ttc', 29, muted)
    draw.rectangle((1610, 508, 1874, 572), '#0c1016')
    write(1742, 784, '声音', 'msyh.ttc', 26, muted)
    write(1742, 839, 'V2.2', 'arialbd.ttf', 34, warm)
    for i, h in enumerate((5, 12, 22, 11, 17, 8, 5)):
        x = 1712 + 10*i
        draw.rounded_rectangle((x-2, 722-h, x+2, 722+h), radius=2, fill=warm)
    bg.save(file)


def probe(movie):
    streams = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', movie]))['streams']
    video, = [s for s in streams if s['codec_type'] == 'video']
    audio, = [s for s in streams if s['codec_type'] == 'audio']
    if not (video['width'] == 1920 and video['height'] == 1080 and
            video['nb_frames'] == '1869' and video['avg_frame_rate'] == '60/1' and
            video['color_space'] == 'bt709' and audio['codec_name'] == 'aac' and
            all(float(s['start_time']) == 0 and abs(float(s['duration'])-31.15) < .001
                for s in (video, audio))):
        raise ValueError(f'请核对输入规格及同步位置 {movie}')


def audio_hash(movie):
    return subprocess.check_output(['ffmpeg', '-v', 'error', '-nostdin', '-i', movie,
                                    '-map', '0:a:0', '-c:a', 'copy', '-f', 'hash', '-']).strip()


def build(old=OLD, new=NEW, out=OUT):
    if out.exists():
        raise FileExistsError(out)
    probe(old)
    probe(new)
    # Include one matte line on either side of the 842-line picture to
    # preserve even chroma coordinates. Both panels use the same scale.
    chain = ''.join(
        f'[{i}:v]crop=1920:844:0:118,scale=1210:532:flags=lanczos,setsar=1,'
        f'pad=1210:540:0:4:black[v{i}];' for i in range(2))
    clock = (FONTS / 'consola.ttf').as_posix().replace(':', '\\:')
    chain += (
        '[v0][v1]vstack=shortest=1[pair];'
        '[2:v]scale=in_range=full:out_range=tv:out_color_matrix=bt709,'
        'format=yuv420p,loop=loop=-1:size=1:start=0,setpts=N/(60*TB)[border];'
        '[border][pair]overlay=x=354:y=0:shortest=1,'
        f"drawtext=fontfile='{clock}':timecode='00\\:00\\:00\\:00':r=60:"
        'x=1742-tw/2:y=540-th/2:fontsize=34:fontcolor=0xd4d9df[out]')
    with TemporaryDirectory(dir=out.parent) as tmp:
        matte, video = Path(tmp) / 'sides.png', Path(tmp) / 'pair.mp4'
        background(matte)
        subprocess.run([
            'ffmpeg', '-nostdin', '-v', 'error', '-n', '-i', old, '-i', new,
            '-framerate', '60', '-i', matte, '-filter_complex_threads', '4',
            '-filter_complex', chain, '-map', '[out]', '-map', '1:a:0',
            '-c:a', 'copy', '-c:v', 'h264_nvenc', '-preset', 'p7', '-tune', 'hq',
            '-rc', 'vbr', '-cq', '14', '-b:v', '16M', '-maxrate', '21M',
            '-bufsize', '24M', '-spatial-aq', '1', '-aq-strength', '6', '-g', '120',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            '-map_metadata', '-1', '-metadata', 'title=挽昼《逆光》 V2.1 与 V2.2 同屏',
            '-movflags', '+faststart', video], check=True)
        probe(video)
        if video.stat().st_size >= 95_000_000:
            raise ValueError('请调整同屏码率')
        digest = audio_hash(new)
        if digest != audio_hash(video):
            raise ValueError('同屏音轨与新版不一致')
        video.rename(out)
        print(out, out.stat().st_size, digest.decode())


if __name__ == '__main__':
    build()
