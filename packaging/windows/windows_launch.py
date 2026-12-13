"""Installed desktop application entrypoint; generated with a product mode."""
import ctypes
import os
from pathlib import Path
import runpy
import sys
import traceback

APP_DIR = Path(__file__).resolve().parent
MODE = "__APP_MODE__"
def main() -> None:
    if MODE == "media":
        ffmpeg = APP_DIR / "ffmpeg-directory.txt"
        if ffmpeg.is_file():
            directory = ffmpeg.read_text(encoding="utf-8").strip()
            if directory:
                os.environ["PATH"] = directory + os.pathsep + os.environ.get("PATH", "")
        sys.argv = [str(APP_DIR / "studio.py")]
        runpy.run_path(str(APP_DIR / "studio.py"), run_name="__main__")
    elif MODE == "chimster":
        sys.argv = ["chimster", "ui"]
        runpy.run_module("chimster", run_name="__main__", alter_sys=True)
    elif MODE == "foundry":
        sys.argv = ["foundry"]
        runpy.run_module("foundry", run_name="__main__", alter_sys=True)
    else:
        raise RuntimeError(f"Unknown product mode: {MODE}")

if __name__ == "__main__":
    try:
        main()
    except SystemExit as exc:
        if exc.code not in (None, 0):
            raise
    except Exception:
        log = APP_DIR.parent / "launch-error.log"
        message = traceback.format_exc()
        try:
            log.write_text(message, encoding="utf-8")
            details = f"Startup did not complete. See {log}"
        except OSError:
            details = message[-800:]
        ctypes.windll.user32.MessageBoxW(None, details, "Application startup", 0x10)
        raise
