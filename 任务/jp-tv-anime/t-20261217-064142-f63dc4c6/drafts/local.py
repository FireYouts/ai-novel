"""Build ComfyUI API graphs to redraw the original Topaz reference sheets offline."""
from pathlib import Path
import argparse
import hashlib
import json
import time
import os
import urllib.request as req
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[1]
E=ROOT.parent/'t-20261217-061733-8012982f'
LOGS=ROOT/'inputs'/'graphs'
RENDERS=ROOT/'drafts'/'renders'
URL='http://127.0.0.1:'+os.environ.get('SEA_COMFY_PORT','8268')+'/'
SEED=42105
EDIT=('Restore this damaged 2 by 2 sheet of four Japanese anime frames. Keep the same four equal panels edge to edge with no gaps. '
      'Redraw the damaged eyes and stray hair marks in clean professional 2D Japanese TV anime cel animation style. '
      'Repair broken pupils, lashes and irises into precise, natural teal eyes. Remove noise and ghosting. '
      'Smooth thin dark outlines, flat colors, clean cel shadows, no texture. Keep every face, hairstyle, expression, color, position, scale and pose EXACTLY aligned to the original. No added text, margins or borders. ')
POSES=[
    'Each frame is a close left-facing profile of the same adult woman with dark navy hair. Just one visible eye in each panel. She gazes left, mouth closed and solemn.',
    'She has navy hair and a red scarf. Both eyes open, gazing to the upper right, tiny closed-mouth smile. Keep the slight eyelid lowering in the lower two panels.',
    'She turns to the right. Only top left has half-open turquoise eyes. In the other three frames both eyes are completely closed, gently smiling. Keep her exact head angles.',
    'Keep the right-facing profile. Both eyes gently closed in all four frames, smiling. Keep windblown hair and scarf.']
TAGS=['from side, profile, facing left, one eye visible, blue eyes, looking to the side, serious',
      'looking up, aqua eyes, green eyes, smile, red scarf, blue sky',
      'turning head, closed eyes, smile, red scarf, blue sky',
      'from side, profile, facing right, closed eyes, smile, red scarf, blue sky']
POS='1girl, solo, adult woman, anime screencap, short hair, dark blue hair, bangs, closed mouth, face, close-up, cel shading, flat color, clean lineart, masterpiece, best quality, very aesthetic, '
NEG='lowres, worst quality, blurry, sketch, watercolor, painting, bad anatomy, extra eyes, cross-eyed, text, watermark, realistic, 3d, sparkle, open mouth, jewelry'


# Keep requirements for open eyes out of the two sheets with closed lids.
LOCKS=[
    'She faces LEFT in strict profile, thoughtful closed lips. The one visible iris is dark indigo at the top and pale turquoise at the bottom with a single tiny white catchlight. Preserve narrow eyes and the subtle cheek strokes.',
    'Gently looking up to the right, narrow almond-shaped half-lidded blue eyes with dark navy at the top fading into pale turquoise, one white catchlight. Her eyelids are relaxed, slightly lower in each successive panel.',
    'Top left only: she looks to the right with HALF CLOSED eyes, eyelids lowered until only the lower part of her dark blue and turquoise irises shows. In the other THREE panels she smiles with her eyes fully CLOSED as two simple curved dark eyelash lines. Only her head turns further to the right.',
    'All FOUR panels depict her smiling with her eyes fully CLOSED. Both eyelids are firmly shut like someone sleeping. In every frame draw each closed eyelid as a single graceful black curved lash stroke. Keep the exact side profile, small closed smile and the blowing hair.']
DIRECT=('Clean up this existing animation cel sheet in place. Keep the exact 2x2 layout of four frames, no borders, no text, no rearranging. '
        'Preserve the same adult woman, warm peach skin, deep violet navy hair, restrained blush, exact facial proportions and all original colors. '
        'Remove only the blurry broken marks, refine them into fine, precise Japanese TV animation lines with smooth flat cel shading. ')


class Graph:
    def __init__(self):
        self.g={}
    def __call__(self,name,**kw):
        i=str(len(self.g)+1)
        self.g[i]={'class_type':name,'inputs':kw}
        return [i,0]


