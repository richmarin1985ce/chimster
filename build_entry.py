"""Desktop entry point; explicit arguments retain the CLI."""
import sys
from chimster.cli import main
if __name__ == "__main__":
    main(sys.argv[1:] or ["ui"])
