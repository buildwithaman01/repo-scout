# Empirical Benchmarks (`4B` vs `31B`, Zero Fine-Tuning / Zero LoRA)

All raw paired task logs live in [`benchmarks/raw/`](benchmarks/raw/) and can be re-aggregated locally anytime with:

```bash
python benchmarks/summarize.py
```

Every comparison below ran **side-by-side inside the same competition Docker sandbox (`L4` for `E4B`, `L4 x4` for `31B`)** on balanced interleaved splits of `fastapi` and `rich` issues from the 72 scorable public tasks (`budget = 28 tool calls, 8 minutes per task`, zero fine-tuning, zero LoRA adapters).

---

## 1. Official Kaggle Standings & Final Private Results

| Ref | Label | Model | Weight Training | Public Score | Private Score | Status (`2026-12-06`) |
|---|---|---|---|---|---|---|
| `58994788` | `E4B v1` | `gemma-4-e4b-it-qat-w4a16-ct` | None | `0.00` | `0.00` | Complete |
| `59168404` | `E4B v2` baseline (9 tools, `think=0`) | `gemma-4-e4b-it-qat-w4a16-ct` | None | `0.05` | `0.06` | Complete |
| `59221381` | **`E4B-scout-v2`** (`5` tools + `repo-scout`, `think=2048`) | `gemma-4-e4b-it-qat-w4a16-ct` | **None (0 LoRA)** | **`0.10`** | **`0.0862` (`0.08`)** | **Complete (Final Pick #1 → Small-LB `#15 / 863`)** |
| `59065300` | `31B` initial baseline | `gemma-4-31b-it-qat-w4a16-ct` | None | `0.12` | `0.10` | Complete (Final Pick #2 → Overall `#5,441 / 7,142`) |
| `59269085` | **`31B-scout`** (`6` tools + `repo-scout`, `think=4096`) | `gemma-4-31b-it-qat-w4a16-ct` | **None (0 LoRA)** | **`0.15`** | **`0.13`** | Complete (scored post-selection; `submitted 2026-12-02 19:51 UTC`) |

### Final Private Small Model Leaderboard (`863` Eligible Teams, `Top 1.74%`)
From `ryanholbrook/gemma-4-developer-agent-small-model-leaderboard` (`Last Updated: 2026-12-04 21:20 UTC`, filtered from `1,765` Public entries to `863` eligible selected Small Model teams):

| Private Score (`58` Tasks) | Eligible Teams | Rank Span | Note |
|---|---|---|---|
| **`0.0862` (`5/58`)** | **`16` teams** | **`#1 – #16`** | **Highest Private score achieved (`Aman Kumar Singh` at `#15`, zero LoRA)** |
| `0.06896` (`4/58`) | `85` teams | `#17 – #101` | Includes Public `#1` `amunozo` (`#36`) |
| `0.05172` (`3/58`) | `270` teams | `#102 – #371` | Includes Public `#2` `Deomai` (`#196`) & `#3` `Amanie El-Hajj` (`#109`) |
| `0.03448` (`2/58`) | `331` teams | `#372 – #702` | Includes Public `#4` `Smart Manoj` (`#382`) |
| `0.01724` (`1/58`) | `116` teams | `#703 – #818` | — |
| `0.0000` (`0/58`) | `45` teams | `#819 – #863` | — |

**Public-to-Private Generalization Validation:** Notice that all top-4 entries from the Dec 1 Public snapshot fell on the unseen Private tasks (`amunozo` `0.12 -> 0.06896`, `Deomai` `0.12 -> 0.05172`, `Amanie El-Hajj` `0.10 -> 0.05172`, `Smart Manoj` `0.10 -> 0.03448`). By explicitly testing against overfitting in local ablations (rejecting the greedy `temp=0.0` mirage and bloated `v3` guardrails), **`E4B-scout-v2` (`59221381`) held `0.0862` Private — finishing `#15 / 863` (Top `1.74%`) and tied for #1 highest Private score on the entire Small Model track** (ranked `#15` by earliest-submission timestamp tie-break behind `Jabrail` at `#1` and `We can't post train` at `#2`). Meanwhile `31B-scout` (`59269085`) improved our hidden Kaggle `31B` score from `0.12 -> 0.15` Public and **`0.10 -> 0.13` Private** (completing after selection lock left official all-track rank at `#5,441 / 7,142`).

---

## 2. Paired GPU Ablations (`522` Task Rollouts Across `11` Runs)

### Run-by-Run Table

| Raw CSV | Arm | Solved | Pass Rate | Empty Patches | Avg Calls | Avg Seconds | Focus Variable |
|---|---|---|---|---|---|---|---|
| `01_e4b_baseline_vs_scout_12tasks.csv` | `e4b_champ_scout` | `4/12` | `33.3%` | `1` | `9.7` | `95.5` | `+repo-scout` (`think=2048`) |
| `01_e4b_baseline_vs_scout_12tasks.csv` | `e4b_champ_v4` | `3/12` | `25.0%` | `1` | `11.5` | `109.1` | Lean 5-tool (`think=4096`) |
| `01_e4b_baseline_vs_scout_12tasks.csv` | `e4b_champ_2048_pinned` | `3/12` | `25.0%` | `0` | `9.1` | `82.2` | Lean 5-tool (`think=2048`, pinned issue) |
| `01_e4b_baseline_vs_scout_12tasks.csv` | `e4b_v2_queued` | `2/12` | `16.7%` | `1` | `18.8` | `147.7` | `0.05` Public baseline (9 tools, `think=0`) |
| `02_e4b_scout_v1_vs_v2_18tasks.csv` | **`e4b_champ_scout_v2`** | **`5/18`** | **`27.8%`** | `1` | `11.2` | `115.6` | Auto `discover_tests` + `WARNING PROTECT` |
| `02_e4b_scout_v1_vs_v2_18tasks.csv` | `e4b_champ_scout` | `2/18` | `11.1%` | `1` | `9.0` | `96.4` | Manual `check.py --tests` |
| `03_e4b_v2_vs_v3_guardrails_18tasks.csv` | **`e4b_champ_scout_v2`** | **`7/18`** | **`38.9%`** | `1` | `8.8` | `81.2` | Lean workflow prompt |
| `03_e4b_v2_vs_v3_guardrails_18tasks.csv` | `e4b_champ_scout_v3` | `3/18` | `16.7%` | `2` | `9.4` | `103.3` | Stricter guardrails / warnings |
| `04_e4b_v2_vs_v3_holdout_18tasks.csv` | **`e4b_champ_scout_v2`** | **`4/18`** | **`22.2%`** | `0` | `8.8` | `94.0` | Holdout verification (`18:36`) |
| `04_e4b_v2_vs_v3_holdout_18tasks.csv` | `e4b_champ_scout_v3` | `2/18` | `11.1%` | `3` | `11.4` | `124.2` | Stricter guardrails (`-50%` again!) |
| `05_e4b_v2_think_2048_vs_4096_18tasks.csv` | `e4b_champ_scout_v2` | `4/18` | `22.2%` | `1` | `10.1` | `100.3` | `thinking_budget = 2048` |
| `05_e4b_v2_think_2048_vs_4096_18tasks.csv` | `e4b_scout_4096` | `4/18` | `22.2%` | `2` | `9.6` | `86.7` | `thinking_budget = 4096` |
| `06_e4b_temp_0_vs_02_slice1_36tasks.csv` | `e4b_scout_t0` | `10/36` | `27.8%` | `4` | `9.3` | `100.0` | `temperature = 0.0` (slice 1) |
| `06_e4b_temp_0_vs_02_slice1_36tasks.csv` | `e4b_champ_scout_v2` | `7/36` | `19.4%` | `4` | `11.5` | `132.4` | `temperature = 0.2` (slice 1) |
| `07_e4b_temp_0_vs_02_slice2_36tasks.csv` | `e4b_scout_t0` | `2/36` | `5.6%` | `4` | `10.5` | `111.4` | `temperature = 0.0` (slice 2) |
| `07_e4b_temp_0_vs_02_slice2_36tasks.csv` | `e4b_champ_scout_v2` | `2/36` | `5.6%` | `3` | `10.7` | `121.3` | `temperature = 0.2` (slice 2) |
| `08_e4b_temp_0_think_sweep_18tasks.csv` | `e4b_t0_4096` | `3/18` | `16.7%` | `2` | `9.0` | `97.8` | `temp = 0.0, think = 4096` |
| `08_e4b_temp_0_think_sweep_18tasks.csv` | `e4b_t0_1024` | `2/18` | `11.1%` | `2` | `11.6` | `117.4` | `temp = 0.0, think = 1024` |
| `08_e4b_temp_0_think_sweep_18tasks.csv` | `e4b_scout_t0` | `1/18` | `5.6%` | `3` | `9.9` | `94.9` | `temp = 0.0, think = 2048` collapse |
| `09_e4b_nowrite_and_card_slice1_18tasks.csv` | **`e4b_v2_nowrite`** | **`5/18`** | **`27.8%`** | `1` | `10.1` | `117.6` | Drop `write_file` (`temp=0.2`) |
| `09_e4b_nowrite_and_card_slice1_18tasks.csv` | `e4b_champ_scout_v2` | `3/18` | `16.7%` | `2` | `11.9` | `105.6` | Reference (`with write_file`) |
| `09_e4b_nowrite_and_card_slice1_18tasks.csv` | `e4b_v2_card` | `2/18` | `11.1%` | `5` | `9.8` | `119.6` | `temperature = 1.0, top_k = 64` |
| `10_e4b_nowrite_and_card_slice2_18tasks.csv` | `e4b_v2_nowrite` | `3/18` | `16.7%` | `5` | `9.1` | `103.3` | Drop `write_file` (holdout) |
| `10_e4b_nowrite_and_card_slice2_18tasks.csv` | `e4b_champ_scout_v2` | `3/18` | `16.7%` | `2` | `10.4` | `121.5` | Reference (holdout) |
| `10_e4b_nowrite_and_card_slice2_18tasks.csv` | `e4b_v2_card` | `1/18` | `5.6%` | `3` | `10.1` | `115.1` | `temperature = 1.0` hurts `4B` |
| **`11_31b_champ_vs_scout_l4x4_12tasks.csv`** | **`31b_scout`** | **`7/12`** | **`58.3%`** | `3` | `17.7` | `413.7` | **`31B` + `repo-scout` (`L4 x4`)** |
| `11_31b_champ_vs_scout_l4x4_12tasks.csv` | `31b_champ` | `5/12` | `41.7%` | `3` | `21.4` | `347.3` | `31B` baseline without `repo-scout` |

---

## 3. Four Practical Lessons From Controlled Negative & Positive Data

1. **Tooling transfers across scales even when prompts and sampling don't (`+16.6pp` local & `0.10 -> 0.13` Private on `31B`, `#15 / 863` Private Small Model finish at `0.0862` on `4B`):**
   Giving compact models deterministic AST/BM25 chunk ranking plus automatic diff-based `discover_tests()` cut `31B` mean tool calls (`21.4 -> 17.7`) while raising `31B` local resolution from `5/12` (`41.7%`) to **`7/12` (`58.3%`)** and hidden Kaggle scores on **both** `E4B` (`0.05 -> 0.10` Public / `0.06 -> 0.0862` Private) and `31B` (`0.12 -> 0.15` Public / `0.10 -> 0.13` Private) without touching weights.
2. **Guardrail bloat halves a `4B` agent's solve rate (`v3` regression):**
   Tightening workflow rules and extra enforcement (`e4b_champ_scout_v3`) cut resolution in half on **both** dev (`7/18 -> 3/18`) and holdout (`4/18 -> 2/18`) sets — `5/36` (`13.9%`) pooled vs `11/36` (`30.6%`) on the same two slices for `v2`.
3. **Greedy `temperature = 0.0` fools small-sample benchmarks:**
   `e4b_scout_t0` briefly surged to `10/36` (`27.8%`) on slice 1, then collapsed to `2/36` (`5.6%`) on slice 2 and `1/18` (`5.6%`) in the sweep — pooling `13/90` (`14.4%`, `11` empty patches) vs `e4b_champ_scout_v2`'s `35/180` (`19.4%`).
4. **Model-card high-temp sampling (`temperature = 1.0, top_k = 64`) breaks `4B` tool editing:**
   Across `36` paired tasks (`09` + `10`), `e4b_v2_card` collapsed to **`3/36` (`8.3%`, `8` empty patches)**, whereas dropping unused `write_file` at `temperature = 0.2` (`e4b_v2_nowrite`) reached **`8/36` (`22.2%`)** vs `6/36` (`16.7%`) for `v2`.
