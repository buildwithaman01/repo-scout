"""Multi-language stdlib code chunkers for Python (AST) and TypeScript/JavaScript."""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CodeChunk:
    """A single indexed symbol definition or fallback module slice."""

    path: str
    start_line: int
    end_line: int
    kind: str
    symbol: str
    language: str
    body: str


_JS_DECL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("class", re.compile(r"^\s*(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)")),
    ("interface", re.compile(r"^\s*(?:export\s+)?interface\s+([A-Za-z_$][\w$]*)")),
    ("type", re.compile(r"^\s*(?:export\s+)?type\s+([A-Za-z_$][\w$]*)\s*=")),
    (
        "def",
        re.compile(r"^\s*(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)"),
    ),
    (
        "def",
        re.compile(
            r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*"
            r"(?::[^=]+)?=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*(?::[^=>]+)?=>"
        ),
    ),
)

_JS_METHOD_RE = re.compile(
    r"^\s{2,}(?:public|private|protected|static|async|override|readonly|\s)*"
    r"([A-Za-z_$][\w$]*)\s*\([^;]*\)\s*(?::[^{;]+)?\{"
)
_JS_CONTROL_KEYWORDS = frozenset({"if", "for", "while", "switch", "catch", "else", "return"})


def _extract_python_chunks(source: str, rel: str, language: str) -> list[CodeChunk]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    lines = source.splitlines()
    found: list[CodeChunk] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                qual = f"{prefix}{child.name}"
                decorators = [d.lineno for d in getattr(child, "decorator_list", ())]
                start = min([*decorators, child.lineno])
                end = getattr(child, "end_lineno", child.lineno) or child.lineno
                kind = "class" if isinstance(child, ast.ClassDef) else "def"
                body = "\n".join(lines[start - 1 : end])
                found.append(CodeChunk(rel, start, end, kind, qual, language, body))
                if isinstance(child, ast.ClassDef):
                    visit(child, f"{qual}.")

    visit(tree, "")
    if not found and lines:
        found.append(CodeChunk(rel, 1, len(lines), "module", rel, language, source[:20_000]))
    return found


def _find_brace_end(lines: list[str], start_idx: int) -> int:
    """Walk forward from `start_idx` (0-based) to the matching closing `}`."""
    depth = 0
    seen_open = False
    in_block_comment = False
    for idx in range(start_idx, len(lines)):
        line = lines[idx]
        i = 0
        quote: str | None = None
        while i < len(line):
            ch = line[i]
            nxt = line[i + 1] if i + 1 < len(line) else ""
            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                    continue
                i += 1
                continue
            if quote:
                if ch == "\\" and i + 1 < len(line):
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch == "/" and nxt == "/":
                break
            if ch == "/" and nxt == "*":
                in_block_comment = True
                i += 2
                continue
            if ch in ("'", '"', "`"):
                quote = ch
                i += 1
                continue
            if ch == "{":
                depth += 1
                seen_open = True
            elif ch == "}" and seen_open:
                depth -= 1
                if depth <= 0:
                    return idx + 1
            i += 1
        if not seen_open and line.rstrip().endswith(";"):
            return idx + 1
    return min(len(lines), start_idx + 120)


def _extract_js_ts_chunks(source: str, rel: str, language: str) -> list[CodeChunk]:
    lines = source.splitlines()
    found: list[CodeChunk] = []
    class_ranges: list[tuple[str, int, int]] = []

    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped or stripped.startswith(("//", "/*", "*")):
            continue
        matched = False
        for kind, pattern in _JS_DECL_PATTERNS:
            m = pattern.match(line)
            if not m:
                continue
            sym = m.group(1)
            start = idx + 1
            end = _find_brace_end(lines, idx)
            body = "\n".join(lines[idx:end])
            found.append(CodeChunk(rel, start, end, kind, sym, language, body))
            if kind == "class":
                class_ranges.append((sym, start, end))
            matched = True
            break
        if matched:
            continue

        for cls_name, c_start, c_end in class_ranges:
            if c_start < idx + 1 < c_end:
                mm = _JS_METHOD_RE.match(line)
                if mm and mm.group(1) not in _JS_CONTROL_KEYWORDS:
                    m_name = mm.group(1)
                    end = min(c_end, _find_brace_end(lines, idx))
                    body = "\n".join(lines[idx:end])
                    found.append(CodeChunk(rel, idx + 1, end, "def", f"{cls_name}.{m_name}", language, body))
                break

    if not found and lines:
        found.append(CodeChunk(rel, 1, len(lines), "module", rel, language, source[:20_000]))
    return found


_PARSERS = {
    "python": _extract_python_chunks,
    "typescript": _extract_js_ts_chunks,
    "javascript": _extract_js_ts_chunks,
}


def extract_chunks(path: Path, rel: str, language: str) -> list[CodeChunk]:
    """Read a source file and extract symbol-level `CodeChunk` entries."""
    parser = _PARSERS.get(language)
    if parser is None:
        return []
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return parser(source, rel, language)
