"""Route 66 shared geospatial terrain and bounded FNV ESM fixture exporter.

Requires numpy, Rasterio (bundled GDAL) and pyproj for production. Native export is experimental;
it does not implement runtime portals, navmesh, or a Havok patch.
"""
import argparse, hashlib, json, math, struct, zlib
from collections import defaultdict
from pathlib import Path

CRS=5070
CELL=4096*20/70
STEP=CELL/32
REGION=64
PATCH=16
DATUM=-100.0
ROUTE_URL="https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/ROSI_Generalized_Route_66_Corridor/FeatureServer/0/query?where=1%3D1&outFields=*&returnGeometry=true&outSR=4326&f=geojson"

def region_of(x,y):
    return x//REGION,y//REGION

def local_cell(x,y):
    rx,ry=region_of(x,y)
    return x-rx*REGION-REGION//2,y-ry*REGION-REGION//2

def plan(route,pad=1):
    """Densified NPS generalized corridor, including alternate alignments.
    Padding is square cell neighborhoods; it is not an exact metric buffer."""
    from pyproj import Transformer
    trans=Transformer.from_crs(4326,CRS,always_xy=True)
    cells=set(); edges=set(); lines=[]
    for f in route['features']:
        geom=f['geometry']
        parts=geom['coordinates'] if geom['type']=='MultiLineString' else [geom['coordinates']]
        for line in parts:
            coords=[trans.transform(p[0],p[1]) for p in line]
            if not coords:continue
            lines.append(coords)
            prev=None
            for a,b in zip(coords,coords[1:]):
                n=max(1,math.ceil(math.dist(a,b)/(CELL/4)))
                for k in range(n+1):
                    x=a[0]+(b[0]-a[0])*k/n;y=a[1]+(b[1]-a[1])*k/n
                    cx,cy=math.floor(x/CELL),math.floor(y/CELL)
                    r=region_of(cx,cy)
                    if prev is not None and prev[0]!=r:
                        e=tuple(sorted((prev[0],r)))
                        edges.add(e)
                    prev=(r,cx,cy)
                    for dx in range(-pad,pad+1):
                        for dy in range(-pad,pad+1):cells.add((cx+dx,cy+dy))
    regions=defaultdict(list)
    for x,y in sorted(cells):regions[region_of(x,y)].append((x,y))
    return regions,edges,lines

from functools import lru_cache

@lru_cache(maxsize=4)
def _raster(path):
    import rasterio
    from pyproj import CRS as ProjCRS, Transformer
    import numpy as np
    with rasterio.open(path) as ds:
        gt=ds.transform.to_gdal()
        if gt[2] or gt[4] or gt[1]<=0 or gt[5]>=0:raise ValueError("expected north-up raster")
        if ds.count!=1 or ds.width<2 or ds.height<2:raise ValueError("expected single-band DEM at least 2x2")
        if ds.crs is None:raise ValueError("DEM coordinate reference system required")
        a=ds.read(1,masked=True).astype(np.float64).filled(np.nan)
        tr=Transformer.from_crs(CRS,ProjCRS.from_wkt(ds.crs.to_wkt()),always_xy=True)
    return a,gt,tr

def _sample(path,xx,yy):
    import numpy as np
    a,gt,tr=_raster(str(path))
    x,y=tr.transform(xx,yy)
    fx=(x-gt[0])/gt[1]-.5;fy=(y-gt[3])/gt[5]-.5
    ix=np.floor(fx).astype(np.int64);iy=np.floor(fy).astype(np.int64)
    ok=(ix>=0)&(iy>=0)&(ix<a.shape[1]-1)&(iy<a.shape[0]-1)
    sx=np.clip(ix,0,a.shape[1]-2);sy=np.clip(iy,0,a.shape[0]-2)
    u=fx-ix;v=fy-iy
    z=(1-v)*((1-u)*a[sy,sx]+u*a[sy,sx+1])+v*((1-u)*a[sy+1,sx]+u*a[sy+1,sx+1])
    distance=np.minimum.reduce([x-gt[0],gt[0]+a.shape[1]*gt[1]-x,y-(gt[3]+a.shape[0]*gt[5]),gt[3]-y])
    return np.where(ok,z,np.nan),distance

