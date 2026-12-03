"""Post-edit syntax check, protected-file guard, diff-based test discovery, and targeted test runner."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from repo_scout.core import (
    DEFAULT_PROTECTED_RE,
    clean_rel_path,
    is_test_path,
    iter_repo_files,
    language_for_path,
    resolve_safe_rel,
    run_git,
    workspace_root,
)

_DIFF_HEADER_RE = re.compile(
    r"@@[^@]*@@\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?"
    r"(?:def|class|function|const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)"
)


def parse_path_list(val: str | list[str] | None) -> list[str]:
    """Parse comma- or whitespace-separated paths into clean relative paths."""
    if not val:
        return []
    if isinstance(val, list):
        return [clean_rel_path(v) for v in val if str(v).strip()]
    txt = str(val).strip()
    if txt in ("[]", "()", "none", "None"):
        return []
    items: list[str] = []
    for raw in re.split(r"[,\s\[\]'\"]+", txt):
        cleaned = clean_rel_path(raw)
        if cleaned:
            items.append(cleaned)
    return items


def discover_tests(root: str | Path, changed_files: list[str], *, limit: int = 2) -> list[str]:
    """Rank relevant test files from `git diff -U0 HEAD` signatures and changed file stems."""
    resolved = Path(root).resolve()
    needles: list[str] = []

    diff_proc = run_git(resolved, "diff", "-U0", "HEAD")
    diff_text = diff_proc.stdout if diff_proc else ""
    for sym in _DIFF_HEADER_RE.findall(diff_text):
        if sym not in needles and len(sym) >= 3:
            needles.append(sym)

    for rel in changed_files:
        stem = os.path.splitext(os.path.basename(rel))[0]
        if stem not in ("__init__", "index", "utils", "main", "models") and stem not in needles:
            needles.append(stem)

    if not needles:
        return []

    scores: dict[str, int] = {}
    for abs_path, rel, _lang in iter_repo_files(resolved, include_source=False, include_tests=True):
        try:
            text = abs_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        fname = os.path.basename(rel).lower()
        score = 0
        for idx, needle in enumerate(needles[:4]):
            weight = 4 if idx == 0 else 2
            if needle.lower() in fname:
                score += 40 * weight
            count = len(re.findall(r"\b" + re.escape(needle) + r"\b", text))
            if count:
                score += min(count, 10) * weight
        if score > 0:
            scores[rel] = score

    ranked = [rel for rel, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))]
    return ranked[: max(1, limit)]


def _check_syntax(root: Path, files: list[str]) -> tuple[int, list[str]]:
    ok = 0
    errs: list[str] = []
    has_node = shutil.which("node") is not None
    for rel in files:
        try:
            abs_path = resolve_safe_rel(root, rel)
        except ValueError as exc:
            errs.append(f"{rel}: {exc}")
            continue
        if not abs_path.exists():
            errs.append(f"{rel}: not found")
            continue
        lang = language_for_path(rel)
        if lang == "python":
            try:
                py_compile.compile(str(abs_path), doraise=True)
                ok += 1
            except py_compile.PyCompileError as exc:
                msg = str(exc).strip().splitlines()[-1][:200]
                errs.append(f"{rel}: {msg}")
        elif lang in ("javascript", "typescript") and has_node and rel.endswith((".js", ".mjs", ".cjs")):
            proc = subprocess.run(["node", "--check", str(abs_path)], capture_output=True, text=True, check=False)
            if proc.returncode == 0:
                ok += 1
            else:
                msg = (proc.stderr or proc.stdout).strip().splitlines()[-1][:200]
                errs.append(f"{rel}: {msg}")
        else:
            ok += 1
    return ok, errs


def _collect_git_state(root: Path) -> tuple[list[str], list[str]]:
    stat_proc = run_git(root, "status", "--short")
    stat_lines = stat_proc.stdout.splitlines() if stat_proc else []
    kept = [
        line.strip()
        for line in stat_lines
        if line.strip() and ".adk_exec_" not in line and "__pycache__" not in line
    ]

    diff_proc = run_git(root, "diff", "--name-only", "HEAD")
    diff_files = diff_proc.stdout.split() if diff_proc else []
    changed_src = [
        clean_rel_path(f)
        for f in diff_files
        if language_for_path(f) and ".adk_exec_" not in f and not is_test_path(f)
    ]
    return kept, changed_src


def _protected_warnings(kept_lines: list[str], extra_patterns: tuple[str, ...] = ()) -> list[str]:
    compiled = [re.compile(p) for p in extra_patterns if p]
    warnings: list[str] = []
    for line in kept_lines:
        path_part = clean_rel_path(line.split()[-1].strip('"'))
        matched = bool(DEFAULT_PROTECTED_RE.search(path_part) or any(rx.search(path_part) for rx in compiled))
        if matched or line.startswith("??"):
            warnings.append(
                f"WARNING PROTECT VIOLATION: `{path_part}` modifies protected/untracked path! "
                f"Revert via `git checkout -- {path_part}` or remove untracked scratch file."
            )
    return warnings


def _run_test_targets(
    root: Path,
    targets: list[str],
    *,
    k_expr: str,
    timeout: int,
    runner: str,
) -> tuple[str, str, list[str]]:
    chosen = runner
    if chosen == "auto":
        chosen = "pytest" if importlib.util.find_spec("pytest") is not None else "unittest"

    py_targets = [t for t in targets if t.split("::", 1)[0].endswith(".py")]
    if chosen == "pytest":
        cmd = [
            sys.executable,
            "-s",
            "-m",
            "pytest",
            *(py_targets or targets),
            "-q",
            "-x",
            "--maxfail=2",
            "-p",
            "no:anyio",
            "-o",
            "timeout=0",
            "-o",
            "python_classes=Test* *Test",
        ]
        if k_expr:
            cmd += ["-k", k_expr]
    elif chosen == "unittest":
        modules = [re.sub(r"\.py$", "", t.split("::", 1)[0]).replace("/", ".") for t in (py_targets or targets)]
        cmd = [sys.executable, "-m", "unittest", "-q", *modules]
    else:
        return "SKIPPED", f"unknown runner {chosen!r}", []

    try:
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", f"TIMEOUT after {timeout}s", []

    out = (proc.stdout + "\n" + proc.stderr).strip().splitlines()
    verdict = "PASS" if proc.returncode == 0 else f"FAIL({proc.returncode})"
    summary = next(
        (l.strip("= ") for l in reversed(out) if re.search(r"\b(passed|failed|error|no tests ran|skipped|ok)\b", l, re.I)),
        "",
    )
    tail = [line[:220] for line in out[-25:]] if proc.returncode != 0 else []
    return verdict, summary, tail


def run_check(
    root: str | Path,
    *,
    files: str | list[str] | None = None,
    tests: str | list[str] | None = None,
    k: str = "",
    timeout: int = 50,
    protect_patterns: tuple[str, ...] = (),
    runner: str = "auto",
    skip_tests: bool = False,
) -> dict[str, Any]:
    """Validate syntax, warn on protected paths, discover affected tests, and run targeted checks."""
    resolved = Path(root).resolve()
    kept_status, git_changed_src = _collect_git_state(resolved)

    checked_files = [f for f in parse_path_list(files) if not is_test_path(f)]
    if not checked_files:
        checked_files = git_changed_src

    ok_count, compile_errors = _check_syntax(resolved, checked_files)
    warnings = _protected_warnings(kept_status, protect_patterns)

    targets = parse_path_list(tests)
    auto_selected: list[str] = []
    if not targets and git_changed_src:
        auto_selected = discover_tests(resolved, git_changed_src)
        targets = auto_selected

    if skip_tests or not targets:
        verdict = "SKIPPED"
        summary = "no matching test target found" if not targets else "skipped (--no-tests)"
        tail: list[str] = []
    else:
        verdict, summary, tail = _run_test_targets(resolved, targets, k_expr=k, timeout=timeout, runner=runner)

    return {
        "root": str(resolved),
        "checked_files": checked_files,
        "compile_ok": ok_count,
        "compile_total": len(checked_files),
        "compile_errors": compile_errors,
        "status_lines": kept_status,
        "protected_warnings": warnings,
        "auto_discovered_tests": auto_selected,
        "test_targets": targets,
        "test_verdict": verdict,
        "test_summary": summary,
        "test_output_tail": tail,
    }


def format_check_text(result: dict[str, Any]) -> str:
    """Format verification output cleanly for terminal and coding-agent consumption."""
    files_note = f" ({', '.join(result['checked_files'])})" if result["checked_files"] else ""
    lines = [f"Compile: {result['compile_ok']}/{result['compile_total']} OK{files_note}"]
    for err in result["compile_errors"]:
        lines.append(f"  ERROR: {err}")
    lines.append("Status: " + (" | ".join(result["status_lines"]) if result["status_lines"] else "clean"))
    lines.extend(result["protected_warnings"])
    if result["auto_discovered_tests"]:
        lines.append("Auto-selected test target(s): " + ", ".join(result["auto_discovered_tests"]))
    if result["test_verdict"] == "SKIPPED":
        lines.append(f"Tests: skipped ({result['test_summary']}).")
    elif result["test_verdict"] == "TIMEOUT":
        lines.append(f"Tests: {result['test_summary']} (narrow target or use -k).")
    else:
        lines.append(f"Tests: {result['test_verdict']} | {result['test_summary']}")
        lines.extend(result["test_output_tail"])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile changed files, guard protected files, and run targeted tests.")
    parser.add_argument("--files", "--file", default="")
    parser.add_argument("--tests", "--test", default="")
    parser.add_argument("--k", default="")
    parser.add_argument("--timeout", type=int, default=50)
    parser.add_argument("--runner", choices=("auto", "pytest", "unittest"), default="auto")
    parser.add_argument("--no-tests", action="store_true")
    parser.add_argument("--protect", action="append", default=[])
    parser.add_argument("--root", default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    opts, _ = parser.parse_known_args(argv)

    result = run_check(
        workspace_root(explicit=opts.root),
        files=opts.files,
        tests=opts.tests,
        k=opts.k,
        timeout=opts.timeout,
        protect_patterns=tuple(opts.protect),
        runner=opts.runner,
        skip_tests=opts.no_tests,
    )
    print(json.dumps(result, indent=2) if opts.as_json else format_check_text(result))
    has_compile_fail = bool(result["compile_errors"])
    has_test_fail = result["test_verdict"].startswith("FAIL") or result["test_verdict"] == "TIMEOUT"
    return 1 if (has_compile_fail or has_test_fail) else 0
