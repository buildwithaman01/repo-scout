"""Integration tests for diff verification, protected-path guards, CLI, ADK wrappers, and MCP server."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from repo_scout.check import discover_tests, run_check
from repo_scout.mcp_server import handle_message


def _git(cwd: Path, *args: str) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Tester",
        "GIT_AUTHOR_EMAIL": "tester@example.com",
        "GIT_COMMITTER_NAME": "Tester",
        "GIT_COMMITTER_EMAIL": "tester@example.com",
    }
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True)


class TestCheckCliAndMcp(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _git(self.root, "init", "-q")
        (self.root / "pkg").mkdir()
        (self.root / "tests").mkdir()
        (self.root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (self.root / "pkg" / "pricing.py").write_text(
            '''def compute_discount(price: float) -> float:
    return price * 0.9
''',
            encoding="utf-8",
        )
        (self.root / "tests" / "test_pricing.py").write_text(
            '''import unittest
from pkg.pricing import compute_discount


class TestPricing(unittest.TestCase):
    def test_discount(self) -> None:
        self.assertAlmostEqual(compute_discount(100.0), 90.0)
''',
            encoding="utf-8",
        )
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-qm", "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_discover_tests_and_syntax_check(self) -> None:
        (self.root / "pkg" / "pricing.py").write_text(
            '''def compute_discount(price: float) -> float:
    return price * 0.85
''',
            encoding="utf-8",
        )
        discovered = discover_tests(self.root, ["pkg/pricing.py"])
        self.assertIn("tests/test_pricing.py", discovered)

        # Syntax error check (skip test runner explicitly so we stay dependency-free)
        (self.root / "pkg" / "pricing.py").write_text("def compute_discount(price:\n", encoding="utf-8")
        res = run_check(self.root, skip_tests=True)
        self.assertEqual(res["compile_ok"], 0)
        self.assertEqual(res["compile_total"], 1)
        self.assertTrue(res["compile_errors"])

    def test_run_check_executes_auto_discovered_unittest_pass_and_fail(self) -> None:
        (self.root / "pkg" / "pricing.py").write_text(
            '''def compute_discount(price: float) -> float:
    return round(price * 0.9, 2)
''',
            encoding="utf-8",
        )
        ok_res = run_check(self.root, runner="unittest")
        self.assertEqual(ok_res["compile_ok"], 1)
        self.assertIn("tests/test_pricing.py", ok_res["auto_discovered_tests"])
        self.assertEqual(ok_res["test_verdict"], "PASS")

        (self.root / "pkg" / "pricing.py").write_text(
            '''def compute_discount(price: float) -> float:
    return price * 0.5
''',
            encoding="utf-8",
        )
        fail_res = run_check(self.root, runner="unittest")
        self.assertTrue(fail_res["test_verdict"].startswith("FAIL("))

    def test_protected_path_warning_on_test_or_untracked_file(self) -> None:
        (self.root / "tests" / "test_pricing.py").write_text("# modified test\n", encoding="utf-8")
        (self.root / "temp_scratch.py").write_text("x = 1\n", encoding="utf-8")
        res = run_check(self.root, skip_tests=True)
        warnings = "\n".join(res["protected_warnings"])
        self.assertIn("tests/test_pricing.py", warnings)
        self.assertIn("temp_scratch.py", warnings)

    def test_cli_and_adk_wrapper_json(self) -> None:
        pkg_root = Path(__file__).resolve().parents[1]
        env = {**os.environ, "PYTHONPATH": str(pkg_root), "SWE_WORKSPACE": str(self.root)}
        proc = subprocess.run(
            [sys.executable, "-m", "repo_scout", "locate", "--query", "compute_discount", "--json"],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["matches"][0]["symbol"], "compute_discount")

        wrapper = pkg_root / "skills" / "repo-scout" / "scripts" / "show.py"
        wrap_proc = subprocess.run(
            [sys.executable, str(wrapper), "--name", "compute_discount"],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("return price * 0.9", wrap_proc.stdout)

    def test_mcp_server_initialize_list_and_call(self) -> None:
        init_resp = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "repo-scout")

        list_resp = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tool_names = {t["name"] for t in list_resp["result"]["tools"]}
        self.assertEqual(tool_names, {"locate", "show", "tests", "check"})

        call_resp = handle_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "locate",
                    "arguments": {"query": "compute_discount", "root": str(self.root)},
                },
            }
        )
        text = call_resp["result"]["content"][0]["text"]
        self.assertIn("pkg/pricing.py", text)


if __name__ == "__main__":
    unittest.main()
