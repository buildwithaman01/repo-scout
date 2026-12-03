---
name: repo-scout
description: Zero-dependency AST/BM25 code locator (scripts/locate.py), bounded exact-line viewer (scripts/show.py), test finder (scripts/tests.py), and diff-aware verifier (scripts/check.py) across Python and TypeScript/JavaScript.
---
# repo-scout
- `scripts/locate.py` (`args` key `query`): BM25+AST/symbol ranker across source files.
- `scripts/show.py` (`args` key `name`, optional `path`): prints exact 1-based lines safely within budget.
- `scripts/tests.py` (`args` key `name`): lists matching Python and JS/TS test files and test cases.
- `scripts/check.py` (`args` optional `files`, `tests`, `k`): checks syntax, guards protected test/config paths, and runs targeted tests (auto-discovering from `git diff` if `tests` is omitted).