def patch_grid(dem,px,py,detail=None):
    """Sample exact global integer lattice indices including a one-sample halo.
    Direct bilinear sampling is deterministic across patch edges; warping each
    patch independently can introduce subpixel rounding at the detail overlay.
    """
    import numpy as np
    n=PATCH*32+3
    xx,yy=np.meshgrid((px*32-1+np.arange(n,dtype=np.int64))*STEP,
                      (py*32-1+np.arange(n,dtype=np.int64))*STEP)
    base,_=_sample(dem,xx,yy)
    if not np.all(np.isfinite(base)):
        raise ValueError(f'missing baseline elevations in patch {px},{py}')
    if detail is not None:
        d,distance=_sample(detail,xx,yy)
        weight=np.where(np.isfinite(d),np.clip(distance/1500,0,1),0)
        base=base*(1-weight)+np.where(weight>0,d,0)*weight
    return np.rint((base-DATUM)*70/20/8).astype(np.int32)

def native_land(q,x,y):
    from .native_plugins.records.fnv_patch import sub
    import numpy as np
    a=q[y+1:y+34,x+1:x+34]
    delta=np.empty_like(a);delta[:,1:]=np.diff(a,axis=1);delta[0,0]=0;delta[1:,0]=np.diff(a[:,0])
    if delta.min() < -128 or delta.max()>127:raise ValueError('VHGT slope overflow')
    vhgt=struct.pack('<f',float(a[0,0]))+delta.astype(np.int8).tobytes()+bytes(3)
    dx=(q[y+1:y+34,x+2:x+35]-q[y+1:y+34,x:x+33])*8/256
    dy=(q[y+2:y+35,x+1:x+34]-q[y:y+33,x+1:x+34])*8/256
    l=np.sqrt(dx*dx+dy*dy+1)
    normals=np.stack((-dx/l,-dy/l,1/l),axis=-1)
    vnml=np.rint(normals*127).astype(np.int8).tobytes()
    return sub(b'DATA',struct.pack('<I',3))+sub(b'VNML',vnml)+sub(b'VHGT',vhgt)+sub(b'VCLR',bytes([255])*3267)

