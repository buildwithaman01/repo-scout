"""Pure-stdlib JSON-RPC 2.0 MCP stdio server exposing `locate`, `show`, `tests`, and `check`."""
from __future__ import annotations

import json
import sys
from typing import Any

from repo_scout import __version__, check, locate, show, tests_finder
from repo_scout.core import workspace_root

_TOOLS: list[dict[str, Any]] = [
    {
        "name": "locate",
        "description": "Rank relevant Python/TypeScript/JS functions and classes for an issue query using BM25 + AST.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Issue description, symbol name, or error text."},
                "top": {"type": "integer", "default": 8},
                "root": {"type": "string", "description": "Optional repository root path."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "show",
        "description": "Print exact 1-based line-numbered definition of a symbol or Class.method.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Function, class, or Class.method name."},
                "path": {"type": "string", "description": "Optional repo-relative file path."},
                "max_lines": {"type": "integer", "default": 95},
                "root": {"type": "string"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "tests",
        "description": "List existing test files and test case names mentioning a symbol or module.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Symbol, module, or filename stem."},
                "limit": {"type": "integer", "default": 8},
                "root": {"type": "string"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "check",
        "description": "Compile changed files, flag protected test/config edits, and auto-run targeted tests.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "files": {"type": "string", "default": ""},
                "tests": {"type": "string", "default": ""},
                "k": {"type": "string", "default": ""},
                "skip_tests": {"type": "boolean", "default": False},
                "root": {"type": "string"},
            },
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> str:
    root = workspace_root(explicit=args.get("root"))
    if name == "locate":
        return locate.format_locate_text(
            locate.locate_chunks(root, str(args.get("query", "")), top=int(args.get("top", 8)))
        )
    if name == "show":
        return show.format_show_text(
            show.show_definition(
                root,
                str(args.get("name", "")),
                rel_path=args.get("path") or None,
                max_lines=int(args.get("max_lines", 95)),
            )
        )
    if name == "tests":
        raw = str(args.get("name", ""))
        return tests_finder.format_tests_text(
            tests_finder.find_tests(root, raw, limit=int(args.get("limit", 8))),
            raw,
        )
    if name == "check":
        return check.format_check_text(
            check.run_check(
                root,
                files=args.get("files") or "",
                tests=args.get("tests") or "",
                k=str(args.get("k", "")),
                skip_tests=bool(args.get("skip_tests", False)),
            )
        )
    raise ValueError(f"Unknown tool: {name!r}")


def handle_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 MCP request and return its response payload (or None)."""
    method = msg.get("method", "")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "notifications/initialized" or req_id is None:
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "repo-scout", "version": __version__},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": _TOOLS}}
    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            text = _call_tool(tool_name, arguments)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": text}], "isError": False}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True}}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    """Run blocking line-delimited JSON-RPC stdio server."""
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
