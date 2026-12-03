"""Bounded 1-based line viewer for Python, TypeScript, and JavaScript definitions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from repo_scout.core import is_test_path, iter_repo_files, language_for_path, resolve_safe_rel, workspace_root
from repo_scout.parsers import CodeChunk, extract_chunks


def _matches_symbol(chunk: CodeChunk, wanted: str) -> bool:
    return chunk.symbol == wanted or chunk.symbol.rsplit(".", 1)[-1] == wanted or chunk.symbol.endswith("." + wanted)


def show_definition(
    root: str | Path,
    wanted: str,
    *,
    rel_path: str | None = None,
    max_lines: int = 95,
    max_matches: int = 2,
) -> dict[str, Any]:
    """Return bounded definition line slices for `wanted` across source and tests."""
    resolved = Path(root).resolve()
    symbol = wanted.strip("[]`()'\" ")
    if not symbol:
        return {"root": str(resolved), "symbol": "", "total_matches": 0, "matches": []}

    if rel_path:
        target = resolve_safe_rel(resolved, rel_path)
        lang = language_for_path(target.name)
        rel = target.relative_to(resolved).as_posix()
        candidates = [(target, rel, lang)] if target.is_file() and lang else []
    else:
        candidates = iter_repo_files(resolved, include_source=True, include_tests=True)

    hits: list[tuple[bool, bool, CodeChunk]] = []
    for abs_path, rel, lang in candidates:
        for ch in extract_chunks(abs_path, rel, lang):
            if ch.kind != "module" and _matches_symbol(ch, symbol):
                hits.append((is_test_path(rel), rel.startswith(("docs", "examples")), ch))

    hits.sort(key=lambda item: (item[0], item[1], item[2].path, item[2].start_line))
    rendered: list[dict[str, Any]] = []
    budget = max(1, max_lines)
    for _, _, ch in hits[: max(1, max_matches)]:
        raw_lines = ch.body.splitlines()
        shown_count = min(len(raw_lines), budget)
        rendered.append(
            {
                "path": ch.path,
                "symbol": ch.symbol,
                "kind": ch.kind,
                "language": ch.language,
                "start_line": ch.start_line,
                "end_line": ch.end_line,
                "shown_end_line": ch.start_line + shown_count - 1,
                "truncated_lines": max(0, len(raw_lines) - shown_count),
                "lines": raw_lines[:shown_count],
            }
        )
        budget -= shown_count
        if budget <= 10:
            break

    return {
        "root": str(resolved),
        "symbol": symbol,
        "total_matches": len(hits),
        "matches": rendered,
    }


def format_show_text(result: dict[str, Any]) -> str:
    """Render bounded definition matches with explicit line numbers."""
    if not result["symbol"]:
        return "Pass function or class name via --name."
    matches = result["matches"]
    if not matches:
        return f"No definition named {result['symbol']!r} found."
    out = [
        f"{result['total_matches']} match(es) for {result['symbol']!r}; "
        f"showing up to {len(matches)} (DO NOT copy NNNN| line prefix into edits):"
    ]
    for m in matches:
        out.append(f"\n== {m['path']}:{m['start_line']}-{m['end_line']} {m['symbol']}")
        for idx, text in enumerate(m["lines"], start=m["start_line"]):
            out.append(f"{idx:5d}| {text}")
        if m["truncated_lines"] > 0:
            next_start = m["shown_end_line"] + 1
            next_end = min(m["end_line"], next_start + 79)
            out.append(f"  ... ({m['truncated_lines']} more lines; next window {m['path']} {next_start}-{next_end})")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print a symbol definition cleanly with 1-based line numbers.")
    parser.add_argument("--name", "--query", "--symbol", "--target", dest="name", default="")
    parser.add_argument("--path", "--file", "--filepath", dest="path", default="")
    parser.add_argument("--max-lines", type=int, default=95)
    parser.add_argument("--root", default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("rest", nargs="*")
    opts, extra = parser.parse_known_args(argv)

    wanted = opts.name or " ".join(opts.rest + [e for e in extra if not e.startswith("--")])
    result = show_definition(
        workspace_root(explicit=opts.root),
        wanted,
        rel_path=opts.path or None,
        max_lines=opts.max_lines,
    )
    print(json.dumps(result, indent=2) if opts.as_json else format_show_text(result))
    return 0
