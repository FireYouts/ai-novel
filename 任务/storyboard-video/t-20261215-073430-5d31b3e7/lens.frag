#version 430
in vec2 uv;
out vec4 color;
uniform sampler2D sky;
uniform sampler2DArray titles;
uniform float t,age,u,bass,hit,pix;
uniform int shot;
#define S smoothstep
vec3 blur(vec2 v,float level){
    vec2 radius=(1./vec2(textureSize(sky,0)))*exp2(level)*.61;
    vec3 col=vec3(0.);
    for(int i=-1;i<=1;i++){
        for(int j=-1;j<=1;j++)
            col+=textureLod(sky,v+vec2(i,j)*radius,level).rgb*(i==0?2.:1.)*(j==0?2.:1.);
    }
    return col/16.;
}
vec3 film(vec3 v){
    v=max(v,0.);
    return pow(clamp(v*(2.51*v+.03)/(v*(2.43*v+.59)+.14),0.,1.),vec3(.454545));
}
float noise(vec2 p){
    return fract(52.982*fract(dot(p,vec2(.06711056,.00583715))));
}
void main(){
    vec2 p=uv-.5;
    bool fast=shot==7||shot==10||shot==9||shot==8||shot==14||shot==15||shot==16;
    vec2 v=uv;
    vec3 src=textureLod(sky,v,0.).rgb;
    if(fast){
        float s=.022*hit+.055*exp(-age*15.);
        vec3 sum=src;
        for(int j=1;j<=8;j++){
            vec2 q=p*(float(j)/8.-.5)*s;
            sum+=textureLod(sky,v+q,0.).rgb;
        }
        src=mix(src,sum/9.,.54);
        vec2 shift=.008*p*(hit+.21);
        src.r=mix(src.r,textureLod(sky,v+shift,0.).r,.31);
        src.b=mix(src.b,textureLod(sky,v-shift,0.).b,.31);
    }
    vec3 fog=blur(v,2.)*.122+blur(v,4.)*.192+blur(v,5.5)*.195+blur(v,7.)*.216+blur(v,8.)*.107;
    src+=fog*(.88+.22*bass);
    src*=1.-1.32*dot(p,p);
    int id=shot==6?0:shot==11?1:shot==12?2:shot==18?3:-1;
    if(id>=0){
        float reveal=S(.018,.22,u);
        float a=reveal*(1.-S(.87,1.,u));
        if(id==3) a=S(.015,.16,u);
        vec2 pos=uv+vec2(0.,-.018*(1.-reveal));
        float mask=texture(titles,vec3(pos,id)).r;
        float band=id==3?.5:.802;
        float vign=exp(-pow(abs((uv.y-band)*10.),2.));
        if(id!=3)vign+=.8*exp(-pow(abs((uv.y-.165)*22.),2.));
        src*=1.-.83*vign*a;
        vec3 type=id==0?vec3(.78,.91,1.):id==1?vec3(1.,.78,.63):vec3(1.,.84,.55);
        float spec=exp(-abs(pos.x+pos.y*.22-u*1.47+.06)*14.);
        type=mix(type,vec3(1.),spec);
        vec3 typeLight=type*(1.67+2.4*spec-.5*sin(pos.y*30.));
        src=mix(src,typeLight,mask*a);
        src+=type*.27*a*textureLod(titles,vec3(pos,id),4.).r;
    }
    vec3 rgb=film(src*.9);
    rgb+=(noise(gl_FragCoord.xy+fract(t*7.)*163.)-.5)*.019;
    rgb*=.7+.3*S(0.,.19,t);
    rgb*=1.-S(29.86,30.54,t);
    color=vec4(rgb,1.);
}
