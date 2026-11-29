# Reference Forge — image-to-asset authoring

Creator direction: make image-driven Asset Forge production a priority for the six Chimster expansions. Keep reconstruction game-neutral; retain Bethesda/native exporters as adapters. Do not split out a standalone application now. No paid API, external modeler or new dependency is needed for this first pass.

## Implemented first pass
The Asset Forge tab offers "Reference Forge — select images" (guided file selection) and "Import calibrated image job / sheet" (JSON). A batch client may use the same Python API or run:

    python -m chimster.reference_forge job.json output-folder

The result includes editable .casset, OBJ/MTL, per-direction PNG and DDS projected colors and material maps, and a manifest with source hashes, calibration, silhouette IoU, occupied voxels and geometry statistics. Original images are unchanged. Output directories must be new. The CPU-only visual hull intersects binary silhouettes, extracts outward surface quads and greedily merges coplanar regions; no native format is written by the reconstruction algorithm. Hidden directions use a neutral material.

## Reference art contract
Generate consistent straight-on orthographic views, no perspective, drop shadows, labels, grids or other objects inside each crop. Use transparent foreground masks or a flat uniform background that differs from all parts of the object. Preserve the same world frame and scale, including padding: front looks from -Y; right from +X; top from +Z; rear and left mirror the horizontal axis. Include dimensions of the complete frame, not only the visible object. Each view may be a separate file or an explicit crop of one sheet; no automatic sheet splitting or alignment is claimed.

Example job (actual input files must be provided):
```json
{
  "schema": "chimster.reference.v1",
  "asset": "coastal_crate",
  "dimensions": [1.2, 0.8, 1.0],
  "resolution": 32,
  "texture_size": 512,
  "views": {
    "front": {"file": "sheet.png", "crop": [0, 0, 512, 512], "background": "alpha"},
    "right": {"file": "sheet.png", "crop": [512, 0, 1024, 512], "background": "alpha"},
    "top": {"file": "sheet.png", "crop": [1024, 0, 1536, 512], "background": "alpha"}
  }
}
```

For a front-only design the explicit depth is extruded; no single-image hidden geometry is inferred. For multi-view reconstruction require front, right, top and optionally back, left, bottom. RGB photographs with real backgrounds, perspective, or shadows require segmentation and calibration first. Generated references can disagree; review IoU and visually inspect alignment. Texture projection uses photographed or illustrated RGB (including existing lighting); it is not physically calibrated albedo. DDS files are initial uncompressed portable candidates, not verified target-native material packages. The existing shaded Asset Forge viewport does not yet display these projected textures directly; OBJ/MTL is available for neutral interchange. The image-derived meshes have duplicated vertices at per-face UV seams and voxel stair steps; do not claim manifold topology, final UVs or native collision. Source art must be original or authorized.

## Next production gates
1. Actual synthetic tests and Windows packaged UI exercise, then generated-art benchmark with known geometry. Track dimensions, silhouette agreement, triangle budget, texture coverage and visual comparison.
2. In-app reference sheet slicing, background masks, view registration and live previews; reference and calibration edits.
3. Smooth surface/feature-aware reconstruction, retopology and seam-aware UVs; modular sockets, dimensions and editable segmentation.
4. Texture preview, de-lighting, seam blending, improved bake and validated material adapters. Initial normal, roughness and metallic outputs implemented; target-specific packing and shader review pending.
5. Reuse existing collision, LOD and native export stages, validating supported game profiles independently. Add engine-neutral glTF export only after interface review.
6. Expose staged image jobs through Chimster's existing AI interoperability interface using artifact IDs and approval/rollback, with no mandatory external credentials. ChatGPT-generated artwork can be manually imported now once implementation is validated; direct ChatGPT image generation integration is not implemented.
7. Optional future photographic multiview calibration and learned depth/reconstruction only after license, compute and offline support review. Do not require external paid services or make claims of exact unseen geometry.

Run `python -m unittest discover -s tests -p test_reference_forge.py -v`. Tests added; do not mark passed without execution.

## Modular sheets and materials (second production pass)

