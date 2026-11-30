"""Asset Forge optional video source: delegate to the local WorkKit worker.

The exported GLB is a reference scene, possibly a point cloud, not an editable
triangle mesh. Never replace the current asset session automatically.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

VIDEO_TYPES = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}

def configured_command(env=None):
    env = os.environ if env is None else env
    keys = ("WORKKIT_LINGBOT_WORKER", "WORKKIT_LINGBOT_CHECKOUT", "WORKKIT_LINGBOT_WEIGHTS")
    if any(not env.get(k) for k in keys):
        raise ValueError("Configure WorkKit LingBot worker, checkout and checkpoint paths first")
    worker, checkout, weights = (Path(env[k]).expanduser().resolve() for k in keys)
    if not worker.is_file() or not checkout.is_dir() or not weights.is_file():
        raise ValueError("Configured WorkKit reconstruction paths are missing")
    python = env.get("WORKKIT_LINGBOT_PYTHON", sys.executable)
    return [python, str(worker)], ["--checkout", str(checkout), "--weights", str(weights),
                                   "--python", python]

def select_source(path):
    return "lingbot-map-v1" if Path(path).suffix.lower() in VIDEO_TYPES else "existing"

def start_video(path, output, env=None):
    path, output = Path(path).resolve(), Path(output).resolve()
    if select_source(path) != "lingbot-map-v1" or not path.is_file():
        raise ValueError("Choose a supported local video")
    if output.exists():
        raise ValueError("Choose a new output directory")
    base, config = configured_command(env)
    # WorkKit performs the GPU readiness check before allocating output.
    return subprocess.Popen(base + ["reconstruct"] + config +
                            ["--video", str(path), "--output", str(output)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env=env)

def read_reference(output):
    root = Path(output).resolve()
    manifest = json.loads((root/"workkit-reconstruction.json").read_text(encoding="utf-8"))
    if (manifest.get("backend") != "lingbot-map-v1" or
            manifest.get("status") != "reconstructed" or
            manifest.get("geometry_kind") != "reconstruction_reference_not_game_ready"):
        raise ValueError("WorkKit did not produce a successful reference scene")
    names = manifest.get("assets")
    if not isinstance(names, list) or not names:
        raise ValueError("No reconstruction assets reported")
    result = []
    for name in names:
        if not isinstance(name, str) or Path(name).name != name or Path(name).suffix.lower() != ".glb":
            raise ValueError("Invalid reference filename")
        path = (root/name).resolve()
        if path.parent != root or not path.is_file():
            raise ValueError("Reference is missing or outside the job directory")
        result.append(path)
    return result
