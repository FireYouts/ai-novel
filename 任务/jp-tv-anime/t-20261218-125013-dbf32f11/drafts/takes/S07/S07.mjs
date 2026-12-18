/**
 * S07 · 倒落、圆心接点、棘轮逆转
 *
 * 从本文件所在目录运行 node S07.mjs。只输出任务 inputs/takes/S07 下的
 * 逐格底片以及本目录的 correction.json。工作板与审片表由制片端管理。
 * 需要 FFmpeg 8/9 和 Node 22+，仅用 CPU。坐标以左上第一个像素中心为 0。
 */
import {execFileSync} from 'node:child_process';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {resolve,dirname} from 'node:path';
import {createHash} from 'node:crypto';

const here=dirname(fileURLToPath(import.meta.url));
const root=resolve(here,'../../..');
const src='results/S07/v001/take.mp4', key='inputs/keys/v003/S08-00d.png';
const rel='inputs/takes/S07', output=resolve(root,rel);
mkdirSync(output,{recursive:true});
const verify=(name,hash)=>{
    if(createHash('sha256').update(readFileSync(resolve(root,name))).digest('hex')!==hash)
        throw new Error('请核对镜头源文件 '+name);
};
verify(src,'3312d9e42f2f50baace109eb358290a0dea9d1b947e405bb9dafab7139a7ceb6');
verify(key,'8ed932c5a1176c7a86db5a0545f9e16558cb0acc9e22d0965b9d242dd99868ef');
const ff=(args,input)=>execFileSync('ffmpeg',[
    '-v','error','-nostdin','-xerror','-threads','2','-filter_complex_threads','2',...args
],{cwd:root,input,maxBuffer:32*1024*1024});
const num=n=>String(n).padStart(2,'0');
const cel=n=>rel+'/F'+num(n)+'.png';
const toPNG=frame=>['-an','-frames:v','1','-pix_fmt','rgb24','-threads','2','-compression_level','5','-y',cel(frame)];

// F0 直接使用 H3 原格。F1–7 分离气泡和暗水的光束，按倒放速度落入轮轴。
// cut 前的 F5–7 水底已有蓝竿的预影，底光用同一拍次的 F0–3 往返。
// 气泡仍来自逐格实拍，最后一格回用 F5 泡面以剔除倒影后的竿影。
// 格号、实拍泡面、实拍水底、泡心裁框起点、底片中心和透视后裁框大小。
const fall=[
    [1,1,1,767,157,905,302,281,281],
    [2,2,2,767,157,900,315,279,280],
    [3,3,3,767,157,893,335,277,279],
    [4,4,3,767,157,884,357,275,277],
    [5,5,2,766,156,876,377,272,275],
    [6,6,1,765,156,870,392,269,273],
    [7,5,0,766,156,867,399,267,271],
];
function sink(){
    for(const [frame,film,water,x,y,u,v,w,h] of fall){
        const pick=k=>'trim=start_frame='+k+':end_frame='+(k+1)+',setpts=PTS-STARTPTS,';
        const feather="clip(255*(1.265-sqrt(pow((X-140)/102,2)+pow((Y-140)/100,2)))/0.24,0,255)";
        const graph=[
          '[0:v]split=2[a][b]',
          '[a]'+pick(water)+'split=3[dark][l][r]',
          '[l]crop=290:290:488:152[lakeL]',
          '[r]crop=290:290:1046:152[lakeR]',
          '[lakeL][lakeR]blend=all_expr=\'A*(0.78-0.65*X/W)+B*(0.22+0.65*X/W)\',format=rgba,'+
            "geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='clip(255*(144-hypot(X-145,Y-145))/31,0,255)'[patch]",
          '[dark][patch]overlay=x=762:y=152:format=rgb:shortest=1[base]',
          '[b]'+pick(film)+'format=rgba,crop=281:281:'+x+':'+y+':exact=1,'+
              "geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='"+feather+"',"+
              'scale='+w+':'+h+':flags=lanczos,setsar=1[bubble]',
          '[base][bubble]overlay=x='+(u-(w-1)/2)+':y='+(v-(h-1)/2)+':format=rgb:shortest=1,format=rgb24[shot]'
        ].join(';');
        ff(['-i',src,'-filter_complex',graph,'-map','[shot]',...toPNG(frame)]);
    }
}


