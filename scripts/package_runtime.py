"""Shared Windows x64 freezer and clean-working-directory smoke-test driver."""
import argparse
from importlib.metadata import distributions
import json
import shutil
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
# Include XML and other resources; native extension hooks retain wheel DLLs.
COLLECT_ALL = ("moderngl", "glcontext", "panda3d", "tkinterdnd2", "lz4", "simplepbr", "gltf", "pyproj")
DISTRIBUTIONS = ("chimster-workshop", "fonttools", "Pillow", "tkinterdnd2", "moderngl", "glcontext",
                 "panda3d", "panda3d-simplepbr", "panda3d-gltf", "lz4",
                 "PyFFI", "setuptools", "numpy", "rasterio", "pyproj", "sounddevice")


def freezer_args(root, stage, work, mode, local_ai=False):
    if mode not in ("onefile", "onedir"):
        raise ValueError("invalid freeze mode")
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--" + mode,
            "--name", "chimster", "--hide-console", "hide-early", "--distpath", str(stage), "--workpath", str(work),
            "--specpath", str(work), "--paths", str(root),
            "--additional-hooks-dir", str(root / "scripts/pyinstaller_hooks"),
            "--exclude-module", "panda3d.rocket", "--hidden-import", "chimster.ui",
            "--collect-data", "chimster", "--add-data", str(root / "docs") + ":chimster/manual",
            "--collect-submodules", "PIL", "--collect-submodules", "fontTools",
            "--collect-data", "pyffi", "--hidden-import", "setuptools._distutils.cmd"]
    for module in COLLECT_ALL + (('llama_cpp',) if local_ai else ()):
        args.extend(("--collect-all", module))
    for name in DISTRIBUTIONS + (('llama-cpp-python',) if local_ai else ()):
        # Includes wheel metadata/embedded notices for installed runtime dependencies.
        args.extend(("--recursive-copy-metadata", name))
    return args + [str(root / "build_entry.py")]


def notices(destination, local_ai=False):
    """Copy resolved wheel metadata/notice files outside the executable as well."""
    from PyInstaller.utils.hooks import copy_metadata
    destination.mkdir()
    inventory = []
    for name in DISTRIBUTIONS + (('llama-cpp-python',) if local_ai else ()):
        for source, target in copy_metadata(name, recursive=True):
            source = Path(source)
            dest = destination / target
            if not dest.exists():
                if source.is_dir():
                    shutil.copytree(source, dest)
                else:
                    raise ValueError("wheel metadata directory required")
    for dist in sorted(distributions(path=[str(destination)]), key=lambda d: d.metadata["Name"].casefold()):
        inventory.append({"name": dist.metadata["Name"], "version": dist.version,
                          "license": dist.metadata.get("License-Expression") or dist.metadata.get("License") or
                                     "See wheel notices and metadata",
                          "source": "https://pypi.org/project/" + dist.metadata["Name"] + "/" + dist.version + "/"})
    (destination / "inventory.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(ROOT / "docs/third-party/PortAudio-LICENSE.txt", destination)
    # GDAL's license file includes notices for codecs and native dependencies.
    import rasterio
    gdal = Path(rasterio.__file__).parent / "gdal_data" / "LICENSE.TXT"
    shutil.copy2(gdal, destination / "GDAL-LICENSE.txt")


def freeze(stage, work, mode, local_ai=False):
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64") or sys.maxsize <= 2**32:
        raise RuntimeError("Official packages require Windows x64")
    work.mkdir(parents=True, exist_ok=True)
    if local_ai:
        from llama_cpp import Llama  # fail early if inference DLLs cannot load
    args=freezer_args(ROOT,stage,work,mode,local_ai)
    if mode=="onefile":
        native=ROOT/"native-package"
        if not (native/"chimster-nifbridge.exe").is_file():
            raise ValueError("Build the native helper and corresponding source before the one-file executable")
        embedded=work/"third-party-notices"
        notices(embedded,local_ai)
        args[-1:-1]=["--add-data",str(native)+":native","--add-data",str(embedded)+":third-party-notices"]
    subprocess.run(args,check=True,cwd=ROOT)
    if mode=="onedir":notices(stage/"chimster"/"third-party-notices",local_ai)


def verify(executable, local_ai=False):
    env = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONHOME", "GDAL_DATA", "PROJ_DATA", "PROJ_LIB", "SD_ENABLE_ASIO"):
        env.pop(key, None)
    env["PROJ_NETWORK"] = "OFF"
    env["PYTHONNOUSERSITE"] = "1"
    with TemporaryDirectory(prefix="chimster-runtime-check-") as cwd:
        result = subprocess.check_output([str(Path(executable).resolve()), "--runtime-self-test"],
                                         cwd=cwd, env=env, timeout=180, text=True, encoding="utf-8")
        report = json.loads(result)
        if not report.get("frozen") or report.get("native_helper") != "passed" or not isinstance(report.get("audio"), dict):
            raise ValueError("Frozen runtime smoke test did not prove bundled capabilities")
        if local_ai:
            ai = json.loads(subprocess.check_output([str(Path(executable).resolve()), "--calipy-runtime-self-test"],
                                                    cwd=cwd, env=env, timeout=120, text=True, encoding="utf-8"))
            if ai.get("frozen") is not True or ai.get("runtime") != "imported":
                raise ValueError("Bundled Calipy runtime smoke failed")
            report["calipy"] = ai
        print(json.dumps(report, indent=2))
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--distpath", type=Path)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--local-ai", action="store_true", help="Include and smoke-test installed inference runtime")
    args = parser.parse_args()
    if (args.distpath is None) == (args.verify is None):
        parser.error("choose a build or a verification")
    if args.verify:
        report = verify(args.verify, args.local_ai)
        args.verify.resolve().parent.joinpath("runtime-verification.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    else:
        with TemporaryDirectory(prefix="chimster-freeze-") as work:
            freeze(args.distpath.resolve(), Path(work), "onedir", args.local_ai)


if __name__ == "__main__":
    main()
