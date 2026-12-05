"""Portable Route 66 regional checkpoint and dungeon connector planning.

Uses real generalized route geometry and decoded LAND from an explicit terrain
fixture. Produces staging data, not a runtime teleport, navmesh, or Havok fix.
"""
import argparse
import hashlib
import json
import math
import struct
import zlib
from collections import defaultdict
from pathlib import Path
from .fallout66_terrain import CELL, REGION, CRS, plan

SPAN=CELL*REGION
UNITS_PER_SOURCE_M=70/20

def region_at(p):
    return tuple(math.floor(v/SPAN) for v in p)

def intervals(a,b):
    """Split line exactly at regional grid boundaries, then label open intervals."""
    cuts={0.,1.}
    for i in range(2):
        lo,hi=sorted((a[i],b[i]))
        if hi==lo:continue
        for k in range(math.floor(lo/SPAN)+1,math.ceil(hi/SPAN)):
            t=(k*SPAN-a[i])/(b[i]-a[i])
            if 0<t<1:cuts.add(t)
    ts=sorted(cuts)
    def point(t):return tuple(a[i]+t*(b[i]-a[i]) for i in range(2))
    for l,r in zip(ts,ts[1:]):
        if r-l>1e-12:
            yield region_at(point((l+r)/2)),point(l),point(r)

def crossing_events(lines):
    """Handle region crossings at source vertices and within segments.

    No invented route between disconnected lines. Each approach stays on the
    actual polyline segment and is inside the source/destination region.
    """
    found=[]
    def walk(pieces,reverse=False):
        seq=list(reversed(pieces)) if reverse else pieces
        pairs=[(b,a) if reverse else (a,b) for a,b in seq]
        total=sum(math.dist(a,b) for a,b in pairs)
        remaining=min(600,.8*total)
        for a,b in pairs:
            d=math.dist(a,b)
            if remaining<=d and d>0:
                return tuple(a[i]+remaining/d*(b[i]-a[i]) for i in range(2))
            remaining-=d
        return pairs[-1][1]
    for line in lines:
        runs=[]
        for a,b in zip(line,line[1:]):
            if math.dist(a,b)<1e-8:continue
            for region,start,end in intervals(a,b):
                if not runs or runs[-1][0]!=region:
                    runs.append((region,[]))
                runs[-1][1].append((start,end))
        for (old,prev),(region,nxt) in zip(runs,runs[1:]):
            border=prev[-1][1]
            if math.dist(border,nxt[0][0])>1e-5:raise ValueError('discontinuous source line')
            p,q=walk(prev,True),walk(nxt)
            if region_at(p)==old and region_at(q)==region:
                left,right=sorted((old,region))
                if old!=left:p,q=q,p
                found.append((left,right,border,p,q))
    # Cluster very close alternative alignments at the same pair of regions.
    # Retain separate crossings elsewhere, rather than force one road per pair.
    grouped=defaultdict(list)
    for v in sorted(found,key=lambda v:(v[0],v[1],-min(math.dist(v[2],v[3]),math.dist(v[2],v[4])),v[2])):
        key=v[:2]
        if not any(math.dist(v[2],c[2])<250 for c in grouped[key]):grouped[key].append(v)
    return [v for pair in sorted(grouped) for v in sorted(grouped[pair],key=lambda x:x[2])]

def local_xy(region,p):
    return tuple((p[i]-(region[i]*REGION+REGION/2)*CELL)*UNITS_PER_SOURCE_M for i in range(2))

def boundary_clearance_game_m(region,p):
    return min(min(p[i]-region[i]*SPAN,(region[i]+1)*SPAN-p[i]) for i in range(2))/20

