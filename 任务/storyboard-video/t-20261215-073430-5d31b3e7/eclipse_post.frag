#version 430
uniform sampler2D scene;
uniform sampler2D typeMask;
uniform int plate,fx;
uniform vec3 lamp;
uniform vec2 aim;
uniform float age,time,u,hit,bass,treble,snap,shutter,wind;
in vec2 uv;
out vec4 rgba;
const vec2 ar=vec2(16./9.,1.);
const vec3 gold=vec3(1.,.53,.12);
#define S smoothstep
float g(float s){return exp(-s*s);}
float gray(vec3 c){return dot(c,vec3(.25,.65,.1));}
float sat(float f){return clamp(f,0.,1.);}
float noise(vec2 v){return fract(52.982*fract(dot(v,vec2(.06711056,.00583715))));}
float ray(vec2 p,float h) {return h/(h+abs(p.y)*17.+abs(p.x)*.14);}
vec3 flare(vec2 p,vec3 hue,float span){
    vec2 s=p/span;
    float r=length(s);
    vec2 z=mat2(.94,-.342,.342,.94)*s;
    float k=ray(s,.008)*2.2+ray(s.yx,.004)+.45*ray(z.yx,.003)+.45*ray(z,.003);
    return hue*(.075/(r+.01)+k)*g(r/.51)+vec3(.96,.843,.55)*g(r/.029);
}
vec3 darksun(vec2 p){
    float a=atan(p.y,p.x);
    float r=length(p);
    float k=pow(u,8.);
    float radius=.136*exp(-u*6.)+.004+.165*k;
    float v=sin(11.*a+age*3.)+sin(23.*a-age*4.)+.7*sin(61.*a);
    float d=r-radius;
    vec3 c=vec3(.003,.006,.014);
    c+=gold*(.67+v*.174)*g(d/(.023+.035*k))*S(-.001,.003,d);
    c+=vec3(1.,.86,.59)*1.75*g((d+.00025)/.00165);
    c+=flare(p+vec2(radius*.85,radius*.515),gold,.15+.65*k)*(.27+.48*k);
    c+=gold*k*2.*g((p.y-.22*p.x)/.006)*g(p.x/.52);
    return c;
}
vec3 curvedStroke(vec2 p,float phase,float dir,float k){
    float h=phase*1.3-.18;
    float r=h-(p.y+dir*p.x*.29+pow(p.x+.3,2.)*.165);
    float x=abs(r);
    float span=g((p.x-dir*(phase-.52)*2.)/.79);
    float core=g(x/.0038)+.47*g((r+.018)/.0017);
    float tail=.18*g(x/.055)+.42*g(x/.014);
    return k*(lamp*(tail+core)+vec3(.97,.90,.7)*core)*span;
}
vec3 circuit(vec2 p){
    float rad=length(p),angle=atan(p.y,p.x);
    float a=age*1.44;
    float radius=(.50-.37*exp(-5.85*age))*(1.+.033*bass);
    vec3 line=vec3(0.);
    for(int i=0;i<2;i++){
        float side=float(i)*2.-1.;
        float f=angle*6.+a*side;
        float petal=.45+.55*pow(abs(cos(f)),.77);
        float k=abs(rad-radius*petal);
        line+=gold*(.82*g(k/.0017)+.23*g(k/.011));
    }
    line+=gold*(g((rad-radius*1.04)/.0016)+g((rad-radius*1.075)/.001));
    return line*S(.06,.24,rad)*(1.-S(.27,.83,age))*.65;
}
vec3 grade(vec3 col) {
    vec3 c=max(col,0.);
    float y=gray(c);
    c=mix(vec3(y),c,.965);
    c=(c-.36)*1.095+.351;
    c+=vec3(.014,.016,.049)*(1.-S(.04,.51,y));
    c+=vec3(.05,.016,-.021)*S(.49,.96,y);
    return max(vec3(.006,.007,.021),c);
}
void main(){
    vec2 p=(uv-.5)*ar;
    vec2 delta=(uv-aim)*ar;
    float strength=hit+.25*snap;
    vec2 dir=(uv-aim)*(.124*hit+.013*snap+.073*shutter);
    dir.x+=wind*(.038*hit+.021*shutter);
    vec2 ab=vec2(.0034,.0004)*hit+(uv-.5)*(.0008+.004*hit);
    vec4 film=textureLod(scene,uv,0.);
    float visible=film.a;
    vec3 mid=film.rgb;
    vec3 c=vec3(textureLod(scene,uv+ab,0.).r,mid.g,textureLod(scene,uv-ab,0.).b);
    float y=gray(c);
    vec3 exposure=vec3(0.);
    for(int i=0;i<8;i++){
        float z=(float(i)+.5)/8.-.24;
        exposure+=textureLod(scene,uv+dir*z,0.).rgb;
    }
    c=mix(c,exposure/8.,sat((strength*1.12+.81*shutter))*.82);
    vec3 bloom=max(textureLod(scene,uv,3.).rgb-.638,0.)*.35+max(textureLod(scene,uv,5.).rgb-.438,0.)*.32;
    c+=bloom*(.131+.088*bass+.384*hit);
    c=grade(c);
    // Silhouettes, a brief ink impact, then clean full colour.
    if(fx==1){
        float lift=S(.0,.84,u);
        float light=S(.36,.85,y+.09*sin(17.*p.x-5.*age));
        c=mix(c,vec3(.031,.049,.112)+lamp*.2*y, .58-.37*lift);
        c*=.42+.42*light+lift*.38;
        c+=.16*lamp*S(.75,.93,y);
    }
    if(fx==2){
        c=vec3(.011,.009,.037)+mix(lamp,vec3(1.),.51)*S(.46,.58,gray(c))*1.12;
        c*=.29+.82*S(.02,.56,u);
    }
    if(fx==3){
        c+=circuit(delta)*visible;
        float d=length(delta)-.92*(1.-exp(-age*4.1));
        c+=gold*(.65*g(d/.005)+.27*g(d/.055))*g(age/.52)*visible;
    }
    if(fx==4 || fx==5){
        float side=fx==4 ? -1. : 1.;
        float w=.13+1.52*pow(u,.68);
        c+=curvedStroke(p,w,side,.95)*visible;
        c+=curvedStroke(vec2(-p.x,p.y),w-.216,-side,.47)*visible;
    }
    if(fx==6){
        float r=length(delta);
        c+=lamp*(.12+.23*treble)*g((r-.26-.15*u)/.058)*visible;
        if(plate==18){
            vec2 h=delta*vec2(.66,3.6);
            float ring=length(h)-(1.-exp(-age*5.4))*.836;
            float weight=(.74*g(ring/.012)+.25*g(ring/.06))*exp(-age*1.9);
            c+=(lamp+vec3(.52,.331,.17))*weight*visible;
        } else c+=curvedStroke(vec2(p.y,p.x),u,-1.,1.1)*visible;
    }
    if(fx==7){
        float sweep=g((p.x+.5-u)/.42);
        c+=gold*(1.15*g(p.x/.006)+.54*g(p.x/.074))*sweep*(1.-S(-.16,.058,p.y));
    }
    if(fx==8)c=mix(c,vec3(gray(c))*.91+vec3(.001,.02,.081),.55);
    if(plate==8 || plate==5 || plate==9 || plate==1 || plate==10 || plate==14 || plate==2){
        float brightness=(.085+.15*bass+.104*treble+.498*hit);
        if(plate==5 || plate==2)brightness*=.53;
        c+=flare(delta,lamp,.21+hit*.34)*brightness;
    }
    if(plate==21)c*=.89;
    if(plate==21 && u>.81)c=mix(c,vec3(gray(c)),S(.81,.96,u));
    if(plate==22)c=darksun(p);
    c+=lamp*hit*hit*.125;
    c*=1.-.287*dot(p,p);
    vec3 over=max(c-.81,vec3(0.));
    c=c-over+.21*(1.-exp(-over/.21));
    if(plate==12){
        float v=S(.025,.162,u);
        float mask=S(.535,.93,uv.y);
        c*=1.-mask*.68*v;
        vec2 q=(uv-vec2(.5,.76))*(1.-.092*exp(-age*5.2))+vec2(.5,.76);
        q.y+=.027*(1.-v);
        vec2 type=textureLod(typeMask,q,0.).rg;
        float glint=.51*g((uv.x+.14*uv.y-.25-age*.45)/.058);
        vec3 metal=mix(vec3(1.,.932,.74),vec3(.91,.618,.254),S(.671,.809,q.y));
        metal+=glint+.036*noise(gl_FragCoord.xy);
        c=mix(c,metal,type.r*v);
        c=mix(c,vec3(.992,.942,.822),type.g*v);
    }
    c+=vec3((noise(gl_FragCoord.xy+fract(time*47.15)*139.)-.5)*.021);
    c*=1.-S(30.057,30.535,time);
    rgba=vec4(c,1.);
}
