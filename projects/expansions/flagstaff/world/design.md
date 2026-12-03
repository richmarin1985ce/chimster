# Fallout: Flagstaff — world and level design
Terrain: approved 1:20 regional baseline in `examples/flagstaff/regional-recipe.json`; 74,898.29 m source extent, 64 x 64 native cells, 2049 x 2049 vertices. The 8 km demo remains a regression fixture. Source center 35.37 N, 111.56 W; all geographic layers use the same projected grid. Local terrain warps and exact kit footprints remain pending.
Source geometry, authored placement, native records and retail verification are distinct. No fabricated geography or proprietary assets.

## Initial slice
pit, labor, store, service, repair. Design links are not verified doors.

## Location inventory
- **Slave pit entrance** (pit) — slice; interior. Native: unbuilt.
- **Labor yard** (labor) — slice; exterior. Native: unbuilt.
- **Guarded supply store** (store) — slice; interior. Native: unbuilt.
- **Service escape corridor** (service) — slice; interior. Native: unbuilt.
- **Roadside repair shop** (repair) — slice; hub. Native: unbuilt.
- **Flagstaff caravan market** (market) — city; hub. Native: unbuilt.
- **Charter records office** (ledger) — city; interior. Native: unbuilt.
- **Legion provisioning depot** (depot) — city; hub. Native: unbuilt.
- **Rusk bighorner ranch** (ranch) — rural; hub. Native: unbuilt.
- **Stockyard** (stockyard) — rural; exterior. Native: unbuilt.
- **Feed mill** (mill) — rural; interior. Native: unbuilt.
- **Community well** (well) — rural; exterior. Native: unbuilt.
- **Roadside station** (station) — highway; interior. Native: unbuilt.
- **Old highway culvert** (culvert) — highway; interior. Native: unbuilt.
- **Motor court** (motel) — highway; interior. Native: unbuilt.
- **Road heritage room** (museum) — highway; interior. Native: unbuilt.
- **Survey camp** (surveycamp) — east; exterior. Native: unbuilt.
- **Abandoned relay station** (relay) — east; interior. Native: unbuilt.
- **Eastbound ridge** (ridge) — east; exterior. Native: unbuilt.
- **Cinder quarry** (quarry) — rural; exterior. Native: unbuilt.
- **Civilian clinic** (clinic) — city; interior. Native: unbuilt.
- **Hidden family refuge** (refuge) — rural; hub. Native: unbuilt.
- **Supply hearing hall** (court) — city; interior. Native: unbuilt.
- **Highway crossroads** (crossroads) — highway; exterior. Native: unbuilt.
- **Mojave return point** (return) — highway; transition. Native: unbuilt.
- **Intake inspection office** (int_01) — slice; interior / building; parent pit; Confiscation records and alternate exit. Native: unbuilt.
- **Workers' quarters** (int_02) — slice; interior / building; parent labor; Captive testimony and personal effects. Native: unbuilt.
- **Caravan inn** (int_03) — city; interior / building; parent market; Rumors and trade contacts. Native: unbuilt.
- **Cloth and leather shop** (int_04) — city; interior / building; parent market; Civilian clothing and repair. Native: unbuilt.
- **Charter treasury** (int_05) — city; interior / building; parent market; Disputed accounts. Native: unbuilt.
- **Supply guard barracks** (int_06) — city; interior / building; parent depot; Provisioning orders. Native: unbuilt.
- **Rusk farmhouse** (int_07) — rural; interior / building; parent ranch; Family history. Native: unbuilt.
- **Bighorner shelter** (int_08) — rural; interior / building; parent ranch; Animal care and feed. Native: unbuilt.
- **Fallow garage** (int_09) — slice; interior / building; parent repair; Workbenches and memorabilia. Native: unbuilt.
- **Hidden safehouse** (int_10) — rural; interior / building; parent refuge; Family reunification. Native: unbuilt.
- **Abandoned cinder mine** (int_11) — rural; interior / dungeon; parent quarry; Unstable levels and salvage. Native: unbuilt.
- **East ridge listening bunker** (int_12) — east; interior / dungeon; parent ridge; Optional intelligence clues. Native: unbuilt.
- **Highway drainage labyrinth** (int_13) — highway; interior / dungeon; parent culvert; Flooded bypass. Native: unbuilt.
- **Motor court cellar** (int_14) — highway; interior / dungeon; parent motel; Locked stores and guest records. Native: unbuilt.
- **Sealed logistics vault** (int_15) — city; interior / dungeon; parent depot; Competing cargo claims. Native: unbuilt.
- **Collapsed overpass chambers** (int_16) — highway; interior / dungeon; parent crossroads; Vertical scavenging routes. Native: unbuilt.
- **Old pumping works** (int_17) — rural; interior / dungeon; parent well; Water routing puzzle. Native: unbuilt.
- **Service tunnel network** (int_18) — highway; interior / dungeon; parent station; Hidden route and caches. Native: unbuilt.
- **Cold storage plant** (int_19) — rural; interior / dungeon; parent stockyard; Power puzzle and supply evidence. Native: unbuilt.
- **Surveyor's field shelter** (int_20) — east; interior / building; parent surveycamp; Field notes. Native: unbuilt.
- **Clinic annex** (int_21) — city; interior / building; parent clinic; Patient stories. Native: unbuilt.
- **Civilian cookhouse** (int_22) — city; interior / building; parent market; Food prices and encounters. Native: unbuilt.
- **Ranch bunkhouse** (int_23) — rural; interior / building; parent ranch; Worker conversations. Native: unbuilt.
- **Hearing archive** (int_24) — city; interior / building; parent court; Past judgments. Native: unbuilt.
- **Road history annex** (int_25) — highway; interior / building; parent museum; Motoring collectibles. Native: unbuilt.

## Level-design contract
Each destination needs entry/exit, adjacency, room graph, encounter or social purpose, distinct discovery, lighting, loot, collision, native pathgrid/navmesh and accessibility. Each dungeon needs a route variation or puzzle, optional reward and safe return. Parent associations are not runtime links. Native dimensions and performance require target-game testing.
