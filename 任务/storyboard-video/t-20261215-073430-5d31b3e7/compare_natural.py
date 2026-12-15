"""Compare identical timeline windows from the fourth and fifth cuts at 60 Hz."""
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


EXPORTS = Path(__file__).resolve().parent / 'exports'
OLD = EXPORTS / '挽昼-全程2D-横屏.mp4'
NEW = EXPORTS / '挽昼-自然动作-横屏.mp4'
OUTPUT = EXPORTS / '挽昼-步频口型对比.mp4'
FPS = 60
CUT, IN, END = 562, 1512, 1833


def labels():
    """Leave the original publisher marks visible in the top black strips."""
    fonts = Path(os.environ['WINDIR']) / 'Fonts'
    bold = ImageFont.truetype(str(fonts / 'msyhbd.ttc'), 29)
    regular = ImageFont.truetype(str(fonts / 'msyh.ttc'), 24)
    timecode = ImageFont.truetype(str(fonts / 'consola.ttf'), 23)
    for start, stop in ((0, CUT), (IN, END)):
        strip = Image.new('RGBA', (1920, 60))
        draw = ImageDraw.Draw(strip)
        for x, version, note, accent in (
            (0, '第四版', '鼓点变速', '#b3bed3'),
            (962, '第五版', '人物原速', '#ffcf85'),
        ):
            draw.rectangle((x+18, 16, x+22, 43), fill=accent)
            draw.text((x+38, 29), version, font=bold, fill=accent, anchor='lm')
            draw.text((x+147, 29), note, font=regular, fill='#f2f1ed', anchor='lm')
            span = f'{start/FPS:05.2f} – {stop/FPS:05.2f} s'
            draw.text((x+479, 31), span, font=timecode, fill='#b3bed3', anchor='mm')
        yield strip.tobytes()


def compare(old=OLD, new=NEW, output=OUTPUT):
    # 962 source rows include the entire action and the publisher's top strip.
    # Both panes are selected by the same frame numbers before retiming the join.
    pane = (f"select='lt(n,{CUT})+between(n,{IN},{END-1})',setpts=N/({FPS}*TB),"
            "crop=1920:962:0:0,scale=958:480:flags=lanczos,setsar=1")
    spf = 44100 // FPS
    splice = 441  # 10 ms click protection on each side of the audio cut
    graph = (
        f'[0:v]{pane},pad=962:480:0:0:black[left];'
        f'[1:v]{pane}[right];'
        '[left][right]hstack=inputs=2:shortest=1[both];'
        '[both][2:v]overlay=repeatlast=1:format=yuv420[v];'
        '[1:a]aresample=44100,asplit[a][b];'
        f'[a]atrim=end_sample={CUT*spf},asetpts=N/SR/TB,'
        f'afade=t=out:ss={CUT*spf-splice}:ns={splice}[opening];'
        f'[b]atrim=start_sample={IN*spf}:end_sample={END*spf},asetpts=N/SR/TB,'
        f'afade=t=in:ss=0:ns={splice}[ending];'
        '[opening][ending]concat=n=2:v=0:a=1[music]'
    )
    cmd = [
        'ffmpeg', '-v', 'error', '-y', '-i', old, '-i', new,
        '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', '1920x60',
        '-framerate', f'{FPS}/{CUT}', '-i', 'pipe:0',
        '-filter_complex', graph, '-map', '[v]', '-map', '[music]',
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
        '-colorspace', 'bt709', '-color_trc', 'bt709', '-color_primaries', 'bt709',
        '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart',
        '-metadata', 'title=挽昼 · 步频与口型对比', output,
    ]
    subprocess.run(cmd, input=b''.join(labels()), check=True)


if __name__ == '__main__':
    compare()
