"""Cutaway animation. A fixed painted background and three individually posed swifts."""
from math import sin, cos, pi, exp
import subprocess

import moderngl as gl
import numpy as np
from flat_film import SIZE, VERT

# All coordinates are screen pixels. The flight paths and lighting advance at
# 60 Hz, while the drawn wing poses follow the original's 30 Hz exposure.
MESH = """#version 330
in vec2 pos;
in vec3 ink;
out vec3 tone;
void main(){
  gl_Position=vec4(pos/vec2(960.,540.)-1.,0.,1.);
  tone=ink;
}"""
PAINT = """#version 330
in vec3 tone;
out vec4 frag;
void main(){frag=vec4(tone,1.);}"""

SKY = """#version 330
in vec2 uv;
uniform sampler2D sky, flight;
uniform float t;
out vec4 frag;
void main(){
  vec2 px=uv*vec2(1920.,1080.)-vec2(0.,119.);
  if(px.y<0. || px.y>=842.){frag=vec4(0.,0.,0.,1.);return;}
  vec3 paper=texture(sky,px/vec2(1920.,842.)).rgb;
  float l=dot(paper,vec3(.213,.715,.072));
  paper=mix(vec3(l),paper,.885)*vec3(1.,1.005,1.032)+vec3(0.,0.,.018);
  vec4 birds=texture(flight,uv);
  vec3 c=paper*(1.-birds.a)+birds.rgb;
  vec2 p=px-vec2(373.,382.);
  float a=atan(p.y,p.x);
  float d=length(p);
  float light=.40+.06*sin(t*3.)+.47*smoothstep(.57,1.,t);
  float streak=pow(abs(cos(5.*a-.2*t)),18.)+.25*pow(abs(cos(12.*a+.15*t)),22.);
  float flare=exp(-d/210.)*(.37+.2*streak)+.44*exp(-d/82.);
  float edge=exp(-abs(p.y+.20*p.x)/8.-d/135.);
  vec3 sun=vec3(1.,.84,.60);
  c+=sun*light*(flare+.32*edge)*(1.-.63*c);
  c+=vec3(.055,.046,.034)*smoothstep(.84,1.,t);
  frag=vec4(min(c,vec3(.992,.990,1.)),1.);
}"""


