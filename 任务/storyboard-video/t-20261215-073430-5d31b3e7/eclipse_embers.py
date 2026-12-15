"""Instanced sparks and tumbling shards for the 16:9 eclipse composite."""

import moderngl as gl


_VERTEX = """#version 430
uniform float t, age, amount, gust, burst, bass, shot;
uniform int layer, hue;
out vec2 uv;
out vec3 bary;
flat out vec3 color;
flat out float strength, heat;
const float AR=16./9.;

// Scramble integer instance IDs. Every draw of the same frame is deterministic.
uint hash(uint n) {
    n ^= n >> 16; n *= 0x7feb352du;
    n ^= n >> 15; n *= 0x846ca68bu;
    return n ^ (n >> 16);
}
float rnd(uint n) { return float(hash(n)) * (1./4294967296.); }
mat2 rot(float a) { float c=cos(a),s=sin(a); return mat2(c,s,-s,c); }
vec3 project(vec3 p) { return vec3(p.x/AR,p.y,0.)/p.z; }
vec3 glow(float w) {
    vec3 gold=vec3(1.,.47,.069);
    if(hue==1 && w>.21) return vec3(1.,.083,.042);
    if(hue==2 && w>.25) return vec3(.16,.525,1.);
    return gold;
}
const vec2 quad[6]=vec2[](vec2(-1.,-1.),vec2(1.,-1.),vec2(1.,1.),
                          vec2(-1.,-1.),vec2(1.,1.),vec2(-1.,1.));

void main() {
    uint k=hash(uint(gl_InstanceID)+uint(layer)*4099u+uint(shot)*65537u);
    float r=rnd(k),s=rnd(k+1u),v=rnd(k+2u),w=rnd(k+3u),j=rnd(k+4u);
    float freq=1.9+v*4.2, phase=w*62.+t*freq;
    float power=clamp(.5*amount+.5,0.,1.45);
    // Floor to ceiling drift in camera space. Wrap only outside the frustum.
    float z=.65+2.5*r*r+.115*sin(1.2*t+31.*s);
    float wind=gust*(1.95+v*3.9);
    float pace=layer==0?.42:1.;
    vec2 path=vec2(.103+.23*sin(s*27.)+wind,-.22-.48*j)*pace;
    vec2 shake=vec2(.056*sin(phase),.047*cos(phase*.67));
    vec2 span=vec2(5.2,3.35);
    vec2 track=vec2(rnd(k+5u),rnd(k+6u))-.5;
    vec2 off=mod((track+.5)*span+(t*path+shake)/(.765+2.5*r*r),span)-.5*span;
    vec3 p=vec3(off*(.765+2.5*r*r),z);
    vec2 vel=(path+vec2(.056*freq*cos(phase),-.0315*freq*sin(phase*.67)))/z;
    float fade=1.;
    if(layer==3) {
        // A separate shower at the cut. Ballistic travel never follows the
        // falling audio envelope backwards.
        float a=age*(1.7+1.6*j);
        vec2 ray=rot(s*6.2831853)*vec2(1.,0.);
        float radius=.11+.38*v+2.75*(1.-exp(-a));
        p=vec3(ray*radius+vec2(wind*.27*age,.23*age*age),z);
        vel=(ray*7.9*exp(-a)+vec2(.27*wind,.46*age))/z;
        fade=(.14+.86*burst)*exp(-2.2*age);
    }
    vec2 nd=project(p).xy;
    float edges=smoothstep(.26,.93,length(nd*vec2(1.08,.94)));
    float density=1.-smoothstep(.29*amount+.23,.29*amount+.52,rnd(k+7u));
    strength=fade*density*min(amount,1.)*mix(.25,1.,edges);
    heat=0.; uv=vec2(0.); bary=vec3(0.);
    if(layer==0) {
        // Irregular octahedra. Each instance has its own 3D spin and glint.
        int face=gl_VertexID/3, vertex=gl_VertexID%3;
        vec3 x=vec3(1.,0.,0.),y=vec3(.17,.35+.29*w,0.),e=vec3(.06,-.04,.24+.14*j);
        x.xy=rot(t*(.71+s)+11.*w)*x.xy;
        y.xy=rot(t*(.71+s)+11.*w)*y.xy;
        e.xy=rot(t*(.71+s)+11.*w)*e.xy;
        mat2 tilt=rot(9.*j+t*(1.57+v));
        x.yz=tilt*x.yz; y.yz=tilt*y.yz; e.yz=tilt*e.yz;
        vec3 a=(face&1)!=0?x:-x*.67;
        vec3 b=(face&2)!=0?y:-y*1.2;
        vec3 c=(face&4)!=0?e:-e;
        vec3 normal=normalize(cross(b-a,c-a));
        if(dot(normal,c)<0.) normal=-normal;
        float size=(.026+.094*pow(s,3.))*min(1.16,power);
        vec3 corner=vertex==0?a:vertex==1?b:c;
        bary[vertex]=1.;
        float light=max(0.,dot(normal,normalize(vec3(-nd.x,-1.,-.32))));
        color=vec3(.012,.014,.028)+vec3(.087,.085,.125)*light;
        heat=(pow(light,9.)+.06*light)*(.62+.45*bass);
        color+=vec3(1.,.47,.104)*heat*.65;
        strength*=smoothstep(.28,.86,length(nd))*step(0.,-dot(normal,p))*.96;
        gl_Position=vec4(project(p+size*corner),1.);
    } else {
        uv=quad[gl_VertexID];
        vec2 dir=normalize(vel+vec2(.0001));
        float rad=(.0038+.012*s*s)*power/z;
        float axis=rad*(1.28+1.6*w)+min(.18,.021*length(vel));
        float blink=.7+.3*sin(phase*2.);
        heat=(.49+.43*blink+.23*bass+.38*burst)*(.56+.75*j);
        color=glow(w);
        if(layer==1) {
            axis=rad=(.026+.075*s*s)/(.76+1.3*r);
            strength*=edges*.135*blink;
        } else if(layer==3) {
            rad*=.72; axis*=.81;
        }
        vec2 q=dir*(uv.x*axis)+vec2(-dir.y,dir.x)*(uv.y*rad);
        gl_Position=vec4(nd+q/vec2(AR,1.),0.,1.);
    }
}
"""

