"""Shared workspace, path safety, tokenization, and file traversal helpers."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "env",
        "build",
        "dist",
        "node_modules",
        "__pycache__",
        ".tox",
        ".eggs",
        "site-packages",
        ".next",
        ".turbo",
        "coverage",
    }
)

STOP_WORDS = frozenset(
    """
    a an and are as at be by can could do does for from has have how if in into is it its may might
    must no not of on or should so than that the then this to use used uses using was were when which
    while will with would you your we our issue bug fix fixed fixes feature add adds added support
    allow allows return returns none true false self cls def class import pr pull request description
    checklist type changes test tests export const let var async await function interface
    """.split()
)

LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
}

DEFAULT_PROTECTED_RE = re.compile(
    r"(^|/)(tests?|testing|__tests__)/"
    r"|(^|/)test_.*\.py$"
    r"|_test\.py$"
    r"|\.(test|spec)\.[cm]?[jt]sx?$"
    r"|^(conftest\.py|pytest\.ini|pyproject\.toml|setup\.cfg|tox\.ini|jest\.config\..*|vitest\.config\..*)$"
)

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_PART_RE = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")
_JS_TS_TEST_RE = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")


def workspace_root(cwd: str | Path | None = None, explicit: str | Path | None = None) -> str:
    """Resolve repository root by explicit path, env var, or walking up to `.git`."""
    if explicit:
        return str(Path(explicit).resolve())

    env_ws = os.environ.get("SWE_WORKSPACE")
    if env_ws and os.path.isdir(env_ws):
        return str(Path(env_ws).resolve())

    start = Path(cwd or os.getcwd()).resolve()
    for ancestor in (start, *start.parents):
        if (ancestor / ".git").exists():
            return str(ancestor)

    for fallback in ("/workspace", os.environ.get("PWD")):
        if fallback and os.path.isdir(os.path.join(fallback, ".git")):
            return str(Path(fallback).resolve())

    return str(start)


def clean_rel_path(raw: str) -> str:
    """Normalize slash separators and strip leading `/workspace/` prefixes."""
    norm = str(raw).replace("\\", "/").strip()
    norm = norm.lstrip("/")
    if norm.startswith("workspace/"):
        norm = norm[len("workspace/") :]
    return norm


def resolve_safe_rel(root: str | Path, rel_path: str) -> Path:
    """Resolve a repository-relative path safely, blocking directory traversal."""
    if not rel_path or "\x00" in rel_path:
        raise ValueError(f"Invalid relative path: {rel_path!r}")
    root_path = Path(root).resolve()
    raw_path = Path(rel_path)
    if raw_path.is_absolute():
        raise ValueError(f"Absolute path not permitted inside repo: {rel_path!r}")
    normalized = clean_rel_path(rel_path)
    candidate = (root_path / normalized).resolve()
    if not candidate.is_relative_to(root_path):
        raise ValueError(f"Path escapes repository root: {rel_path!r}")
    return candidate


def is_test_path(rel: str) -> bool:
    """Return True when a repo-relative path follows Python or JS/TS test conventions."""
    norm = rel.replace("\\", "/").lower()
    name = norm.rsplit("/", 1)[-1]
    if re.search(r"(^|/)(tests?|testing|__tests__)/", norm):
        return True
    if name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py":
        return True
    return bool(_JS_TS_TEST_RE.search(name))


def tokenize_identifier(text: str) -> list[str]:
    """Extract normalized identifier tokens plus camelCase/snake_case sub-tokens."""
    out: list[str] = []
    for word in _IDENT_RE.findall(text):
        low = word.lower()
        if low not in STOP_WORDS and len(low) > 1:
            out.append(low)
        parts = [p.lower() for p in _PART_RE.findall(word)]
        if len(parts) > 1 or "_" in word:
            sub = parts + low.split("_")
            out.extend(p for p in sub if len(p) > 2 and p not in STOP_WORDS)
    return out


def language_for_path(rel_or_name: str) -> str | None:
    """Map filename extension to a supported language identifier."""
    _, ext = os.path.splitext(rel_or_name.lower())
    return LANGUAGE_BY_EXT.get(ext)


def iter_repo_files(
    root: str | Path,
    *,
    include_source: bool = True,
    include_tests: bool = False,
    languages: set[str] | None = None,
    max_bytes: int = 400_000,
) -> list[tuple[Path, str, str]]:
    """Walk supported repository files returning `(abs_path, rel_posix, language)`."""
    root_path = Path(root).resolve()
    collected: list[tuple[Path, str, str]] = []
    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fname in sorted(filenames):
            if fname.startswith("."):
                continue
            lang = language_for_path(fname)
            if not lang or (languages is not None and lang not in languages):
                continue
            abs_path = Path(dirpath) / fname
            rel = abs_path.relative_to(root_path).as_posix()
            is_test = is_test_path(rel)
            if is_test and not include_tests:
                continue
            if not is_test and not include_source:
                continue
            try:
                if abs_path.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            collected.append((abs_path, rel, lang))
    return collected


def run_git(root: str | Path, *args: str, timeout: int = 20) -> subprocess.CompletedProcess[str] | None:
    """Execute a bounded git command safely without raising on non-git folders."""
    try:
        return subprocess.run(
            ["git", *args],
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
