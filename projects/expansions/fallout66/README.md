# Fallout 66 — umbrella expansion scope
Status: creator-directed scope change, 2026-12-05. Target: Fallout: New Vegas (PC fan expansion; no affiliation). Design only; no new playable build, runtime fix or map-size benchmark has been verified.

## Creator-directed requirements
- Fallout 66 supersedes the standalone Flagstaff expansion name/scope. Flagstaff remains a major chapter and production slice; preserve its existing work, IDs, story and approved terrain recipe.
- Start with the Mojave-to-Flagstaff journey, continue along Route 66 toward Chicago, then return west/southwest and open the remaining road into California. Chicago and California are part of the same expansion. The exact additional return-loop alignment is not yet specified; do not invent a required parallel highway.
- Build the largest practical road-oriented world, aiming initially at 3–4 times the prior project scope and potentially substantially beyond Fallout 76's playable map area if runtime engineering permits. The comparison baseline and measurement are not yet locked; track traversable road length, playable exterior area, density, and travel time separately.
- Include as much of the historic road as feasible, its tributary routes and feeder settlements. Terminate non-playable branches at credible geological features or physical road damage instead of arbitrary invisible walls.
- One persistent, player-owned, genuinely drivable Corvega-style car, correctly scaled to the character and road geometry. No fleet or other player-drivable vehicles. Use original new mod assets or authorized installed-game dependencies, never redistribute proprietary assets. This is a real-time driving experience, not merely a fast-travel selection.
- The Courier can operate an ongoing courier business on Route 66. The road, its communities, and the player's car form the main exploration and economic loop.
- Prefer a single contiguous exterior world if a safe large-world runtime solution is proven; otherwise use linked worldspaces with practically uninterrupted player/vehicle continuity where feasible. Do not promise a fix or sacrifice reliability for a single map.

## Continuity
Retain 2281, the pre-final-battle setting, independent merchant slavers, Flagstaff as Legion capital, the mandatory opening quest CR_MQ01 **The Roman Holiday**, approved existing character/quest IDs and other creator-locked Flagstaff requirements unless explicitly revised. The Chicago reconnaissance thread remains optional; no new faction or regional canon is decided here. Preserve the three approved Flagstaff vault numbers and all prior established local design. Flagstaff's regional source remains the approved 1:20 baseline (64 x 64 cells, 74.898 km geographic footprint); its current test fixture and tooling remain intact.

## Geographic production backbone
Plan from the historic highway alignment and public elevation/road data with provenance. Candidate geographic anchors (not locked settlement content):
- Illinois: Chicago, Joliet, Springfield.
- Missouri: St. Louis, Rolla, Springfield, Joplin.
- Kansas: Galena, Baxter Springs.
- Oklahoma: Tulsa, Oklahoma City, western plains.
- Texas: Shamrock, Amarillo, Adrian.
- New Mexico: Tucumcari, Albuquerque, Gallup.
- Arizona: Holbrook, Winslow, Flagstaff, Williams, Seligman, Kingman, Oatman.
- California: Needles, Mojave Desert, Barstow, San Bernardino, Los Angeles/Santa Monica.
Choose a documented pre-1964 historical reference alignment consistent with the existing 1963 cutoff; use real terrain as source, not modern infrastructure or assumed 2281 conditions. Use the narrow playable corridor in sparse regions, expand city and junction terrain, keep road grade, bridges, turning radii and collision consistent. Do not generate a giant rectangular empty landmass merely to inflate area. Natural boundaries vary by region: canyon rims, washes, mesas, ridges, escarpments, rivers, damaged bridges or washed-out roads as appropriate. Do not invent mountains in the Great Plains.

At approximately 2,400 historical route miles, 1:20 uniform compression gives about 193 km of drivable centerline (about 3,300 exterior-cell widths at 58.5 m per cell). This is a reference estimate, not actual authored mileage. At 60 km/h constant game-world speed, end-to-end uninterrupted travel would take about 3.2 hours before stops. Regional compression may change after measured gameplay. Sources: NPS https://npgallery.nps.gov/ROSI/About ; GECK https://geckwiki.com/index.php?title=Exterior_Cells .

