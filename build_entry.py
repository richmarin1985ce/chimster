"""Desktop entry point; explicit arguments retain the CLI."""
import sys
from chimster.cli import main
if __name__ == "__main__":
    if sys.argv[1:] == ["--runtime-self-test"]:
        from chimster.runtime_check import main as runtime_check
        runtime_check()
    elif sys.argv[1:] == ["--calipy-runtime-self-test"]:
        import json
        from importlib.metadata import version
        from llama_cpp import Llama  # native DLL is loaded by the package import
        print(json.dumps({"frozen": bool(getattr(sys, "frozen", False)),
                          "runtime": "imported", "llama_cpp_version": version("llama-cpp-python"),
                          "inference": "not tested"}))
    else:
        main(sys.argv[1:] or ["ui"])
