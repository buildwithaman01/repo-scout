"""Allow running `python -m repo_scout ...`."""
import sys

from repo_scout.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
