"""Zero-dependency codebase scout, AST/symbol locator, and verification toolkit."""

from repo_scout.check import discover_tests, run_check
from repo_scout.core import is_test_path, tokenize_identifier, workspace_root
from repo_scout.locate import locate_chunks
from repo_scout.show import show_definition
from repo_scout.tests_finder import find_tests

__all__ = [
    "discover_tests",
    "find_tests",
    "is_test_path",
    "locate_chunks",
    "run_check",
    "show_definition",
    "tokenize_identifier",
    "workspace_root",
]

__version__ = "0.1.0"
