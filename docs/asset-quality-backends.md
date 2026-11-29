# Asset Forge production-quality backends

This isolated dependency-review branch builds on Reference Forge PR #61. Keep the default installation working without optional geometry packages. Do not publish proprietary artwork or game assets to public CI.

## Implemented in this branch

* Optional MIT-licensed xatlas Python binding (0.0.11) and NumPy in the asset-quality extra; public Windows/Linux CPython 3.12 wheel tests. The adapter validates original triangle winding, material groups, and source vertex correspondence. It returns the new UV mesh and the original UV per remapped vertex. It deliberately does not replace the UVs of a textured asset in place. Texture rebaking, chart-aware dilation, atlas resolution and texel-density validation are required before production binding.
* Native procedural architectural material generation (weathered stucco, rusted steel, aged timber, concrete) using the existing Pillow and texture engine. Deterministic seed, weather amount, color, height, normal, roughness, metallic and specular maps; PNG and uncompressed DDS with full mip chains. Optional explicit specular-in-normal-alpha authoring; do not assume all Bethesda shader profiles use that channel. Material parameters are artistic approximations, not measured physical properties. No geometric AO or high-to-low baking yet.
* Desktop material generation controls and original synthetic regression fixtures. CI generates example stucco/timber/steel material bundles as artifacts. No automatic installation or external API calls.

## Candidate dependency review

| Project | Upstream license | Proposed scope |
| --- | --- | --- |
| https://github.com/jpcy/xatlas and https://github.com/mworchel/xatlas-python | MIT | UV charts and packing; optional adapter now |
| https://github.com/elalish/manifold | Apache-2.0 | Solid Boolean geometry, openings, architecture; validate watertight inputs and attribute transfer |
| https://github.com/zeux/meshoptimizer | MIT | Mesh simplification, optimized indices, LOD with error budgets |
| https://github.com/mikedh/trimesh | MIT | Mesh inspection and interchange; avoid duplicating existing operations |
| https://github.com/AcademySoftwareFoundation/MaterialX | Apache-2.0 | Material graph interchange; shader/baking adapter required |
| https://github.com/AcademySoftwareFoundation/OpenImageIO | Apache-2.0 plus legacy BSD portions | Optional advanced image and texture conversion |
| https://www.blender.org/about/license/ | GPL | Optional separate advanced worker; Blender API scripts GPL-compatible, redistribution/source obligations and third-party notices reviewed before bundling |

This table records candidate upstream licensing, not a completed legal review of transitive dependencies or binaries. Before shipping any optional library, verify exact versions, licenses, wheel architecture, notices and redistribution obligations. Do not embed Blender in the MIT core or bundle its runtime by default. Keep optional native features capability-detected. Prefer existing native tools where adequate.

## Next production gates

1. UV source-to-atlas color rebake, padding and mip-safe chart isolation; validate before rebinding.
2. Manifold CSG candidate with original beveled architecture fixtures and explicit material reassignment.
3. High-to-low normal/AO bake and shader profile validation, geometry/collision and LOD.
4. Rebuild the Flagstaff motor court with original detailed artwork, wear variations, windows, recesses and trim. Compare a rendered assembly against the previous synthetic fixture, then verify in game. Repeat across the six expansion mods.

No claim of in-game visual quality is supported by the initial backend tests alone. Connector-first repository access; no DNS changes or workarounds, free standard runners for public synthetic tests, preserve private data.


## Second integration pass

Manifold 3.5.4 is pinned in the isolated optional dependency group. Construct architecture solid takes a JSON job with schema chimster.architecture-solid.v1 and up to 64 ordered operations. Each operation contains op (add, subtract or intersect), size (positive XYZ) and origin (XYZ). The first must add. The backend produces new planar material groups and UVs with a closed-edge audit. It does not preserve imported material semantics, implement general arbitrary-mesh Boolean editing, bevel geometry, or generate native collision.

Rebake UV atlas (diffuse) reads a saved textured asset, generates xatlas charts, samples original colors via barycentric UV correspondence, checks for inter-chart overlap and subpixel triangles, and pads unoccupied texels from neighboring chart colors. It saves a new editable asset and diffuse DDS with mipmaps. Source projects are untouched. Cutout materials are rejected; existing normal maps are explicitly omitted because tangent frames change with UVs. This is not high-to-low baking or guaranteed mip isolation. The output uses a square atlas; rectangular packing may change texel density. The desktop prompts before either operation.

The optional-backend workflow requires all three imports and exercises the actual doorway volume subtraction, xatlas conversion and complete diffuse bundle, on Windows and Linux. No new library is installed in the base package. Standard workflows on the previous revision succeeded, but optional backend execution was not returned in that status response; do not equate standard test success with successful optional imports. Keep the dependency branch isolated until verified.


## Third integration pass: chamfers and geometric baking

Architectural box operations now accept optional bevel (flat chamfer distance in model units, strictly less than half the smallest box dimension). The backend builds a bounded 24-point convex hull with the same outer bounds as the original box. It can be combined with existing solid operations. This is not arbitrary edge beveling or curved fillets; UVs and material groups remain provisional.

The experimental high-detail bake uses corresponding low/high mesh coordinates, low-poly unique UVs and a bounded projection cage. It ray casts to high-poly triangles and encodes their normals in flat-face tangent space (DirectX green convention). Deterministic hemisphere rays produce local ambient occlusion and a coverage map. It reports misses and rejects overlapping destination UV samples and excessive ray workloads. The desktop entry exports a separate 64-pixel test bundle with DDS mipmaps and does not bind maps automatically. The CPU implementation also supports 128 and 256 pixels subject to the ray budget. It is not a production-scale MikkTSpace baker, chart-aware high-detail padding, or a guarantee of matching native game tangent conventions. An accelerated spatial index, larger texture support, smoothing and target shader tests remain gates.

The preceding revision (7ff61e1b4b0a004b44db9e84dbb14af295ca194e) had eight successful standard workflows. No optional asset-quality workflow result was returned for that revision or the preceding dependency change. Do not infer optional dependency success from standard workflow results. New analytic tests cover bevel bounds and planar normal/AO projection; actual Manifold chamfer tests require the optional library. All new source remains on the isolated quality branch, pending execution.
