"""Discover existing Python and JS/TS test files and test cases mentioning a symbol."""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

from repo_scout.core import iter_repo_files, workspace_root

_PY_TEST_RE = re.compile(r"^\s*(?:async\s+)?def\s+(test_\w+)")
_JS_TEST_RE = re.compile(r"""^\s*(?:test|it|describe)\s*\(\s*["'`]([^"'`]+)["'`]""")


def _extract_needle(raw: str) -> str:
    cleaned = raw.strip("[]`()'\" ")
    no_ext = re.sub(r"\.(?:py|[cm]?[jt]sx?)$", "", cleaned.replace("\\", "/").replace("/", "."))
    return no_ext.split(".")[-1]


def find_tests(root: str | Path, needle_raw: str, *, limit: int = 8) -> list[dict[str, Any]]:
    """Find test files and individual test cases referencing `needle_raw`."""
    needle = _extract_needle(needle_raw)
    if not needle or len(needle) < 2:
        return []

    resolved = Path(root).resolve()
    pattern = re.compile(r"\b" + re.escape(needle) + r"\b")
    found: list[dict[str, Any]] = []

    for abs_path, rel, lang in iter_repo_files(resolved, include_source=False, include_tests=True):
        try:
            text = abs_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        hits = len(pattern.findall(text))
        name_hit = needle.lower() in os.path.basename(rel).lower()
        if not hits and not name_hit:
            continue

        cases: list[str] = []
        current_case: str | None = None
        case_re = _PY_TEST_RE if lang == "python" else _JS_TEST_RE
        for line in text.splitlines():
            m = case_re.match(line)
            if m:
                current_case = m.group(1)
                if pattern.search(line) and current_case not in cases:
                    cases.append(current_case)
            elif current_case and pattern.search(line) and current_case not in cases:
                cases.append(current_case)

        score = hits + (50 if name_hit else 0)
        found.append({"score": score, "path": rel, "language": lang, "hits": hits, "cases": cases})

    found.sort(key=lambda item: (-item["score"], item["path"]))
    return found[: max(1, limit)]


def format_tests_text(found: list[dict[str, Any]], raw_query: str) -> str:
    """Format test discovery results into compact plain text."""
    if not raw_query.strip():
        return "Pass symbol or module name via --name."
    if not found:
        return f"No test mentions {raw_query.strip()!r}."
    lines: list[str] = []
    for item in found[:6]:
        cases = ", ".join(item["cases"][:5])
        lines.append(f"  {item['path']}" + (f" -> {cases}" if cases else ""))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List existing tests mentioning a symbol or module.")
    parser.add_argument("--name", "--query", "--symbol", "--module", "--file", dest="name", default="")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--root", default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("rest", nargs="*")
    opts, extra = parser.parse_known_args(argv)

    raw = (opts.name or " ".join(opts.rest + [e for e in extra if not e.startswith("--")])).strip()
    root = workspace_root(explicit=opts.root)
    hits = find_tests(root, raw, limit=opts.limit) if raw else []
    if opts.as_json:
        print(json.dumps({"root": root, "query": raw, "matches": hits}, indent=2))
    else:
        print(format_tests_text(hits, raw))
    return 0
