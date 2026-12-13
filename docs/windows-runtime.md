# Windows x64 offline runtime packaging

The official Windows preview folder and versioned offline installable ZIP share
one freezer recipe (`scripts/package_runtime.py`) and full
`chimster-workshop[windows-runtime]` dependency set. This is build-time
installation, not an instruction for a packaged user to install pip or
third-party applications.

| Runtime | Role | Verification gate |
|---|---|---|
| Python + Tk/TkDnD | Embedded app, desktop, drag/drop | Frozen desktop smoke |
| Pillow, fontTools | Texture/PNG and font tools | PNG roundtrip, imports, font regressions |
| Panda3D, simplepbr, gltf, ModernGL, glcontext | Render and asset preview | Imports, existing desktop/GPU tests |
| LZ4 | Native archive codec | Frozen block codec roundtrip |
| PyFFI 2.2.3 + setuptools compatibility | Existing Morrowind legacy NIF adapter (XML data included) | Original one-triangle NIF export/reopen |
| NumPy, Rasterio/GDAL, pyproj/PROJ | Geospatial processing, DEM sample lattice | Local GeoTIFF, two patch seams, offline CRS transforms |
| sounddevice + ordinary Windows x64 PortAudio | Voice recording backend | Frozen DLL version query, device capture deferred |
| Nifly bridge | Modern native NIF, profile-selected helper | Existing pinned helper build/source/notices and original NIF export/reopen |

PyFFI uses the legacy distutils API; its extra explicitly brings setuptools' vendored distutils on Python 3.12, retained by the frozen runtime hook.

The build copies installed wheel metadata and notices and records exact resolved
distribution versions in `third-party-notices/inventory.json`. The wheel's
GDAL data license and PortAudio license are retained separately; the build
selects the non-ASIO x64 DLL only (no ASIO SDK, ARM or 32-bit DLL).
The GPL native helper remains release-adjacent with its corresponding source
and checksum. A final redistribution/license audit of native DLLs is still
required before any public binary release.

Both frozen formats run `chimster.exe --runtime-self-test` from a fresh working
directory, without Python/GDAL/PROJ override paths and with PROJ network access
disabled. Preview saves the JSON verification next to the executable;
installer stores a separate verification JSON with the archive and SHA-256.
Tests do not use retail game assets or require a microphone, game installation
or real GPU rendering context. Existing desktop, activation, rollback, MCP and
native backend smoke tests are retained.

Not bundled yet: a native Papyrus/legacy-script compiler covering all profiles;
complete Fallout 4 native physics reader (the existing optional PyNifly
adapter is not safe to bundle as a Blender add-on); complete native LOD,
animation/behavior, localization and voice/lip codecs; local model inference
runtime/weights. Existing integrations remain available as source or
explicitly configured optional legacy paths, not certified offline workflows.
No proprietary tool or game content is distributed, and no OpenMW startup
acceptance is required.

Source-level tests use the same Rasterio/GDAL wheel interface, replacing the
separately installed `osgeo` binding for the original regional testbed; route
geometry, sampling, native record generation and checkpoint logic are retained.
Physical Windows installation, GPU, microphone capture and per-game retail
acceptance remain manual gates.
