"""Unified CLI entrypoint for `repo-scout`."""
from __future__ import annotations

import sys

from repo_scout import check, locate, show, tests_finder

_COMMANDS = {
    "locate": locate.main,
    "show": show.main,
    "tests": tests_finder.main,
    "check": check.main,
}

_USAGE = """usage: repo-scout <command> [options]

commands:
  locate   Rank functions/classes matching a query (--query / positional terms)
  show     Print bounded source definition with 1-based line numbers (--name)
  tests    List test files and test cases mentioning a symbol (--name)
  check    Compile changed files, guard protected paths, and run targeted tests
"""


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(_USAGE.strip())
        return 0
    cmd, rest = args[0], args[1:]
    handler = _COMMANDS.get(cmd)
    if handler is None:
        print(f"Unknown command: {cmd!r}\n\n{_USAGE.strip()}", file=sys.stderr)
        return 2
    return handler(rest)