def land_index(plugin,manifest):
    """Read actual native LAND IDs and height arrays; bind only to exact ESM."""
    from .native_plugins.records.fnv_records import scan,HEADER,subs
    from .native_plugins.worldspace.fnv_world import decode_height
    index=scan(plugin);groups={g['offset']:g for g in index['groups']}
    world={w['form_id']:tuple(w['region']) for w in manifest['plugin']['worlds']}
    cells={};lands={}
    with Path(plugin).open('rb') as f:
        for r in index['records']:
            if r['signature'] not in ('CELL','LAND'):continue
            f.seek(r['offset']);_,n,flags,*_=HEADER.unpack(f.read(24));raw=f.read(n)
            if r['signature']=='CELL':
                if flags&0x400:continue
                fields=dict(subs(raw));x,y=struct.unpack_from('<ii',fields[b'XCLC'])
                w=next(groups[g]['owner']['local_id'] for g in r['groups'] if groups[g]['type']==1)
                rx,ry=world[w];cells[r['local_id']]=(rx*REGION+x+32,ry*REGION+y+32)
            else:
                c=next(groups[g]['owner']['local_id'] for g in r['groups'] if groups[g]['type']==6)
                fields=dict(subs(zlib.decompress(raw[4:]) if flags&0x40000 else raw))
                lands[cells[c]]=(c,r['local_id'],fields[b'VHGT'])
    return lands,decode_height

def sample_land(p,lands,decode):
    cell=tuple(math.floor(v/CELL) for v in p)
    if cell not in lands:raise ValueError(f'checkpoint approach missing LAND {cell}')
    cid,lid,raw=lands[cell];h=decode(raw)
    x,y=[(p[i]/CELL-cell[i])*32 for i in range(2)]
    ix,iy=min(31,max(0,math.floor(x))),min(31,max(0,math.floor(y)))
    u,v=x-ix,y-iy
    z=8*((1-v)*((1-u)*h[iy][ix]+u*h[iy][ix+1])+v*((1-u)*h[iy+1][ix]+u*h[iy+1][ix+1]))
    return cell,cid,lid,z

def relief(dem,point):
    """Elevation relief only, explicitly not geological or hydrology evidence."""
    import numpy as np
    from .fallout66_terrain import _sample
    x,y=point;offsets=np.linspace(-2000,2000,9);xx,yy=np.meshgrid(x+offsets,y+offsets)
    a,_=_sample(dem,xx,yy)
    if not np.isfinite(a).all():return None,'survey_required'
    r=float(np.ptp(a))
    return round(r,1),('rugged' if r>=180 else 'rolling' if r>=60 else 'low_relief')

STYLES={
    'rugged':('rock-cut or mountain pass checkpoint','optional mine, cave or secured tunnel; confirm geology'),
    'rolling':('road cut, embankment or bridge approach checkpoint','optional utility tunnel, shelter or drainage connector; survey first'),
    'low_relief':('freight inspection yard, weigh station or barricaded motor court','optional bunker or service/utility passage; do not invent cliffs'),
    'survey_required':('freight inspection checkpoint; site survey required','underground connector candidate; survey required'),
}

