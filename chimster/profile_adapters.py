"""Allowlisted structural layout and compiler adapters, not native writer certification."""
from dataclasses import dataclass
from types import MappingProxyType
from .profile_registry import MANIFESTS
from .native_profiles import canonical_profile

@dataclass(frozen=True)
class RecordAdapter:
    subrecord_header: str
    subrecord_header_size: int
    compression_flag: int
    extended_size_marker: bytes | None

_RECORD_ADAPTERS = MappingProxyType({
    "tes3": RecordAdapter("<4sI", 8, 0, None),
    "tes4": RecordAdapter("<4sH", 6, 0x40000, b"XXXX"),
})

def record_adapter(game):
    return _RECORD_ADAPTERS[MANIFESTS[canonical_profile(game)]["record_adapter"]]

def papyrus_target(game):
    profile = MANIFESTS[canonical_profile(game)]
    adapter = profile["papyrus"]
    if adapter is None or profile["release_scope"] != "active":
        raise ValueError("unsupported active Papyrus profile")
    return adapter["target"], adapter["endian"], adapter["game_id"]