def build_esm(regions,dem,out,detail=None,limit=None):
    """Single masterless ESM with multiple bounded worldspaces; compressed LAND.
    Record IDs deterministic for identical plan; not a published identity baseline."""
    from .native_plugins.records.fnv_records import HEADER,scan
    from .native_plugins.records.fnv_patch import sub,record
    from .native_plugins.worldspace.fnv_world import group,cstr,cell_record
    out=Path(out)
    if out.exists() or out.suffix.lower()!='.esm':raise ValueError('new ESM required')
    nextid=0x800;count=0;worlds=[];total=0
    def alloc():
        nonlocal nextid
        if nextid>0xffffff:raise ValueError('FormID exhausted')
        i=nextid;nextid+=1;return i
    def g(k,label,body):
        nonlocal count
        count+=1;return group(k,label,body)
    def rec(k,body,i,compressed=False):
        nonlocal count
        count+=1
        if compressed:
            raw=struct.pack('<I',len(body))+zlib.compress(body,6)
            return HEADER.pack(k,len(raw),0x40000,i,0,15,0)+raw
        return record(k,body,i)
    chosen=sorted(regions.items())
    if limit:chosen=chosen[:limit]
    # Temporary spool bounds peak memory to one region plus the final stream.
    spool=out.with_suffix('.body.tmp')
    if spool.exists():raise FileExistsError(spool)
    try:
        with spool.open('xb') as dst:
            for (rx,ry),cells in chosen:
                w=alloc();pers=alloc();blocks=defaultdict(lambda:defaultdict(list));patches={}
                eid=f'F66R{"N" if rx<0 else "P"}{abs(rx)}_{"N" if ry<0 else "P"}{abs(ry)}'
                for gx,gy in cells:
                    px,py=gx//PATCH*PATCH,gy//PATCH*PATCH
                    if (px,py) not in patches:patches[px,py]=patch_grid(dem,px,py,detail)
                    lx,ly=local_cell(gx,gy);cid,lid=alloc(),alloc()
                    land=rec(b'LAND',native_land(patches[px,py],(gx-px)*32,(gy-py)*32),lid,True)
                    count+=1
                    cell=cell_record(cid,lx,ly)+g(6,cid,g(9,cid,land))
                    blocks[(ly//32,lx//32)][(ly//8,lx//8)].append(cell)
                count+=1
                children=cell_record(pers,0,0,True)
                for block,subblocks in sorted(blocks.items()):
                    children+=g(4,struct.pack('<hh',*block),b''.join(g(5,struct.pack('<hh',*s),b''.join(v)) for s,v in sorted(subblocks.items())))
                wrld=sub(b'EDID',cstr(eid))+sub(b'FULL',cstr(eid))+sub(b'PNAM',b'\0\0')+sub(b'DNAM',struct.pack('<ff',0,-10000))+sub(b'ONAM',struct.pack('<fff',1,0,0))+sub(b'DATA',b'\x12')+sub(b'NAM0',struct.pack('<ff',-32,-32))+sub(b'NAM9',struct.pack('<ff',31,31))+sub(b'NNAM',b'\0')+sub(b'XNAM',b'\0')
                dst.write(rec(b'WRLD',wrld,w)+g(1,w,children));total+=len(cells)
                worlds.append({'region':[rx,ry],'editor_id':eid,'form_id':w,'cells':len(cells)})
                print(f'{eid}: {len(cells)} cells; cumulative {total}',flush=True)
        import shutil
        header=sub(b'HEDR',struct.pack('<fII',1.34,count+1,nextid))+sub(b'CNAM',b'Chimster\0')+sub(b'SNAM',b'Experimental Fallout 66 terrain fixture; not retail verified\0')
        with out.open('xb') as dst,spool.open('rb') as src:
            dst.write(HEADER.pack(b'TES4',len(header),1,0,0,15,0)+header)
            dst.write(struct.pack('<4sI4sIII',b'GRUP',24+spool.stat().st_size,b'WRLD',0,0,0));shutil.copyfileobj(src,dst)
        checked=scan(out)
        from collections import Counter
        found=Counter(r['signature'] for r in checked['records'])
        if found!={'WRLD':len(chosen),'CELL':total+len(chosen),'LAND':total}:raise ValueError(f'record count mismatch {found}')
        if any(r['flags']!=0x40000 for r in checked['records'] if r['signature']=='LAND'):raise ValueError('LAND compression flag mismatch')
        # Reopen and decode every terrain payload; verify shape and local field structure.
        from .native_plugins.records.fnv_records import subs
        with out.open('rb') as src:
            for r in checked['records']:
                if r['signature']!='LAND':continue
                src.seek(r['offset']);_,n,*_=HEADER.unpack(src.read(24));raw=src.read(n);data=zlib.decompress(raw[4:])
                if len(data)!=struct.unpack('<I',raw[:4])[0]:raise ValueError('LAND decompression size')
                if {k:len(v) for k,v in subs(data)}!={b'DATA':4,b'VNML':3267,b'VHGT':1096,b'VCLR':3267}:raise ValueError('LAND fields')
        return {'bytes':out.stat().st_size,'worlds':worlds,'records':dict(found),'status':'masterless experimental ESM; structural scan and compressed LAND fields verified; not retail tested'}
    except Exception:
        if out.exists():out.unlink()
        raise
    finally:
        if spool.exists():spool.unlink()

def verify_seams(p,m):
    """Decode actual plugin LAND edges, including cross-worldspace neighbors."""
    import numpy as np
    from .native_plugins.records.fnv_records import scan,HEADER,subs
    from .native_plugins.worldspace.fnv_world import decode_height
    p=Path(p)
    wids={w['form_id']:w['region'] for w in m['plugin']['worlds']}
    s=scan(p);groups={g['offset']:g for g in s['groups']};cells={};edges={}
    with p.open('rb') as f:
     for r in s['records']:
      if r['signature'] not in ('CELL','LAND'):continue
      f.seek(r['offset']);_,n,flags,*_=HEADER.unpack(f.read(24));raw=f.read(n)
      if r['signature']=='CELL':
       if flags&0x400:continue
       fields=dict(subs(raw));x,y=struct.unpack_from('<ii',fields[b'XCLC'])
       w=next(groups[g]['owner']['local_id'] for g in r['groups'] if groups[g]['type']==1)
       rx,ry=wids[w];cells[r['local_id']]=(rx*64+x+32,ry*64+y+32)
      else:
       owner=next(groups[g]['owner']['local_id'] for g in r['groups'] if groups[g]['type']==6)
       flds=dict(subs(zlib.decompress(raw[4:])))
       a=np.array(decode_height(flds[b'VHGT']),dtype=np.int32)
       nrm=np.frombuffer(flds[b'VNML'],dtype=np.int8).reshape(33,33,3)
       edges[cells[owner]]=(a[:,0],a[:,-1],a[0,:],a[-1,:],nrm[:,0],nrm[:,-1],nrm[0,:],nrm[-1,:])
    matches=0;cross=0;bad=[];normalbad=[]
    for (x,y),v in edges.items():
     for nbr,inds in [((x+1,y),(1,0,5,4)),((x,y+1),(3,2,7,6))]:
      if nbr not in edges:continue
      matches+=1
      if (x//64,y//64)!=(nbr[0]//64,nbr[1]//64):cross+=1
      a,b,c,d=inds;w=edges[nbr]
      if not np.array_equal(v[a],w[b]):bad.append([x,y,*nbr])
      if not np.array_equal(v[c],w[d]):normalbad.append([x,y,*nbr])
    result={'checked_cells':len(edges),'neighbor_edges':matches,'cross_region_edges':cross,'height_mismatch_count':len(bad),'normal_mismatch_count':len(normalbad),'height_mismatch_examples':bad[:10],'normal_mismatch_examples':normalbad[:10]}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('route');p.add_argument('dem');p.add_argument('output');p.add_argument('--detail');p.add_argument('--pad',type=int,default=1);p.add_argument('--limit',type=int);p.add_argument('--plan-only',action='store_true');a=p.parse_args()
    if not 0<=a.pad<=4:raise ValueError('pad must be 0–4')
    route=json.loads(Path(a.route).read_text());regions,edges,lines=plan(route,a.pad)
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    report={'crs':CRS,'compression':20,'cell_spacing_source_m':CELL,'sample_spacing_source_m':STEP,'global_datum_m':DATUM,'region_cells':64,'local_cell_bounds':[-32,31],'source_route_sha256':hashlib.sha256(Path(a.route).read_bytes()).hexdigest(),'source_dem_sha256':hashlib.sha256(Path(a.dem).read_bytes()).hexdigest(),'route_status':'NPS generalized corridor; alternate segments, historical date not resolved','regions':[{ 'id':list(r),'cells':len(c)} for r,c in sorted(regions.items())],'route_crossings':[[list(a),list(b)] for a,b in sorted(edges)],'cell_count':sum(map(len,regions.values())),'playable_area_sq_km':sum(map(len,regions.values()))*(CELL/20/1000)**2}
    if a.detail:report['detail_sha256']=hashlib.sha256(Path(a.detail).read_bytes()).hexdigest()
    (out/'manifest.json').write_text(json.dumps(report,indent=2))
    if not a.plan_only:
        report['plugin']=build_esm(regions,a.dem,out/'Fallout66Terrain.esm',a.detail,a.limit)
        result=verify_seams(out/'Fallout66Terrain.esm',report)
        (out/'seam-validation.json').write_text(json.dumps(result,indent=2))
        from .world_validator import validate
        validation=validate([out/'Fallout66Terrain.esm'])
        (out/'structural-validation.json').write_text(json.dumps(validation,indent=2))
        if result['height_mismatch_count'] or result['normal_mismatch_count'] or not validation['valid']:
            raise ValueError('terrain validation failed; diagnostic export is not a release')
        (out/'manifest.json').write_text(json.dumps(report,indent=2))
    print(f"{len(regions)} regions, {report['cell_count']} cells, {report['playable_area_sq_km']:.2f} sq km",flush=True)
if __name__=='__main__':main()
