#version 430
in vec2 uv;
out vec4 color;
uniform float t, age, u, hit, bass, high, pix;
uniform int shot;
uniform float weight=1.;
const float PI=3.14159265, TAU=6.2831853;
const vec3 gold=vec3(1.,.452,.091),ice=vec3(.39,.79,1.),flame=vec3(1.,.038,.007);
#define S smoothstep
float sat(float a){return clamp(a,0.,1.);}
float sq(float a){return a*a;}
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}
vec2 dir(float a){return vec2(cos(a),sin(a));}
float hash(vec2 p){
    vec3 q=fract(p.xyx*vec3(.1031,.103,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
}
float noise(vec2 p){
    vec2 i=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
float fbm(vec2 p){
    float k=.52,v=0.;
    for(int i=0;i<6;i++){v+=k*noise(p); p=mat2(1.62,1.27,-1.27,1.62)*p+2.8; k*=.49;}
    return v;
}
float gau(float k){return exp(-k*k);}
float ink(float x,float r,float aa){return 1.-S(max(0.,r-aa*.55),r+aa*.55,abs(x));}
float spike(vec2 p,float size){
    vec2 v=abs(p)/size;
    return exp(-length(v)*14.)*6.+.95*exp(-v.x*1.8-v.y*240.)+
         .53*exp(-v.y*4.-v.x*190.)+.8*exp(-length(v)*3.)*exp(-v.x*v.y*165.);
}
float stars(vec2 p,float k){
    vec2 id=floor(p*k),f=fract(p*k)-.5;
    float v=hash(id+54.1);
    f+=.69*(vec2(hash(id+30.),hash(id+62.))-.5);
    float d=length(f);
    float r=(.015+.018*hash(id+5.))*max(.85,pix*460.);
    return S(.78,1.,v)*(.32+.68*sq(sin(t*1.1+v*70.)))*(gau(d/r)+.09*gau(d/(r*3.)));
}
vec3 space(vec2 p,vec3 tone,float spin){
    vec2 q=rot(spin)*p;
    vec2 z=q*1.55+vec2(.03*t,-t*.048);
    float a=fbm(z+fbm(z*1.38));
    float dust=fbm(z*2.9+vec2(a*2.,-a*1.4));
    float n=pow(sat(1.13*a+.55*dust-.435),3.);
    vec3 base=mix(vec3(.003,.009,.026),tone*.02,.2);
    vec3 col=base*(.2+3.5*n)+(.11*tone+vec3(.006,.004,.018))*n;
    col+=mix(vec3(.52,.68,.95),tone,.38)*(stars(q+.006*t,17.)*.82+stars(q+.01*t,34.)*.48);
    return col;
}
// Backlit sphere. The corona is advected radially in angular coordinates, with
// a thin limb, a turbulent mantle, solar prominences and an orbiting flare.
vec3 eclipse(vec3 back,vec2 p,float R,vec3 tone,float a0,float power,float aa){
    float d=length(p),s=d-R,h=s/R,ang=atan(p.y,p.x);
    vec2 v=p/max(d,.0001);
    float face=S(-aa,aa,s);
    float side=dot(v,dir(a0))*.5+.5;
    float m=.32+.68*side;
    float f=fbm(v*4.3+vec2(-h*2.+t*.19,.12*t));
    float fil=fbm(22.*v+f*3.+vec2(-h*6.+t*.8,.43*t));
    float b=noise(94.*v+vec2(t*.6,-h*8.));
    float prominence=(.018+.15*pow(f,3.)+.04*fil);
    float rim=exp(-abs(h)*116.)+gau(s/max(R*.005,aa));
    float cor=exp(-abs(h)/prominence)*(.53+2.*fil*fil+.45*b);
    float rays=pow(max(.001,fil*.84+b*.16),3.)*exp(-max(h,0.)*2.3);
    vec3 sky=back+tone*m*power*(cor*1.5+rays*1.69+.064*exp(-abs(h)*1.8));
    float rock=fbm(p/R*4.+t*.03);
    vec3 dark=vec3(.001,.0015,.003)*(.44+rock)+tone*(.026*sq(rock)*pow(min(1.,d/R),4.)+.065*exp(-abs(h)*18.))*m;
    vec3 c=mix(dark,sky,face);
    c+=power*(tone+.16)*rim*(.7+f*1.3)*m;
    vec2 point=p-dir(a0)*R;
    c+=power*mix(tone,vec3(1.),.22)*spike(point,.72*R);
    c+=power*tone*pow(side,84.)*1.6*exp(-abs(h)*22.);
    return c;
}
// Perspective surface with small capillary waves laid over longer rolling crests.
vec3 sea(vec2 p,float horizon,float R,float height,float sun,vec3 tint){
    float y=max(0.,horizon-p.y);
    float depth=.73/(.064+y);
    vec2 v=vec2(p.x*depth,depth*2.);
    float w=fbm(v*vec2(1.5,4.)-vec2(.32,.58)*t);
    float a=fbm(v*vec2(4.,15.)+vec2(w*3.,w*6.)+vec2(.31,-1.45)*t);
    float b=noise(v*vec2(9.,54.)-vec2(2.1,.63)*t+w*4.);
    float slope=a-.52+.41*(w-.5)+.22*(b-.5);
    vec2 reflectUV=vec2(p.x+.17*slope,y-height+slope*(1.+1.8*y));
    float delta=abs(length(reflectUV)-R);
    float glint=exp(-delta*28.)+.24*exp(-delta*5.);
    float path=gau(p.x/(.06+.57*y)+.92*slope);
    vec3 c=vec3(.003,.008,.018)*(.15+sq(a)*4.);
    c+=tint*(.07+.14*w)*exp(-y*14.);
    c+=tint*sun*(glint*(.16+.84*path)+path*(1.35*S(.12,.33,slope)+.055))*exp(-y*1.5);
    return c+(.35*tint+.12)*gau(y/.0022);
}
// Tilted annular planes projected from a finite eye, with occlusion by the globe.
vec3 orbit(vec3 c,vec2 p,float R,float rad,float tilt,float roll,float spin,vec3 tint,float aa){
    vec2 v=rot(roll)*p;
    float k=cos(tilt),s=sin(tilt),eye=3.7;
    float y=v.y*eye/max(.04,eye*k+s*v.y);
    float z=s*y;
    vec2 q=vec2(v.x*(1.-z/eye),y);
    float r=length(q),d=r-rad,a=atan(q.y,q.x)+spin;
    float width=aa/max(.29,k);
    if((z<0. && length(p)<R)||abs(d)>.117)return c;
    float shimmer=pow(.5+.5*cos(4.*a+.5*t),9.)+pow(.5+.5*cos(7.*a-t),23.);
    float bar=ink(d,.012,width);
    float edge=ink(abs(d)-.012,.002,width)+ink(d+.037,.001,width);
    float tick=ink(d-.035,.013,width)*ink(rad*sin(a*64.),.12,width*64.);
    float rhomb=abs(d-.032)+.36*abs(sin(a*8.))*.95;
    float badge=ink(rhomb-.037,.002,width)+ink(rhomb,.019,width);
    float mat=(.07+shimmer)*(.7+.3*cos(d*170.));
    c*=1.-.95*bar;
    return c+tint*((bar*mat+.76*edge+.49*tick+badge*1.75)*(.31+shimmer*1.72));
}

// Polar goldwork. Two facets per leaf, narrow bevels and a recessed centre.
// Each motif has an independent silhouette, expansion and counter-rotation.
vec3 jewel(vec2 p,int kind,float turn,float open,float aa){
    float r=length(p),a=atan(p.y,p.x);
    bool snow=kind==0,red=kind==1;
    vec3 metal=red?vec3(1.,.215,.045):snow?vec3(.58,.85,1.):gold;
    vec3 c=vec3(0.);
    for(int j=0;j<3;j++){
        float i=float(j);
        float n=snow?6.*(j==0?1.:2.):(red?12.+i*6.:12.*(i+1.));
        float theta=a+((j==1)?-turn*.63:turn)+i*PI/n;
        float phase=fract(theta*n/TAU+.5)-.5;
        float local=phase*TAU/n;
        vec2 q=r*dir(local);
        float len=(snow?.94:(red?.93:.82))*(1.-.15*i)*open;
        float base=(snow?.15:.265)+.051*i;
        float span=max(.02,len-base);
        float f=(q.x-base)/span;
        float curve=(red?.19:0.)*f*(1.-f)*span;
        float ww=PI/n*(snow?.69:.8)*span;
        float halfw=ww*max(0.,min(f*1.95,(1.-f)*.83));
        if(!red) halfw*=.58+.37*sq(sin(f*5.3));
        float x=q.y-curve;
        float df=max(max(base-q.x,q.x-len),abs(x)-halfw);
        if(df>aa*2.)continue;
        float edge=ink(df,.0024,aa);
        float ridge=ink(x,.0017,aa);
        float leaf=1.-S(-aa*.7,aa*.7,df);
        float light=pow(.5+.5*cos((theta-local)*3.+.95*t+f*.8+sign(x)*1.3),6.);
        float bevel=.21+.6*light+.3*hash(vec2(floor(theta*n/TAU+.5),i));
        float facet=abs(x)/max(.0001,halfw);
        float shade=leaf*bevel*(.18+.73*light)*(.44+.56*facet);
        float inlay=ink(abs(x)-.75*halfw,.0014,aa)*S(.2,.45,f)*(1.-S(.59,.88,f));
        c=mix(c,c*.26+metal*(shade+.28*ridge+.61*inlay),leaf);
        c+=metal*edge*(.55+light*2.);
    }
    // Fine scale, notched rims, filigree and dangling diamonds.
    for(int j=0;j<4;j++){
        float k=float(j),h=j%2==0?1.:-1.;
        float rad=(.345+.128*k+.025*sin(t*1.6+k))*open;
        float theta=a+turn*h*(.66+.2*k);
        float d=r-rad;
        float seg=fract(theta*(red?6.:12.)/TAU);
        float loc=fract(theta*144./TAU)-.5;
        float valid=red?S(.12,.15,seg):1.;
        float dash=.5+.5*cos(floor(theta*144./TAU)*PI*.3333333);
        float line=ink(d,.0018,aa)+.43*ink(d-.022,.0012,aa);
        float ticks=ink(d+.018,.006+.012*dash,aa)*ink(loc,.066,aa*20.);
        float medallion=abs(d)+abs(seg-.5)*.34;
        float deco=ink(medallion-.019,.0015,aa)+ink(medallion,.008,aa);
        float shine=pow(.5+.5*cos(5.*theta+t),6.);
        c+=mix(gold,metal,.45)*(line+.55*ticks+deco*2.)*(.35+1.53*shine)*valid;
    }
    return c;
}
vec3 mandala(vec3 bg,vec2 p,int kind,float turn,float open,float aa){
    vec3 tint=kind==0?ice:kind==1?flame:gold;
    float a=atan(p.y,p.x),r=length(p);
    float rad=(kind==0?.199:kind==1?.279:.314)*(.89+.11*open);
    float q=turn*1.3;
    float rays=pow(abs(cos((a+turn)*(kind==0?3.:6.))),58.);
    bg+=tint*(.28+.39*bass)*rays*exp(-r*r*1.72);
    bg+=jewel(p,kind,turn,open,aa)*(.78+.36*hit);
    vec3 c=eclipse(bg,p,rad,tint,q,.79+.5*bass,aa);
    if(kind==0){
        vec2 v=rot(turn)*p;
        c+=ice*(spike(v,.44)+spike(rot(PI/3.)*v,.38)+spike(rot(-PI/3.)*v,.38))*.57;
        c+=vec3(1.,.82,.45)*ink(r-rad*.72,.0015,aa);
    } else if(kind==1){
        vec2 v=rot(.69+sin(turn)*.23)*p;
        c+=vec3(1.,.19,.037)*exp(-abs(v.x)*190.)*gau(v.y/.46)*2.3;
        c+=flame*gau(r/.19)*(.24+.41*hit);
    } else {
        c=orbit(c,p,rad,.63,1.19,.47+turn*.47,turn,gold,aa);
        c=orbit(c,p,rad,.72,1.07,-.41+turn*.47,-turn,gold,aa);
        c+=vec3(1.,.73,.24)*spike(p,.36)*.67;
    }
    return c;
}
// Parallax embers at four depths, integrated streaks for fast camera moves.
vec3 embers(vec2 p,vec3 tone,float speed){
    vec3 c=vec3(0.);
    for(int j=0;j<4;j++){
        float z=float(j);
        vec2 v=rot(.18*z-.33)*p;
        float k=18.-4.68*z;
        v*=k;
        v+=vec2(sin(z+t*.42)*.37,-speed*(t*.73+.77*z*t))+z*27.;
        // Include the adjacent rows, so that a long trail crosses cells intact.
        for(int m=-1;m<=1;m++){
            vec2 id=floor(v)+vec2(0.,float(m));
            float h=hash(id);
            if(h<.81)continue;
            float amp=hash(id-23.);
            vec2 f=v-id-.5+.54*(vec2(hash(id+63.),hash(id-15.))-.5);
            float r=(.013+.023*amp)*(1.+.22*z);
            float blur=z>2.?.036:.003;
            f.y*=1./(1.+.62*speed*z);
            float d=length(f);
            float dotVal=(1.-S(.0,r+blur,d))*(.19+amp)*(.5+.5*cos(t*2.+h*128.));
            c+=(tone+vec3(.13,.09,.03))*(dotVal+.07*gau(d/(.09+blur)))*(1.+high)*(.45+amp);
        }
    }
    return c;
}
void main(){
    vec2 p=(uv-.5)*vec2(2.,-3.55555556);
    float x=S(0.,1.,u), slam=exp(-age*6.), pace=hit*.021+bass*.009;
    vec3 tint=gold,c;
    float speed=.33;
    if(shot==1 || shot==13){
        bool late=shot==13;
        float H=late?-.475:-.32;
        float R=late?.48+.14*x:.228+.126*x;
        float cy=late?.31:.24;
        float intensity=late?1.35:.4+.7*x;
        float spin=late?1.1-u*1.74:2.54-u*1.01;
        if(p.y>H){
            c=space(p,late?gold:vec3(.07,.31,.69),-.018*t);
            float band=fbm(p*vec2(1.2,8.)-t*.08);
            c+=vec3(.1,.16,.28)*exp(-abs(p.y-H)*3.)*band*band;
            c+=gold*(.21+.11*bass)*exp(-abs(p.y-H)*8.-abs(p.x)*1.2);
            c=eclipse(c,p-vec2(0.,cy),R,tint,spin,intensity+.26*bass,pix);
            c+=gold*ink(p.x,.0014,pix)*.45*S(R,R+.04,abs(p.y-cy));
            if(late)c=orbit(c,p-vec2(0.,cy),R,R*1.7,1.29,-.32+.28*u,t*.49,gold,pix);
        }else c=sea(p,H,R,cy-H,intensity,gold);
    }else if(shot==2){
        float ang=.57+.32*u;
        vec2 q=p+dir(ang)*(1.73-.29*x);
        c=space(p,gold,.02*t);
        c=eclipse(c,q,1.58,gold,ang-.38+.76*u,1.1+.32*bass,pix);
        c=orbit(c,q,1.58,1.77,.21,.03,t*.28,gold,pix);
        speed=1.5;
    }else if(shot==3){
        float scale=.69+.33*slam+.23*x+pace;
        vec2 q=p/scale;
        c=space(p,vec3(.29,.22,.48),-.13*u);
        c=eclipse(c,q,.31,gold,t,1.18,pix);
        for(int j=0;j<3;j++){
            float k=float(j);
            c=orbit(c,q,.31,.72+.09*k,1.23-.22*sin(t*1.5+k),k*PI/3.+t*.59,t*(.42+k*.15),gold,pix);
        }
        c+=gold*spike(q,.53)*(.42+.34*bass);
        speed=.8;
    }else if(shot==4){
        int k=int(floor(uv.x*3.));
        tint=k==0?ice:k==1?flame:gold;
        float shift=float(k-1);
        vec2 v=vec2(p.x-shift*.667,p.y-shift*(.49-.49*x));
        float scale=.69+.24*x+.06*hit;
        c=space(v,tint,.12*t);
        c=mandala(c,v/scale,k,t*.51+shift,1.,pix/scale);
        float d=abs(abs(p.x)-.33333);
        c*=S(.001,.016,d);
        c+=gold*ink(d,.001,pix)*.68;
        c*=1.-S(.78,1.,u)*.95;
    }else if(shot==5){
        c=vec3(.001,.002,.004)+gold*spike(p,.035+.43*(1.-x)+.31*pow(u,8.));
        speed=.06;
    }else if(shot==9){
        tint=flame;
        vec2 v=rot(-.85+.12*x)*p;
        float d=v.y+.48-1.03*u;
        vec2 q=v+vec2(sign(d)*.29*x,sign(d)*(-.035-.12*x));
        c=eclipse(space(p,tint,.15*t),q,.62+.18*slam,flame,-1.2+t,1.26,pix);
        c+=flame*(gau(d/.092)*.73+gau(d/.013)*1.82)+vec3(1,.72,.37)*ink(d,.003,pix)*3.;
        c+=vec3(1,.38,.15)*spike(vec2(v.x-2.*u+1.,d),.79);
        speed=2.8;
    }else if(shot==17){
        float converge=S(.21,.94,u);
        float dist=(.57+.18*slam)*(1.-converge);
        c=space(p,gold,.45*t);
        for(int j=0;j<3;j++){
            float a=TAU*float(j)/3.+.9+u*3.2+u*u*2.9;
            vec3 col=j==0?ice:j==1?flame:gold;
            vec2 q=p-dir(a)*dist;
            c+=eclipse(vec3(0.),q,.164+.031*hit,col,a+.7,1.21,pix);
            c+=col*ink(length(p)-dist,.003,pix)*pow(.5+.5*cos(atan(p.y,p.x)-a+.45),5.);
        }
        c+=jewel(p,2,-.75*t,1.,pix)*(.36+.48*converge);
        c+=gold*spike(p,.02+pow(converge,4.)*1.26)*converge;
        c+=vec3(1.,.55,.14)*gau(length(p)/(max(.004,pow(u,9.)*1.83)))*5.;
        speed=2.;
    }else if(shot==18){
        float R=.676+.21*slam+.033*x;
        c=space(p,gold,.025*t);
        c+=jewel(p/1.46,2,.061*t,1.,pix)*.16;
        c=eclipse(c,p,R,gold,1.94-.63*x,.79-.39*x,pix);
        c+=gold*ink(length(p)-R-.071,.0014,pix)*.52;
        c+=vec3(.91,.56,.23)*exp(-age*10.)*.63;
        speed=.22;
    }else{
        int k=shot<9||shot==14?0:shot<12||shot==15?1:2;
        tint=k==0?ice:k==1?flame:gold;
        float speedR=k==0?.47:k==1?-.83:.24;
        float spin=t*speedR+slam*.33;
        float scale=.91+.08*u+pace+.18*slam;
        float op=.99-.24*slam;
        if(shot==6||shot==11) op=.99-.54*exp(-age*4.7);
        vec2 v=p-vec2(0.,.12);
        if(shot==7||shot==10){
            v=rot((shot==7?1.:-1.)*(.38+.79*x))*p;
            v+=vec2(.78+.24*u,.5-.9*x);
            v.y*=1.58;
            scale=2.31+.36*u+.21*hit;
        }
        if(shot==8){scale=.81+.73*slam+.085*hit;v=p;}
        if(shot>=14){scale=1.32-.87*x+pace;v=p;spin+=x*.48;op=1.;}
        c=space(v/scale,tint,-spin*.3);
        c=mandala(c,v/scale,k,spin,op,pix/scale);
        speed=shot==10?3.:k==2?.47:1.09;
    }
    if(shot!=5)c+=embers(p,tint,speed)*.69;
    color=vec4(clamp(c,0.,16.),weight);
}