Use one equal-cell grid per orthographic direction, with exactly the same module order and calibrated framing in each cell. The batch importer crops cells deterministically; it does not identify unlabeled objects or automatically align inconsistent perspectives. Keep sheet cells free of labels and shadows. Empty unused cells are allowed. Individual dimensions describe each cell's full frame, including padding.

Example batch job:
```json
{
  "schema": "chimster.reference-kit.v1",
  "grid": [2, 1],
  "sheets": {
    "front": {"file": "front.png"},
    "right": {"file": "right.png"},
    "top": {"file": "top.png"}
  },
  "assets": [
    {"asset": "wall_panel", "dimensions": [2.4, 0.4, 3.0]},
    {"asset": "door_frame", "dimensions": [1.4, 0.4, 3.0], "materials": {"roughness": 0.6}}
  ],
  "resolution": 32,
  "texture_size": 256,
  "materials": {"relief_strength": 2, "roughness": 0.8, "metallic": 0}
}
```

Run `python -m chimster.reference_kit kit.json new-kit-folder` or use Batch modular sheets in Asset Forge. Up to 24 modules; each gets an editable project, portable OBJ/MTL, textures and its own manifest. The batch fails without publishing the final folder if an input fails validation before publishing. A filesystem error during final publication can leave partial output; do not treat it as complete without checking the manifest. Output is not installed into game data automatically.

Normal maps are flat by default. Optional relief_strength (0–16) derives a smoothed luminance gradient, restricted to the interior of the foreground mask to avoid false silhouette edges. It is an artistic approximation, not recovered surface relief. Roughness and metallic values (0–1) are user-authored constants, configurable per module. DDS normal paths are bound to the editable project; roughness and metallic are portable sidecars, not native Bethesda packed maps. Check target-specific conventions and color space. The neutral OBJ/MTL still references source-color PNGs only.

### Infrastructure policy
Use free standard hosted runners for public, nonconfidential synthetic tests; the existing Foundation workflow already uses ubuntu-latest. Isolate experimental dependencies on separate branches. Never upload private code, confidential images, proprietary game data or credentials to public branches, workflows or logs. Use suitable local execution or the authorized GitHub connector when direct Git/runner access fails. Keep core and showcase changes independently reviewable; do not merge on unverified tests. No additional dependency is introduced in this pass.

## Surface reconstruction modes

The default block mode preserves sharp grid-aligned architectural shapes and merges adjacent coplanar voxel faces. Set "surface": "interpolated" on a single job, kit default or individual kit module (or select the rounded option in the guided desktop workflow). This experimental marching-tetrahedra extraction interpolates the boundary between occupied and empty cell centres, yielding diagonal faces and fewer stair-step corners. It uses consistent tetrahedral subdivision, outward winding, shared positions within material/UV seams, and a strict 60,000 vertex/triangle cap. It does not guarantee a manifold result for arbitrary noisy inputs, does not recover concealed geometry, and does not implement automatic retopology or smooth shading. Silhouette IoU in the manifest measures the pre-interpolation occupancy, not the final projected mesh. Review both modes before choosing. Synthetic closed-surface, winding and reproducibility tests have been added. Follow the [project infrastructure policy](infrastructure-policy.md).

## Registration and geometry audit

Set "alignment": "translate" for optional bounded translation registration, on a single job, kit or individual module; the desktop guided import offers the same option. Shared world-axis bounding-box centres are aligned to their median using consistent view directions. The same integer-pixel transform is applied to color and mask before reconstruction and texture projection. It rejects clipped silhouettes, large translation and inconsistent normalized extents. It does not rotate, rescale, infer camera perspective, or solve arbitrary correspondence; calibrated framing and consistent art remain essential. Default is unchanged ("none"). The manifest records shifts and before/after bounds.

All built assets now report an exact-position geometry audit, including geometric duplicate/degenerate triangles, boundary/nonmanifold edge counts, and vertex-connected components. Separate UV and material vertices are not welded. Greedy block meshes may have T-junctions, so boundary counts are diagnostic, not certification. No topology is silently rewritten. Automatic retopology remains pending. Tests cover translation, corresponding RGB/mask, input preservation, scale mismatch rejection and audit behavior across seams.

Repository access is connector-first under infrastructure-policy.md; do not attempt direct Git DNS resolution or workarounds unless explicitly directed. Standard public runners and suitable local execution remain available options for testing.

