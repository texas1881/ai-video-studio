"""Closed GLSL 330 pipeline. Only built-in source, never shader strings from plans."""
import time
import json
from functools import lru_cache
import cv2 as cv
import numpy as np

VERT="""#version 330
out vec2 uv;
void main(){
 uv=vec2((gl_VertexID<<1)&2, gl_VertexID&2);
 gl_Position=vec4(uv*2.-1.,0.,1.);
}"""
FRAG="""#version 330
uniform sampler2D A,B;
uniform sampler3D cube;
uniform vec2 resolution;
uniform float p,amount,dir,clock,alpha;
uniform int mode;
in vec2 uv;
out vec4 frag;
vec3 streak(sampler2D tex,vec2 q,vec2 delta){
 vec3 c=vec3(0.);
 for(int j=-4;j<=4;++j){
   float t=float(j)/4.;
   c+=texture(tex,q+delta*t).rgb*(5.-abs(float(j)));
 }
 return c/25.;
}
void main(){
 vec3 src=texture(A,uv).rgb;
 if(mode==2){frag=vec4(texture(cube,(src*64.+.5)/65.).rgb,1);return;}
 vec2 d=uv-.5;
 vec2 aspect=resolution/min(resolution.x,resolution.y);
 float r=length(d*aspect);
 float k=sin(3.14159265*p)*amount;
 if(mode==1){
   float pos=.5+dir*d.x-.17*d.y;
   float m=smoothstep(pos-.19,pos+.19,p*1.5-.25);
   vec2 q=d*(1.-.16*k)+.5;
   vec2 v=vec2(dir,-.07)*k;
   vec3 a=streak(A,q+v*.07,v*.076);
   vec3 b=streak(B,q-v*.07,v*.076);
   vec3 c=mix(a,b,m);
   frag=vec4(c+vec3(.07,.012,.036)*4.*m*(1.-m)*k,1.);
 }else{
   vec2 q=.5+d*(1.-amount*(.025+.07*r*r));
   q.x+=.0025*dir*amount*sin(uv.y*21.+clock*5.);
   vec2 v=d*amount*(.012+.055*r);
   vec3 c=streak(A,q,v);
   vec2 shift=dir*v*.32;
   c.rb=vec2(texture(A,q+shift).r,texture(A,q-shift).b);
   vec3 h=max(streak(A,q,v*3.+vec2(.018,0.))-.56,0.);
   c+=h*vec3(.55,.22,.45)*amount*(1.-c);
   frag=vec4(mix(src,c,alpha),1.);
 }
}"""

def reset():
    global metrics
    metrics=dict(renderer=None,frames={},seconds={},fallbacks={})
reset()


@lru_cache(maxsize=1)
def context():
    import moderngl
    ctx=moderngl.create_standalone_context(require=330)
    program=ctx.program(vertex_shader=VERT,fragment_shader=FRAG)
    return ctx,program,ctx.vertex_array(program,[])


@lru_cache(maxsize=1)
def surfaces(w,h):
    ctx,_,_=context()
    pair=[ctx.texture((w,h),3) for _ in range(2)]
    for tex in pair: tex.repeat_x=tex.repeat_y=False
    return pair,ctx.simple_framebuffer((w,h),components=3)


@lru_cache(maxsize=2)
def texture(spec):
    import color
    ctx,_,_=context()
    v=np.linspace(0,255,65).round().astype(np.uint8)
    grid=np.stack(np.meshgrid(v,v,v,indexing="ij"),-1).reshape(-1,65,3)
    table=color.correct(grid,json.loads(spec))[:,:,::-1].copy()
    tex=ctx.texture3d((65,65,65),3,table.tobytes(),dtype="f4")
    tex.repeat_x=tex.repeat_y=tex.repeat_z=False
    return tex


def apply(a,b=None,p=0,amount=1,direction=1,clock=0,alpha=1,grade=None):
    import color,fx
    mode=2 if grade is not None else 1 if b is not None else 0
    name=("refraction","slipstream","grade")[mode]
    t=time.perf_counter()
    try:
        ctx,prog,vao=context()
        metrics["renderer"]=ctx.info["GL_RENDERER"]
        h,w=a.shape[:2]
        pair,target=surfaces(w,h)
        target.use()
        cube=texture(json.dumps(grade or {},sort_keys=True))
        for i,im in enumerate((a,b)):
            if im is not None: pair[i].write(cv.cvtColor(im,cv.COLOR_BGR2RGB).tobytes())
            pair[i].use(i)
        cube.use(2)
        for key,val in dict(A=0,B=1,cube=2,resolution=(w,h),mode=mode,p=p,amount=amount,
                            dir=direction,clock=clock,alpha=alpha).items(): prog[key].value=val
        vao.render(vertices=3)
        out=np.frombuffer(target.read(components=3,alignment=1),np.uint8).reshape(h,w,3)
        if ctx.error!="GL_NO_ERROR": raise RuntimeError("GL draw failed")
        metrics["frames"][name]=metrics["frames"].get(name,0)+1
        metrics["seconds"][name]=metrics["seconds"].get(name,0)+time.perf_counter()-t
        return cv.cvtColor(out,cv.COLOR_RGB2BGR)
    except Exception as exc:
        error=name+":"+type(exc).__name__
        metrics["fallbacks"][error]=metrics["fallbacks"].get(error,0)+1
        if mode==2: return color.apply_uint8(a,grade)
        if mode==1: return fx.transition(a,b,p,"whip",direction)
        return fx.mix(a,fx.process(a,"zoom_blur",amount,0,30,0),alpha)
