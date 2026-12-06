# Credits & Provenance

`repo-scout` originated during hands-on engineering work in the **Google — The Gemma 4 Developer Agent Competition** (`gemma-4-developer-agent`, closed December 2, 2026) and was refactored into a multi-language open-source package for local/offline coding agents (`Ollama`, `vLLM`, `Google ADK`, and `MCP`).

## Core Team & Co-Authors

| Contributor | GitHub | Role |
|---|---|---|
| **Aman Kumar Singh** | [@buildwithaman01](https://github.com/buildwithaman01) | Architecture, `repo-scout` package refactor (TS/JS, CLI, stdio MCP, Ollama runner), competition strategy & submissions |
| **Monalisa Nayak** | [@codewithmonalisa01](https://github.com/codewithmonalisa01) | Co-architect & GPU evaluation lead (paired holdout `E4B` ablations and `GPU L4 x4` `31B` verification runs) |

## Upstream & Competition Roots Acknowledged

- **Google DeepMind / Google ADK Competition Team:** Official offline quantized Gemma 4 checkpoints (`gemma-4-e4b-it-qat-w4a16-ct`, `gemma-4-31b-it-qat-w4a16-ct`), ADK YAML skill runtime (`run_skill_script`), and Docker SWE evaluation harness.
- **Ryan Holbrook (`ryanholbrook`):** Starter agent architecture (`getting-started-gemma-4-developer-agent`) and the Small Model Prize public tracking leaderboard (`gemma-4-developer-agent-small-model-leaderboard`).
- **Purnima Pathak (`purnimapathak15`):** Public identification of the **72 locally scorable tasks** (`score-gemma4-agent-on-72-scorable-tasks`, separating scorable tasks where gold passes and empty fails from unbuildable/trivial tasks in the 129-task dev split) and the `0.41–0.46` local-to-LB calibration ratio baseline.
- **Public Community Baselines (`g4-blackcat-e4b`, `what-moved-the-score-and-what-didn-t-e4b-31b`, `score-gemma4-agent-on-72-scorable-tasks`):**
  - Early `repo-scout` ADK script pattern (`locate.py`, `show.py`, `tests.py`, manual `check.py` with `blackcat` sub-agent architecture).
  - Controlled empirical evidence on LoRA distillation failures (`31B -> E4B` SFT/LoRA/DPO losing to un-fine-tuned `E4B`) from public write-ups (`what-moved-the-score-and-what-didn-t-e4b-31b`).

## What This Repository Contributed & Built

- **`v2` Harness & Tool Evolution (Zero Fine-Tuning / Zero LoRA):**
  - Eliminated slow sub-agent wrapper overhead for `4B` inside tight `28`-call / `8`-minute envelopes.
  - Added **git-diff hunk & filename needle `discover_tests()` auto-discovery** to `check.py` so compact models still run targeted regression checks even when omitting `--tests`.
  - Added regex **protected-file / untracked-scratch-file warnings (`WARNING PROTECT VIOLATION`)** to catch test edits before submission grading.
- **522 Paired Local `L4` / `L4 x4` GPU Benchmark Rollouts:**
  - `11` controlled side-by-side runs (`10` on `E4B`, `1` on `31B`) isolating guardrail density, `thinking_budget`, `temperature` (`0.0` vs `0.2` vs `1.0`), `write_file` removal, and `repo-scout` impact (`benchmarks/raw/*.csv`).
- **Open-Source Standalone Package (`0.1.0`):**
  - Refactored duplicated helper logic across 4 scripts into shared pure-stdlib Python (`repo_scout/core.py`, `parsers.py`, `locate.py`, `show.py`, `tests_finder.py`, `check.py`).
  - Added **TypeScript / JSX / JavaScript** symbol extraction (`interface`, `type`, functions, arrow exports, class methods).
  - Added unified CLI (`repo-scout` + `--json`), zero-dep **stdio MCP server** (`repo-scout-mcp`), Google ADK `SKILL.md` wrappers, local **Ollama** tool-calling runner (`examples/ollama_scout_agent.py`), and `unittest` test suite.
