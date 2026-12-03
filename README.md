# repo-scout

**Zero-dependency Python-stdlib AST/BM25 codebase locator, bounded definition viewer, and git-diff auto-test verifier for compact coding agents (`4B`–`31B` on Ollama, vLLM, Google ADK, and MCP).**

- **Zero external runtime dependencies** (Python `>= 3.10` standard library only — no tree-sitter binaries, vector DBs, or daemon servers)
- **Multi-language symbol indexing:** Python (`ast`) + TypeScript / JSX / JavaScript (`.ts`, `.tsx`, `.js`, `.jsx`, `.mjs`, `.cjs`)
- **Diff-aware verification (`check`):** compiles edited files (`py_compile` / `node --check`), warns immediately on protected test/config modifications (`WARNING PROTECT VIOLATION`), and auto-discovers targeted test suites from `git diff` signatures when `--tests` is omitted
- **Runs everywhere:** CLI (`repo-scout`), Python library, **stdio MCP server** (`repo-scout-mcp`), Google ADK `SKILL.md` drop-in, and pure-stdlib **Ollama** local agent loop (`examples/ollama_scout_agent.py`)

---

## Why `repo-scout` Exists (Empirical Proof)

Compact local coding models (`4B`–`31B`) rarely fail from lack of Python knowledge — they burn their tool budget searching big repos with blind `grep`s, copy formatted line-number prefixes into edits, accidentally touch protected test files, or forget to run targeted tests before submitting.

Across **522 controlled GPU rollouts (`L4` / `L4 x4`)** in the Gemma 4 Developer Agent benchmark (see [`BENCHMARKS.md`](BENCHMARKS.md) and [`benchmarks/raw/`](benchmarks/raw/)):

- **Zero fine-tuning / zero LoRA (`4B` `E4B`):** Paired with a lean 5-tool loop, `repo-scout` doubled our Kaggle Public LB score (`0.05` -> `0.10`, `0.06 -> 0.08` Private; submission `59221381`), reaching the **`0.10` Public score tier** (behind only `2` teams at `0.12`, Ranks `#3–49` tied across `1,765` small-model teams) while several published SFT/LoRA distillation runs scored worse than base weights.
- **Scales cleanly to `31B`:** Lifted `GPU L4 x4` paired solve rate from `5/12` (`41.7%`) to **`7/12` (`58.3%`)** while cutting average tool calls (`21.4` -> `17.7`), and improved our hidden Kaggle `31B` run (`59269085`) from `0.12 -> 0.15` Public and **`0.10 -> 0.13` Private** (`59065300` -> `59269085`).
- **Exposes critical compact-agent failure modes:** Stricter workflow guardrails (`v3`) halved `4B` solve rate (`38.9% -> 16.7%` and `22.2% -> 11.1%` holdout), greedy `temp=0.0` pooled worse (`14.4%` vs `19.4%`), and `temp=1.0, top_k=64` collapsed `4B` to `8.3%`.

Full tables, submission audit, and reproducible summary script are in [`BENCHMARKS.md`](BENCHMARKS.md) and [`CREDITS.md`](CREDITS.md).

---

## Quickstart

### 1. CLI (Zero Install or Editable Install)

```bash
# Run straight from repo root with zero pip installs:
python -m repo_scout locate --query "calculateGstTotal negative amount"
python -m repo_scout show --name "TaxEngine.calculate_gst_total"
python -m repo_scout tests --name "calculate_gst_total"
python -m repo_scout check

# Or install locally:
pip install -e .
repo-scout locate --query "fetchPatientReport" --json
```

### 2. Local Ollama Agent (`http://localhost:11434`, Zero External Deps)

```bash
# Dry-run BM25+AST localization without calling Ollama:
python examples/ollama_scout_agent.py --dry-run "discover_tests WARNING PROTECT"

# Run tool-calling loop with local Ollama (e.g. qwen2.5-coder or gemma4):
python examples/ollama_scout_agent.py --model qwen2.5-coder:latest "Where are protected test edits flagged?"
```

### 3. Stdio MCP Server (Claude Code / Cursor / Antigravity / Custom Hosts)

Point any MCP host at:

```json
{
  "mcpServers": {
    "repo-scout": {
      "command": "python",
      "args": ["-m", "repo_scout.mcp_server"]
    }
  }
}
```

Exposes `locate`, `show`, `tests`, and `check` over standard line-delimited JSON-RPC 2.0 `stdio`.

### 4. Google ADK `SkillToolset` Drop-In

The `skills/repo-scout/` directory follows the ADK skill convention (`SKILL.md` + `scripts/{locate,show,tests,check}.py`), delegating cleanly to `repo_scout` with zero duplicated parser/ranking code.

---

## Repository Layout

```text
repo-scout/
├── repo_scout/
│   ├── core.py          # Workspace root, path traversal guard, identifiers, file walker
│   ├── parsers.py       # Python AST + TypeScript/JS symbol chunkers
│   ├── locate.py        # BM25 + exact identifier + quoted-phrase ranker
│   ├── show.py          # Budget-capped 1-based definition viewer
│   ├── tests_finder.py  # Python & JS/TS test file + case discovery
│   ├── check.py         # Syntax check, protected-file guard, diff-based auto-tests
│   ├── cli.py           # Unified `repo-scout` CLI (--json supported)
│   └── mcp_server.py    # Pure-stdlib JSON-RPC stdio MCP server
├── skills/repo-scout/   # Google ADK Skill wrapper (SKILL.md + scripts/)
├── examples/            # Runnable zero-dep Ollama tool-calling scout script
├── benchmarks/
│   ├── raw/             # 11 raw paired CSV logs (522 GPU rollouts)
│   └── summarize.py     # Prints exact per-run & pooled metrics from raw CSVs
├── tests/               # Stdlib unittest suite (also pytest-compatible)
├── BENCHMARKS.md        # Verified competition & local GPU ablation write-up
└── CREDITS.md           # Full competition & community provenance
```

---

## Running Tests & Reproducing Benchmark Totals

```bash
python -m unittest discover -v -s tests
python benchmarks/summarize.py
```

---

## License & Author

Licensed under the [Apache License 2.0](LICENSE). Refactored and maintained by **Aman Kumar Singh** ([buildwithaman01](https://github.com/buildwithaman01)), with full attribution to upstream Google ADK / Kaggle community baselines in [`CREDITS.md`](CREDITS.md).
