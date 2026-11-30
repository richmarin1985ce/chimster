"""Bounded reference high-to-low face-normal and ambient-occlusion baker.

Uses flat face tangent frames, not MikkTSpace. Experimental CPU ray casting.
"""
from math import sqrt,cos,sin,pi,floor,ceil,isfinite
from PIL import Image
from .flora import cross
from .lod import validate_mesh
from .production_bvh import BVH

def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def mul(a,t):return tuple(x*t for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def unit(a):
    n=sqrt(dot(a,a))
    if n<1e-12:raise ValueError("Degenerate vector")
    return mul(a,1/n)

def triangle(a,b,c):
    e1,e2=sub(b,a),sub(c,a)
    return a,e1,e2,unit(cross(e1,e2))

def ray(tri,o,d,limit):
    a,e1,e2,n=tri
    p=cross(d,e2);det=dot(e1,p)
    if abs(det)<1e-10:return None
    inv=1/det;t=sub(o,a);u=dot(t,p)*inv
    if not 0<=u<=1:return None
    q=cross(t,e1);v=dot(d,q)*inv
    if v<0 or u+v>1:return None
    z=dot(e2,q)*inv
    if not 1e-8<z<=limit:return None
    return z,n

def bake(low,high,size=128,cage=.05,ao_distance=.2,ao_samples=4):
    validate_mesh(low);validate_mesh(high)
    if type(size) is not int or size not in (64,128,256,512):raise ValueError("Experimental bake size must be 64,128,256,512")
    if type(ao_samples) is not int or not 0<=ao_samples<=8:raise ValueError("Invalid AO sample count")
    if any(type(x) not in (int,float) or not isfinite(x) or not 1e-6<=x<=1000 for x in (cage,ao_distance)):
        raise ValueError("Invalid bake distances")
    if len(low.faces)>12000 or len(high.faces)>60000:raise ValueError("Experimental triangle budget")
    if any(not 0<=v<=1 for uv in low.uv for v in uv):raise ValueError("Normalized destination UV required")
    src=[triangle(*(high.vertices[i] for i in ids)) for ids,_ in high.faces]
    index=BVH(src)
    normals=Image.new("RGB",(size,size),(128,128,255));ao=Image.new("L",(size,size),255)
    mask=Image.new("L",(size,size),0);occupied=set();covered=hits=misses=0;budget=visits=0;raster_work=0
    def cast(o,d,limit,ignore=None):
        nonlocal budget,visits
        hit,tests,nodes=index.nearest(o,d,limit,ray,ignore)
        budget+=tests;visits+=nodes
        if budget>20000000 or visits>30000000:raise ValueError("Ray work budget exceeded; reduce bake complexity")
        return hit
    for ids,_ in low.faces:
        p,q,r=[low.vertices[i] for i in ids];e1,e2=sub(q,p),sub(r,p)
        n=unit(cross(e1,e2));u,v,w=[low.uv[i] for i in ids]
        du,dv=sub(v,u),sub(w,u);det=du[0]*dv[1]-du[1]*dv[0]
        if abs(det)<1e-12:raise ValueError("Degenerate UV triangle")
        tangent=unit(mul(sub(mul(e1,dv[1]),mul(e2,du[1])),1/det))
        bitangent=mul(unit(cross(n,tangent)),1 if det>0 else -1)
        a,b,c=[(uv[0]*size,(1-uv[1])*size) for uv in (u,v,w)]
        den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        raster_work+=(min(size,ceil(max(a[0],b[0],c[0])))-max(0,floor(min(a[0],b[0],c[0]))))*(min(size,ceil(max(a[1],b[1],c[1])))-max(0,floor(min(a[1],b[1],c[1]))))
        if raster_work>size*size*32:raise ValueError("UV raster work budget exceeded")
        for y in range(max(0,floor(min(a[1],b[1],c[1]))),min(size,ceil(max(a[1],b[1],c[1])))):
            for x in range(max(0,floor(min(a[0],b[0],c[0]))),min(size,ceil(max(a[0],b[0],c[0])))):
                px,py=x+.5,y+.5
                f=((b[1]-c[1])*(px-c[0])+(c[0]-b[0])*(py-c[1]))/den
                g=((c[1]-a[1])*(px-c[0])+(a[0]-c[0])*(py-c[1]))/den
                h=1-f-g
                if min(f,g,h)<-1e-9:continue
                if (x,y) in occupied:
                    if min(f,g,h)>1e-8:raise ValueError("Overlapping destination UVs")
                    continue
                occupied.add((x,y));covered+=1
                pos=add(add(mul(p,f),mul(q,g)),mul(r,h))
                origin=add(pos,mul(n,cage));hit=cast(origin,mul(n,-1),2*cage)
                if hit is None or dot(n,hit[1])<=0:misses+=1;continue
                distance,hn,idx=hit;hits+=1
                normal=(dot(hn,tangent),-dot(hn,bitangent),dot(hn,n))
                normals.putpixel((x,y),tuple(max(0,min(255,round(127.5*(a+1)))) for a in normal))
                mask.putpixel((x,y),255)
                if ao_samples:
                    surface=add(origin,mul(n,-distance))
                    origin2=add(surface,mul(hn,max(1e-7,cage*1e-4)))
                    ht=unit(cross(hn,(0,0,1) if abs(hn[2])<.9 else (0,1,0)));hb=cross(hn,ht)
                    blocked=0
                    for i in range(ao_samples):
                        z=(i+.5)/ao_samples;theta=i*2.399963229728653
                        radius=sqrt(1-z*z)
                        d=add(mul(hn,z),add(mul(ht,radius*cos(theta)),mul(hb,radius*sin(theta))))
                        if cast(origin2,d,ao_distance,idx) is not None:blocked+=1
                    ao.putpixel((x,y),round(255*(1-blocked/ao_samples)))
    if not hits:raise ValueError("No valid high-surface hits")
    return {"normal":normals,"ao":ao,"coverage":mask},{"covered":covered,"hits":hits,"misses":misses,
        "ray_triangle_tests":budget,"bvh_node_visits":visits,"acceleration":"median-split BVH","normal_basis":"flat-face DirectX convention; not MikkTSpace",
        "scope":"experimental geometric bake; no padding, smoothing, or target shader validation"}
