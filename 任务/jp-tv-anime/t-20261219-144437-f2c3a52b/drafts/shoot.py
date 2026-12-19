"""One limited-motion effects test. The approved cut and its sound remain untouched."""
from pathlib import Path
import sys,os,json
T=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T.parents[2]))
from tools import tv_anime_h3 as h3
os.environ.setdefault("TV_ANIME_RESERVE_GIB","8.5")
p=T/'results/S40/v001'
key=T/'inputs/keys/S40-flight.png'
prompt="""How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the first frame and defines the exact side view, silhouettes, hand contacts, props and colors throughout.

integrated_multimodal_description: [Shot 1] One uninterrupted level side tracking shot in 2D Japanese TV cel animation. A pair of adult anglers skim across the lake toward screen right at constant speed. Keep both of their full bodies and the silver anchor blade completely within a stable full shot. The golden-haired winged woman behind is already flying horizontally, trailing feet steadily in the air, one gold fishing rod and a free hand guiding the wind. The dark teal-haired woman in front keeps her two planted feet apart on the flat metal anchor, slight flex of knees, straight back. Her near hand keeps tension on the blue rope to the ring below, her far hand holds a single fishing rod pointing forward. Maintain their exact facial features, closed mouths, grips and poses. Small motion in fluttering hair tips and wing feathers. The thin wave rolls under the anchor from right to left, the blade slices a short white spray backward. Gentle forward travel with background drifting very slowly left, constant framing, level horizon and restrained timing. No camera shake, zoom, transition, new objects or captions.
overall_soundscape: Continuous water wake.
non_diegetic_music: N/A"""
opts=dict(width=1344,height=768,frames=39,seed=381940,mode='FL2VA',sampler='standard',steps=20)
if __name__=='__main__':
    take=h3.render(first=key,prompt=prompt,output=p/'take.mp4',**opts)
    (p/'render.json').write_text(json.dumps(dict(first=key.relative_to(T).as_posix(),prompt=prompt,job=opts,result=take),indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(take['frames'],take['elapsed_seconds'])
