"""Native project writer dispatch. Only explicitly implemented bundles are enabled."""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable
from .native_profiles import canonical_profile
from .profile_registry import MANIFESTS

def _fnv_records(spec, output, masters, allocator, *, script_draft=False):
    from .record_project import export
    return export(spec, output, masters, allocator)

def _fnv_quest(spec, output, masters, allocator, *, script_draft=False):
    from .fnv_quest import export
    return export(spec, output, masters, allocator, script_draft=script_draft)

@dataclass(frozen=True)
class ProjectWriter:
    suffix: str
    allocator: str
    operations: MappingProxyType

    def operation(self, kind) -> Callable:
        if not isinstance(kind, str) or kind not in self.operations:
            raise ValueError("unsupported project build kind")
        return self.operations[kind]

_WRITERS = MappingProxyType({
    "fnv-formid-v1": ProjectWriter(".esp", "formid-v1", MappingProxyType({
        "records": _fnv_records, "quest": _fnv_quest,
    })),
})

def project_writer(game):
    profile = MANIFESTS[canonical_profile(game)]
    key = profile["project_writer"]
    if profile["release_scope"] != "active" or key not in _WRITERS:
        raise ValueError("native project writer unavailable for " + profile["id"])
    return _WRITERS[key]
