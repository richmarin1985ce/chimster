"""Install and locate the pinned Calipy model outside immutable app versions."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from .model_payload import (BLOCK, DEFAULT, MANIFEST, LICENSE, NAME, PART,
                            _identity, assemble)


def default_path(*, frozen=None, executable=None, source_dir=None):
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if frozen:
        # PyInstaller onefile extracts __file__ into a temporary directory. The
        # executable path is stable. Versioned installs share one weight copy.
        folder = Path(executable or sys.executable).resolve().parent
        if folder.parent.name == "versions" and (folder / "chimster-app-release.json").is_file():
            folder = folder.parent.parent
    else:
        folder = Path(source_dir) if source_dir is not None else Path(__file__).parent
    return folder / "models" / NAME


def present(path, *, spec=DEFAULT):
    """Cheap, non-authoritative presence check for UI/status displays."""
    path = Path(path)
    try:
        return (not path.parent.is_symlink() and not path.is_symlink()
                and path.is_file() and path.stat().st_size == spec.size)
    except OSError:
        return False


def verify(path, *, spec=DEFAULT, part_size=PART):
    """Verify the installed weight and retained media identity before use."""
    path = Path(path)
    if path.name != NAME or not present(path, spec=spec):
        raise ValueError("Pinned Calipy model is missing or has an incorrect size")
    manifest, notice = path.parent / MANIFEST, path.parent / LICENSE
    if (manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 65536
            or notice.is_symlink() or not notice.is_file() or not 1 <= notice.stat().st_size <= 1048576):
        raise ValueError("Missing or invalid model manifest/license")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    identity = _identity(spec, part_size)
    if not isinstance(data, dict) or any(data.get(k) != v for k, v in identity.items()):
        raise ValueError("Installed model identity mismatch")
    if hashlib.sha256(notice.read_bytes()).hexdigest() != data.get("notice_sha256"):
        raise ValueError("Model license integrity failure")
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as stream:
        if stream.read(4) != b"GGUF":
            raise ValueError("Not a GGUF model")
        stream.seek(0)
        for block in iter(lambda: stream.read(BLOCK), b""):
            n += len(block)
            if n > spec.size:
                raise ValueError("Model size changed")
            h.update(block)
    if n != spec.size or h.hexdigest() != spec.sha256:
        raise ValueError("Installed model digest mismatch")
    return {"model": identity["model"], "revision": identity["revision"], "path": str(path),
            "size": n, "sha256": h.hexdigest(), "verified": True}


def install(root, payload, *, spec=DEFAULT, part_size=PART):
    """Called under the application installation lock; never overwrite weights."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Existing application installation root required")
    directory = root / "models"
    path = directory / NAME
    if directory.exists() or directory.is_symlink():
        return {**verify(path, spec=spec, part_size=part_size), "reused": True}
    if shutil.disk_usage(root).free < spec.size:
        raise OSError("Insufficient free space for the assembled model")
    path = assemble(payload, directory, spec=spec, part_size=part_size)
    # assemble verifies every part and the aggregate digest; no second large
    # hash is needed here. A later inference or explicit verify hashes again.
    return {"model": _identity(spec, part_size)["model"], "path": str(path),
            "size": spec.size, "sha256": spec.sha256, "verified": True, "reused": False}
