"""Conservative observed-view texture seam harmonization.

Samples corresponding exact geometric edges. No hidden-surface synthesis,
camera inference, or physical de-lighting. Source images remain unchanged.
"""
from collections import defaultdict
from math import ceil, dist

def blend(mesh, images, masks, radius=3, strength=.75):
    if type(radius) is not int or not 1<=radius<=6:raise ValueError("Seam radius must be 1–6 pixels")
    if type(strength) not in (int,float) or not 0<=strength<=1:raise ValueError("Invalid seam strength")
    edges=defaultdict(list)
    for tri,group in mesh.faces:
        if group not in images:continue
        for i,j in zip(tri,tri[1:]+tri[:1]):
            a,b=tuple(mesh.vertices[i]),tuple(mesh.vertices[j])
            if a==b:continue
            if a>b:a,b,i,j=b,a,j,i
            edges[(a,b)].append((group,mesh.uv[i],mesh.uv[j]))
    pairs=[];sample_count=0
    def xy(uv,im):
        return (max(0,min(im.width-1,round(uv[0]*(im.width-1)))),
                max(0,min(im.height-1,round((1-uv[1])*(im.height-1)))))
    def nearest(g,p):
        x,y=p;im=masks[g]
        if im.getpixel(p):return p
        valid=[(dx*dx+dy*dy,x+dx,y+dy) for dx in range(-radius,radius+1) for dy in range(-radius,radius+1)
               if dx*dx+dy*dy<=radius*radius and 0<=x+dx<im.width and 0<=y+dy<im.height and im.getpixel((x+dx,y+dy))]
        if not valid:return None
        _,a,b=min(valid);return a,b
    matched=0
    for key,adj in sorted(edges.items()):
        if len(adj)!=2 or adj[0][0]==adj[1][0]:continue
        (g,a,b),(h,c,d)=adj
        n=max(1,ceil(max(dist(xy(a,images[g]),xy(b,images[g])),dist(xy(c,images[h]),xy(d,images[h])))))
        sample_count+=n+1
        if sample_count>40000:
            return images,{"status":"skipped: sampling budget exceeded","matched_edges":matched,"samples":0}
        matched+=1
        for i in range(n+1):
            t=i/n
            p=nearest(g,xy(tuple((1-t)*x+t*y for x,y in zip(a,b)),images[g]))
            q=nearest(h,xy(tuple((1-t)*x+t*y for x,y in zip(c,d)),images[h]))
            if p is not None and q is not None:pairs.append((g,p,h,q))
    pairs=sorted(set(pairs))
    if not pairs or strength==0:return images,{"status":"no usable seam samples or disabled","matched_edges":matched,"samples":len(pairs)}
    accum=defaultdict(dict)
    for g,p,h,q in pairs:
        color=tuple((a+b)/2 for a,b in zip(images[g].getpixel(p),images[h].getpixel(q)))
        for name,(x,y) in ((g,p),(h,q)):
            im=masks[name]
            for dy in range(-radius,radius+1):
                for dx in range(-radius,radius+1):
                    r=dist((0,0),(dx,dy))
                    if r>radius:continue
                    pt=(x+dx,y+dy)
                    if not (0<=pt[0]<im.width and 0<=pt[1]<im.height and im.getpixel(pt)):continue
                    weight=1-r/(radius+1)
                    v=accum[name].setdefault(pt,[0.,0.,0.,0.,0.])
                    for k in range(3):v[k]+=color[k]*weight
                    v[3]+=weight;v[4]=max(v[4],weight)
    out={g:im.copy() for g,im in images.items()}
    for g,points in accum.items():
        for p,v in points.items():
            a=strength*v[4];src=images[g].getpixel(p)
            out[g].putpixel(p,tuple(round((1-a)*src[k]+a*v[k]/v[3]) for k in range(3)))
    def mismatch(source):
        return sum(sum(abs(a-b) for a,b in zip(source[g].getpixel(p),source[h].getpixel(q)))/3
                   for g,p,h,q in pairs)/len(pairs)
    before,after=mismatch(images),mismatch(out)
    if after>before+1e-9:
        return images,{"status":"rejected: seam mismatch increased","matched_edges":matched,"samples":len(pairs),
                       "mean_rgb_difference_before":before,"mean_rgb_difference_after":before}
    return out,{"status":"blended","matched_edges":matched,"samples":len(pairs),
                "mean_rgb_difference_before":round(before,4),"mean_rgb_difference_after":round(after,4),
                "note":"Sampled observed seams only; exact edges, not T-junctions or unobserved materials."}
