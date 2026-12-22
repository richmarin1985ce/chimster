"""Prepare an offline, pinned Calipy model payload in small verified parts.

The normal Chimster release ZIP retains its 2 GiB safety bound. No download,
network service, privilege escalation, or execution of the weight file.
"""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct-GGUF"
REVISION = "872f8a96064a1242ac3a3359cad77c3042548405"
NAME = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
UPSTREAM = f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{NAME}"
BLOCK = 4 * 1024 * 1024
PART = 1024 * 1024 * 1024
MANIFEST = "calipy-model.json"
LICENSE = "MODEL-LICENSE.txt"


@dataclass(frozen=True)
class Weight:
    size: int
    sha256: str


DEFAULT = Weight(491400032, "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db")


def _parts(spec, part_size):
    return [(f"model-{i:03d}.ggufpart", min(part_size, spec.size - offset))
            for i, offset in enumerate(range(0, spec.size, part_size))]


def _copy(source, destination, size, total):
    """One bounded stream pass, maintaining both part and aggregate hashes."""
    digest = hashlib.sha256()
    remaining = size
    while remaining:
        data = source.read(min(BLOCK, remaining))
        if not data:
            raise ValueError("Model or part is truncated")
        destination.write(data)
        digest.update(data)
        total.update(data)
        remaining -= len(data)
    return digest.hexdigest()


def _identity(spec, part_size):
    return {"schema": 1, "model": MODEL_ID, "revision": REVISION,
            "name": NAME, "size": spec.size, "sha256": spec.sha256,
            "part_size": part_size, "license": "Apache-2.0", "source": UPSTREAM}


def pack(weights, notice, output, *, spec=DEFAULT, part_size=PART):
    """Developer-only staging. Produce no payload if original bytes fail the pin."""
    weights, notice, output = map(Path, (weights, notice, output))
    if (output.exists() or output.is_symlink() or weights.is_symlink() or
            not weights.is_file() or weights.stat().st_size != spec.size):
        raise ValueError("Need a new output directory and the exact pinned GGUF")
    if not notice.is_file() or notice.is_symlink() or not 1 <= notice.stat().st_size <= 1024 * 1024:
        raise ValueError("Include the upstream model license and required notices")
    if not 1 <= part_size <= PART:
        raise ValueError("Invalid part size")
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".calipy-payload-", dir=output.parent))
    try:
        total, rows = hashlib.sha256(), []
        with weights.open("rb") as source:
            if source.read(4) != b"GGUF":
                raise ValueError("Not a GGUF file")
            source.seek(0)
            for name, size in _parts(spec, part_size):
                with (stage / name).open("xb") as out:
                    digest = _copy(source, out, size, total)
                rows.append({"name": name, "size": size, "sha256": digest})
            if source.read(1) or total.hexdigest() != spec.sha256:
                raise ValueError("Pinned model digest mismatch")
        shutil.copyfile(notice, stage / LICENSE)
        data = {**_identity(spec, part_size), "parts": rows,
                "notice_sha256": hashlib.sha256((stage / LICENSE).read_bytes()).hexdigest()}
        (stage / MANIFEST).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise ValueError("Output appeared during packaging")
        stage.rename(output)
        return data
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def assemble(payload, destination_dir, *, spec=DEFAULT, part_size=PART):
    """Install weights beside the application; never modify an existing model."""
    payload, destination_dir = Path(payload), Path(destination_dir)
    manifest = payload / MANIFEST
    if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 65536:
        raise ValueError("Missing or oversized model manifest")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    expected = _identity(spec, part_size)
    if not isinstance(data, dict) or any(data.get(k) != v for k, v in expected.items()):
        raise ValueError("Model manifest does not match pinned release")
    if set(data) != set(expected) | {"parts", "notice_sha256"}:
        raise ValueError("Unexpected model manifest fields")
    rows, layout = data["parts"], _parts(spec, part_size)
    if not isinstance(rows, list) or len(rows) != len(layout):
        raise ValueError("Incorrect part count")
    license_file = payload / LICENSE
    if (license_file.is_symlink() or not license_file.is_file() or
            not 1 <= license_file.stat().st_size <= 1024 * 1024):
        raise ValueError("Missing model license")
    license_bytes = license_file.read_bytes()
    if hashlib.sha256(license_bytes).hexdigest() != data["notice_sha256"]:
        raise ValueError("License copy integrity failure")
    if destination_dir.exists() or destination_dir.is_symlink():
        raise ValueError("New model directory required; existing model is retained")
    destination_dir.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".calipy-install-", dir=destination_dir.parent))
    try:
        total = hashlib.sha256()
        with (stage / NAME).open("xb") as out:
            for row, (name, size) in zip(rows, layout):
                if (not isinstance(row, dict) or set(row) != {"name", "size", "sha256"} or
                        row["name"] != name or type(row["size"]) is not int or row["size"] != size):
                    raise ValueError("Wrong part layout")
                path = payload / name
                if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
                    raise ValueError("Missing or incorrectly sized part")
                with path.open("rb") as source:
                    digest = _copy(source, out, size, total)
                    if source.read(1) or digest != row["sha256"]:
                        raise ValueError("Part digest mismatch")
        if total.hexdigest() != spec.sha256:
            raise ValueError("Pinned model digest mismatch")
        with (stage / NAME).open("rb") as result:
            if result.read(4) != b"GGUF":
                raise ValueError("Not a GGUF file")
        (stage / LICENSE).write_bytes(license_bytes)
        (stage / MANIFEST).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        if destination_dir.exists() or destination_dir.is_symlink():
            raise ValueError("Destination appeared during installation")
        stage.rename(destination_dir)
        return destination_dir / NAME
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("pack")
    prepare.add_argument("weights")
    prepare.add_argument("license_notice")
    prepare.add_argument("output")
    install = commands.add_parser("assemble")
    install.add_argument("payload")
    install.add_argument("new_model_directory")
    args = cli.parse_args()
    if args.command == "pack":
        print(json.dumps(pack(args.weights, args.license_notice, args.output), indent=2))
    else:
        print(assemble(args.payload, args.new_model_directory))


if __name__ == "__main__":
    main()
