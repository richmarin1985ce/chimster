# Getting started
Chimster is an experimental local-first modding workbench. Use copied game files and disposable profiles. No original retail game assets or proprietary tools are included.

## Installation
Python 3.10 or later is required for the source version. From the repository root:
    python -m pip install ".[textures]"
    python -m chimster ui
    python -m chimster --help
    python -m chimster wiki list

Official previews and versioned offline installable ZIPs target Windows x64 only. They are not signed installers. Keep the entire portable folder (including the native helper and license notices); no system Python, pip, or separately installed GIS or audio package is intended to be required. The shared Windows freezer includes Tk, rendering, Pillow, fonts, archives, legacy NIF, geospatial and recording dependencies and runs a synthetic runtime check. Source developers on Windows can install the same Python runtime set via `python -m pip install ".[windows-runtime]"`. Native game acceptance and physical machine installation are separate. See [Windows runtime packaging](windows-runtime.md).

## Typical workflows
- Inspect a plugin: python -m chimster inspect newvegas Example.esp
- Inspect tools: python -m chimster tools --game newvegas
- Detect installed utilities: python -m chimster discover-tools
- Search help: python -m chimster wiki search "texture atlas"
- Build a procedural tree: python -m chimster lod tree tree-output
- Generate normal and specular maps: python -m chimster textures material height.png mask.png material-output
- Stage copied loose files: python -m chimster stage-overlay staged-data base-data mod-a mod-b

Use new output folders for generation. Check generated assets in the target engine before distributing a mod. Do not replace an active plugin while the game runs. Most modern record writing, native modern NIF export, archive generation and integrated 3D editing remain under development. See roadmap.md and the relevant module notes for current limits.
