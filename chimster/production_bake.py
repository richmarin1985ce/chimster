"""Bounded source-color rebake to a new UV layout; no tangent-space normal transfer."""
from math import floor,ceil,isfinite
from collections import deque
from array import array
from PIL import Image

def bake(mesh,source_uv,images,size=512,padding=4):
    if type(size) is not int or size not in (128,256,512,1024):raise ValueError("Invalid bake size")
    if type(padding) is not int or not 0<=padding<=16:raise ValueError("Invalid padding")
    if len(source_uv)!=len(mesh.vertices) or len(mesh.uv)!=len(mesh.vertices) or len(mesh.faces)>60000:
        raise ValueError("Invalid bake geometry")
    for uv in [*source_uv,*mesh.uv]:
        if len(uv)!=2 or any(not isfinite(v) or not 0<=v<=1 for v in uv):raise ValueError("Expected normalized UVs")
    if set(g for _,g in mesh.faces)-set(images):raise ValueError("Missing source material")
    sources={k:v.convert("RGB") for k,v in images.items()}
    if any(max(v.size)>4096 for v in sources.values()):raise ValueError("Source image too large")
    # Chart components follow shared atlas vertices, not source positions.
    parent=list(range(len(mesh.vertices)))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for (a,b,c),_ in mesh.faces:
        parent[find(b)]=find(a);parent[find(c)]=find(a)
    owner=array("i",[-1])*(size*size);pixels=bytearray(size*size*3)
    work=0;overlaps=0;covered=0;missed=0
    for ids,group in mesh.faces:
        a,b,c=[(mesh.uv[i][0]*size,(1-mesh.uv[i][1])*size) for i in ids]
        den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-10:raise ValueError("Degenerate atlas triangle")
        x0=max(0,floor(min(a[0],b[0],c[0])));x1=min(size,ceil(max(a[0],b[0],c[0])))
        y0=max(0,floor(min(a[1],b[1],c[1])));y1=min(size,ceil(max(a[1],b[1],c[1])))
        work+=(x1-x0)*(y1-y0)
        if work>size*size*32:raise ValueError("Atlas raster work budget exceeded")
        chart=find(ids[0]);src=sources[group];hit=0
        for y in range(y0,y1):
            for x in range(x0,x1):
                px,py=x+.5,y+.5
                u=((b[1]-c[1])*(px-c[0])+(c[0]-b[0])*(py-c[1]))/den
                v=((c[1]-a[1])*(px-c[0])+(a[0]-c[0])*(py-c[1]))/den
                w=1-u-v
                if min(u,v,w)<-1e-9:continue
                hit+=1;i=y*size+x
                if owner[i]>=0:
                    if owner[i]!=chart:overlaps+=1
                    continue
                su,sv=[sum(t*source_uv[j][k] for t,j in zip((u,v,w),ids)) for k in range(2)]
                color=src.getpixel((max(0,min(src.width-1,int(su*src.width))),
                                    max(0,min(src.height-1,int((1-sv)*src.height)))))
                owner[i]=chart;pixels[3*i:3*i+3]=bytes(color);covered+=1
        if not hit:missed+=1
    if overlaps or missed:raise ValueError("Atlas overlaps or subpixel triangles; increase resolution or repack")
    if not covered:raise ValueError("Empty atlas")
    # Multi-source dilation copies the nearest chart's color, never averages charts.
    q=deque(i for i,c in enumerate(owner) if c>=0);distance=array("b",[0])*(size*size)
    padded=0
    while q:
        i=q.popleft()
        if distance[i]>=padding:continue
        x,y=i%size,i//size
        for j in ([i-1] if x else [])+([i+1] if x+1<size else [])+([i-size] if y else [])+([i+size] if y+1<size else []):
            if owner[j]>=0:continue
            owner[j]=owner[i];pixels[3*j:3*j+3]=pixels[3*i:3*i+3]
            distance[j]=distance[i]+1;padded+=1;q.append(j)
    return Image.frombytes("RGB",(size,size),bytes(pixels)),{"covered_texels":covered,"padded_texels":padded,
        "padding":padding,"chart_overlap_samples":overlaps,"subpixel_triangles":missed,
        "scope":"source color only; chart padding does not guarantee isolation at all mip levels"}
