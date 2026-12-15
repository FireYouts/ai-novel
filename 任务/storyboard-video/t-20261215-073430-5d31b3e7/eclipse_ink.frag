#version 430
// One material pass per drawing, in source space. Ink boundaries stay locked to the scene.
uniform sampler2D paint;
uniform float strength;
in vec2 uv;
out vec4 rgba;
float Y(vec3 c){return dot(c,vec3(.25,.65,.10));}
#define S smoothstep
float tone(float y) {
    float v=.045;
    v+=.081*S(.051,.123,y);
    v+=.082*S(.138,.215,y);
    v+=.116*S(.240,.309,y);
    v+=.163*S(.371,.425,y);
    v+=.145*S(.514,.617,y);
    v+=.165*S(.666,.737,y);
    v+=.137*S(.827,.946,y);
    return v;
}
void main(){
    vec2 px=1./vec2(textureSize(paint,0));
    vec3 c=textureLod(paint,uv,0.).rgb;
    float y=Y(c);
    vec3 avg=vec3(0.);
    float weight=0., local=0., edge=0., med=0.;
    for(int i=-3;i<=3;++i)for(int j=-3;j<=3;++j){
        vec2 p=vec2(i,j);
        vec3 v=textureLod(paint,uv+px*p,0.).rgb;
        float l=Y(v);
        float k=exp(-dot(p,p)*.139);
        float w=k*exp(-dot(c-v,c-v)*37.);
        avg+=v*w;
        weight+=w;
        med+=k;local+=l*k;
        if(abs(i)<=1 && abs(j)<=1)edge=max(edge,abs(y-l));
    }
    avg/=weight;
    local/=med;
    vec3 basePaint=mix(c,avg,.705);
    float luma=Y(basePaint);
    float skin=S(.03,.17,basePaint.r-basePaint.b)*S(.22,.563,basePaint.g)*S(.13,.454,basePaint.b);
    // Broad cool half-shadows, restrained warm highlights. Preserve eye and ribbon colour.
    float glow=S(.69,.987,luma);
    vec3 ink=vec3(.023,.03,.069);
    float zone=tone(luma);
    float value=mix(luma,zone,.66);
    vec3 pigment=basePaint-luma;
    pigment*=vec3(.89,.878,.972);
    float hot=S(.28,.57,basePaint.r-basePaint.b)*S(.56,.97,basePaint.r);
    vec3 lit=vec3(value)+pigment;
    lit=mix(lit,vec3(value)+vec3(.095,.002,-.063),.29*skin);
    lit+=vec3(-.004,.009,.016)*(1.-glow);
    lit=mix(lit,vec3(.946,.928,.829),.113*hot);
    lit-=glow*vec3(.029,.025,.006);
    float line=S(.027,.155,local-y)*S(.033,.207,edge);
    lit=mix(lit,ink,.48*line*(1.-S(.39,.74,luma)));
    lit+=vec3(.148,.15,.128)*max(y-local,0.)*S(.12,.34,edge);
    rgba=vec4(mix(c,lit,strength),1.);
}