def flock(n):
    tris=[]
    t=n/105
    cel=(n//2)*2/60

    def swift(x,y,r,tilt,bank,phase,depth,glide):
        # Forward, across the wing span and up. The far wing is painted first.
        ca,sa=cos(tilt),sin(tilt)
        def proj(f,side,z):
            xx=-.83*f+.52*side
            yy=-.18*f-.39*side-.91*z
            return (x+r*(ca*xx-sa*yy),119+y+r*(sa*xx+ca*yy))
        shade=np.array([.17,.115,.15])+depth*np.array([.30,.245,.185])
        warm=np.array([.88,.572,.32])

        def polygon(points,ink):
            for i in range(1,len(points)-1):
                for j in (0,i,i+1):
                    tris.append((*points[j],*ink))

        def wing(sign):
            # Shoulders lead the wrists. The outer primaries flex on recovery
            # and extend into an almost straight swept wing in a glide.
            top=bank*sign+.15+.84*glide*sin(phase)
            tip=bank*sign+.06+1.04*glide*sin(phase-.98)
            fold=.5*(1.+cos(phase-.35))*glide
            def point(u,fore,bend=0):
                a,b=min(.415,u),max(u-.415,0.)
                side=sign*(a*cos(top)+b*cos(tip)*(1.-.15*fold))
                z=a*sin(top)+b*sin(tip)+bend
                return proj(fore-.25*b*fold,side,z)
            wrist=[(0,.112,-.106),(.15,.136,-.151),(.32,.141,-.165),(.415,.127,-.150),
                   (.54,.087,-.136),(.68,.022,-.150),(.83,-.082,-.181),
                   (.95,-.189,-.217),(1.027,-.268,-.270)]
            far=shade+.058 if sign<0 else shade
            for i,((u,a,b),(v,c,d)) in enumerate(zip(wrist,wrist[1:])):
                polygon([point(u,a),point(v,c),point(v,d),point(u,b)],far)
                if i<7:
                    polygon([point(u,a),point(v,c),point(v,c-.010),point(u,a-.012)],
                            .6*far+.4*warm)
            for j in range(4):
                u=.53+j*.095
                polygon([point(u,-.055-j*.012),point(u+.19,-.218-.011*j),
                         point(u+.09,-.107-j*.015)],far)
        wing(-1)
        for side in (-1,1):
            polygon([proj(-.06,0,.034),proj(-.422,side*.14,.045),
                     proj(-.294,0,.013),proj(-.067,0,-.046)],shade)
        profile=[(.36,-.003),(.29,.023),(.257,.061),(.207,.068),(.14,.055),
                 (.024,.08),(-.104,.047),(-.26,.013),(-.148,-.038),(.024,-.086),
                 (.144,-.082),(.235,-.056),(.281,-.024)]
        for a,b in zip(profile,profile[1:]+profile[:1]):
            polygon([proj(.05,0,0),proj(a[0],0,a[1]),proj(b[0],0,b[1])],shade)
        polygon([proj(.32,0,.012),proj(.245,0,.070),proj(.158,0,.058),
                 proj(.22,0,.043)],warm*.76+shade*.24)
        wing(1)

    # Two companions cross the distant sky. The third comes in on a wider
    # arc, banks towards the tower, then catches up in the backlight.
    swift(1330-1220*t,286-116*t-82*sin(pi*t),68-9*t,
          .09+.21*cos(pi*t),.31*cos(5*t),2*pi*3.2*cel+.3,.80,.84-.67*exp(-((t-.52)/.17)**2))
    swift(1580-1340*t,398-225*t-68*sin(pi*t),85-12*t,
          .16+.15*cos(4*t),.27*sin(6*t)-.13,2*pi*3.55*cel-1.9,.59,.78-.63*exp(-((t-.29)/.19)**2))
    swift(2180-1750*t-80*sin(pi*t),648-339*t-68*sin(2*pi*t),202-80*t,
          .24+.21*cos(2*pi*t),-.47+.76*t,2*pi*2.87*cel-1.4,.14+.42*t,
          .87-.81*exp(-((t-.55)/.185)**2))
    return np.asarray(tris,dtype='f4')


class Flight:
    def __init__(self,film,path):
        self.film=film
        c=film.c
        data=subprocess.check_output(['ffmpeg','-v','error','-i',path,'-frames:v','1',
                                      '-f','rawvideo','-pix_fmt','rgb24','pipe:1'])
        self.sky=c.texture((1891,831),3,data)
        self.sky.repeat_x=self.sky.repeat_y=False
        self.planes=c.simple_framebuffer(SIZE,components=4,samples=4)
        self.layer=c.texture(SIZE,4)
        self.resolve=c.framebuffer([self.layer])
        self.mesh=c.program(vertex_shader=MESH,fragment_shader=PAINT)
        self.buf=c.buffer(reserve=65536)
        self.shapes=c.vertex_array(self.mesh,[(self.buf,'2f 3f','pos','ink')])
        self.p=c.program(vertex_shader=VERT,fragment_shader=SKY)
        self.p['sky']=2
        self.p['flight']=3
        self.screen=c.vertex_array(self.p,[])

    def render(self,n):
        vertices=flock(n)
        self.planes.use()
        self.planes.clear(0,0,0,0)
        self.buf.write(vertices.tobytes())
        self.shapes.render(gl.TRIANGLES,vertices=len(vertices))
        self.film.c.copy_framebuffer(self.resolve,self.planes)
        self.film.fb.use()
        self.sky.use(2)
        self.layer.use(3)
        self.p['t']=n/105.
        self.screen.render(vertices=3)
        return self.film.fb.read(components=3,alignment=1)
