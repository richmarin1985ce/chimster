"""Select bundled native mesh adapters; never infer support from file extension."""
from .nif_profile_specs import SPECS
from ...native_profiles import canonical_profile
from ...profile_registry import MANIFESTS

def nif_spec(game, backend=None):
    # OpenMW shares the existing legacy exporter, not a separate native game.
    if isinstance(game, str) and game.casefold() == "openmw":
        game = "morrowind"
    manifest = MANIFESTS[canonical_profile(game)]
    spec = SPECS.get(manifest["nif_adapter"])
    if (manifest["release_scope"] != "active" or spec is None or
            (backend is not None and spec.backend != backend)):
        raise ValueError("unsupported NIF backend for " + manifest["id"])
    return spec

def modern_targets():
    return {SPECS[m["nif_adapter"]].helper_target for m in MANIFESTS.values()
            if m["release_scope"] == "active" and m["nif_adapter"] in SPECS
            and SPECS[m["nif_adapter"]].backend == "nifly"}

def collision_material_profile(game):
    try:
        return nif_spec(game, "nifly").collision_materials
    except ValueError:
        return None