## Feature-aware reduction

An optional reduction object (for example {"ratio":0.5,"error_fraction":0.02}) can be set on individual reference jobs, entire kits or per module, or selected in the guided desktop import. The ratio is a target fraction of original triangles; error_fraction is a maximum accumulated original-vertex displacement bound relative to the mesh bounding-box diagonal. Reduction operates on the existing indexed triangles and only collapses short interior edges that pass a local link-condition, triangle-area and normal-rotation test. UV/material seams, open boundaries, and sharp edges are pinned. Independent nonoverlapping local neighborhoods are processed in bounded rounds. A before/after exact-position audit rejects increases in defects or changes in connectivity or material groups. The manifest reports original and resulting triangle counts, actual target, collapse count, displacement bound, and why reduction stopped. The target is not guaranteed; protecting geometry takes priority. The displacement metric is not a surface Hausdorff measurement or proof of collision correctness. This is conservative triangle simplification, not quad retopology, seam blending or general mesh repair. No new library or runtime is required. Regression fixtures cover dense planar patches, hard-edge no-op, material seams, error limits and deterministic results. Use connector-first access; no DNS retries or workarounds.

## Seam harmonization and modular attachment candidates

Optional "seams": {"radius":3,"strength":0.75} enables bounded foreground-only texture harmonization before normal and material map generation. It matches exact shared geometric edges between observed view materials, samples corresponding UVs, and blends nearby foreground colors toward a shared average. The manifest records paired samples and mean RGB difference before/after; changes are discarded if that metric worsens. Hidden directions are not painted, source images are not modified, and T-junctions, lighting differences and ambiguous many-to-one projections remain review items. A sampling budget prevents runaway processing. This is not a full texture atlas, inverse lighting solution or multi-camera texture baker.

Optional "sockets": {"min_coverage":0.2} proposes axis-aligned planar attachment candidates where mesh triangles support the bounding plane. The manifest stores candidate position, normal, tangent axes, face spans, projected coverage and review flags. A face center is used only when supported, otherwise a supported triangle centroid is proposed. The neutral translation helper aligns opposing sockets with compatible spans; it does not rotate modules, validate physical clearance or modify world records. These are manifest candidates, not persistent native attachment nodes. Single jobs, kits and individual modules support both options; guided desktop import exposes defaults. Synthetic regression tests exercise seam discrepancy reduction, protected background pixels, reproducibility, six box sockets and rejection of incompatible mating faces. Use only authorized connector access and standard public synthetic-test runners; keep proprietary data private.

## Socket-linked module assembly

Asset Forge's Assemble reference modules button, or python -m chimster.reference_assembly job.json output-directory, consumes an explicit ordered assembly job. Each root has a position; attached instances name a previously placed module and its socket, plus their own mating socket. Optional yaw is 0/90/180/270 degrees, and local asset sockets are recalculated from the current .casset geometry. Opposing normals and face spans must match; reused sockets and positive-volume AABB overlaps are rejected. This intentionally conservative broad-phase screen can reject valid interlocking or concave objects; it is not triangle collision detection. No asset geometry is changed.

Example:
```json
{"schema":"chimster.reference-assembly.v1","assets":{"wall":"kit/wall/wall.casset"},"instances":[{"id":"wall_a","asset":"wall","position":[0,0,0]},{"id":"wall_b","asset":"wall","attach":{"to":"wall_a","target_socket":"x_max","socket":"x_min"}}]}
```

The output assembly.json is the existing portable scene schema for geometry/instance preview and editing. It does not persist material bindings or render textured assets. The manifest records exact candidate transforms, links and bounds. An optional fnv object with models mapping asset IDs to native model paths, metres_per_model_unit, origin_m and game_units_per_model_unit creates fnv-content.json compatible with the experimental FNV world writer. The caller must separately export NIFs with matching scale and supply calibrated terrain, native units, and review before creating a plugin. No native model is generated, no worldspace record is edited, and no retail validation is claimed. Other game profiles still need explicit native adapters. Synthetic tests cover rotated mating, duplicate attachment and overlap rejection, scene roundtrip, and native static bounds. All repository work remains connector-first and uses existing infrastructure.


## Release pipeline extension

