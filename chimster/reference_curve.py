"""Local sketch silhouette analysis and curved elliptical profile completion.

No semantic classifier or perspective inversion. All hidden cross-sections are
explicit hypotheses. Outputs use game-neutral coordinates and Mesh.
"""
from pathlib import Path
from math import isfinite,pi,cos,sin
from PIL import Image,ImageOps,ImageDraw,ImageChops
from .flora import Mesh
from .reference_quality import audit
from .lod import validate_mesh

def silhouette(path,mode="outline",threshold=100):
    if mode not in ("outline","filled","auto") or type(threshold) is not int or not 10<=threshold<=245:
        raise ValueError("Invalid sketch mode or threshold")
    p=Path(path)
    if not p.is_file() or p.stat().st_size>32*1024*1024:raise ValueError("Expected bounded local sketch")
    with Image.open(p) as im:
        if im.format not in ("PNG","JPEG","BMP","WEBP") or im.width*im.height>16777216:
            raise ValueError("Unsupported or oversized sketch")
        rgba=im.convert("RGBA")
    # Transparent colored silhouettes, or dark ink on a light background.
    alpha=rgba.getchannel("A")
    if alpha.getextrema()[0]<128:
        mask=alpha.point(lambda v:255 if v>=128 else 0)
    else:
        gray=ImageOps.grayscale(rgba.convert("RGB"))
        mask=gray.point(lambda v:255 if v<threshold else 0)
    if max(mask.size)>1024:
        mask.thumbnail((1024,1024),Image.Resampling.NEAREST)
    bbox=mask.getbbox()
    if bbox is None or min(bbox[2]-bbox[0],bbox[3]-bbox[1])<8:
        raise ValueError("No usable sketch silhouette")
    if bbox[0]==0 or bbox[1]==0 or bbox[2]==mask.width or bbox[3]==mask.height:
        raise ValueError("Sketch touches image boundary; include blank margins")
    if mode=="auto" and alpha.getextrema()[0]<128:
        # Alpha is explicit occupancy, including enclosed transparent openings.
        return mask
    if mode in ("outline","auto"):
        # Fill enclosed areas only. Open strokes remain open and are not healed.
        padded=ImageOps.expand(mask,border=1,fill=0)
        ImageDraw.floodfill(padded,(0,0),128)
        filled=padded.point(lambda v:0 if v==128 else 255).crop((1,1,mask.width+1,mask.height+1))
        ink=mask.histogram()[255];area=filled.histogram()[255]
        if area<=ink and mode=="outline":
            raise ValueError("No closed outline found; use filled mode for solid silhouettes")
        if area>ink:
            if mode=="auto" and ink/area>=.45:
                # Dense ink may be a filled silhouette with intentional holes.
                # Preserve observed occupancy rather than silently sealing it.
                return mask
            mask=filled
        elif mode=="auto" and ink<.45*(bbox[2]-bbox[0])*(bbox[3]-bbox[1]):
            raise ValueError("Ambiguous sparse or open sketch; review outline or filled mode")
    return mask

def profile(mask):
    """Measured per-row widths; reject gaps and rows with multiple intervals."""
    bbox=mask.getbbox()
    if bbox is None:raise ValueError("Empty silhouette")
    l,t,r,b=bbox;w,h=r-l,b-t
    if min(w,h)<8:raise ValueError("Silhouette too small")
    m=mask.crop(bbox);pix=m.load();rows=[];inter=union=0
    for y in range(h):
        xs=[x for x in range(w) if pix[x,y]]
        if not xs or len(xs)!=xs[-1]-xs[0]+1:
            raise ValueError("Profile has gaps or multiple spans; use another reconstruction method")
        rows.append((xs[0]/w,(xs[-1]+1)/w))
        for x in range(w):
            a=bool(pix[x,y]);b2=bool(pix[w-1-x,y])
            inter+=a and b2;union+=a or b2
    score=inter/union
    # Top-to-bottom image rows to bottom-to-top model sections.
    return list(reversed(rows)),{"pixel_bounds":list(bbox),"aspect_width_height":w/h,
        "bilateral_symmetry_iou":round(score,4),"profile_rows":h,
        "suggested_method":"elliptical loft candidate" if score>=.9 else "manual review or asymmetric loft"}

