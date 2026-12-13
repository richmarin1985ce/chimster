"""Keep the wheel's GDAL/PROJ data and delvewheel DLL layout intact."""
from PyInstaller.utils.hooks import collect_all, collect_delvewheel_libs_directory

datas, binaries, hiddenimports = collect_all("rasterio")
datas, binaries = collect_delvewheel_libs_directory("rasterio", datas=datas, binaries=binaries)
