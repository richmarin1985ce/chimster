"""Deterministic median-split triangle BVH for bounded CPU texture baking."""
from math import isfinite

class BVH:
    def __init__(self, triangles, leaf_size=8):
        if not triangles or len(triangles)>60000 or not 1<=leaf_size<=32:
            raise ValueError("Invalid triangle BVH budget")
        self.triangles=triangles;self.nodes=[];self.bounds=[]
        for a,e1,e2,_ in triangles:
            points=(a,tuple(x+y for x,y in zip(a,e1)),tuple(x+y for x,y in zip(a,e2)))
            self.bounds.append((tuple(min(p[k] for p in points) for k in range(3)),
                                tuple(max(p[k] for p in points) for k in range(3))))
        def build(ids):
            lo=tuple(min(self.bounds[i][0][k] for i in ids) for k in range(3))
            hi=tuple(max(self.bounds[i][1][k] for i in ids) for k in range(3))
            j=len(self.nodes);self.nodes.append(None)
            if len(ids)<=leaf_size:self.nodes[j]=(lo,hi,None,None,tuple(ids))
            else:
                k=max(range(3),key=lambda k:hi[k]-lo[k])
                ids.sort(key=lambda i:(self.bounds[i][0][k]+self.bounds[i][1][k],i))
                mid=len(ids)//2;left=build(ids[:mid]);right=build(ids[mid:])
                self.nodes[j]=(lo,hi,left,right,None)
            return j
        build(list(range(len(triangles))))

    @staticmethod
    def interval(lo,hi,o,d,limit):
        near=0.;far=limit
        for a,b,p,v in zip(lo,hi,o,d):
            # Tiny padding protects triangle edge hits against rounding.
            eps=1e-9*max(1.,abs(a),abs(b));a-=eps;b+=eps
            if abs(v)<1e-15:
                if not a<=p<=b:return None
                continue
            t,u=(a-p)/v,(b-p)/v
            near=max(near,min(t,u));far=min(far,max(t,u))
            if far<near:return None
        return near

    def nearest(self,o,d,limit,intersect,ignore=None):
        found=None;tests=visits=0;stack=[0]
        while stack:
            j=stack.pop();lo,hi,left,right,ids=self.nodes[j];visits+=1
            bound=found[0] if found else limit
            if self.interval(lo,hi,o,d,bound) is None:continue
            if ids is not None:
                for i in ids:
                    if i==ignore:continue
                    tests+=1
                    h=intersect(self.triangles[i],o,d,found[0] if found else limit)
                    if h is not None and (found is None or (h[0],i)<(found[0],found[2])):
                        found=(h[0],h[1],i)
            else:
                children=[]
                for k in (left,right):
                    a,b,*_=self.nodes[k];t=self.interval(a,b,o,d,bound)
                    if t is not None:children.append((t,k))
                stack.extend(k for _,k in sorted(children,reverse=True))
        return found,tests,visits