def smooth_sample(values,t):
    """Shape-preserving cubic interpolation with limited slopes, no overshoot."""
    n=len(values)
    x=max(0.,min(1.,t))*(n-1);i=min(n-2,int(x));u=x-i
    a,b=values[i:i+2];delta=b-a
    def slope(p,q):
        return 2*p*q/(p+q) if p*q>0 else 0.
    m0=delta if i==0 else slope(a-values[i-1],delta)
    m1=delta if i+2==n else slope(delta,values[i+2]-b)
    v=(2*u**3-3*u*u+1)*a+(u**3-2*u*u+u)*m0+(-2*u**3+3*u*u)*b+(u**3-u*u)*m1
    return max(min(a,b),min(max(a,b),v))

def loft(front, height=1.,depth_ratio=1.,side=None,rings=64,sides=32):
    if any(type(v) not in (int,float) or not isfinite(v) for v in (height,depth_ratio)) or not 0<height<=10000 or not .05<=depth_ratio<=4:
        raise ValueError("Invalid loft calibration")
    if type(rings) is not int or not 8<=rings<=256 or type(sides) is not int or not 12<=sides<=96 or sides%4:
        raise ValueError("Invalid loft tessellation")
    rows,front_info=profile(front)
    if front_info["bilateral_symmetry_iou"]<.9 and side is None:
        raise ValueError("Single-view symmetric completion needs a symmetric profile; review manually")
    side_rows,side_info=profile(side) if side is not None else (None,None)
    width=height*front_info["aspect_width_height"]
    depth=height*side_info["aspect_width_height"] if side_info else width*depth_ratio
    xl=[r[0] for r in rows];xr=[r[1] for r in rows]
    if side_rows:
        yl=[r[0] for r in side_rows];yr=[r[1] for r in side_rows]
    m=Mesh();sections=[]
    for j in range(rings+1):
        t=j/rings;l,r=smooth_sample(xl,t),smooth_sample(xr,t)
        cx=(l+r-1)*width/2;rx=(r-l)*width/2
        if side_rows:
            l,r=smooth_sample(yl,t),smooth_sample(yr,t)
            cy=(l+r-1)*depth/2;ry=(r-l)*depth/2
        else:cy=0.;ry=rx*depth_ratio
        section=[]
        for i in range(sides):
            theta=2*pi*i/sides;section.append((cx+rx*cos(theta),cy+ry*sin(theta),t*height))
        sections.append(section)
        m.vertices.extend(section+[section[0]])
        m.uv.extend((i/sides,t) for i in range(sides+1))
    stride=sides+1
    for j in range(rings):
        for i in range(sides):
            a=j*stride+i;b=a+1;c=a+stride;d=c+1
            m.faces.extend([((a,b,d),"curved_surface"),((a,d,c),"curved_surface")])
    for j in (0,rings):
        points=sections[j];base=len(m.vertices)
        center=tuple(sum(p[k] for p in points)/sides for k in range(3))
        m.vertices.extend(points+[center])
        m.uv.extend([(0.5+0.5*cos(2*pi*i/sides),0.5+0.5*sin(2*pi*i/sides)) for i in range(sides)]+[(.5,.5)])
        for i in range(sides):
            a=base+i;b=base+(i+1)%sides;c=base+sides
            m.faces.append(((c,b,a) if j==0 else (c,a,b),"inferred_caps"))
    validate_mesh(m);quality=audit(m)
    if any(quality[k] for k in ("boundary_edges","nonmanifold_edges","duplicate_triangles","degenerate_triangles")):
        raise ValueError("Curved mesh failed edge audit")
    return m,{"method":"elliptical profile loft","front":front_info,"side":side_info,
        "height":height,"width":width,"depth":depth,"rings":rings,"sides":sides,
        "provenance":{"front_profile":"observed silhouette","side_profile":"observed silhouette" if side_info else "inferred depth ratio",
                      "cross_sections":"inferred elliptical geometry","caps":"inferred closure"},
        "geometry_audit":quality,"review_required":True,**m.stats()}