def graph(kind,k,prefix,seed,strength,large,directed):
    instruction=DIRECT+LOCKS[k] if directed else EDIT+POSES[k]
    n=Graph()
    w,h=([(1248,1184),(1152,1056),(1152,1056),(1152,1056)] if large else
         [(1056,992),(1088,992),(1088,992),(1088,992)])[k]
    source=n('LoadImage',image=f'guide{k}.png')
    image=n('ImageScale',image=source,upscale_method='lanczos',width=w,height=h,crop='disabled')
    if kind=='flux':
        unet=n('UNETLoader',unet_name='flux-2-klein-9b-fp8.safetensors',weight_dtype='default')
        clip=n('CLIPLoader',clip_name='qwen_3_8b_fp8mixed.safetensors',type='flux2',device='default')
        vae=n('VAELoader',vae_name='flux2-vae.safetensors')
        pos=n('CLIPTextEncode',clip=clip,text=instruction)
        lat=n('VAEEncode',pixels=image,vae=vae)
        pos=n('ReferenceLatent',conditioning=pos,latent=lat)
        guide=n('BasicGuider',model=unet,conditioning=pos)
        noisy=n('RandomNoise',noise_seed=seed)
        sampler=n('KSamplerSelect',sampler_name='euler')
        sigmas=n('Flux2Scheduler',steps=4,width=w,height=h)
        empty=n('EmptyFlux2LatentImage',width=w,height=h,batch_size=1)
        result=n('SamplerCustomAdvanced',noise=noisy,guider=guide,sampler=sampler,sigmas=sigmas,latent_image=empty)
    elif kind=='qwen':
        unet=n('UNETLoader',unet_name='qwen_image_2.1_int8_convrot.safetensors',weight_dtype='default')
        clip=n('CLIPLoader',clip_name='qwen3vl_8b_int8_convrot.safetensors',type='qwen_image',device='default')
        vae=n('VAELoader',vae_name='qwen_image_2.1_vae_bf16.safetensors')
        pos=n('TextEncodeQwenImage21',clip=clip,vae=vae,prompt=instruction,negative_prompt='',resolution=0,**{'images.image_1':image})
        model=n('QwenImage21Cache',model=unet,device='auto',dtype='default')
        result=n('KSampler',model=model,positive=pos,negative=[pos[0],1],latent_image=[pos[0],2],
                 seed=seed,steps=25,cfg=1.,sampler_name='euler',scheduler='simple',denoise=1.)
    else:
        ckpt='animagineXL40_v4Opt_4Opt.safetensors' if kind=='anim' else '2D\\平涂 base noobai XL 1.1_4ep.safetensors'
        model=n('CheckpointLoaderSimple',ckpt_name=ckpt)
        clip=[model[0],1]
        vae=[model[0],2]
        pos=n('CLIPTextEncode',clip=clip,text=POS+TAGS[k])
        neg=n('CLIPTextEncode',clip=clip,text=NEG)
        lat=n('VAEEncode',pixels=image,vae=vae)
        result=n('KSampler',model=model,positive=pos,negative=neg,latent_image=lat,seed=seed,steps=18,cfg=4.5,
                 sampler_name='dpmpp_2m',scheduler='karras',denoise=strength)
    out=n('VAEDecode',samples=result,vae=vae)
    n('SaveImage',images=out,filename_prefix=prefix)
    return n.g


def api(path,data=None):
    payload=json.dumps(data).encode() if data else None
    try:
        with req.urlopen(req.Request(URL+path,data=payload,headers={'Content-Type':'application/json'}),timeout=240) as r:
            return json.load(r)
    except HTTPError as e:
        raise RuntimeError(e.read().decode('utf8')[:1500]) from e


def run(args,k):
    prefix=f'{args.label}_p{k}'
    target=LOGS/(prefix+'.json')
    g=graph(args.model,k,prefix,args.seed,args.strength,args.large,args.directed)
    LOGS.mkdir(parents=True,exist_ok=True)
    if target.exists() or any(RENDERS.glob(prefix+'_*.png')):
        raise FileExistsError(prefix)
    t=time.monotonic()
    uid=api('prompt',{'prompt':g,'client_id':'sea-local'})['prompt_id']
    print(prefix,uid,flush=True)
    target.write_text(json.dumps(g,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    while not (h:=api('history/'+uid).get(uid)):
        time.sleep(1)
    if h['status']['status_str']!='success':
        print([(a,b.get('exception_message','')) for a,b in h['status']['messages'] if a=='execution_error'])
        raise RuntimeError(prefix)
    file=RENDERS/h['outputs'][str(len(g))]['images'][0]['filename']
    report=dict(file=file.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                input_sha256=hashlib.sha256((E/f'inputs/cels/guide{k}.png').read_bytes()).hexdigest(),
                seconds=round(time.monotonic()-t,2),model=args.model,page=k)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'results'/(prefix+'.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(report,flush=True)


if __name__=='__main__':
    ps=argparse.ArgumentParser()
    ps.add_argument('model',choices=['flux','qwen','anim','flat'])
    ps.add_argument('label')
    ps.add_argument('pages',nargs='+',type=int,choices=range(4))
    ps.add_argument('--seed',type=int,default=SEED)
    ps.add_argument('--strength',type=float,default=.42)
    ps.add_argument('--large',action='store_true')
    ps.add_argument('--directed',action='store_true')
    args=ps.parse_args()
    for k in args.pages:
        run(args,k)
