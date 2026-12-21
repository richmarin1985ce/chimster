"""Bounded native static mesh staging using Chimster's existing NIF backends."""
import importlib.util
import json
import re
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path

from .asset_forge import Session
from .profile_nif import nif_spec
from .scene import load_obj


def available(game):
    """Never discover executables in PATH, project data or model-supplied settings."""
    try:
        spec = nif_spec(game)
        if spec.backend == "pyffi-4002":
            return importlib.util.find_spec("pyffi") is not None
        from .modern_nif import bundled_helper
        bundled_helper()
        return True
    except (ValueError, OSError, ImportError):
        return False


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate NIF settings field")
        result[key] = value
    return result


def load_settings(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64*1024:
        raise ValueError("invalid native NIF settings file")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)


def stage(source, target, game, settings=None):
    """Only Chimster-style v/vt triangulated OBJ, not a lossless arbitrary OBJ importer."""
    spec = nif_spec(game)
    source, target = Path(source), Path(target)
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 8*1024*1024:
        raise ValueError("invalid or oversized native OBJ source")
    if target.suffix.lower() != ".nif" or target.exists() or target.is_symlink():
        raise ValueError("new NIF staging output required")
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if (parts[0] == "v" and len(parts) == 4
                    or parts[0] == "vt" and len(parts) == 3
                    or parts[0] in ("g", "usemtl") and len(parts) == 2
                    or parts[0] == "f" and len(parts) == 4
                    and all(re.fullmatch(r"[1-9][0-9]*/[1-9][0-9]*", p) for p in parts[1:])):
                continue
            raise ValueError("native staging requires Chimster-style triangulated OBJ with UVs; unsupported attributes")
    session = Session(load_obj(source))
    if settings is None:
        settings = {}
    if not isinstance(settings, dict) or set(settings) - {"scale", "box_collision", "materials"}:
        raise ValueError("invalid native NIF settings")
    scale = settings.get("scale", 1)
    box = settings.get("box_collision", False)
    materials = settings.get("materials", {})
    if type(scale) not in (int, float) or not .000001 <= scale <= 100000:
        raise ValueError("invalid native NIF scale")
    if any(abs(v * scale) > 1e9 for vertex in session.mesh.vertices for v in vertex):
        raise ValueError("scaled geometry exceeds bounds")
    if type(box) is not bool or (box and spec.collision_materials != "fo3-havok"):
        raise ValueError("box collision unavailable for target profile")
    if box and any((hi - lo) * scale < .001 for lo, hi in session.report()["bounds"]):
        raise ValueError("box collision requires nondegenerate 3D bounds")
    if not isinstance(materials, dict) or set(materials) - set(session.groups()):
        raise ValueError("unknown native material group")
    if len(session.groups()) > 256:
        raise ValueError("native shape count limit")
    for group in session.groups():
        binding = materials.get(group, {})
        if not isinstance(binding, dict) or set(binding) - {"diffuse", "normal", "cutout"}:
            raise ValueError("invalid native material settings")
        diffuse, normal = binding.get("diffuse", ""), binding.get("normal", "")
        cutout = binding.get("cutout", group.endswith("__cutout"))
        if not isinstance(diffuse, str) or not isinstance(normal, str) or type(cutout) is not bool:
            raise ValueError("invalid native material values")
        if (cutout or normal) and not diffuse:
            raise ValueError("alpha or normal map requires an explicit diffuse texture reference")
        if spec.backend == "pyffi-4002" and (normal or cutout != group.endswith("__cutout")):
            raise ValueError("legacy profile cannot represent these material settings")
        session.bind(group, diffuse, normal, cutout)
    # No helper path exposed: modern export uses the checksum-verified bundled helper.
    with TemporaryDirectory(prefix="chimster-nif-stage-", dir=target.parent) as tmp:
        candidate = Path(tmp)/"candidate.nif"
        report = session.export_nif(candidate, game, scale, box_collision=box)
        report.pop("path", None)
        report.pop("output", None)
        if report.get("triangles") != len(session.mesh.faces):
            raise ValueError("native export triangle count mismatch")
        if (candidate.is_symlink() or not candidate.is_file() or
                not 1 <= candidate.stat().st_size <= 16*1024*1024):
            raise ValueError("invalid or oversized native output")
        created = False
        try:
            with target.open("xb") as dest:
                created = True
                with candidate.open("rb") as stream:
                    shutil.copyfileobj(stream, dest)
        except Exception:
            if created:
                target.unlink(missing_ok=True)
            raise
    return {"game": game, "backend": spec.backend, "scale": scale, "native_export": True,
            "box_collision_requested": box, "bindings": session.materials,
            "texture_references_verified": False, "retail_verified": False,
            "scope": "Static geometry candidate; normals regenerated, game-relative DDS references only; not retail-tested",
            "report": report}
