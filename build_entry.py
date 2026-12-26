"""Desktop entry point; explicit arguments retain the CLI and MCP transports."""
import sys
from chimster.cli import main

def launch_desktop():
    import logging
    from logging.handlers import RotatingFileHandler
    from pathlib import Path
    import os
    from chimster.game_data_index import user_data
    logs=user_data()/"logs"
    logs.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,handlers=[RotatingFileHandler(
        logs/"chimster.log",maxBytes=2*1024*1024,backupCount=2,encoding="utf-8")],
        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # Avoid using Program Files or a temporary frozen extraction directory for writes.
    projects=Path.home()/"Documents"/"Chimster"
    projects.mkdir(parents=True,exist_ok=True)
    os.chdir(projects)
    try:main(["ui"])
    except Exception:
        logging.exception("Desktop startup failed")
        if sys.platform=="win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,"Startup failed. See "+str(logs/"chimster.log"),"Chimster",16)
        raise

if __name__ == "__main__":
    if sys.argv[1:] == ["--runtime-self-test"]:
        from chimster.runtime_check import main as runtime_check
        runtime_check()
    elif len(sys.argv)==3 and sys.argv[1]=="--export-bundled-notices":
        from pathlib import Path
        import shutil
        if not getattr(sys,"frozen",False):
            raise SystemExit("Bundled notices are available in frozen builds")
        root=Path(sys._MEIPASS)
        dest=Path(sys.argv[2])
        dest.mkdir()
        shutil.copytree(root/"third-party-notices",dest/"third-party-notices")
        shutil.copytree(root/"native",dest/"native")
    elif sys.argv[1:] == ["--calipy-runtime-self-test"]:
        import json
        from importlib.metadata import version
        from llama_cpp import Llama
        print(json.dumps({"frozen":bool(getattr(sys,"frozen",False)),
                          "runtime":"imported","llama_cpp_version":version("llama-cpp-python"),
                          "inference":"not tested"}))
    elif not sys.argv[1:]:
        launch_desktop()
    else:
        main(sys.argv[1:])