_FRAGMENT = """#version 430
uniform int layer;
in vec2 uv;
in vec3 bary;
flat in vec3 color;
flat in float strength,heat;
out vec4 rgba;
void main() {
    if(layer==0) {
        vec3 pixel=bary/max(fwidth(bary),vec3(.00001));
        float edge=1.-smoothstep(.06,1.39,min(pixel.x,min(pixel.y,pixel.z)));
        vec3 c=color+edge*vec3(1.,.59,.175)*(.11+1.48*heat);
        rgba=vec4(c,1.)*strength;
    } else {
        float d=dot(uv,uv);
        if(layer==1) {
            float disk=(1.-smoothstep(.46,1.,d))*(.53+.48*d);
            rgba=vec4(color*disk*strength,0.);
        } else {
            float core=exp(-15.*d);
            float aura=exp(-4.*d);
            vec3 c=color*(core+.19*aura)+vec3(.91,.86,.73)*core*core*.76;
            rgba=vec4(c*strength*heat,0.);
        }
    }
}
"""


class Embers:
    def __init__(self, ctx):
        self.ctx = ctx
        self.program = ctx.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)
        self.vao = ctx.vertex_array(self.program, [])

    def draw(self, t, age, shot, amount, gust, hue, burst, bass):
        ctx = self.ctx
        ctx.disable(gl.DEPTH_TEST | gl.CULL_FACE)
        ctx.enable(gl.BLEND)
        ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
        ctx.blend_equation = gl.FUNC_ADD
        try:
            if amount <= 0:
                return
            for name, value in zip(('t','age','shot','amount','gust','burst','bass'),
                                   (t,age,shot,amount,gust,burst,bass)):
                self.program[name].value = float(value)
            self.program['hue'].value = int(hue)
            for layer, count in enumerate((57, 36, 470, 240)):
                if layer == 3 and (age > .95 or burst < .01):
                    continue
                self.program['layer'].value = layer
                self.vao.render(mode=gl.TRIANGLES, vertices=6 if layer else 24, instances=count)
        finally:
            ctx.disable(gl.BLEND)