## Runtime architecture and QA gates (proposed)
1. Establish a reproducible retail New Vegas baseline: synthetic original test terrain near origin, then progressively distant positive/negative X/Y/diagonal cells. Test character grounding, vehicles, projectiles, dropped items, activation, collision/raycast, navmesh, AI, LOD, cell loading/unloading, streaming velocity, save/reload and teleport/recovery. Record engine/extension versions and coordinates. GECK community bug reference: https://geckwiki.com/index.php?title=Engine_Bugs_%28Fallout_New_Vegas%29 . Exact safe bounds must be measured on New Vegas, not inferred from Skyrim.
2. Investigate native xNVSE-compatible physics/worldspace mitigation, including local-origin rebasing or bounded physics islands, as hypotheses only. Require source-backed instrumentation and reproducible runtime results. Preserve fallback segmented worlds until all relevant failure modes are tested.
3. Build one original vehicle prototype on a small retail test track: input, acceleration/braking/reverse, steering, suspension/grounding, collision, seat alignment, camera, entry/exit, cargo state, parking and save/load. Test steep grades, bumps, cell boundaries and recovery. Do not rely on vanilla wreck meshes as drivable rigs or claim scripting alone is sufficient before testing.
4. Build region graph with stable global route stationing, local worldspace coordinates and bidirectional gateways. Keep one persistent logical vehicle ID, owned inventory, vehicle condition, orientation and quest/contract state. Transition transaction: serialize, load safe adjacent marker, restore exactly once, confirm and recover on failure. Protect against duplication, lost inventory or stranded player. Seam concealment via passes, bends, bridge/tunnel approaches or other believable road features; actual seamlessness is a test gate.
5. Prototype corridor cell/LOD preloading, sparse terrain generation and resource budgets. Benchmark sustained drives at target speed, stutter, memory, streaming correctness, AI and collision. Use meaningful accessible area and road length for comparisons rather than the rectangular bounding box.
6. Extend existing Flagstaff slice with a first road delivery and car acquisition path as a proposed design, respecting opening-capture and escape continuity. No committed acquisition scene or fuel rules yet.

## Courier business (proposed system)
Accept freight/dispatch contracts at towns and depots; carry persistent manifested cargo; drive routes; resolve road incidents, hazards, detours and encounters; deliver and earn caps/reputation; service and upgrade the same car. Support return trips and repeatable deliveries alongside authored quests. Vehicle cargo, security, repair and operating economy are design proposals to test rather than prescribed final mechanics. No mandatory fuel/survival burden or time pressure until approved and balanced.

## Immediate production order
- Preserve Flagstaff and finish its regional terrain pipeline.
- Establish distant-coordinate and driving test fixtures before committing to whole-route scale.
- Build the regional route/corridor index with source provenance, 1963-cutoff data and alternate alignment metadata.
- Verify one car and a two-region crossing, then expand eastward toward Chicago and finally reopen west to California.
- No native records or gameplay implementation are represented by this document; all release claims require independent retail runtime verification.

## Creator-directed story and presentation update (2026-12-05)
Make rebuilding nationwide overland freight and trucking a major main-story arc, not railroads: the Courier forges an alliance of independent roadside communities, establishes shipping hubs, secures supply routes, and helps restore organized truck freight. The Corvega remains the only player-drivable vehicle; freight truck appearances or scripted movements are distinct from player vehicles and remain technical proposals. Use checkpoints as practical regional loading and logistics infrastructure, with the specific faction and political ownership unresolved. Route amenities include motor courts, service stations, diners, roadside attractions, long vistas, warehouses and unusual discoveries (crop circles; possible Zetan/alien encounters, subject to creator confirmation of terminology and lore). San Francisco is a candidate California branch, not part of the historic Route 66 centerline. Keep 2281 and prior regional canon; avoid assigning ownership or final plot outcomes without approval.

Environment target: expansive vistas and recognizable terrain with practical LOD, high-quality original assets modestly above base resolution where justified, and optional enhanced graphics through compatible mods. Base-game visual and stable performance compatibility is a requirement; avoid making graphics overhauls mandatory. Test texture budgets, draw calls, landscape LOD, VRAM/memory, sustained driving, and ordinary retail settings before release. Distinct original title-art direction: weathered Route 66 shield with bullet holes, large 66, and retro travel/diner neon FALLOUT lettering.

## Terrain prototype: geographic source and runtime separation
The new `chimster.fallout66_terrain` pipeline reads the NPS generalized Route 66 corridor GeoJSON and USGS 3DEP DEM inputs. It samples one EPSG:5070 grid, using 1:20 horizontal/vertical scale, 4096 game units per cell, 32 intervals per cell, common source datum -100 m, and 64x64-cell regional envelopes (local -32..31). Sparse 1-cell padding is the preliminary corridor footprint; not final authored level extent. A finer Flagstaff DEM is reprojected into the common grid with a 1.5 km coverage feather. Actual historic alignment dates, source LiDAR coverage, feeder routes and San Francisco are pending. The coarse nationwide raster is an overview, not final road-grade terrain.

