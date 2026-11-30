"""Read-only legacy scanner routes, distinct from native authoring capability.

Active game layouts are owned by the bundled manifests. Historical scanner-only
exceptions are deliberately isolated: their presence grants no write support.
"""
from types import MappingProxyType
from .profile_registry import MANIFESTS, NAMES

def _scanner_layout(manifest):
    return ("TES3" if manifest["record_adapter"] == "tes3" else "TES4",
            manifest["record_header"])

# Keep existing short names while accepting canonical profile identifiers and
# declared aliases. Deferred formats must opt in explicitly below.
_routes = {name: _scanner_layout(MANIFESTS[key]) for name, key in NAMES.items()
           if MANIFESTS[key]["release_scope"] == "active"}
_routes["openmw"] = _routes["morrowind"]
# These are the historical scanner layouts, not native format certification.
# Remastered's existing 24-byte scanner probe intentionally differs from the
# deferred 20-byte native metadata used by the separate structural parser.
_routes["starfield"] = ("TES4", 24)
_routes["oblivionremastered"] = ("TES4", 24)
SCANNER_PROFILES = MappingProxyType(_routes)

def scanner_layout(game):
    if not isinstance(game, str) or game not in SCANNER_PROFILES:
        raise ValueError("Unknown game profile")
    return SCANNER_PROFILES[game]