// 近似正交摄影。沿 Y 轴倾斜的轮面局部坐标 (u,v,z) 投影到
// x=x0+c·u+s·z，y=y0+v。x0 为盘心，向前伸出的轴帽在 x=866.44。
// S08-00d 的 11 个未被遮挡的孔拟合出孔圈半径 63，短长轴比 0.970。
// 孔壁、卷线盘、连杆、摇柄和金属手柄独立投影，按深度合成，只有后壳和
// 轴帽留在底片上。移动件用本镜的色指定，亮部朝向固定在世界坐标的左上。
const {PI,sin,cos,sqrt,min,max,abs,atan2,round,hypot,floor}=Math;
const rad=PI/180, c=.970, s=sqrt(1-c*c), x0=862.6,y0=399.30;
const Z=12.0, thick=22, U=(968.0-x0-s*Z)/c, V=499.2-y0;
const length=hypot(U,V), baseAngle=atan2(V,U);
const left=648,top=272,W=416,H=328;
const clip=v=>min(1,max(0,v));
const saturate=v=>min(255,max(0,v));
const mix=(a,b,u)=>a.map((v,i)=>v+(b[i]-v)*u);
const shade=(a,t)=>a.map(v=>v*t);
const silver=[
    [173,156,157],[172,154,154],[176,160,159],[179,162,163],
    [197,179,172],[185,166,165],[192,175,171],[233,216,208],
    [227,210,204],[191,173,171],[184,167,165],[175,158,157]
];
const nearHole=2*PI/12;
const angles=[108,97,85,72,59,46,33,21,11,3,0,0];
const steel=[47,39,46];
const tau=2*PI;
function plate(x,y,u,v,r,phi,turn){
    const t=(phi+tau)*6/PI, i=floor(t);
    let material=mix(silver[i%12],silver[(i+1)%12],t-i);
    const sheen=(1+0.105*clip(1-abs(phi/rad+135)/12)
                +.15*clip(1-abs(phi/rad-119)/5))
                *(1+.010*cos(5*(phi-turn)));
    material=shade(material,sheen);
    // 内圈轴承
    if(r<32.7) return [59,49,54];
    if(r<34.0) return [171,157,155];
    if(r<40.5) return shade(material,.72);
    if(r<41.6) return [77,64,68];
    if(r<43.5) return shade(material,.86);
    // 轮缘由反光倒角、薄线、厚度和后沿构成。遮去底片中摇柄的初始投影。
    if(r>79){
        if(r<83.3) return material;
        if(r<84.6) return [119,101,105];
        if(r<85.8) return [239,226,223];
        if(r<87.1) return [200,183,182];
        if(r<93.3) return shade(material,1.018);
        if(r<94.8) return [136,120,121];
        return [47,39,44];
    }
    // 钻孔连同盘面绕轴旋转。光源不随盘面旋转，孔沿受光和内壁遮蔽分开。
    const a=turn+9*rad+round((phi-turn-9*rad)/nearHole)*nearHole;
    const du=u-63.1*cos(a), dv=v-63.1*sin(a);
    const d=sqrt(du*du+dv*dv);
    if(d>=11.2) return material;
    const light=(du+dv)*.707, cavity=clip(.35-.5*cos(phi+.8));
    const albedo=1+.20*cavity;
    if(d>10.0) return mix(material,light>0?[253,240,234]:[148,131,131],clip((11.2-d)*.84));
    if(d>9.15) return light>0?[251,240,237]:[117,104,106];
    if(d>8.25) return light>0?[67,56,61]:[42,35,40];
    if((du+.75)**2+(dv-9.3)**2<8.6**2)
        return shade([97,89,98],albedo);
    return shade([66,61,68],albedo*(.75+.25*clip((dv+8.7)/3)));
}
// 矩形截面连杆。观察射线先交顶面，再交朝镜头一侧的厚边。
function crank(T,n,k,th){
    if(T<18||T>length+7) return null;
    const a=-th-7.0, b=6.8;
    if(n<a||n>b+th*.55) return null;
    if(n<a+1.15||n>b+th*.55-1.15) return steel;
    if(n<a+2.4) return [254,245,236];
    if(n<.3-th*.16){
        const lum=clip((T-40)/82), spec=clip((58-T)*.45);
        return mix(mix([219,203,199],[190,169,165],lum),[237,222,216],spec);
    }
    if(n<1.2-th*.16) return [221,204,198];
    if(n>b+th*.55-3) return [156,140,140];
    return shade([120,108,111],.94+.08*k);
}
// 金色旋钮与握柄套筒位于连杆前端。套筒在轴向伸出，具有独立的高光和轮廓。
function grip(x,y,dx,dy,ex,ey){
    if(abs(x-dx)>49||abs(y-dy)>49) return null;
    const u=(x-ex)/.96, v=y-ey;
    const d2=u*u+v*v;
    if(d2<28.5**2){
        const d=sqrt(d2), nl=(-u-v)/39.5;
        if(d>27.2) return [68,38,25];
        if(d>26.3) return nl>.15?[255,250,181]:[239,175,56];
        if(d>25.25) return nl>.05?[255,226,141]:[192,119,27];
        const depth=hypot(u-3.6,v-1.8);
        const xg=u-2, yg=v-2;
        if(depth>22.5){
            if(depth<23.6) return v>4?[131,80,32]:[187,117,38];
            if(v>0&&v-1.12*(u+23)<11) return [175,113,33];
            if(nl>.765) return [255,255,210];
            return shade([253,181,62],1+.16*nl);
        }
        if(xg<0&&yg<0&&abs(xg-yg*.95)<3.8&&abs(xg+yg+22.8)<7.4)
            return [255,246,190];
        if((xg+4)**2+(yg+4)**2<2.2) return [255,247,176];
        if((u-13)**2+(v-9.5)**2<13.9**2 || v>12)
            return shade([165,107,36],1+.04*cos(u*.123));
        if(v>0&&(u+9.8)**2+(v+6.1)**2>14.7**2)
            return shade([172,112,39],1+.04*sin(u*.12));
        return shade([248,184,74],1+.026*nl);
    }
    const kx=ex-dx,ky=ey-dy,t=clip(((x-dx)*kx+(y-dy)*ky)/(kx*kx+ky*ky));
    const g=hypot(x-dx-kx*t,y-dy-ky*t);
    if(g>22.1) return null;
    if(g>20.7) return [46,37,46];
    const h=(x-dx)*.595-(y-dy)*.803;
    if(h>14) return [244,239,242];
    if(h>9) return [195,177,185];
    if(h>3) return [125,112,119];
    if(h>-10) return [100,92,101];
    return [57,54,69];
}
function pose(angle){
    const turn=angle*rad,cs=cos(baseAngle+turn),sn=sin(baseAngle+turn);
    const dx=x0+Z*s+c*length*cs, dy=y0+length*sn;
    // 末端的斜轴柄锥由钢套筒延伸到金帽。
    const ex=dx+17.2, ey=dy+12.5;
    return {cs,sn,dx,dy,ex,ey,turn,th:thick*s*sn*1.52};
}
function ray(x,y,p){
    const {cs,sn,dx,dy,ex,ey,turn,th}=p;
    const v=y-y0,u=(x-x0)/c,r=sqrt(u*u+v*v);
    const spindle=hypot((x-866.44)/.974,y-398.90);
    if(spindle<31.4) return null;
    const g=grip(x,y,dx,dy,ex,ey);
    if(g) return g;
    const T=(u-s*Z/c)*cs+v*sn, n=v*cs-(u-s*Z/c)*sn;
    const lever=crank(T,n,cs,th);
    if(lever) return lever;
    if(r>98.0) return null;
    const phi=atan2(v,u);
    // 保护底片上的轴心、银色外圈、金属后壳与蓝色绕线。
    const armSector=phi>0.29&&phi<1.09;
    if(r>78.5&&!armSector) return null;
    if(r<44){
        const ring=hypot((x-863.4)/.970,y-399.6);
        if(spindle<32.1) return [70,58,62];
        if(ring<40.1){
            const ambient=.5-.5*cos(phi-.8);
            return shade([127,112,114],.92+.56*ambient+.36*clip(1-abs(phi+2.35)/.33));
        }
        if(ring<41.5) return phi<0||phi>2?[249,233,228]:[146,128,131];
        if(ring<42.6) return [89,72,73];
    }
    const rim=r<79?r:hypot((x-861.8)/.962,y-400.0);
    if(rim>96.3) return null;
    const body=plate(x,y,u,v,rim,phi,turn);
    const shadeN = 3.4*sn+9.8*cs;
    if(T>0&&r<82.8&&abs(n-shadeN)<11.5) return shade(body,.71);
    return body;
}
// 3×3 亚像素采样，按覆盖率算透明度。只渲染运动机构的局部 RGBA 片层。
function render(p){
    const out=Buffer.alloc(W*H*4);
    for(let y=top;y<top+H;y++) for(let x=left;x<left+W;x++){
        let sumR=0,sumG=0,sumB=0,cnt=0;
        for(let yy=-1;yy<=1;yy++) for(let xx=-1;xx<=1;xx++){
            const hit=ray(x+xx/3,y+yy/3,p);
            if(!hit)continue;
            sumR+=hit[0]; sumG+=hit[1]; sumB+=hit[2]; cnt++;
        }
        if(!cnt)continue;
        const offset=((y-top)*W+(x-left))*4;
        out[offset]=saturate(round(sumR/cnt));
        out[offset+1]=saturate(round(sumG/cnt));
        out[offset+2]=saturate(round(sumB/cnt));
        out[offset+3]=round(255*cnt/9);
    }
    return out;
}


