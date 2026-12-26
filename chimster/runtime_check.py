"""Small original fixtures for both frozen Windows builds, without retail files."""
import io
import json
from importlib.metadata import version
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def check(*, audio=True, native=True):
    import fontTools.ttLib
    import glcontext
    import gltf
    import moderngl
    import panda3d.core
    import simplepbr
    import tkinterdnd2
    import lz4.block
    import numpy as np
    import rasterio
    import pyproj
    from PIL import Image
    from .flora import Mesh
    from .native_plugins.nif.nif_export import export_legacy
    from .fallout66_terrain import patch_grid, PATCH

    with TemporaryDirectory(prefix="chimster-runtime-fixture-") as temp:
        folder = Path(temp)
        from .plugin_session import create_esp,resolve
        from .game_data_index import build_index,page
        base=create_esp("newvegas",folder/"SyntheticBase.esp",[])
        patch=create_esp("newvegas",folder/"SyntheticPatch.esp",[base])
        files=resolve("newvegas",folder,[patch.name])
        db,hit=build_index("newvegas",files,database=folder/"index.sqlite",workers=2)
        if files!=(base,patch) or hit or page(db)!=(0,[]) or not build_index("newvegas",files,database=db)[1]:
            raise RuntimeError("Game data index fixture failed")
        data = io.BytesIO()
        Image.new("RGB", (2, 2), (1, 2, 3)).save(data, "PNG")
        data.seek(0)
        if Image.open(data).getpixel((0, 0)) != (1, 2, 3):
            raise RuntimeError("PNG codec failed")
        raw = b"chimster original archive fixture" * 10
        if lz4.block.decompress(lz4.block.compress(raw)) != raw:
            raise RuntimeError("LZ4 codec failed")
        mesh = Mesh()
        mesh.add([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)], [(0.,0.),(1.,0.),(0.,1.)], [(0,1,2)], "smoke")
        report = export_legacy(mesh, folder / "smoke.nif")
        if report["triangles"] != 1:
            raise RuntimeError("Legacy NIF fixture failed")
        dem = folder / "dem.tif"
        with rasterio.open(dem, "w", driver="GTiff", width=100, height=100, count=1,
                           dtype="float32", crs="EPSG:5070",
                           transform=rasterio.transform.from_origin(-2000,30000,500,500)) as ds:
            ds.write(np.add.outer(np.arange(100),np.arange(100)).astype(np.float32), 1)
        a, b = patch_grid(dem,0,0), patch_grid(dem,PATCH,0)
        if not np.array_equal(a[:,-3:],b[:,:3]):
            raise RuntimeError("Geospatial seam fixture failed")
        lon, lat = pyproj.Transformer.from_crs(5070,4326,always_xy=True).transform(0,0)
        if abs(lon+96)>1e-6 or abs(lat-23)>1e-6:
            raise RuntimeError("Local PROJ database fixture failed")
        from rasterio.warp import transform
        x,y = transform("EPSG:5070","EPSG:4326",[0],[0])
        if abs(x[0]-lon)>1e-6 or abs(y[0]-lat)>1e-6:
            raise RuntimeError("Rasterio/PROJ transformation mismatch")
    result = {"frozen": bool(getattr(sys,"frozen",False)),
              "game_data_index":"passed","png":"passed","lz4":"passed","legacy_nif":"passed","geospatial":"passed",
              "desktop_render_imports":"passed","audio":"not tested","native_helper":"not tested",
              "versions":{name:version(name) for name in ("fonttools","Pillow","lz4","PyFFI","numpy","rasterio",
                  "pyproj","setuptools","panda3d","panda3d-simplepbr","panda3d-gltf","moderngl","glcontext","tkinterdnd2")}}
    if audio:
        from .voice_record import backend
        number, description = backend().get_portaudio_version()
        if number <= 0:
            raise RuntimeError("PortAudio library unavailable")
        result["audio"] = {"version":description,"device_capture":"not tested"}
        result["versions"]["sounddevice"] = version("sounddevice")
    if native:
        from .modern_nif import bundled_smoke
        bundled_smoke()
        result["native_helper"] = "passed"
    return result


def main():
    print(json.dumps(check(), indent=2))


if __name__ == "__main__":
    main()
