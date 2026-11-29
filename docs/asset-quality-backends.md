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


## Fourth integration pass: bake acceleration, collision and LOD

The geometric normal/AO baker now uses a deterministic median-split triangle BVH and nearest-hit pruning. It accepts up to 512-pixel square maps and 60,000 high-detail triangles (12,000 destination triangles) subject to strict raster/ray work budgets. These are limits, not measured performance guarantees. Regression tests compare the spatial index against brute force and test pruning and ignored-face behavior. The desktop exposes resolution selection. Tangent convention, smoothing, coverage padding and game shader validation remain outstanding.

Architecture collision derives nonoverlapping compound AABBs by subdividing the original axis-aligned CSG recipe and greedily merging occupied cells. Subtracted doorway/window volumes stay empty. The operation rejects chamfers, excessive subdivisions and unsupported materials, rather than approximating holes with a global bounds box. Desktop generation creates the matching original solid and collision together so unrelated geometry cannot silently inherit it. FO3/FNV compound collision only; native export and in-game validation required.

The LOD ladder uses the existing protected-feature reducer independently on the original mesh at 75%, 50% and 25% requested triangle ratios. It preserves existing texture bindings and copies their required files into a separate portable bundle, audits each emitted tier, and omits redundant/non-improving tiers. These ratios are targets, not guaranteed reductions; the displacement metric is not a complete surface error bound. Distant tiers do not inherit collision. Native LOD registration, visual validation and a more aggressive optional simplifier remain future gates.

New regression cases check exact doorway collision volume and preserved opening, BVH correctness and conservative LOD omission. The previous standard workflow check showed seven successes and one installer workflow in progress; the optional dependency workflow was still not returned. The new revision is not yet validated. All changes remain on the isolated branch.


## First procedural motor court art pass

Run python -m chimster.production_motor_court new-output --size 512 --helper /trusted/local/chimster-nifbridge to generate a 564-triangle editable room shell, six material groups and six authored maps per material, with native New Vegas candidate packaging. The existing modern-NIF workflow now schedules the full recipe and publishes its outputs. The local visual preview used a separately transcribed equivalent geometry/material recipe and a CPU textured rasterizer; it was not an in-game capture or full Chimster runtime test. Its portable DDS files are single-level, whereas the CI material builder generates mipmaps.

The first asset is deliberately original and provisional: weathered stucco, concrete, timber, steel, faded teal paint, and opaque dusty-glass approximation. Architectural elements are built from separate box components, so the mesh is not a unified watertight Boolean solid. Collision, transparent glass shaders, operable doors, interiors, bevel integration, texel-density correction, native LOD registration and retail runtime checks remain outstanding. This is an art candidate, not a release-ready playable building. The preceding revision reported nine successful workflows including built-in LOD regression; the optional-library-specific execution remains unverified.


## Second motor court art pass

The previous art candidate passed the modern native NIF workflow (run 46318167271), publishing artifact 15332234914 with the editable room, mipmapped 512-pixel material maps and native New Vegas package. This confirms the exporter round trip, not game-runtime compatibility.

The second pass adds an original six-asset modular kit: room shell with canopy/roof ribs, separate hinge-origin door, bed, nightstand, dresser and Last Resort roadside sign. The door is now geometrically independent, with its opening retained in the shell; it is not yet a functional DOOR record. The assembly includes six preview instances, shared material bindings and original sign texture. Plaster/concrete wear now uses seeded branching crack masks in both diffuse and height maps before normal-map generation. Fabric and worn flooring presets expand the reusable material library.

Run python -m chimster.production_motor_court_kit new-output --size 256 --helper /trusted/local/chimster-nifbridge for the full new candidate. The existing native workflow schedules six separate NIF packages with the original art and textures, preserving the prior fixture. The additional regression checks all editable assets, material file existence, deterministic cracks and the portable assembly. New results are not yet verified. No new optional dependencies are needed for this recipe; native collision, game-specific glass, door records, LOD registration and retail runtime review remain independent tasks. The furniture shapes and sign design are initial proposed art decisions, not final approvals.


## Reviewed concept boards and structural completion

The mixed-layout descriptor now feeds a batch production compiler (chimster.reference_board_kit). Run python -m chimster.reference_board_kit description.json board.png new-kit --mode strict. The compiler verifies the source image hash and crop bounds, extracts lossless references, builds calibrated ready assets, records provenance and skipped assets, and publishes the completed kit atomically. Symmetric mode can generate missing opposing orthographic views only for explicitly approved symmetry axes. Structural mode additionally permits a reviewed front-only constant-depth extrusion. These are controlled assumptions, not autonomous recovery of hidden detail. Perspective-only assets without sufficient calibration are skipped.

The game-neutral construction graph (chimster.reference_structure) accepts explicitly described box parts with material IDs and observed/derived/speculative provenance. Approved mirror and repeat rules expand structural components deterministically. It is suitable for provisional building shells, industrial supports, furniture and other modular art. It does not classify raw sketches, automatically discover construction priors, fuse overlapping components, or infer exact unseen geometry. Both the reviewed board build and construction graph have GUI entry points. New synthetic regression fixtures cover batch production, skipped assets, mirror provenance, and approved repetition.

Keep the core geometry, references, material processing and construction rules independent of native game formats. Native Bethesda packaging remains an adapter. Do not create a separate repository, product name or standalone release track at this stage. Continue proving the pipeline with the expansion mods. A standalone prototype is a later decision after repeatable image-to-kit validation, not a promised release date.

The preceding revision 73232e23550face8302db408e600c8965b093bbb reported nine successful standard workflows. New tests and optional dependencies require separate verification.


## Sketch interpretation and curved geometry completion

The new game-neutral reference_curve module accepts PNG/JPEG/BMP/WebP orthographic silhouettes or dark closed line drawings. It fills enclosed contours with a flood fill, measures row intervals, estimates bilateral symmetry using mask intersection/union, and flags multi-span, gapped or sparse open sketches. Automatic mask mode is heuristic: it is not a semantic classifier, perspective solver or handwritten drawing recognition model. It can fill holes enclosed by outlines, so use filled mode where negative space is already encoded in a silhouette. Ambiguous outlines need review.

The curved completion backend samples measured silhouette widths and centers using bounded monotone cubic interpolation. It constructs closed elliptical lofts with independently adjustable ring and angular tessellation, optional paired side profile, explicit height and single-view depth ratio, seam UVs and cap UVs. A single-view candidate requires at least 0.9 bilateral symmetry IoU. A second view must already correspond to the same orthographic height; the implementation does not determine camera orientation or reconcile mismatched crops. The profile method cannot recover an interior, arbitrary concavity, true cross-sections or semantic parts. All ellipse sections and end caps are inferred, even with two supplied views. Topology is audited by exact geometric edge counts.

The desktop button Interpret sketch / complete curved geometry requests explicit approval of the inferred cross-section, saves an independent editable asset, OBJ, extracted masks and provenance manifest, then opens a candidate session. No texture mapping or native export is assumed. Tests cover closed-outline fill, transparent silhouettes, two-view depth, cubic bounds, ambiguous inputs, topology and portable bundle loading. No separate project or standalone product is being created.

The preceding revision c85f30b3961f250e20ecaf1bcc64c1ca614cc4d6 had nine successful reported workflows; this latest sketch pass must be verified separately.
