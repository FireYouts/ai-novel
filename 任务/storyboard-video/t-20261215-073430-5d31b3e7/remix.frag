#version 430
// The delivery texture and the render target both use top-left origins.
in vec2 uv;
out vec4 rgba;
uniform sampler2D foot;
uniform sampler2DArray glyph,poster;
uniform float u, t, age, zoom, impulse;
uniform int style,label;
uniform bool vert;
uniform vec2 center;
const vec3 paper=vec3(.977,.969,.903);
const vec3 ink=vec3(.023,.024,.047);
const vec3 lemon=vec3(1.,.923,.061);
const vec3 coral=vec3(1.,.151,.351);
const vec3 teal=vec3(.17,.94,.933);
const float cinema=1916./806.;
const float wide=16./9.;
#define S smoothstep
float hit;
float ar;
float lum(vec3 c) { return dot(c,vec3(.2126,.7152,.0722)); }
float gauss(float v) {return exp(-v*v);}
float sat(float v) {return clamp(v,0.,1.);}
float grain(vec2 p) {return fract(52.982*fract(dot(p,vec2(.06711056,.00583715))));}
float ease(float a){ return 1.-pow(1.-sat(a),3.); }
// Unit coordinates within the actual 2.37:1 picture. Protect both boundaries
// against sampling the music subtitles, including on the graded transition frames.
vec2 src(vec2 q) {return (vec2(2.,137.)+clamp(q,vec2(0.),vec2(1.))*vec2(1916.,806.))/vec2(1920.,1080.);}
vec3 panel(vec2 pos,vec2 mid,vec2 span,float scale, vec2 focus){
    float ratio=ar*span.x/span.y/cinema;
    vec2 extent=vec2(min(1.,ratio),min(1.,1./ratio))/scale;
    vec2 offset=clamp(focus,extent*.5,1.-extent*.5);
    vec2 q=(pos-mid)*extent/span+offset;
    return textureLod(foot,src(q),max(0.,log2(806.*extent.y/(span.y*(vert?1920.:1080.))))).rgb;
}
vec3 shot(vec2 pos,vec2 point,float z){
    return panel(pos,vec2(.5),vec2(1),z,point);
}
vec3 letterbox(vec2 pos){
    // Preserve the original publisher mark in the upper matte of the wide cut.
    if(abs(pos.y-.5)>.373){
        if (pos.x>.77 && pos.y<.11) return textureLod(foot,pos,0.).rgb;
        return vec3(0.);
    }
    vec2 q=(pos-.5)/(1.+.056*hit)+.5;
    return textureLod(foot,q,0.).rgb;
}
float halftone(vec2 xy){
    vec2 p=mat2(.866,.5,-.5,.866)*xy/7.;
    return 1.-S(.22,.35,length(fract(p)-.5));
}
vec3 separator(vec3 c,float d,vec3 edge){
    c=mix(edge,c,S(.003,.0036,abs(d+.001)));
    return mix(ink,c,S(.0012,.0017,abs(d-.001)));
}
// Two synchronized panels allow distinct objects in a wide frame to keep their relative positions.
vec3 pairView(vec2 p,float y0,float angle,vec2 f1,vec2 f2,float s1,float s2,vec3 edge){
    float slit=y0+(p.x-.5)*angle;
    float h=abs(angle);
    float d=p.y-slit;
    vec3 c=d<0.?panel(p,vec2(.5,(y0+h*.5)*.5),vec2(1.,y0+h*.5),s1,f1):
                      panel(p,vec2(.5,(1.+y0-h*.5)*.5),vec2(1.,1.-y0+h*.5),s2,f2);
    return separator(c,d,edge);
}
vec3 strips(vec2 p,vec2 a,vec2 b,vec2 c,vec3 z,float slant,float reveal){
    float yy=p.y+(p.x-.5)*slant;
    int idx=int(clamp(floor(yy*3.),0.,2.));
    float base=(float(idx)+.5)/3.;
    vec3 col=panel(p,vec2(.5,base),vec2(1.,.333334+abs(slant)),z[idx],idx==0?a:idx==1?b:c);
    vec3 dye=idx==0?teal:idx==1?lemon:coral;
    float power=S(.0,.18,reveal-float(idx));
    col=mix(ink+.69*lum(col)*dye*.55+.078*halftone(gl_FragCoord.xy)*dye,col,power);
    return separator(col,yy-(yy<.5?.333333:.666667),dye);
}
vec3 sequence(vec2 p){
    if(style==7){
        vec2 q=(p-.5)*vec2(ar,1.);
        float k=length(q);
        float light=.008+.11*exp(-age*8.)+.047*pow(u,9.);
        vec3 col=ink*.28+lemon*gauss(k/light)*1.6;
        col+=vec3(1.,.62,.19)*(.78*gauss(q.y/.00165)*gauss(q.x/(light*5.))+.59*gauss(q.x/.0017)*gauss(q.y/(light*2.8)));
        float fade=1.-S(.0,.34,u);
        vec3 eyes=vert?pairView(p,.494,-.114,vec2(.379,.54),vec2(.698,.671),1.82,1.81,lemon):letterbox(p);
        return mix(col,eyes,fade);
    }
    if(!vert){
        vec3 c=letterbox(p);
        if(style==1 && abs(p.y-.5)<.373){
            float b=p.x<.431?.0:p.x<.628?1.:2.;
            float reveal=S(0.,.119,u*3.-b);
            vec3 dye=b==0.?teal:b==1.?lemon:coral;
            c=mix(.5*lum(c)*dye+.03*halftone(gl_FragCoord.xy),c,reveal);
        }
        return c;
    }
    if(style==1)
        return strips(p,vec2(.326,.295),vec2(.543,.416),vec2(.746,.707),
                      vec3(1.75,1.70,1.66)+.068*u,.048,3.*u);
    if(style==2)
        return pairView(p,.51,.069,vec2(.361,.39),vec2(.618,.39),1.13,1.16,lemon);
    if(style==3)
        return pairView(p,.39,-.055,vec2(.422,.28),vec2(.784,.59),1.24,1.12,coral);
    if(style==4){
        float k=style==4 && t<5.26?1.:0.;
        return pairView(p,.405,-.07,vec2(k>.5?.627:.608,.448),vec2(.243,.432),1.04,1.006,k>.5?coral:teal);
    }
    if(style==5)
        return strips(p,vec2(.184,.467),vec2(.471,.475),vec2(.782,.431),vec3(2.23,2.24,2.23),-.025,1.+u*4.);
    if(style==6){
        return pairView(p,.494,-.114,vec2(.379,.54),vec2(.698,.671),1.63+.19*u,1.62+.19*u,lemon);
    }
    if(style==8){
        float lim=.694-.09*(p.x-.5);
        if(p.y<lim) return panel(p,vec2(.5,.3695),vec2(1.,.739),1.+.028*hit,vec2(.522,.5));
        vec3 crop=panel(p,vec2(.5,.825),vec2(1.,.35),1.55,vec2(.567,.432));
        vec3 strip=mix(ink,teal*.65,lum(crop)*.75+.23*halftone(gl_FragCoord.xy));
        return separator(strip,p.y-lim,teal);
    }
    if(style==9){
        return pairView(p,.4,.072,vec2(.159,.487),vec2(.478,.51),1.,1.06,teal);
    }
    if(style==10)
        return pairView(p,.52,-.098,vec2(mix(.481,.302,S(0.,.54,u)),.445),vec2(.688,.484),1.11,1.,teal);
    if(style==11){
        return shot(p,vec2(.682,.42),1.14+.155*u);
    }
    if(style==12)
        return pairView(p,.42,-.099,vec2(.285,.563),vec2(.646,.483),1.02,1.,coral);
    if(style==13)
        return shot(p,vec2(mix(.682,.701,u),.692),1.015+.30*u*u);
    if(style==14)
        return pairView(p,.423,-.073,vec2(.375,.50),vec2(.753,.59),1.016,1.05,lemon);
    if(style==15)
        return pairView(p,.41,.085,vec2(.273-.075*u,.19),vec2(.518,.34),1.91,1.32,teal);
    if(style==16)
        return shot(p,center,1.);
    if(style==17)
        return strips(p,vec2(.229,.204+.034*u),vec2(.435,.21+.185*u),vec2(.69-.033*u,.379+.154*u),
                      vec3(2.21,2.39,1.94)+.072*u,.046,4.);
    return shot(p, center,zoom*(1.+.041*hit));
}
vec3 cover(vec2 p){
    // Three separately selected poses, in parallel slanted panels.
    float d=vert?p.y+.064*(p.x-.5):p.x+.107*(p.y-.5);
    float band=vert?.263:1./3.;
    int idx=int(clamp(floor(d/band),0.,2.));
    float unit=float(idx);
    float offset=exp(-age*12.)*(idx==1?-1.:1.);
    vec2 mid=vert?vec2(.5,(unit+.5)*band):vec2((unit+.5)*band,.332);
    vec2 span=vert?vec2(1.,.337):vec2(.461,.81);
    vec2 focus=idx==0?vec2(.515,.308):idx==1?vec2(.508,.435):vec2(.55,.372);
    vec2 q=p-mid;
    q.x+=.133*offset;
    float h=vert?(idx==1?.799:.563):(idx==1?.994:.775);
    vec2 ext=vec2(h*ar*span.x/span.y/cinema,h)*(1.-.042*u);
    vec2 uv0=q*ext/span+clamp(focus,ext*.5,1.-ext*.5);
    vec3 col=textureLod(poster,vec3(src(uv0),unit),0.).rgb;
    float edge=d-(d<band*1.5?band:band*2.);
    vec3 dye=idx==0?teal:idx==1?lemon:coral;
    col=clamp((col-.37)*1.12+.38,0.,1.);
    col+=dye*.055;
    float pat=halftone(gl_FragCoord.xy);
    float mask=S(.24,.5,abs(vert?p.x-.5:p.y-.3));
    col+=.13*pat*mask*dye;
    col=separator(col,edge,idx==2?coral:lemon);
    float base=vert?.743:.608;
    col=mix(col,ink,S(base-.115,base+.069,p.y));
    col+=vec3(.022,.019,.023)*pat*S(base,base+.08,p.y);
    return col;
}
void main(){
    vec2 p=uv;
    ar=vert?1./wide:wide;
    hit=impulse*exp(-age*14.);
    vec2 j=.009*hit*vec2(sin(age*119.),cos(age*162.));
    vec3 col=style==18?cover(p):sequence(p+j);
    if(style!=18){
        col=clamp((col-vec3(.34))*1.04+.345,0.,1.);
        col=mix(vec3(lum(col)),col,1.045);
        col+=hit*.123*vec3(.86,.88,1.);
        if(vert) col*=1.-.15*dot(p-.5,p-.5);
    }
    if(label>=0){
        bool end=label==3;
        float k=end?S(.01,.13,u):S(.016,.16,u)*(1.-S(.827,.975,u));
        float dx=end?0.:.31*(1.-ease((u-.012)*5.))-.21*S(.85,1.,u);
        vec2 q=p;
        float cy=end?(vert?.802:.684):(vert?.747:.698);
        if(end){
            float scale=1.-.098*exp(-age*6.7)*cos(age*18.);
            q=(p-vec2(.5,cy))*scale+vec2(.5,cy);
            if(p.y>.908)q=p;
        }else{
            col*=1.-.30*k*gauss((p.y-cy)/.15)*gauss((p.x-.21)/.37);
        }
        if(!end||p.y<.908){
            q.x+=(p.y-cy)*.147/ar+dx;
            q.y+=.036*(p.x-(end?.5:.23))*ar;
        }
        vec4 type=textureLod(glyph,vec3(q,float(label)),0.);
        col=mix(col,type.rgb,type.a*k);
        if(end) col+=.38*exp(-age*12.)*lemon;
    }
    col*=1.-S(30.17,30.541,t);
    rgba=vec4(col,1.);
}
