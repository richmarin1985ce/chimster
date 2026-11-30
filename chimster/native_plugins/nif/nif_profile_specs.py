"""Shared immutable native NIF backend contracts; no geometry or game assets."""
from dataclasses import dataclass
from types import MappingProxyType

@dataclass(frozen=True)
class NifSpec:
    backend: str
    helper_target: str | None
    user_version: int | None
    stream_version: int | None
    collision_materials: str | None = None

SPECS = MappingProxyType({
    "legacy-4002": NifSpec("pyffi-4002", None, None, None),
    "fo3": NifSpec("nifly", "fallout3", 11, 34, "fo3-havok"),
    "fnv": NifSpec("nifly", "newvegas", 11, 34, "fo3-havok"),
    "tes5": NifSpec("nifly", "skyrim", 12, 83),
    "tes5se": NifSpec("nifly", "skyrimse", 12, 100),
    "tes5vr": NifSpec("nifly", "skyrimvr", 12, 100),
    "fo4": NifSpec("nifly", "fallout4", 12, 130),
    "fo4vr": NifSpec("nifly", "fallout4vr", 12, 130),
})
# Registration safety guard, not a claim of general NIF compatibility.
ALLOWED_FAMILIES = MappingProxyType({
    "legacy-4002": "TES3", "fo3": "FO3", "fnv": "FNV",
    "tes5": "TES5", "tes5se": "TES5SE", "tes5vr": "TES5VR",
    "fo4": "FO4", "fo4vr": "FO4VR",
})
