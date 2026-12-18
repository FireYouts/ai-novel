"""《借我十秒》两位人物的台词在本地分组试读，参考原音保留在项目外。"""
from pathlib import Path
import sys

TASK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TASK.parents[2] / 'tools'))
import tv_anime_voxcpm as vox

QA = Path('E:/AI/AnimeVoiceLocal/QA')
CACHE = QA / TASK.name
PROMPTS = QA / 't-20261217-142948-ecf08dae'
REFS = {
    'vl': ('薇斯纳', '能从维修厂偷零件组装出这家伙，倒也有点本事。'),
    'd': ('达妮卡', '怎么会呢？我相信你能躲开。')
}
LINES = {
    'v1': (1.55, '达妮卡，借我十秒。'),
    'd1': (4.45, '这回，又要拆什么？'),
    'v2': (7.35, '闭眼嘛。'),
    'v3': (20.10, '十秒到了。'),
    'd2': (22.40, '还没有。'),
    'v4': (23.80, '诶？'),
    'd3': (25.35, '我还没按呢。')
}
READS = {
    'v1': '达妮卡！借我十秒。',
    'v2': '闭眼嘛！',
    'v3': '十秒到了！',
    'v4': '欸？',
    'd1': '这回……又要拆什么？',
    'd2': '还没有。',
    'd3': '我，还没按呢。'
}
def generate():
    CACHE.mkdir(exist_ok=True, parents=True)
    for key, (role, transcript) in REFS.items():
        dest = CACHE/key
        if dest.exists():
            print('已存在', dest)
            continue
        takes = [dict(id=f'{name}_{seed}', text=(line if seed != 122 else READS[name]), seed=seed)
                 for name, (_, line) in LINES.items() if name[0] == key[0]
                 for seed in [1071, 1536, 122]]
        vox.run(prompt_wav=PROMPTS/f'ref_{key}.wav',prompt_text=transcript, out_dir=dest,
                takes=takes, source=f'用户提供的《锚刃旋游》预告角色声样 · {role}')
        for f in sorted(dest.glob('*.wav')):
            print(f.name, vox.audio_info(f)['seconds'], flush=True)

if __name__ == '__main__':
    generate()