The first locally built terrain-only ESM covers 59 worldspaces and 15,481 LAND cells (~53.01 km²); 7.96 MB compressed, no master dependencies or proprietary assets. The corrected build decoded 26,441 neighboring cell edges, including 365 across worldspaces, with 0 height or normal mismatches. This is a structural fixture, not an install-ready playable DLC. No portal, worldspace load, collision or Havok runtime proof is implied. Candidate graph contains 61 distinct inter-region route connections. The initial ESM's FormIDs are prototype-only; reserve a persistent allocation ledger before content is authored against them. The existing Flagstaff local terrain recipe remains intact.

Build (geospatial stack: NumPy, Rasterio with bundled GDAL, pyproj; source extra `terrain`):
```sh
python -m chimster.fallout66_terrain route66.geojson route66-overview.tif output --detail flagstaff-3dep.tif
```
NPS ROSI generalized corridor dataset: https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/ROSI_Generalized_Route_66_Corridor/FeatureServer/0 . USGS 3DEP ImageServer: https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer . Preserve raw downloaded inputs and source hashes for reproducibility.

## Transit checkpoints, underground links and depth target — creator directive (2026-12-05)
Build the whole corridor as a connected, regionally streamed world. Every regional road crossing must have a diegetic transit checkpoint: a freight inspection gate, repair or supply stop, pass, bridge approach, road cut or other credible location. Use actual geological terrain and surveyed features to fence in the playable corridor wherever possible; avoid arbitrary barriers, fictional mountain ranges on flat terrain or abrupt empty cells. In low-relief areas prefer roadworks, damaged infrastructure, waterways only when verified, overgrown land, ruins or established secure facilities. These are worldbuilding elements, not a requirement to stop each vehicle for a scripted inspection every time.

Some transitions also have optional underground routes: original mines, bunkers, caves, drainage and freight service tunnels as locally appropriate. A dungeon may span two regions through an independently loaded interior; provide reciprocal entrance/exit staging, quest-aware alternate routing, clear navigation, safe player/vehicle separation and recovery. Do not require routine freight players to clear a dungeon each crossing. No new vault numbers, ownership/factions or story claims are decided by the geography pass. Dungeons are a major content pillar throughout the corridor, including standalone dungeons away from regional seams.

The creator's new ambition is approximately **18× Fallout: New Vegas in overall content depth and scale**. This is a development target, not an achieved game size, an area multiplier, or a claim that the current terrain fixture includes gameplay. Track separate baselines for authored locations, quests and quest branches, dungeon interiors and encounters, NPCs/dialogue, usable road length, exploration hours and traversable exterior area. Do not inflate counts by repeated empty cells or generic procedural interiors. Existing 53.01 km² sparse LAND footprint is only a foundation; the final scope includes expanded settlements, feeder roads, underground layers and broad visible terrain. Preserve ordinary retail performance and vanilla-compatible content where possible.

### Checkpoint staging pass v0.001
The new `chimster.fallout66_checkpoints` builder uses the exact NPS route geometry and the existing native terrain manifest. It intersects source polylines with actual regional grid boundaries, clusters only very close alternative crossings (250 m source, 12.5 m game), and walks up to 600 m of real source road (30 m game) into each region. Every paired endpoint is bound to a decoded terrain CELL/LAND in the 7.96 MB prototype, including local XY and sampled ground Z. The geometric plan produces:

- 102 distinct checkpoint candidates with 204 reciprocal endpoint markers and 60 exact region pairs.
- One connected component spanning all 59 worldspaces. A diagonal pair from the coarse sampled graph is not a direct crossing in the exact geometry; two alternate paths through neighboring regions exist.
- 4 rugged, 42 rolling and 56 low-relief candidate sites from measured 4 km elevation relief. Terrain classes are not field-verified geology or hydrology.
- 16 checkpoints with an approach less than 10 game-world meters from a region envelope edge; authoring and clearance review required before use.
- 4 rugged first-pass candidates for substantial underground traversal, subject to site survey and original authored layouts. Additional standalone dungeons and optional connectors are a major production priority.

The output contains geographic coordinates, provisional native world/cell/land IDs, reciprocal marker links, candidate surface/underground themes, and clearance warnings. Prototype FormIDs are not a stable production allocation ledger. Runtime door/trigger records, vehicle serialization, collision, navmesh, landing clearance, interior geometry and in-game survival across transitions remain unverified. Implement a two-worldspace checkpoint with one optional dungeon first; load both directions while on foot, then while driving, verify exactly one persistent car and cargo, and test save/reload/recovery. No automatic opening of an arbitrary world boundary or invisible teleport while traveling; only approved transition gates and original interiors.

```sh
python -m chimster.fallout66_checkpoints route66.geojson manifest.json Fallout66Terrain.esm route66-overview.tif checkpoints.json
```
