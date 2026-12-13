"""Build a single-file Windows setup executable with NSIS (from Linux/Windows)."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=HERE.parents[1])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--revision", default="local-source")
    args = parser.parse_args()
    config = json.loads((HERE / "product.json").read_text(encoding="utf-8"))
    root = args.source_root.resolve()
    output = (args.output or root / config["filename"]).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    compiler = os.environ.get("MAKENSIS") or shutil.which("makensis")
    if not compiler:
        raise SystemExit("Install NSIS 3.x or set MAKENSIS to the compiler path.")
    with tempfile.TemporaryDirectory(prefix="endable-installer-") as temporary:
        stage = Path(temporary) / "app"
        stage.mkdir()
        paths = [root / name for name in config["include"]]
        if config["mode"] == "media":
            paths += sorted(root.glob("*.py"))
        for path in paths:
            if not path.exists():
                raise FileNotFoundError(path)
            if path.is_symlink():
                raise RuntimeError(f"Unexpected symbolic link: {path}")
            dest = stage / path.name
            if path.is_dir():
                shutil.copytree(path, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", ".venv", "*.exe", "*.msi"))
            else:
                shutil.copy2(path, dest)
        (stage / "windows_launch.py").write_text(
            (HERE / "windows_launch.py").read_text(encoding="utf-8").replace("__APP_MODE__", config["mode"]),
            encoding="utf-8",
        )
        (stage / "SOURCE-REVISION.txt").write_text(args.revision + "\n", encoding="utf-8")
        defines = {
            "PRODUCT_TITLE": config["title"],
            "PRODUCT_ID": config["id"],
            "PUBLISHER": config["publisher"],
            "VERSION_TEXT": config["version_text"],
            "VERSION_NUM": config["version_num"],
            "APP_MODE": config["mode"],
            "OUT_FILE": str(output),
            "PAYLOAD_DIR": str(stage),
            "RUNTIME_SCRIPT": str(HERE / "prepare-runtime.ps1"),
            "NSIS_NOTICE": str(HERE / "NSIS-LICENSE.txt"),
        }
        prefix = "/" if os.name == "nt" else "-"
        subprocess.run([compiler, *[f"{prefix}D{k}={v}" for k, v in defines.items()], str(HERE / "setup.nsi")], check=True)
    if output.read_bytes()[:2] != b"MZ":
        raise RuntimeError("Compiler did not produce a Windows PE executable.")
    print(f"Built {output} ({output.stat().st_size:,} bytes)")

if __name__ == "__main__":
    main()
