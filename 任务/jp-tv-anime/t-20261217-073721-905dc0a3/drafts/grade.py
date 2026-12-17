"""Reconcile the four cel groups without touching the moving background or source audio.
Run from the production root using py -3 drafts/grade.py. FFmpeg renders the 3D LUTs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess as sp
import tempfile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FIRST = ROOT/'revisions/finish/v001'
PILOT = ROOT.parent/'t-20261217-071349-579c0b20/results/regression/revisions/finish/v001/g001'
MASKS = [[302,296,302,296], [199,202,178,160], [218,208,182,159], [234,214,163,169]]
# Registration in final-plate pixels. No optical flow, retiming or interpolation between poses.
SHIFT = [[6,7], [-2,11], [-4,14], [-2,23]]
# Upper lash, ear and nose anchors for four successive profile drawings.
PROFILE = [[6,15], [11,10], [14,6], [17,1]]
FACE = [[252,205,165], [251,202,168], [251,202,168], [251,202,168]]
HAIR = [[38,30,68], [43,31,82], [43,31,82], [43,31,82]]


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ramp(a, lo, hi):
    x = np.clip((a-lo)/(hi-lo), 0, 1)
    return x*x*(3-2*x)


def palette(page, frame, dest):
    r, g, b = frame.astype(float).transpose(2,0,1)
    skin = np.median(frame[(r>225)&(g>155)&(r-g>18)&(r-b>25)&(b>112)],axis=0)
    hair = np.median(frame[(r<76)&(b-r>16)&(g<68)],axis=0)
    assert np.isfinite(skin).all() and np.isfinite(hair).all()
    # Adobe .cube format, red changes fastest. Preserve cel shadows and highlights.
    size = 41
    rgb = np.indices((size,)*3)[::-1].reshape(3,-1).T * (255./(size-1))
    r,g,b = rgb.T
    face = ramp(r,156,230)*ramp(g,92,155)*ramp(r-b,17,50)*ramp(r-g,5,32)
    indigo = ramp(b-r,9,30)*(1-ramp(g,58,127))*ramp(b,25,60)
    cheek = ramp(r,208,242)*ramp(g,158,188)*ramp(b,95,130)
    # Softly compress small paint and screen-tone deviations, retaining the warm shadow.
    draw = rgb + face[:,None]*(FACE[page]-skin)
    draw -= (face*cheek)[:,None]*np.clip(rgb-skin,-13,13)*.57
    draw += indigo[:,None]*(HAIR[page]-hair)
    # Tint warm black lashes consistently in all three medium-shot pages.
    lashes = ramp(r-b,-3,9)*(1-ramp(r,65,122))*(1-ramp(g,48,85))*ramp(r,5,29)
    draw += lashes[:,None]*(np.array([42,24,33])-draw)*.55
    np.savetxt(dest,np.clip(draw/255.,0,1),fmt='%.6f',header=f'LUT_3D_SIZE {size}',comments='')
    return dict(skin=skin.tolist(),hair=hair.tolist(),target=FACE[page],indigo=HAIR[page])


def collar(folder, group, k, graph, temp):
    """Place the transition in the flat cheek and retain the original taper of each neck lock."""
    frame = group['cells'][k]['frame']
    base = FIRST/'base.mp4'
    ref = Path(temp)/f'pose{k}.png'
    sp.run(['ffmpeg','-nostdin','-v','error','-n','-ss',str(frame/24),'-i',base,'-frames:v','1',
            '-vf','crop=624:592:538:124,scale=iw:ih:in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24',
            '-update','1',ref],check=True)
    # Border at each ear. Do not bridge the flyaway and the shadow with an artificial dark line.
    shaft=[392,369,348,328][k]
    fall=f'min((X-{shaft}+44)/34,(Y-288)/56)'
    right='min((X-413)/48,(Y-422)/39)'
    neck=f'min(({shaft}+62-X)/30,{fall})'
    bottom='(Y-519)/39'
    alpha=f'255*clip(1-max(max({right},{neck}),{bottom}),0,1)'
    if group.get('seam') == 'contour':
        split=[387,368,345,330][k]
        side=f'({split}-X+0.12*(Y-380))/30'
        tips=f'max(min({side},(512-Y)/46),(405-Y)/76)'
        ear=f'min((X-{split}-27)/28,(491-Y)/50)'
        alpha=f'255*clip(max(min(({split}-X)/28,(554-Y)/28),max({tips},{ear})),0,1)'
    if group.get('seam') == 'lock':
        # Preserve the original lock from the hair mass beside the temple down to its tip.
        left=[382,362,343,321][k]
        right=[420,409,401,388][k]
        mid=f'min(min((X-{left}+8)/15,({right}+13-X)/14),(Y-282)/40)'
        below='min((X-290)/35,(Y-450)/50)'
        low='(Y-527)/30'
        alpha=f'255*clip(1-max(max({mid},{below}),{low}),0,1)'
    graph.append(f'[pfix{k}]split=2[paint{k}][plane{k}]')
    graph.append(f"[plane{k}]geq=r='{alpha}':g='{alpha}':b='{alpha}'[mat{k}]")
    graph.append(f'[{k+1}:v]format=gbrp[ref{k}]')
    graph.append(f'[ref{k}][paint{k}][mat{k}]maskedmerge[c{k}]')
    return ['-i',ref]


def render(page, folder, group, output):
    src = folder/'ink.png'
    record = read(folder/'draw.json')['result']
    assert record['model']=='qwen' and record['sha256']==sha(src)
    assert record['input_sha256']==sha(folder/'guide.png')
    if folder == PILOT:
        assert sha(FIRST/'g003/guide.png') == record['input_sha256']
    sample = np.asarray(Image.open(src).convert('RGB'))
    h,w=sample.shape[0]//2,sample.shape[1]//2
    new_profile = page==0 and output.parent.name not in ('tone1','tone2')
    extra=[]
    trace,graph=[],['[0:v]format=gbrp,split=4[p0][p1][p2][p3]']
    with tempfile.TemporaryDirectory(prefix='wind-grade-') as temp:
        for k in range(4):
            x,y=(k%2)*w,(k//2)*h
            lut=f'tone{k}.cube'
            step=palette(page,sample[y:y+h,x:x+w],Path(temp)/lut)
            dx,dy=SHIFT[k] if page==0 else (0,0)
            ix,iy=round(dx*w/group['crop'][0]),round(dy*h/group['crop'][1])
            trace.append(dict(step,frame=group['cells'][k]['frame'],shift=[dx,dy],sheet=[ix,iy]))
            filt=f'[p{k}]crop={w}:{h}:{x}:{y}:exact=1,lut3d=file={lut}:interp=tetrahedral'
            if page==0 and output.parent.name!='tone1':
                ox,oy=PROFILE[k]
                if new_profile and output.parent.name=='tone3':
                    ox,oy=[[2,15],[4,10],[6,6],[9,1]][k]
                sw=634 if new_profile and output.parent.name=='tone3' else 658
                filt+=f',scale={sw}:642:flags=lanczos,crop=624:592:{ox}:{oy}:exact=1'
                trace[-1]=dict(step,frame=group['cells'][k]['frame'],scale=[sw,642],crop=[624,592,ox,oy])
            elif ix or iy:
                filt+=f',pad=iw+64:ih+64:32:32,crop={w}:{h}:{32-ix}:{32-iy}:exact=1'
            if new_profile:
                graph.append(filt+f'[pfix{k}]')
                extra+=collar(folder,dict(group,seam={'tone3':'trial','tone4':'contour'}.get(output.parent.name,'lock')),k,graph,temp)
            else:
                graph.append(filt+f'[c{k}]')
        graph.extend(['[c0][c1]hstack[t]','[c2][c3]hstack[b]','[t][b]vstack,format=rgb24[out]'])
        sp.run(['ffmpeg','-nostdin','-v','error','-n','-i',src,*extra,'-filter_complex_threads','3','-filter_complex',';'.join(graph),
                '-map','[out]','-frames:v','1','-update','1',output],cwd=temp,check=True)
    return dict(source=str(src.relative_to(ROOT.parent).as_posix()),sha256=sha(src),
                output=output.relative_to(ROOT).as_posix(),output_hash=sha(output),cells=trace)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('label')
    args=parser.parse_args()
    assert args.label.isalnum()
    if args.label == 'tone1':
        MASKS[0]=[202,209,97,134]
    out=ROOT/'inputs'/args.label
    out.mkdir()
    plan=read(FIRST/'finish.json')
    sources=[FIRST/'g001',FIRST/'g002',PILOT,FIRST/'g004']
    traces=[]
    for i,(g,folder) in enumerate(zip(plan['groups'],sources)):
        dest=out/f'ink{i+1}.png'
        trace=render(i,folder,g,dest)
        traces.append(trace)
        g.update(mask=MASKS[i],replacement=trace['output'],artist='本机 Qwen Image 2.1 + FFmpeg 色指定',
                 reason='侧脸按睫毛和眉弓配准，统一发色和颊色' if i==0 else
                        '同角度同帧的 V3.2 试画保留半睁眼，防止下巴处漏出围巾底色' if i==2 else
                        '使用全片同套明部和靛蓝色标，抑制不同批次的脸、发和睫毛颜色差')
    for path,data in [(out/'palette.json',traces),(ROOT/'drafts/finish.json',plan)]:
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
