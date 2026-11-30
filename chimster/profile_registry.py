"""Versioned, data-only bundled game profiles. No arbitrary code execution."""
from importlib.resources import files
import json
import re
from types import MappingProxyType
from .nif_profile_specs import ALLOWED_FAMILIES

CAPABILITY_KEYS = frozenset((
    "structural_read", "dependency_audit", "runtime_identity",
    "partial_reference_catalog", "typed_reference_schema",
    "native_creation_templates", "native_formid_allocation", "archive_read",
    "archive_packaging", "archive_pair_packaging", "archive_cubemap_packaging",
    "archive_precedence_preview", "external_archive_comparison", "retail_verified",
))
FIELDS = frozenset(("api_version", "id", "family", "record_header", "group_header",
    "light_runtime", "schema_revision", "experimental", "aliases",
    "release_scope", "capabilities", "record_adapter", "papyrus", "project_writer", "nif_adapter"))

def _identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) is not None

def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate profile manifest key: " + key)
        result[key] = value
    return result

def build_registry(manifests):
    profiles, names = {}, {}
    for manifest in manifests:
        if not isinstance(manifest, dict) or set(manifest) != FIELDS:
            raise ValueError("invalid game profile manifest fields")
        m = dict(manifest)
        if type(m["api_version"]) is not int or m["api_version"] != 1:
            raise ValueError("unsupported profile API version")
        if not _identifier(m["id"]) or not isinstance(m["family"], str) or not m["family"]:
            raise ValueError("invalid profile identity")
        if type(m["record_header"]) is not int or m["record_header"] not in (16, 20, 24):
            raise ValueError("unsupported record header")
        if m["group_header"] is not None and (type(m["group_header"]) is not int or m["group_header"] not in (20, 24)):
            raise ValueError("unsupported group header")
        if (m["record_header"] == 16) != (m["group_header"] is None):
            raise ValueError("incompatible record/group headers")
        if m["group_header"] is not None and m["group_header"] != m["record_header"]:
            raise ValueError("incompatible record/group headers")
        if m["schema_revision"] not in (None, "fnv-generated-v1"):
            raise ValueError("unknown schema revision")
        if m["schema_revision"] is not None and m["family"] != "FNV":
            raise ValueError("schema family mismatch")
        if type(m["light_runtime"]) is not bool or type(m["experimental"]) is not bool:
            raise ValueError("invalid profile flags")
        if m["release_scope"] not in ("active", "deferred"):
            raise ValueError("invalid release scope")
        expected_adapter = "tes3" if m["record_header"] == 16 else "tes4"
        if m["record_adapter"] != expected_adapter:
            raise ValueError("incompatible record adapter")
        papyrus = m["papyrus"]
        if papyrus is not None:
            if not isinstance(papyrus, dict) or set(papyrus) != {"target", "endian", "game_id"}:
                raise ValueError("invalid Papyrus adapter")
            if m["release_scope"] != "active" or type(papyrus["game_id"]) is not int:
                raise ValueError("unsupported Papyrus adapter")
            expected = (("skyrim", ">", 1) if m["family"] in ("TES5", "TES5SE", "TES5VR")
                        else ("fallout4", "<", 2) if m["family"] in ("FO4", "FO4VR") else None)
            if (papyrus["target"], papyrus["endian"], papyrus["game_id"]) != expected:
                raise ValueError("incompatible Papyrus adapter")
            m["papyrus"] = MappingProxyType(dict(papyrus))
        caps = m["capabilities"]
        if not isinstance(caps, dict) or set(caps) != CAPABILITY_KEYS or any(type(v) is not bool for v in caps.values()):
            raise ValueError("invalid profile capability declarations")
        nif = m["nif_adapter"]
        if nif is not None and (not isinstance(nif, str) or
                ALLOWED_FAMILIES.get(nif) != m["family"] or
                m["release_scope"] != "active"):
            raise ValueError("incompatible NIF adapter")
        writer = m["project_writer"]
        if writer is not None and (writer != "fnv-formid-v1" or
                m["family"] != "FNV" or m["release_scope"] != "active" or
                not caps["native_formid_allocation"] or
                not caps["typed_reference_schema"]):
            raise ValueError("incompatible native project writer")
        if caps["retail_verified"] or (m["release_scope"] == "deferred" and any(caps.values())):
            raise ValueError("unsupported capability claim")
        if caps["runtime_identity"] and (m["experimental"] or m["record_header"] == 16):
            raise ValueError("unsupported runtime identity capability")
        if caps["typed_reference_schema"] != (m["release_scope"] == "active" and m["schema_revision"] == "fnv-generated-v1"):
            raise ValueError("incompatible schema capability")
        if not isinstance(m["aliases"], list) or any(not _identifier(a) for a in m["aliases"]):
            raise ValueError("invalid profile aliases")
        for alias in (m["id"], *m["aliases"]):
            if alias in names:
                raise ValueError("duplicate profile identity or alias: " + alias)
            names[alias] = m["id"]
        m["aliases"] = tuple(m["aliases"])
        m["capabilities"] = MappingProxyType(dict(caps))
        profiles[m["id"]] = MappingProxyType(m)
    if not profiles:
        raise ValueError("no bundled game profiles")
    return MappingProxyType(profiles), MappingProxyType(names)

def load_bundled_profiles():
    root = files("chimster").joinpath("game_profiles")
    manifests = sorted((item for item in root.iterdir() if item.name.endswith(".json") and item.is_file()), key=lambda item: item.name)
    return build_registry(json.loads(item.read_text(encoding="utf-8"), object_pairs_hook=_unique_object) for item in manifests)

MANIFESTS, NAMES = load_bundled_profiles()