def extrude_mask(mask,height=1.,depth_ratio=1.,resolution=96):
    """Bounded pixel-cell solid, retaining holes; depth is explicitly inferred."""
    if any(type(v) not in (int,float) or not isfinite(v) for v in (height,depth_ratio)) or not 0<height<=10000 or not .05<=depth_ratio<=4:
        raise ValueError("Invalid extrusion calibration")
    if type(resolution) is not int or not 16<=resolution<=128:
        raise ValueError("Invalid extrusion resolution")
    bbox=mask.getbbox()
    if bbox is None:raise ValueError("Empty silhouette")
    l,t,r,b=bbox
    width=height*(r-l)/(b-t);depth=width*depth_ratio
    grid=mask.crop(bbox).convert("L")
    grid.thumbnail((resolution,resolution),Image.Resampling.NEAREST)
    w,h=grid.size
    occupied={(x,h-1-y) for y in range(h) for x in range(w) if grid.getpixel((x,y))>=128}
    if not occupied:raise ValueError("Empty sampled silhouette")
    m=Mesh();ids={}
    def quad(corners,group):
        indices=[]
        for x,y,z in corners:
            key=(x,y,z,group)
            if key not in ids:
                ids[key]=len(m.vertices)
                m.vertices.append(((x/w-.5)*width,(y-.5)*depth,z/h*height))
                m.uv.append((x/w,z/h) if group in ("front","back") else (y,z/h) if group in ("left","right") else (x/w,y))
            indices.append(ids[key])
        a,b,c,d=indices
        m.faces.extend([((a,b,c),group),((a,c,d),group)])
    for x,z in sorted(occupied):
        a=(x,0,z);b=(x+1,0,z);c=(x+1,0,z+1);d=(x,0,z+1)
        e=(x,1,z);f=(x+1,1,z);g=(x+1,1,z+1);k=(x,1,z+1)
        quad((a,b,c,d),"front");quad((e,k,g,f),"back")
        if (x-1,z) not in occupied:quad((a,d,k,e),"left")
        if (x+1,z) not in occupied:quad((b,f,g,c),"right")
        if (x,z-1) not in occupied:quad((a,e,f,b),"bottom")
        if (x,z+1) not in occupied:quad((d,c,g,k),"top")
    validate_mesh(m);quality=audit(m)
    if any(quality[k] for k in ("boundary_edges","nonmanifold_edges","duplicate_triangles","degenerate_triangles")):
        raise ValueError("Extrusion failed edge audit; review diagonal contacts or sampling")
    return m,{"method":"silhouette extrusion","height":height,"width":width,"depth":depth,
              "sample_grid":[w,h],"occupied_cells":len(occupied),"geometry_audit":quality,
              "provenance":{"front_profile":"observed silhouette","depth":"inferred constant depth",
                            "surface":"pixel-cell approximation; provisional planar UVs"},
              "review_required":True,**m.stats()}