- **Topology:** Optional conform:true (single job or kit/module) splits exact grid-aligned T-junctions before polygon reduction, interpolating UVs and preserving group assignments. The before/after topology audit rejects regressions. This is not arbitrary remeshing, smooth quad flow or a guarantee of watertightness.
- **Perspective:** Use the desktop Import RGB-D job or python -m chimster.reference_depth job.json output. Schema chimster.reference-depth.v1 contains asset, rgb, depth and camera (fx, fy, cx, cy in pixels; depth_scale, stride and max_jump). RGB and integer/float depth PNG/TIFF frames must share registration and dimensions. Depth is optical-axis distance, not ray length. Output is an editable open visible surface with a projected texture. Depth discontinuities are rejected. Single-photograph depth estimation, camera pose recovery and multi-view fusion are not implemented.
- **Native:** Package reference NIF or python -m chimster.reference_native asset.casset new-output game --scale 1 invokes the existing exporter, collects only its bound local textures and hashes the resulting files. The modern backend accepts Fallout 3, New Vegas, Skyrim and Fallout 4 variants in GAMES; Morrowind/OpenMW uses legacy geometry with explicit --legacy-diffuse-only if normal bindings exist. Classic Oblivion is rejected rather than using another format. Native collision is not generated by this package step; authored collision, target shader settings, LOD, and runtime validation remain release gates. Native placement remains FNV-only in the assembly adapter; other target-specific worldspace writers must be verified independently. 
- **AI:** The existing project-scoped MCP production_preview and production_start support reference-reconstruct. The input is a stored JSON reference job artifact, with views mapping each view name to an artifact_id for a registered texture artifact instead of file. Crop/background settings remain local job controls. The operation stages a bounded ZIP package through the existing approval and atomic publication flow. It does not call an image-generation service or grant unrestricted file access; artwork is imported separately. No automatic install or native write. Live ChatGPT client connection still requires end-to-end validation.
- **Showcase:** python -m chimster.reference_showcase examples/expansions/architecture-kits.json new-briefs-folder derives 24 proposed kit briefs (96 initial modules) for six expansions. Each brief supplies six-view sheet instructions and a matching batch job. Dimensions and module selections are provisional design defaults, not locked new canon. The outdoor trial ring receives low-profile components rather than zero-height geometry. These are authoring inputs, not generated art, tested meshes, playable mods or release packages.

Keep the two independent draft PRs isolated until regression results are verified. Use the existing standard public runners for synthetic tests and the connector for repository access, with no proprietary data in fixtures or logs. Coordinate release only after actual art, mesh, material, collision, native plugin and in-game playability gates are met independently for every target.


## First expansion mod production integration fixture: Flagstaff motor court

Run python -m chimster.reference_motor_court new-output-folder (portable, self-reader-checked FNV ESP fixture), or pass --helper /trusted/local/chimster-nifbridge to additionally invoke the real modern NIF backend. The existing public Ubuntu modern-NIF workflow builds the pinned native helper, runs the reference fixture and publishes its original synthetic outputs. It uses no retail game data, paid runner or direct Git access from the assistant. The fixture generates six calibrated transparent 2x2 sheets with a wall, door frame, floor and trim, conforms grid topology, registers views, harmonizes seams, extracts sockets, assembles two snapped wall instances and three separate modules, and builds a small new FNV world fixture. The tests check the doorway opening, silhouette coverage, audit results, placement and native record counts. The same wall is also scheduled for FO3, Skyrim SE and FO4 native NIF packaging when the helper is supplied. That is cross-profile mesh/material packaging, not cross-game plugin placement. No native collisions or actual playable motor court are provided.

The existing approval-scoped AI production interface also supports reference-depth, which accepts rgb_artifact_id and depth_artifact_id instead of local image paths in a stored chimster.reference-depth.v1 job. It stages a ZIP candidate using the same project revision and publication gates. It requires calibrated measured or externally supplied depth, not an inferred depth estimate or a general photo-to-solid solution.

Use the term expansion mods in release planning. The fixture dimensions, colors and layout are proposed test defaults, not final artistic decisions. Final motor court concept art, physical collision, runtime validation and the other target-specific worldspace adapters remain independent gates.
