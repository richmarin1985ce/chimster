# Original Legion concept study — Asset Forge

The accompanying concept.jpg is an original generated Roman-salvage design sheet, not extracted or traced retail-game art. The mesh generator is a separate, deliberately low-poly interpretation, using abstract mesh units.

| Asset | Role |
|---|---|
| Aquila Blade | Leaf silhouette, bronze guard, red wrapped grip |
| Roadwarden Maul | Faceted salvage head, muted grip and bronze bands |
| Ash Guard | Layered bronze torso and shoulders, burgundy underlayer, segmented skirt, shin guards |
| Dust Centurion | Asymmetric shoulder armor, charcoal underlayer, crimson sash, shin guards |

From the repository root, generate fresh standalone outputs (choose a new empty output directory):

```bash
python -c "from chimster.asset_legion import build_all; build_all('legion-output', 'projects/expansions/flagstaff/assets/legion-study/concept.jpg')"
```

This writes four editable .casset projects, four GLB models, and matching original prototype diffuse DDS swatches. The two NPCs have 16-joint portable skeletons, mixed elbow/knee skinning, rigid hand attachments, and a two-second sample pose animation. Open either project in Asset Forge and toggle Rest / pose. The static weapon projects can be exported as experimental New Vegas NIF via a trusted bundled or explicitly configured helper, with the texture directory installed alongside the mesh. Native scale and attachment orientation need review in the game. The clothes are combined with an original mannequin for the preview; this is NOT a wearable game NIF or an adapter for retail skeletons.

Concept fidelity is a first-pass blockout: no sculpted faces, hand-painted wear, production UV unwrap, textures beyond color swatches, fingers, facial rig or game collision/animation validation. The concept image can be replaced independently in Asset Forge; importing a reference does not generate geometry automatically.