def build(route,manifest,plugin,dem):
    if hashlib.sha256(Path(route).read_bytes()).hexdigest()!=manifest['source_route_sha256']:
        raise ValueError('route source differs from terrain manifest')
    if hashlib.sha256(Path(dem).read_bytes()).hexdigest()!=manifest['source_dem_sha256']:
        raise ValueError('DEM source differs from terrain manifest')
    _,_,lines=plan(json.loads(Path(route).read_text()))
    lands,decode=land_index(plugin,manifest)
    worlds={tuple(w['region']):w for w in manifest['plugin']['worlds']}
    from pyproj import Transformer
    inverse=Transformer.from_crs(CRS,4326,always_xy=True)
    checkpoints=[];skipped=[]
    for a,b,c,p,q in crossing_events(lines):
        key=f'{a[0]},{a[1]}:{b[0]},{b[1]}:{round(c[0])},{round(c[1])}'
        cid='F66CP_'+hashlib.sha256(key.encode()).hexdigest()[:12].upper()
        endpoints=[]
        try:
            for r,point,other in ((a,p,q),(b,q,p)):
                cell,cellid,landid,z=sample_land(point,lands,decode)
                xy=local_xy(r,point)
                heading=math.degrees(math.atan2(other[0]-point[0],other[1]-point[1]))%360
                endpoints.append({'id':cid+('_A' if r==a else '_B'),'region':list(r),'world_editor_id':worlds[r]['editor_id'],'prototype_world_form_id':worlds[r]['form_id'],'prototype_cell_form_id':cellid,'prototype_land_form_id':landid,'global_cell':list(cell),'source_xy_m':list(point),'local_xy_game_units':list(xy),'sampled_ground_z_game_units':z,'heading_toward_other_degrees':heading,'approach_distance_source_m':math.dist(point,c),'boundary_clearance_game_m':boundary_clearance_game_m(r,point)})
        except (ValueError,KeyError) as e:
            skipped.append({'regions':[list(a),list(b)],'crossing_source_xy_m':list(c),'reason':str(e)});continue
        r,kind=relief(dem,c);surface,dungeon=STYLES[kind]
        lon,lat=inverse.transform(*c)
        checkpoints.append({'id':cid,'regions':[list(a),list(b)],'crossing_source_xy_m':list(c),'longitude':lon,'latitude':lat,'relief_m_over_4km':r,'terrain_class':kind,'surface_checkpoint_proposal':surface,'optional_dungeon_proposal':dungeon,'dungeon_link_policy':'optional alternative through authored original underground interior, never the only routine freight connection unless separately approved','needs_approach_authoring':any(e['boundary_clearance_game_m']<10 for e in endpoints),'endpoints':endpoints,'links':[{'from':endpoints[0]['id'],'to':endpoints[1]['id']},{'from':endpoints[1]['id'],'to':endpoints[0]['id']}],'status':'coordinate-validated candidate; needs authored road grade, clearance, navmesh and retail transition verification'})
    pairs={tuple(tuple(v) for v in x['regions']) for x in checkpoints}
    expected={tuple(tuple(v) for v in x) for x in manifest['route_crossings']}
    missing=sorted(expected-pairs)
    graph=defaultdict(set)
    for a,b in pairs:graph[a].add(b);graph[b].add(a)
    def reachable(start):
        visited=set();queue=[start]
        while queue:
            node=queue.pop()
            if node in visited:continue
            visited.add(node);queue.extend(graph[node]-visited)
        return visited
    all_worlds=set(worlds);components=[];remaining=set(all_worlds)
    while remaining:
        component=reachable(min(remaining));components.append(len(component))
        remaining-=component
    alternatives=[]
    for a,b in missing:
        via=sorted(graph[a]&graph[b])
        alternatives.append({'regions':[a,b],'via_candidates':via,'reachable':b in reachable(a)})
    return {'schema':1,'status':'portable checkpoint staging; no native door references, runtime streaming or Havok fix','source_route_sha256':manifest['source_route_sha256'],'terrain_esm_sha256':hashlib.sha256(Path(plugin).read_bytes()).hexdigest(),'checkpoint_count':len(checkpoints),'region_pair_count':len(pairs),'manifest_region_pairs':len(expected),'missing_manifest_pairs':missing,'alternative_routes_for_missing_pairs':alternatives,'connected_components':sorted(components,reverse=True),'worldspace_count':len(all_worlds),'approach_authoring_required_count':sum(c['needs_approach_authoring'] for c in checkpoints),'skipped':skipped,'checkpoints':checkpoints}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('route');p.add_argument('manifest');p.add_argument('esm');p.add_argument('dem');p.add_argument('output')
    a=p.parse_args();out=Path(a.output)
    if out.exists():raise FileExistsError(out)
    result=build(a.route,json.loads(Path(a.manifest).read_text()),a.esm,a.dem)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('checkpoints','skipped')},indent=2))
if __name__=='__main__':main()
