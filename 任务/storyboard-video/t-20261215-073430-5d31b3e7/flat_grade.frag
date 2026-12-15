#version 330
// Single 2D video plane. No generated frames, optical flow or depth reprojection.
in vec2 uv;
out vec4 outColor;
uniform sampler2D frameTex, typeTex;
uniform vec4 crop;
uniform float time;
uniform int original;
uniform bool soften;
uniform bool plainBars;
const vec2 size=vec2(1920,1080);
const vec3 navy=vec3(.036,.049,.107);
#define S smoothstep

vec3 sampleFootage(vec2 q){
    vec3 c=texture(frameTex,q).rgb;
    vec2 d=1./size;
    vec3 around=.25*(texture(frameTex,q+d*vec2(1,0)).rgb+texture(frameTex,q-d*vec2(1,0)).rgb+
                      texture(frameTex,q+d*vec2(0,1)).rgb+texture(frameTex,q-d*vec2(0,1)).rgb);
    return c+clamp(.265*(c-around),vec3(-.024),vec3(.024));
}
vec3 colorPass(vec3 c){
    float l=dot(c,vec3(.213,.715,.072));
    float dark=1.-S(.025,.43,l);
    float light=S(.55,1.,l);
    float warm=S(.045,.37,c.r-c.b);
    // Keep bright warm clouds readable and keep a blue-black ink floor in both sequences.
    c=mix(vec3(l),c,1.025-.104*warm);
    c=c*vec3(1.004,1.014,1.029)-vec3(.017,.016,.012);
    c=mix(c,navy,.224*dark);
    c+=vec3(-.009,-.002,.03)*dark;
    c+=vec3(-.012,-.006,.027)*light;
    c+=vec3(.011,-.005,.022)*S(.28,.8,c.r-c.g);
    return clamp(c,vec3(.011,.012,.028),vec3(.984,.983,.999));
}
vec3 title(vec3 c,vec2 px){
    float age=time-27.81666666;
    if(age<0.)return c;
    vec2 q=(px-vec2(48.,296.)) / vec2(620.,464.);
    if(any(lessThan(q,vec2(0.)))||any(greaterThanEqual(q,vec2(1.))))return c;
    vec3 ink=texture(typeTex,q).rgb;
    float wipe=1.-S(-.025,.044,q.x+.042*q.y-1.24*S(.02,.39,age));
    float seal=S(.27,.415,age);
    c=mix(c,vec3(.066,.067,.126),wipe*ink.r);
    c=mix(c,vec3(.087,.094,.152),S(.325,.58,age)*ink.g);
    return mix(c,vec3(.765,.083,.125),seal*ink.b);
}
void main(){
    vec2 px=uv*size;
    vec2 outPos=vec2(uv.x,(px.y-119.)/842.);
    vec3 c;
    if(outPos.y<0.||outPos.y>=1.){
        // Earlier cuts retain the source's top strip. The clean cut uses two matte bars.
        c=(!plainBars && outPos.y<0.) ? texture(frameTex,uv).rgb : vec3(0.);
    }else{
        vec2 q=(crop.xy+outPos*crop.zw)/size;
        c=colorPass(sampleFootage(q));
        // The animation contains cuts to paper white. Keep the ink and lower the white point
        // only on those original drawings. No extra flash or animated exposure envelope.
        if(original>=6721 && original<=6724) c*=vec3(.875,.923,.968);
        if(original>=6857 && original<=6865) c*=vec3(.813,.887,.941);
        if(original>=7167 && original<=7176) c*=vec3(.693,.794,.886);
        // V5: shape the two brief inversions on their original drawings.
        // A cool floor in the darkest ink carries the preceding blue through the cut.
        if(soften){
            if(original>=6721 && original<=6723) c*=vec3(.83,.86,.90);
            if(original==6724) c=mix(c,vec3(.54,.66,.82),.27);
            if(original==6725) c*=vec3(.84,.88,.94);
            if(original>=7170 && original<=7171) c*=vec3(.83,.86,.91);
            if(original>=7172 && original<=7174) c=mix(c,vec3(.45,.55,.74),.34);
            if(original>=7175 && original<=7176) c*=vec3(.80,.84,.89);
        }
        c=title(c,px);
    }
    outColor=vec4(c*(1.-S(30.025,30.53,time)),1.);
}