def visual_hull(front,side,height=1.,resolution=32,*,top=None):
    """Intersect aligned orthographic occupancy; hidden concavities remain unknown."""
    if type(height) not in (int,float) or not isfinite(height) or not 0<height<=10000:
        raise ValueError("Invalid hull height")
    if type(resolution) is not int or not 8<=resolution<=48:
        raise ValueError("Invalid hull resolution")
    def grid(mask):
        bbox=mask.getbbox()
        if bbox is None:raise ValueError("Empty hull view")
        l,t,r,b=bbox
        aspect=(r-l)/(b-t)
        n=max(1,min(resolution,round(resolution*aspect)))
        return mask.crop(bbox).convert("L").resize((n,resolution),Image.Resampling.NEAREST),aspect
    a,aw=grid(front);b,bw=grid(side)
    nx,ny,nz=a.width,b.width,resolution
    width,depth=height*aw,height*bw
    cells={(x,y,z) for z in range(nz) for x in range(nx) if a.getpixel((x,nz-1-z))>=128
           for y in range(ny) if b.getpixel((y,nz-1-z))>=128}
    if top is not None:
        bounds=top.getbbox()
        if bounds is None:raise ValueError("Empty top view")
        plan=top.crop(bounds).convert("L").resize((nx,ny),Image.Resampling.NEAREST)
        cells={(x,y,z) for x,y,z in cells if plan.getpixel((x,ny-1-y))>=128}
        # Reject contradictory views rather than silently dropping observed occupancy.
        projections=({(x,z) for x,y,z in cells},{(y,z) for x,y,z in cells},{(x,y) for x,y,z in cells})
        expected=({(x,z) for x in range(nx) for z in range(nz) if a.getpixel((x,nz-1-z))>=128},
                  {(y,z) for y in range(ny) for z in range(nz) if b.getpixel((y,nz-1-z))>=128},
                  {(x,y) for x in range(nx) for y in range(ny) if plan.getpixel((x,ny-1-y))>=128})
        if any(p!=e for p,e in zip(projections,expected)):
            raise ValueError("Inconsistent three-view silhouettes at sampled resolution; review alignment")
    if not cells:raise ValueError("Views have no common occupied volume")
    m=Mesh();ids={}
    # Outward oriented exposed cell faces; shared positions retain planar UV seams.
    faces=[((-1,0,0),((0,0,0),(0,0,1),(0,1,1),(0,1,0)),"left"),
           ((1,0,0),((1,0,0),(1,1,0),(1,1,1),(1,0,1)),"right"),
           ((0,-1,0),((0,0,0),(1,0,0),(1,0,1),(0,0,1)),"front"),
           ((0,1,0),((0,1,0),(0,1,1),(1,1,1),(1,1,0)),"back"),
           ((0,0,-1),((0,0,0),(0,1,0),(1,1,0),(1,0,0)),"bottom"),
           ((0,0,1),((0,0,1),(1,0,1),(1,1,1),(0,1,1)),"top")]
    for x,y,z in sorted(cells):
        for (dx,dy,dz),corners,group in faces:
            if (x+dx,y+dy,z+dz) in cells:continue
            q=[]
            for i,j,k in corners:
                key=(x+i,y+j,z+k,group)
                if key not in ids:
                    u,v,w=(x+i)/nx,(y+j)/ny,(z+k)/nz
                    ids[key]=len(m.vertices)
                    m.vertices.append(((u-.5)*width,(v-.5)*depth,w*height))
                    m.uv.append((v,w) if dx else (u,w) if dy else (u,v))
                q.append(ids[key])
            i,j,k,l=q;m.faces.extend([((i,j,k),group),((i,k,l),group)])
            if len(m.faces)>60000:raise ValueError("Hull exceeds triangle budget")
    validate_mesh(m);quality=audit(m)
    if any(quality[k] for k in ("boundary_edges","nonmanifold_edges","duplicate_triangles","degenerate_triangles")):
        raise ValueError("Hull failed edge audit; review diagonal contacts")
    return m,{"method":"orthographic visual hull","height":height,"width":width,"depth":depth,
              "sample_grid":[nx,ny,nz],"occupied_cells":len(cells),"geometry_audit":quality,
              "provenance":{"front_profile":"observed silhouette","side_profile":"observed silhouette",
                            "top_profile":"observed silhouette" if top is not None else "not supplied",
                            "alignment":"inferred shared bounding extents; top image up maps to positive Y",
                            "volume":"maximal silhouette intersection; hidden concavities unknown"},
              "review_required":True,**m.stats()}

def select_backend(front,side=None,requested="auto",*,top=None):
    """Conservative geometric routing; silhouette alone cannot identify a solid."""
    if requested not in ("auto","loft","extrusion","hull"):
        raise ValueError("Unknown reconstruction backend")
    def cues(mask):
        try:
            rows,info=profile(mask)
        except ValueError as exc:
            return {"profile_supported":False,"reason":str(exc)}
        widths=[r-l for l,r in rows]
        variation=max(widths)-min(widths)
        return {**info,"profile_supported":True,"width_variation":variation,
                "rectangular":min(widths)>=.96 and variation<=.04}
    a=cues(front);b=cues(side) if side is not None else None
    if top is not None:
        if b is None or requested not in ("auto","hull"):
            raise ValueError("Top view requires side view and hull backend")
        return {"backend":"hull","requested":requested,"reason":"Three orthographic occupancy constraints",
                "front_cues":a,"side_cues":b,"top_supplied":True,"review_required":True}
    if requested=="extrusion" and b is not None:
        raise ValueError("Extrusion override requires a single view; cannot discard side evidence")
    if requested=="hull":
        if b is None:raise ValueError("Hull requires paired views")
        backend,reason="hull","Explicit orthographic intersection assumption"
    elif requested=="loft":
        if not a["profile_supported"] or (b is not None and not b["profile_supported"]):
            raise ValueError("Loft override cannot preserve multiple spans")
        backend,reason="loft","Explicit elliptical cross-section assumption"
    elif requested=="extrusion":
        backend,reason="extrusion","Explicit constant-depth assumption"
    elif b is not None:
        if not a["profile_supported"] or not b["profile_supported"] or a["rectangular"] or b["rectangular"]:
            backend,reason="hull","Paired views require solid silhouette intersection"
        else:
            backend,reason="loft","Paired contiguous profiles support provisional elliptical sections"
    elif not a["profile_supported"]:
        backend,reason="extrusion","Multiple spans or gaps require preserved silhouette occupancy"
    elif a["rectangular"] or a["bilateral_symmetry_iou"]<.9:
        backend,reason="extrusion","Rectangular or asymmetric silhouette; avoid automatic rounding"
    else:
        backend,reason="loft","Symmetric contiguous silhouette; elliptical depth is a hypothesis"
    return {"backend":backend,"requested":requested,"reason":reason,
            "front_cues":a,"side_cues":b,"review_required":True}

