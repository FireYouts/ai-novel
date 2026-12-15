#version 430
// Construct a 3D surface of varying range along the original camera rays.
in vec2 coord;
uniform sampler2DArray depthGrid;
uniform int plate;
uniform vec4 camera;
uniform vec2 orbit;
out vec2 xy;
out float proximity;
const vec2 ar=vec2(16./9.,1.);
void main(){
    xy=coord;
    vec2 screen=(coord-.5)*ar;
    float d=plate<21 ? textureLod(depthGrid,vec3(coord,float(plate)),0.).r : .5;
    proximity=d;
    float z=1./(.625+.50*d);
    vec3 pos=vec3(screen*z,z);
    vec2 shift=(camera.yz-.5)*ar;
    vec3 eye=vec3(orbit,.115*(1.-1./camera.x));
    vec3 ray=pos-eye;
    vec2 plane=ray.xy/ray.z+eye.xy*.875-shift;
    plane*=camera.x*(1.-eye.z*.875);
    float a=radians(camera.w);
    plane=mat2(cos(a),sin(a),-sin(a),cos(a))*plane;
    gl_Position=vec4(2.*plane/ar,(ray.z-1.14)*.65,1.)*ray.z;
}
