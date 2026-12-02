# Flagstaff landscape generation

The 8 km city demonstration is not the full expansion. Do not choose final
bounds or compress geographic distances until the world layout is approved.
Include the eastern/northeastern volcanic region associated with Vault 67,
including the Sunset Crater area, Bonito and Kana'a lava flows. Consider SP
Crater only if final northern bounds include it. Preserve mapped lava flow
outlines and cinder cone morphology; do not generate them from elevation alone.

## Public reference sources
- [USGS geologic GIS database DS 961](https://pubs.usgs.gov/publication/ds961):
  source polygons and unit descriptions; preserve original units and record
  explicit local class crosswalk.
- [NPS vegetation inventory for Sunset Crater](https://www.nps.gov/im/vmi-sucr.htm):
  mapped vegetation, field plots, aerial imagery and accuracy assessment.
- [USGS 3DEP and NAIP download](https://www.usgs.gov/tools/download-data-maps-national-map):
  elevation and orthoimagery.
- [USGS land cover and LANDFIRE](https://www.usgs.gov/centers/eros/data-access):
  broader vegetation coverage beyond the monument.
- [NASA natural-color satellite reference](https://science.nasa.gov/earth/earth-observatory/sunset-crater-90413/):
  volcanic field context and visual review.

## Input and output contract
Reproject and align all inputs on a north-up EPSG:32612 grid. Use nearest
neighbor for categorical geology/cover, appropriate continuous resampling
for DEM and RGB. Retain the original downloads, acquisition dates, crosswalk
and SHA-256 checksums. Do not label modern roads/buildings as prewar content.
Do not infer geologic units merely from dark imagery or classify shadows as lava.

Run:
    python -m chimster.flagstaff_landscape dem.tif geology-remapped.tif cover-remapped.tif rgb.tif landscape-output --stride 4

The inputs must be exactly aligned; consult GEO and COVER in the module for
internal class codes. Input preparation and class crosswalk from actual
source datasets remain separate work. Outputs are material classification
PNG/JSON, aligned RGB comparison PNG, candidate species/rock placements in UTM
coordinates and a checksummed manifest. The RGB image is for comparison,
not baked into the landscape as a detail texture.

## Materials and flora
Young basalt: jagged blocky aa, fractured slabs, lava ropes where mapped,
dark vesicular surfaces; almost no plants in mapped barren cores.
Scoria: separate black and red loose cinder materials, angular porous
scatter and sparse colonization where observed. Older weathered basalt:
grayer/browner surfaces, dust accumulation and mapped plant cover.
Other geology: distinct silicic and sedimentary outcrops and alluvial soils.
Forest: ponderosa, pinyon/juniper, aspen and mixed conifer according to source
cover; meadows and shrublands distinct. Current weights are artistic
proposals, not surveyed stem densities. Species require original mesh
variants, rock collision, UVs, diffuse and normal maps, and native LOD.
The classifier does not yet produce native LAND layers, REGN object lists,
texture DDS assets, collision or native placement references.

## Acceptance
Side-by-side comparison with source orthoimagery at the same scale:
flow outlines, cinder cone distribution, vegetation boundaries, open
meadows and rock exposures. Verify no random forest in barren flow cores.
Validate native LAND, LTEX/TXST and placements with actual New Vegas once
export and art assets are implemented. Never substitute another game engine
for retail verification. No paid data or proprietary assets required.
