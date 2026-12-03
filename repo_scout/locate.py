"""BM25 + identifier + phrase code localization across Python, TypeScript, and JavaScript."""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from repo_scout.core import iter_repo_files, tokenize_identifier, workspace_root
from repo_scout.parsers import CodeChunk, extract_chunks

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BACKTICK_RE = re.compile(r"`([A-Za-z_][\w.]*)`")
_QUOTED_PHRASE_RE = re.compile(r"""["']([^"'\n]{6,80})["']""")


def _query_signals(query: str) -> tuple[list[str], set[str], list[str]]:
    q_tokens = tokenize_identifier(query)
    exact = {
        w
        for w in _IDENT_RE.findall(query)
        if len(w) >= 4 and ("_" in w or any(c.isupper() for c in w[1:]))
    }
    exact |= set(_BACKTICK_RE.findall(query))
    phrases = [p.strip() for p in _QUOTED_PHRASE_RE.findall(query)]
    return q_tokens, exact, phrases


def _score_chunks(
    chunks: list[CodeChunk],
    q_tokens: list[str],
    exact: set[str],
    phrases: list[str],
) -> list[tuple[float, CodeChunk]]:
    docs: list[tuple[Counter[str], int]] = []
    df: Counter[str] = Counter()
    for ch in chunks:
        toks = (
            tokenize_identifier(ch.symbol) * 3
            + tokenize_identifier(ch.path) * 2
            + tokenize_identifier(ch.body[:8000])
        )
        counts = Counter(toks)
        docs.append((counts, max(len(toks), 1)))
        df.update(counts.keys())

    n_docs = len(docs)
    avg_len = sum(length for _, length in docs) / max(n_docs, 1)
    q_counts = Counter(q_tokens)

    scored: list[tuple[float, CodeChunk]] = []
    for (counts, length), ch in zip(docs, chunks):
        score = 0.0
        for term, qf in q_counts.items():
            tf = counts.get(term, 0)
            if tf:
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                denom = tf + 1.2 * (0.25 + 0.75 * length / avg_len)
                score += idf * tf * 2.2 / denom * min(qf, 3)

        short = ch.symbol.rsplit(".", 1)[-1]
        if short in exact or ch.symbol in exact:
            score += 12.0
        elif any(e in ch.body for e in exact):
            score += 3.0

        score += sum(6.0 for p in phrases if p in ch.body)
        if ch.path.startswith(("docs/", "docs_src/", "scripts/", "examples/")):
            score *= 0.7
        if score > 0:
            scored.append((score, ch))

    scored.sort(key=lambda item: (-item[0], item[1].path, item[1].start_line))
    return scored


def locate_chunks(
    root: str | Path,
    query: str,
    *,
    top: int = 8,
    languages: set[str] | None = None,
) -> dict[str, Any]:
    """Rank repository source chunks for `query` using BM25 + exact symbol boosts."""
    resolved = Path(root).resolve()
    cleaned_query = query.strip("[]()'\" ")
    q_tokens, exact, phrases = _query_signals(cleaned_query)
    if not cleaned_query or not q_tokens:
        return {"root": str(resolved), "query": cleaned_query, "matches": [], "files": []}

    chunks: list[CodeChunk] = []
    for abs_path, rel, lang in iter_repo_files(resolved, include_source=True, languages=languages):
        chunks.extend(extract_chunks(abs_path, rel, lang))

    scored = _score_chunks(chunks, q_tokens, exact, phrases)
    matches = [
        {
            "score": round(score, 2),
            "path": ch.path,
            "start_line": ch.start_line,
            "end_line": ch.end_line,
            "kind": ch.kind,
            "symbol": ch.symbol,
            "language": ch.language,
        }
        for score, ch in scored[: max(1, top)]
    ]

    by_file: dict[str, float] = defaultdict(float)
    for score, ch in scored[:40]:
        by_file[ch.path] = max(by_file[ch.path], score)
    top_files = [
        {"path": rel, "score": round(score, 2)}
        for rel, score in sorted(by_file.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    ]
    return {"root": str(resolved), "query": cleaned_query, "matches": matches, "files": top_files}


def format_locate_text(result: dict[str, Any]) -> str:
    """Format localization payload into compact agent-friendly plain text."""
    if not result["query"]:
        return "Pass issue title, identifiers, or error text via --query."
    matches = result["matches"]
    if not matches:
        return "No matches. Try git grep -n -F or other identifiers."
    lines = [f"Top {len(matches)} locations:"]
    for m in matches:
        lines.append(f"  {m['score']:6.1f}  {m['path']}:{m['start_line']}-{m['end_line']}  {m['kind']} {m['symbol']}")
    if result["files"]:
        file_str = ", ".join(f"{f['path']}({f['score']:.1f})" for f in result["files"])
        lines.append(f"Files: {file_str}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rank source functions/classes matching a query.")
    parser.add_argument("--query", "--name", "--symbol", "--q", "--keywords", dest="query", default="")
    parser.add_argument("--top", type=int, default=8)
    parser.add_argument("--root", default=None)
    parser.add_argument("--lang", default="", help="Comma-separated languages (python,typescript,javascript).")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("rest", nargs="*")
    opts, extra = parser.parse_known_args(argv)

    extra_vals = [e for e in extra if not e.startswith("--")]
    query = " ".join([opts.query, *opts.rest, *extra_vals]).strip()
    langs = {s.strip().lower() for s in opts.lang.split(",") if s.strip()} or None
    result = locate_chunks(workspace_root(explicit=opts.root), query, top=opts.top, languages=langs)
    print(json.dumps(result, indent=2) if opts.as_json else format_locate_text(result))
    return 0
