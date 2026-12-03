"""Minimal zero-dependency Ollama read-only code scout loop using `repo_scout`.

Connects to a local Ollama server (default http://localhost:11434) with any pulled
coding model (e.g. `qwen2.5-coder:latest` or `gemma4`) and lets the model invoke
`locate`, `show`, and `tests` via standard tool calling — zero external pip packages.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

_PKG_ROOT = str(Path(__file__).resolve().parents[1])
if _PKG_ROOT not in sys.path:
    sys.path.insert(0, _PKG_ROOT)

from repo_scout import locate, show, tests_finder  # noqa: E402
from repo_scout.core import workspace_root  # noqa: E402

OLLAMA_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "locate",
            "description": "Rank relevant functions/classes matching a bug query or error message.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "show",
            "description": "Show bounded 1-based source lines of a symbol or Class.method.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "path": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "tests",
            "description": "Find existing test files and test cases mentioning a symbol.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
]


def dispatch_tool(root: Path, name: str, args: dict[str, Any]) -> str:
    """Execute one read-only repo-scout tool call locally."""
    if name == "locate":
        return locate.format_locate_text(locate.locate_chunks(root, str(args.get("query", ""))))
    if name == "show":
        return show.format_show_text(
            show.show_definition(root, str(args.get("name", "")), rel_path=args.get("path") or None)
        )
    if name == "tests":
        raw = str(args.get("name", ""))
        return tests_finder.format_tests_text(tests_finder.find_tests(root, raw), raw)
    return f"Unknown tool: {name}"


def chat_once(base_url: str, model: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
    """Send a single `/api/chat` request to Ollama without third-party SDKs."""
    payload = json.dumps({"model": model, "messages": messages, "tools": OLLAMA_TOOLS, "stream": False}).encode()
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def run_agent(root: Path, model: str, question: str, *, base_url: str, max_turns: int, dry_run: bool) -> int:
    if dry_run:
        print(locate.format_locate_text(locate.locate_chunks(root, question)))
        return 0

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "You are a concise codebase navigator. Use `locate`, `show`, and `tests` to pinpoint "
                "exact file paths, line ranges, root cause, and relevant tests before answering."
            ),
        },
        {"role": "user", "content": question},
    ]

    for turn in range(1, max_turns + 1):
        try:
            reply = chat_once(base_url, model, messages)
        except urllib.error.URLError as exc:
            print(f"Ollama unreachable at {base_url}: {exc}", file=sys.stderr)
            return 1
        msg = reply.get("message", {})
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            print(msg.get("content", "").strip())
            return 0
        for call in calls:
            fn = call.get("function", {})
            fn_name = fn.get("name", "")
            raw_args = fn.get("arguments", {})
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            obs = dispatch_tool(root, fn_name, args or {})
            print(f"[turn {turn}] {fn_name}({args}) -> {len(obs)} chars", file=sys.stderr)
            messages.append({"role": "tool", "content": obs})

    print("Reached max_turns without final answer.", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local Ollama coding scout using repo-scout tools.")
    parser.add_argument("question", help="Issue description or engineering question.")
    parser.add_argument("--model", default="qwen2.5-coder:latest")
    parser.add_argument("--root", default=None)
    parser.add_argument("--base-url", default="http://localhost:11434")
    parser.add_argument("--max-turns", type=int, default=6)
    parser.add_argument("--dry-run", action="store_true", help="Run local locate without contacting Ollama.")
    opts = parser.parse_args()
    root = Path(workspace_root(explicit=opts.root))
    return run_agent(root, opts.model, opts.question, base_url=opts.base_url, max_turns=opts.max_turns, dry_run=opts.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
