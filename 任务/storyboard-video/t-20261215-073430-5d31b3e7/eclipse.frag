#version 430
in vec2 xy;
in float proximity;
out vec4 rgba;
uniform sampler2D art;
uniform int plate;
uniform vec3 lamp;
uniform vec2 focus;
uniform float time,age,u,hit,bass;
const vec2 ar=vec2(16./9.,1.);
const vec3 gold=vec3(1.,.501,.121);
float g(float x){return exp(-x*x);}
float lum(vec3 c){return dot(c,vec3(.25,.65,.10));}
vec3 caustic(vec2 q){
    float r=length(q*vec2(1.,3.3));
    float s=sin(92.*r-28.*age+1.6*sin(9.*q.x+time*3.));
    return gold*.28*pow(.5+.5*s,4.)*g((r-.1-age*.7)/.21);
}
void main(){
    vec3 c=texture(art,xy).rgb;
    float y=lum(c);
    vec2 q=(xy-focus)*ar;
    vec2 p=(xy-.5)*ar;
    float r=length(q);
    float d=proximity;
    if(plate==21){
        c=mix(c,vec3(y),.36)*vec3(.98,.97,1.12);
        c.b+=.042*(1.-y);
        c.r+=.23*smoothstep(.6,.9,y);
    }
    if(plate==14 && xy.y>.43)c+=caustic((xy-vec2(.5,.55))*ar);
    // Diffuse smoke on the far surfaces. Edgelight is calculated from the mesh normals.
    vec3 n=normalize(vec3(-dFdx(d)*38.,-dFdy(d)*38.,.5));
    vec3 l=normalize(vec3(-q.x+.2*sin(time*3.),-q.y-.12,.172+.14*cos(time*2.9)));
    float rim=max(.0,dot(n,l))*(1.-n.z);
    float shaft=sin((p.x+p.y*.355-.26*age)*7.+sin(3.*p.x+p.y));
    c+=lamp*(.08+.11*bass)*rim;
    c+=vec3(.23,.239,.42)*(.06+.11*shaft)*pow(1.-d,2.)*max(.0,1.-y);
    float value=sin(15.*r-9.*age+sin(p.x*15.));
    c*=1.+.06*value*(1.-d)*smoothstep(.24,.7,y);
    c+=lamp*pow(max(.0,.5+.5*cos(21.*r-13.*age)),4.)*.047*smoothstep(.51,1.,y);
    if(plate==16){
        float x=abs(p.x);
        float a=1.-smoothstep(.23,.49,xy.y);
        c+=a*gold*2.*g(x/(.042+.033*bass))*(.21+.7*bass);
    }
    if(plate==15){
        c+=vec3(.94,.83,.46)*(.6+.45*sin(34.*r+17.*age))*smoothstep(.59,.99,y);
    }
    c*=.985+.028*bass+.092*hit;
    // Save depth visibility for the moving trails. Reserve the eyes even at glancing angles.
    vec2 face=vec2(-2.);
    if(plate==3) face=vec2(.252,.409);
    if(plate==4) face=vec2(.52,.127);
    if(plate==6) face=vec2(.577,.492);
    if(plate==7) face=vec2(.785,.286);
    if(plate==10) face=vec2(.658,.285);
    if(plate==17) face=vec2(.704,.411);
    if(plate==18) face=vec2(.716,.531);
    if(plate==19) face=vec2(.319,.513);
    float open=smoothstep(.159,.269,length((xy-face)*vec2(1.29,1.)));
    float vis=open*(1.-.71*smoothstep(.37,.61,d));
    rgba=vec4(c,vis);
}
