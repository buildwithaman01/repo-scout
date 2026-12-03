"""ADK skill wrapper for `repo_scout.tests_finder`."""
import sys
from pathlib import Path

_PKG_ROOT = str(Path(__file__).resolve().parents[3])
if _PKG_ROOT not in sys.path:
    sys.path.insert(0, _PKG_ROOT)

from repo_scout.tests_finder import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
