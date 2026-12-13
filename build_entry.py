"""Desktop entry point; explicit arguments retain the CLI."""
import sys
from chimster.cli import main
if __name__ == "__main__":
    if sys.argv[1:] == ["--runtime-self-test"]:
        from chimster.runtime_check import main as runtime_check
        runtime_check()
    else:
        main(sys.argv[1:] or ["ui"])
