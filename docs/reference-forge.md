# Reference Forge — image-to-asset authoring

Creator direction: make image-driven Asset Forge production a priority for the six Chimster expansions. Keep reconstruction game-neutral; retain Bethesda/native exporters as adapters. Do not split out a standalone application now. No paid API, external modeler or new dependency is needed for this first pass.

## Implemented first pass
The Asset Forge tab offers "Reference Forge — select images" (guided file selection) and "Import calibrated image job / sheet" (JSON). A batch client may use the same Python API or run:

    python -m chimster.reference_forge job.json output-folder

The result includes editable .casset, OBJ/MTL, per-observed-direction PNG and DDS projected colors, and a manifest with source hashes, calibration, silhouette IoU, occupied voxels and geometry statistics. Original images are unchanged. Output directories must be new. The CPU-only visual hull intersects binary silhouettes, extracts outward surface quads and greedily merges coplanar regions; no native format is written by the reconstruction algorithm. Hidden directions use a neutral material.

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
4. Texture preview, de-lighting, seam blending, bake and texture maps (height-derived normals only when explicitly marked approximate; roughness/metalness authored or inferred with uncertainty).
5. Reuse existing collision, LOD and native export stages, validating supported game profiles independently. Add engine-neutral glTF export only after interface review.
6. Expose staged image jobs through Chimster's existing AI interoperability interface using artifact IDs and approval/rollback, with no mandatory external credentials. ChatGPT-generated artwork can be manually imported now once implementation is validated; direct ChatGPT image generation integration is not implemented.
7. Optional future photographic multiview calibration and learned depth/reconstruction only after license, compute and offline support review. Do not require external paid services or make claims of exact unseen geometry.

Run `python -m unittest discover -s tests -p test_reference_forge.py -v`. Tests added; do not mark passed without execution.