def analyze(path,mode="auto",threshold=100):
    mask=silhouette(path,mode,threshold)
    try:rows,info=profile(mask)
    except ValueError as exc:
        return mask,{"suggested_method":"silhouette extrusion candidate","profile_supported":False,"reason":str(exc)}
    widths=[b-a for a,b in rows];mean=sum(widths)/len(widths)
    variation=max(widths)-min(widths)
    info.update({"profile_supported":True,"width_variation":round(variation,4),
                 "shape_hint":"near_constant_width" if variation<.08 else "varying_width",
                 "mean_normalized_width":round(mean,4),
                 "scope":"geometry cues, not semantic object classification"})
    return mask,info

def build(source,output,*,height=1.,depth_ratio=1.,side=None,top=None,mode="auto",threshold=100,rings=64,sides=32,backend="auto",sweep_parameters=None):
    from tempfile import TemporaryDirectory
    from hashlib import sha256
    import json
    from .asset_forge import Session
    from .asset_project import save
    root=Path(output)
    if root.exists() or root.is_symlink():raise FileExistsError(root)
    front,info=analyze(source,mode,threshold)
    side_mask=silhouette(side,mode,threshold) if side is not None else None
    top_mask=silhouette(top,mode,threshold) if top is not None else None
    if backend=="sweep":
        if side_mask is not None or top_mask is not None:
            raise ValueError("Explicit sweep cannot discard additional views")
        if not isinstance(sweep_parameters,dict) or not {"points","radii"}<=sweep_parameters.keys() or sweep_parameters.keys()-{"points","radii","wall","sides"}:
            raise ValueError("Sweep requires editable points and radii; optional wall and sides")
        selection={"backend":"sweep","requested":"sweep","reason":"Explicit editable path hypothesis","review_required":True}
    else:
        if sweep_parameters is not None:raise ValueError("Sweep parameters require sweep backend")
        selection=select_backend(front,side_mask,backend,top=top_mask)
    if selection["backend"]=="review":raise ValueError(selection["reason"])
    if selection["backend"]=="sweep":
        from .reference_sweep import sweep
        mesh,report=sweep(**sweep_parameters)
        report["provenance"]["front_profile"]="reference retained; sweep fit not verified"
    elif selection["backend"]=="extrusion":
        mesh,report=extrude_mask(front,height,depth_ratio)
    elif selection["backend"]=="hull":
        mesh,report=visual_hull(front,side_mask,height,top=top_mask)
    else:
        mesh,report=loft(front,height,depth_ratio,side_mask,rings,sides)
    report["backend_selection"]=selection
    report.update({"schema":"chimster.sketch-curve.result.v1","analysis":info,
                   "source_sha256":sha256(Path(source).read_bytes()).hexdigest(),
                   "side_sha256":sha256(Path(side).read_bytes()).hexdigest() if side is not None else None,
                   "top_sha256":sha256(Path(top).read_bytes()).hexdigest() if top is not None else None,
                   "status":"editable untextured inferred geometry; review required"})
    root.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        stage=Path(tmp)/"curve";stage.mkdir()
        front.save(stage/"front-mask.png")
        if side_mask:side_mask.save(stage/"side-mask.png")
        if top_mask:top_mask.save(stage/"top-mask.png")
        session=Session(mesh);save(session,stage/"curved_asset.casset")
        session.export_obj(stage/"curved_asset.obj")
        (stage/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        stage.rename(root)
    return session,report
