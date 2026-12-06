<div align="center">

# 🧭 repo-scout

**Zero-dependency AST/BM25 codebase locator, bounded definition viewer, and git-diff auto-test verifier for compact coding agents (`4B`–`31B`).**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero_(Stdlib)-2ea44f?style=for-the-badge)](pyproject.toml)
[![Languages](https://img.shields.io/badge/Languages-Python_%7C_TS_%2F_JS-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](repo_scout/parsers.py)
[![Protocols](https://img.shields.io/badge/Interfaces-CLI_%E2%80%A2_MCP_%E2%80%A2_ADK-7c3aed?style=for-the-badge)](repo_scout/mcp_server.py)
[![Small Model LB](https://img.shields.io/badge/Kaggle_Private-%2315_%2F_863_(0.0862)-f59e0b?style=for-the-badge)](BENCHMARKS.md)
[![Benchmarks](https://img.shields.io/badge/Evaluated-522_GPU_Runs-ea580c?style=for-the-badge)](BENCHMARKS.md)
[![License](https://img.shields.io/badge/License-Apache_2.0-1e293b?style=for-the-badge)](LICENSE)

[📊 Benchmarks & Raw CSVs](BENCHMARKS.md) • [🚀 Quickstart](#-getting-started) • [🔌 MCP & Ollama](#-getting-started) • [🙏 Upstream Credits](CREDITS.md)

</div>

---

## 📌 Executive Summary

Compact local coding models (`4B`–`31B`) rarely fail from syntax blindness — they burn turn budgets running noisy text greps across unfamiliar repositories, corrupt patches by copying line-number prefixes, accidentally modify protected test suites, or skip verification before finishing.

Most existing code-navigation servers drag in `tree-sitter` native bindings, vector databases, embedding daemons, or Node runtimes that break inside air-gapped sandboxes and slow down local setups.

**`repo-scout`** solves all four failure modes in **pure Python standard library (`0` third-party dependencies)**:
1. **Locate (`locate`)**: Ranks exact functions, classes, and methods via BM25 + camelCase/snake_case sub-tokens + quoted error-phrase boosts across Python and TypeScript/JavaScript.
2. **Inspect (`show`)**: Extracts bounded 1-based line windows for exact symbols (`Class.method`), enforcing repo-root safety and warning against line-prefix copy errors.
3. **Discover Tests (`tests`)**: Finds matching test files and case names (`pytest`/`unittest` in Python, `test()`/`it()`/`describe()` in JS/TS).
4. **Verify (`check`)**: Runs syntax checks (`py_compile` / optional `node --check`), emits `WARNING PROTECT VIOLATION` on modified tests or stray files, and auto-discovers targeted test suites straight from `git diff -U0 HEAD` signatures (`discover_tests()`).

---

## 🏗️ Architecture & Pipeline

```text
                       ┌─────────────────────────────────────────────┐
                       │           Agent & Developer Surfaces        │
                       │  CLI (--json) • stdio MCP • ADK • Ollama    │
                       └──────────────────────┬──────────────────────┘
                                              │
        ┌─────────────────────────┬───────────┴───────────┬─────────────────────────┐
        ▼                         ▼                       ▼                         ▼
┌───────────────┐       ┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│ locate.py     │       │ show.py         │     │ tests_finder.py  │     │ check.py         │
│ BM25 + Exact  │       │ Bounded 1-based │     │ Python + JS/TS   │     │ py_compile +     │
│ Symbol Ranker │       │ Symbol Viewer   │     │ Case Discovery   │     │ discover_tests() │
└───────┬───────┘       └────────┬────────┘     └─────────┬────────┘     └─────────┬────────┘
        │                        │                        │                        │
        └────────────────────────┴───────────┬────────────┴────────────────────────┘
                                             │
                        ┌────────────────────┴────────────────────┐
                        ▼                                         ▼
              ┌───────────────────┐                     ┌───────────────────┐
              │ parsers.py        │                     │ core.py           │
              │ Python `ast`      │                     │ Path-Escape Guard │
              │ TS/JSX/JS Braces  │                     │ Subtoken & Git IO │
              └───────────────────┘                     └───────────────────┘
```

### ⚙️ Engineering Highlights

- **Multi-Language Without Binaries (`repo_scout/parsers.py`):** Uses Python's native `ast` for `.py` (including `@decorator` line bounds) and a clean quote/comment-aware brace scanner for `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs`, and `.cjs` (`class`, `interface`, `type`, `function`, `export const ... =>`, and class methods).
- **Zero-Config Diff Test Discovery (`discover_tests`):** When an agent calls `check` without knowing exact test paths, `repo-scout` parses modified symbol headers from `git diff -U0 HEAD` plus source filename stems to automatically rank and run the highest-signal test file.
- **Guardrail Enforcement Without Prompt Bloat:** Flags protected modifications (`tests/`, `conftest.py`, `pyproject.toml`, `*.test.*`, `*.spec.*`, untracked scratch files) immediately so compact agents revert noise before patch submission.
- **Universal Drop-In (`0` Dependencies):** Works identically via unified CLI, `--json` pipe, `stdio` JSON-RPC 2.0 MCP server (`repo-scout-mcp`), Google ADK `SkillToolset` wrappers (`skills/repo-scout/`), or a local Ollama tool-calling loop (`examples/ollama_scout_agent.py`).

---

## 📊 Empirical Results (`4B` & `31B`, Zero Fine-Tuning / Zero LoRA)

All metrics below are directly reproducible from the [`11` raw CSVs](benchmarks/raw/) (**`522` controlled GPU task runs** on competition Docker `L4` / `L4 x4` sandboxes) via `python benchmarks/summarize.py`.

### 1. Cross-Scale Impact (`repo-scout` Unlocked Higher Solve Rates on Both Weights)

| Track / Model | Baseline | With `repo-scout` | Measured Gain | Weight Training |
|---|---|---|---|---|
| **Gemma 4 E4B (`4B`) — Kaggle Private Small Model LB** | `0.05` Public / `0.06` Private (`59168404`) | **`0.10` Public / `0.0862` Private (`59221381`)** | **`#15 / 863` (Top `1.74%`), tied `#1` Private score¹** | None (`0` LoRA) |
| **Gemma 4 `31B` — Local `L4 x4` Paired** | `5/12` (`41.7%`, `21.4` avg calls) | **`7/12` (`58.3%`, `17.7` avg calls)** | **+16.6 pp solve rate**, `-17.3%` fewer tool calls | None (`0` LoRA) |
| **Gemma 4 `31B` — Kaggle Eval** | `0.12` Public / `0.10` Private (`59065300`) | **`0.15` Public / `0.13` Private (`59269085`²)** | **+0.03 Public / +0.03 Private** on hidden grading | None (`0` LoRA) |

<details>
<summary>Final Private Small Model Leaderboard Context & Public-to-Private Shake-Up</summary>

1. ¹ On Ryan Holbrook's final Private Small Model Prize leaderboard (`Last Updated: 2026-12-04 21:20 UTC`, `863` eligible teams out of `1,765` Public entries), **`0.0862` (`5/58`) was the #1 highest Private score achieved** (`16` teams tied `#1–16` by submission timestamp). **`E4B-scout-v2` (`59221381`) placed `#15 / 863` (Top `1.74%`) with zero fine-tuning and zero LoRA**, outlasting all top-4 Public snapshot entries on Private generalization (`amunozo` `0.12 -> 0.06896` `#36`, `Deomai` `0.12 -> 0.05172` `#196`, `Amanie El-Hajj` `0.10 -> 0.05172` `#109`, `Smart Manoj` `0.10 -> 0.03448` `#382`).
2. ² Submission `59269085` (`31B-scout`) finished scoring after selection lock (`#5,441 / 7,142` overall Private rank across all tracks used pre-lock selections `59221381` and `59065300`). Full tables live in [`BENCHMARKS.md`](BENCHMARKS.md).

</details>

### 2. Three Counter-Intuitive Failure Modes Uncovered in `4B` Ablations

| Experiment | Controlled Comparison | Result | Key Takeaway |
|---|---|---|---|
| **Guardrail Bloat (`v3` vs `v2`)** | Strict enforcement + keyhole warnings vs lean `v2` | `7/18 -> 3/18` (`dev`), `4/18 -> 2/18` (`holdout`) | Heavy workflow guardrails cut `4B` accuracy **in half** (`13.9%` vs `30.6%` on same slices). |
| **Greedy Decoding (`temp=0.0` vs `0.2`)** | `e4b_scout_t0` across `3` runs (`90` rollouts) | `10/36` -> `2/36` -> `1/18` (**`14.4%` pooled**) | Small-slice greedy spikes are misleading (`v2` pooled `19.4%` across `180` rollouts). |
| **Sampling Mismatch & Tool Trim** | `temp=1.0, top_k=64` (`card`) vs lean `nowrite` (`temp=0.2`) | **`8.3%`** (`3/36`, `card`) vs **`22.2%`** (`8/36`, `nowrite`) | `31B` model-card high-temp defaults break `4B` editing; dropping unused `write_file` helps. |

Full per-run tables (`01` through `11`) and methodology live in [`BENCHMARKS.md`](BENCHMARKS.md).

---

## 💻 Integration Interfaces

| Surface | Entrypoint | Dependency Footprint | Best For |
|---|---|---|---|
| **Unified CLI** | `repo-scout` / `python -m repo_scout` | Pure Python `>= 3.10` stdlib | Terminal usage, scripts, `--json` pipelines |
| **Python API** | `from repo_scout import locate_chunks, show_definition, find_tests, run_check` | Zero external packages | Custom eval harnesses & agent loops |
| **Stdio MCP Server** | `repo-scout-mcp` / `python -m repo_scout.mcp_server` | Pure stdlib JSON-RPC `2.0` | Antigravity, Claude Code, Cursor, Gemini CLI |
| **Google ADK Skill** | `skills/repo-scout/SKILL.md` + `scripts/*.py` | Zero external packages | Drop-in `run_skill_script` ADK workflows |
| **Local Ollama Runner** | `examples/ollama_scout_agent.py` | Pure stdlib `urllib.request` | Running `qwen2.5-coder`, `gemma4`, or `llama3.1` locally |

---

## 📂 Project Structure

```text
repo-scout/
├── repo_scout/
│   ├── __init__.py          # Public library API & version export
│   ├── __main__.py          # `python -m repo_scout` runner
│   ├── core.py              # Workspace resolution, path-escape guards, sub-tokenization
│   ├── parsers.py           # Python AST + TS/JSX/JS symbol chunk extractors
│   ├── locate.py            # BM25 + exact identifier + quoted-phrase ranker
│   ├── show.py              # Budget-capped 1-based definition printer
│   ├── tests_finder.py      # Python & JS/TS test file + case discovery
│   ├── check.py             # Syntax validation, protected-path warnings & discover_tests()
│   ├── cli.py               # Unified subcommand dispatcher (`locate|show|tests|check`)
│   └── mcp_server.py        # Pure-stdlib JSON-RPC 2.0 stdio MCP server
├── skills/repo-scout/       # Google ADK `SkillToolset` drop-in wrappers
│   ├── SKILL.md
│   └── scripts/             # `locate.py`, `show.py`, `tests.py`, `check.py`
├── examples/
│   └── ollama_scout_agent.py # Zero-dependency local Ollama tool-calling scout
├── benchmarks/
│   ├── raw/                 # 11 paired GPU evaluation CSV logs (522 task runs)
│   └── summarize.py         # Deterministic aggregator for per-run & pooled metrics
├── tests/                   # Stdlib unittest suite (pytest-discoverable)
│   ├── __init__.py
│   ├── test_repo_scout.py   # Multi-language locate/show/tests & security path checks
│   └── test_check_and_mcp.py # Git diff discovery, guardrails, CLI, ADK wrappers & MCP RPC
├── BENCHMARKS.md            # Complete Kaggle + local GPU benchmark report
├── CITATION.cff             # GitHub "Cite this repository" co-author metadata
├── CREDITS.md               # Core team & upstream Google ADK / Kaggle provenance
├── LICENSE                  # Apache License 2.0
└── pyproject.toml           # PEP 621 package metadata & console entrypoints
```

---

## 📈 Quality & Verification Scorecard

| Check | Scope | Result | Notes |
|---|---|---|---|
| **Automated Test Suite** | Core, TS/JS, Git Diff, CLI, ADK, MCP | `13/13` passing | `python -m unittest discover -v -s tests` (`0` test deps) |
| **Runtime Dependencies** | Production & CLI | `0` third-party packages | Pure Python `>= 3.10` standard library |
| **Path Security** | Repo file inspector (`show` / `check`) | Traversal blocked | Rejects `..` / absolute paths escaping repository root |
| **Protected Edit Guard** | Pre-submit `check` workflow | Active | Flags `tests/`, `test_*.py`, `*.test.*`, configs, scratch files |
| **Benchmark Audit** | All `11` paired GPU CSVs | `522` rollouts verified | Reproducible via `python benchmarks/summarize.py` |

---

## 🚀 Getting Started

### Prerequisites
- **Python**: `3.10` or higher (`git` recommended for `discover_tests()` and status checks; `node` optional for JS syntax verification)

### 1. Run Directly or Install Locally

```bash
git clone https://github.com/buildwithaman01/repo-scout.git
cd repo-scout

# Run straight from source with zero installation:
python -m repo_scout locate --query "calculateGstTotal negative amount"
python -m repo_scout show --name "TaxEngine.calculate_gst_total"
python -m repo_scout tests --name "calculate_gst_total"
python -m repo_scout check

# Or install editable console commands (`repo-scout` and `repo-scout-mcp`):
pip install -e .
repo-scout locate --query "fetchPatientReport" --json
```

### 2. Wire Into Any MCP Host (`Claude Code`, `Cursor`, `Antigravity`)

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

### 3. Run With Local Ollama (`http://localhost:11434`)

```bash
# Offline BM25+AST localization smoke test (no running Ollama needed):
python examples/ollama_scout_agent.py --dry-run "discover_tests WARNING PROTECT"

# Live local tool-calling scout (works with qwen2.5-coder, gemma4, llama3.1, etc.):
python examples/ollama_scout_agent.py --model qwen2.5-coder:latest "Where are protected test edits flagged?"
```

### 4. Verify Tests & Reproduce Benchmark Tables

```bash
python -m unittest discover -v -s tests
python benchmarks/summarize.py
```

---

## 👨‍💻 Engineering Team & Provenance

| Contributor | GitHub | Contribution |
|---|---|---|
| **Aman Kumar Singh** | [@buildwithaman01](https://github.com/buildwithaman01) | Architecture, `repo-scout` package refactor (TS/JS, CLI, stdio MCP, Ollama runner), competition strategy & submissions |
| **Monalisa Nayak** | [@codewithmonalisa01](https://github.com/codewithmonalisa01) | Co-architect & GPU evaluation lead (paired holdout `E4B` ablations and `GPU L4 x4` `31B` verification runs) |

- **Upstream Community Attribution:** [`CREDITS.md`](CREDITS.md) documents upstream Google DeepMind ADK harnesses, `ryanholbrook` starter/small-model leaderboards, `purnimapathak15`'s 72-task scorable benchmark, and public community `repo-scout` / `blackcat` roots alongside our own extensions.
- **Citation & Metadata:** See [`CITATION.cff`](CITATION.cff) (GitHub **"Cite this repository"** sidebar) and [`pyproject.toml`](pyproject.toml).
- **License:** [Apache License 2.0](LICENSE)

<div align="center">
  <sub>Built for compact, offline, and local-first coding agents by <a href="https://github.com/buildwithaman01"><b>Aman Kumar Singh</b></a> &amp; <a href="https://github.com/codewithmonalisa01"><b>Monalisa Nayak</b></a> • #15 / 863 Private Small Model LB (`0.0862`) • Verified on 522 paired GPU runs.</sub>
</div>
