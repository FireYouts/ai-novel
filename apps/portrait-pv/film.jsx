import React from 'react';
import {AbsoluteFill, Composition, Img, Sequence, random, registerRoot, staticFile,
  useCurrentFrame, useVideoConfig} from 'remotion';

const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(x, b));
const smooth = t => t * t * (3 - 2*t);
const ease = {linear: t => t, soft: smooth, out: t => 1 - (1-t)**3, in: t => t**3};

function camera(keys, t, curve) {
  const i = keys.findIndex((k, n) => n && k[0] >= t);
  const a = keys[i-1], b = keys[i];
  const u = ease[curve]((t-a[0]) / (b[0]-a[0]));
  return a.map((v, n) => v + (b[n]-v)*u);
}

function Plane({item, images, t}) {
  const {width: w, height: h} = useVideoConfig();
  const {file, width, height} = images[item.image];
  const [, x, y, zoom] = camera(item.keys, t, item.ease ?? 'soft');
  const full = item.fit !== 'contain';
  const scale = (full ? Math.max : Math.min)(w/width, h/height) * zoom;
  const iw = width*scale, ih = height*scale;
  // Keep covered edges outside the viewport, including at extreme focal points.
  const left = full ? clamp(w/2-x*iw, w-iw, 0) : w/2-x*iw;
  const top = full ? clamp(h/2-y*ih, h-ih, 0) : h/2-y*ih;
  return <Img src={staticFile(file)} style={{position:'absolute', width:iw, height:ih,
    left, top, opacity:item.opacity ?? 1}}/>;
}

function Wind({snow}) {
  const frame = useCurrentFrame();
  const {fps, width} = useVideoConfig();
  return Array.from({length:48}, (_, i) => {
    const z = random('z'+i), time = frame/fps, s = (1+z**3*5)*width/1500;
    const x = (random('x'+i)*105 + time*(4+z*14))%105 - 2;
    const y = (random('y'+i)*110 + (snow ? 1 : -1)*time*(3+z*9) + 1100)%110 - 5;
    return <div key={i} style={{position:'absolute', left:x+'%', top:y+'%', width:s, height:s,
      borderRadius:'50%', background:snow?'#fff':'#ffe4aa', filter:'blur('+s*.22+'px)',
      opacity:.28+.22*Math.sin(i+time*2)}}/>;
  });
}

function Shot({shot, images, color}) {
  const f = useCurrentFrame();
  const {width, height, fps} = useVideoConfig();
  const t = clamp(f/(shot.duration-1));
  const u = shot.transition ? smooth(clamp(f/(shot.transition-1))) : 1;
  const fx = shot.fx ?? [];
  const p = u*130-15;
  const mask = {
    wipe: 'polygon(0 0,'+(p+15)+'% 0,'+(p-15)+'% 100%,0 100%)',
    iris: 'circle('+(u*76)+'% at 50% 50%)',
    shutter: 'inset('+((1-u)*50)+'% 0)',
  }[shot.enter];
  const caption = shot.caption;
  const reveal = smooth(clamp((f/fps-.18)/.66));
  const light = shot.light;
  return <AbsoluteFill style={{backgroundColor:color, overflow:'hidden', clipPath:mask,
    opacity:shot.enter==='dissolve'?u:1}}>
    {shot.fit==='contain' && !images[shot.image].alpha &&
      <Img src={staticFile(images[shot.image].file)} style={{position:'absolute', width:'110%',
        height:'110%', top:'-5%', left:'-5%', objectFit:'cover', opacity:.36, filter:'blur('+width*.022+'px)'}}/>}
    {[shot,...(shot.layers ?? [])].map((item,i)=><Plane key={i} {...{item,images,t}}/>)}
    {light && <AbsoluteFill style={{mixBlendMode:'screen', opacity:.18+.36*Math.sin(t*Math.PI),
      background:'radial-gradient(circle at '+light[0]*100+'% '+light[1]*100+'%, #ffad53, transparent 28%)'}}/>}
    {fx.includes('sweep') && <AbsoluteFill style={{background:'linear-gradient(115deg, transparent 38%, #fff2c648 50%, transparent 62%)',
      transform:'translateX('+((t*2-1)*100)+'%)', mixBlendMode:'screen'}}/>}
    {fx.includes('vignette') && <AbsoluteFill style={{background:'radial-gradient(ellipse,transparent 42%,#030b1766)'}}/>}
    {(fx.includes('dust') || fx.includes('snow')) && <Wind snow={fx.includes('snow')}/>}
    {caption && <div style={{position:'absolute', left:caption.x*width, top:caption.y*height,
      color:caption.color ?? '#fff3db', fontSize:Math.min(width,height)*caption.size,
      fontFamily:'STSong, SimSun, serif', fontWeight:700, letterSpacing:'.13em',
      whiteSpace:'nowrap', textShadow:'0 2px 14px #0008', opacity:reveal,
      transform:'translateY('+((1-reveal)*.3)+'em)', clipPath:'inset(0 '+((1-reveal)*100)+'% 0 0)'}}>
      {caption.text}
      {caption.sub && <div style={{font:'500 0.18em Arial', marginTop:'1em', letterSpacing:'.44em',
        borderTop: '1px solid currentColor', paddingTop:'1em'}}>{caption.sub}</div>}
    </div>}
    {shot.enter==='flash' && <AbsoluteFill style={{background:'#fff3dd',opacity:.86*(1-u)**2}}/>}
  </AbsoluteFill>;
}

function Film({shots, images, color, fade}) {
  const f = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const visibility = fade ? Math.min(1,(f+1)/fade,(durationInFrames-f)/fade) : 1;
  return <AbsoluteFill style={{backgroundColor:color}}>
    {shots.map((shot,i)=><Sequence key={i} from={shot.start} durationInFrames={shot.duration}>
      <Shot {...{shot,images,color}}/>
    </Sequence>)}
    <AbsoluteFill style={{backgroundColor:color,opacity:1-visibility}}/>
  </AbsoluteFill>;
}

registerRoot(()=><Composition id="PortraitPV" component={Film}
  calculateMetadata={({props})=>({width:props.width,height:props.height,
    fps:props.fps,durationInFrames:props.frames})}/>);
