"""Approved Flagstaff regional grid preparation; no retail plugin export."""
import argparse
import json
import math
from pathlib import Path
from .flagstaff import dem_request, fetch_dem, read_dem

def load_recipe(path):
    r=json.loads(Path(path).read_text(encoding="utf-8"))
    if (r["epsg"],r["target_game"],r["units_per_cell"],r["intervals_per_cell"])!=(32612,"newvegas",4096,32):
        raise ValueError("Unexpected native terrain convention")
    if (r["compression"],r["cells_per_axis"],r["samples"],r["tile_cells"],r["game_units_per_m"])!=(20,64,2049,16,70):
        raise ValueError("Unexpected approved regional dimensions")
    if not math.isclose(r["extent_m"],r["cells_per_axis"]*r["units_per_cell"]*r["compression"]/r["game_units_per_m"],abs_tol=1e-8,rel_tol=0):
        raise ValueError("Extent does not align to native cells")
    if not math.isfinite(r["vertical_compression"]) or r["vertical_compression"]<=0:
        raise ValueError("Invalid vertical scale")
    if r["native_origin_cells"]!=[-32,-32]:
        raise ValueError("Unexpected native origin")
    return r

def source_origin(r):
    from rasterio.warp import transform
    c=r["center_wgs84"]
    x,y=transform("EPSG:4326","EPSG:32612",[c["longitude"]],[c["latitude"]])
    half=r["extent_m"]/2
    return x[0]-half,y[0]-half

def world_position(r,easting,northing):
    x,y=source_origin(r)
    # Coordinates are in the native worldspace, not relative to its lower-left.
    factor=r["game_units_per_m"]/r["compression"]
    ox,oy=r["native_origin_cells"]
    return ((easting-x)*factor+ox*r["units_per_cell"],
            (northing-y)*factor+oy*r["units_per_cell"])

def tile_windows(cells,tile_cells,intervals=32):
    if type(cells)!=int or type(tile_cells)!=int or cells<=0 or tile_cells<=0 or cells%tile_cells:
        raise ValueError("Tile size must divide the grid")
    for y in range(0,cells,tile_cells):
        for x in range(0,cells,tile_cells):
            yield x,y,slice(y*intervals,(y+tile_cells)*intervals+1),slice(x*intervals,(x+tile_cells)*intervals+1)

def build(r,dem,out):
    import numpy as np
    grid,metadata=read_dem(r,dem)
    source=np.asarray(grid,dtype=np.float32)
    del grid
    datum=float(source.min())
    # Initial isotropic baseline; local hill shaping is a separate authored pass.
    game=(source.astype(np.float64)-datum)/r["vertical_compression"]
    if not np.all(np.isfinite(game)): raise ValueError("Invalid scaled elevation")
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    np.save(out/"source-elevation-m.npy",source,allow_pickle=False)
    np.save(out/"game-elevation-m.npy",game,allow_pickle=False)
    tiles=[]
    ox,oy=r["native_origin_cells"]
    for x,y,ys,xs in tile_windows(r["cells_per_axis"],r["tile_cells"]):
        name=f"terrain-{x:02d}-{y:02d}.npy"
        np.save(out/name,game[ys,xs],allow_pickle=False)
        tiles.append({"file":name,"origin_cells":[ox+x,oy+y],"shape":list(game[ys,xs].shape)})
    manifest={"recipe":r,"source":metadata,"source_origin_utm_m":source_origin(r),
              "source_datum_m":datum,"game_spacing_m":r["units_per_cell"]/r["game_units_per_m"]/r["intervals_per_cell"],
              "game_extent_m":r["extent_m"]/r["compression"],"row_order":"south to north",
              "tiles":tiles,"status":"regional intermediate; native single-worldspace export pending"}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("fetch","build","url"))
    p.add_argument("recipe");p.add_argument("dem",nargs="?");p.add_argument("out",nargs="?")
    a=p.parse_args();r=load_recipe(a.recipe)
    if a.action=="url": print(dem_request(r));return
    if not a.dem or (a.action=="build" and not a.out):p.error("DEM and build output required")
    result=fetch_dem(r,a.dem) if a.action=="fetch" else build(r,a.dem,a.out)
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