// 手、竿、后壳由 S08 首格保持。移走摇柄后，从同一湖面补出它遮挡的窄条水面。
// 裁框左上 (892,418)，局部坐标中原摇柄盖 (93,94)，套筒 (76,81)。
// 与前后镜头相同的 24 fps。光色由暖到晨，末两格直接使用 S08 首格。
function shoot(frame){
    const p=pose(angles[frame-8]);
    const time=(18-frame)/10, warm=time*time*(3-2*time);
    const model=render(p);
    const water="clip(min(140-hypot(X+29.4,Y+18.7),hypot(X+29.4,Y+18.7)-82),0,12)";
    const mask="max(max(clip((39-hypot(X-93,Y-94))/8,0,1),clip((31-hypot(X-76,Y-81))/7,0,1)),"+
        "clip((24-abs(X-Y+7.5)*0.707)/6,0,1)*"+water+"/12)";
    const graph=[
        '[0:v]split=2[bg][w]',
        '[w]crop=152:148:1065:446,format=rgba,'+
          "geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='255*("+mask+")'[clean]",
        '[bg][clean]overlay=x=892:y=418:format=rgb:shortest=1[deck]',
        '[deck][1:v]overlay=x='+left+':y='+top+':format=rgb:shortest=1,format=gbrp,'+
          'colorchannelmixer=rr='+(1+.034*warm)+':rg='+(.052*warm)+':gg='+(1-.016*warm)+
          ':bb='+(1-.106*warm)+',format=rgb24[shot]'
    ].join(';');
    ff(['-i',key,'-f','rawvideo','-pix_fmt','rgba','-s',W+'x'+H,'-r','24','-i','pipe:0',
        '-filter_complex',graph,'-map','[shot]',...toPNG(frame)],model);
}


// F8 是硬切起始格，棘轮每格转角不超过 13°，低于 12 孔的半孔距。
// F18–19 固定到下镜已确认的同一张首格原画。F20–55 在剪辑区间外。
sink();
for(let i=8;i<18;i++) shoot(i);
const spec={
    parent:'v001',
    reason:'F0–7 沿用首拍的泡面、双鱼倒影与暗水，倒落到银轮金轴。F8 同心硬切，以 S08-00d 锁定手、蓝竿和水面，独立计算 12 孔卷线盘和曲柄绕轴逆转。暖金退为晨色，F18–19 在 S08 原画上停稳，无切点叠化。',
    windows:[{range:[0,20],cells:[[0,1],...Array.from({length:17},(_,i)=>[cel(i+1),1]),[key,2]]}]
};
writeFileSync(resolve(here,'correction.json'),JSON.stringify(spec,null,2)+'\n');
console.log('S07 逐格摄影输入已生成。主工作板、原始拍次和审片表未改。');
