"""Reproduce every paired ablation metric cleanly from `benchmarks/raw/*.csv`."""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path


def summarize(raw_dir: Path | None = None) -> None:
    target = raw_dir or Path(__file__).resolve().parent / "raw"
    csv_files = sorted(target.glob("*.csv"))
    pooled: dict[str, dict[str, float]] = defaultdict(
        lambda: {"n": 0, "solved": 0, "empty": 0, "calls": 0, "sec": 0.0, "runs": 0}
    )

    for path in csv_files:
        by_agent: dict[str, list[dict[str, str]]] = defaultdict(list)
        with path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                by_agent[row["agent"]].append(row)
        print(f"=== {path.name} ===")
        for agent, rows in by_agent.items():
            n = len(rows)
            solved = sum(r["resolved"] == "True" for r in rows)
            empty = sum(int(r["patch_bytes"]) == 0 for r in rows)
            calls = sum(int(r["tool_calls"]) for r in rows)
            sec = sum(float(r["seconds"]) for r in rows)
            p = pooled[agent]
            p["n"] += n
            p["solved"] += solved
            p["empty"] += empty
            p["calls"] += calls
            p["sec"] += sec
            p["runs"] += 1
            print(
                f"  {agent:22s} solved={solved:2d}/{n:2d} ({100*solved/n:5.1f}%)  "
                f"empty={empty:2d}  avg_calls={calls/n:4.1f}  avg_s={sec/n:5.1f}"
            )

    total_rollouts = int(sum(v["n"] for v in pooled.values()))
    print(f"\n=== POOLED BY AGENT (total_rollouts={total_rollouts}) ===")
    for agent, p in sorted(pooled.items()):
        n = int(p["n"])
        print(
            f"  {agent:22s} solved={int(p['solved']):2d}/{n:3d} ({100*p['solved']/n:5.1f}%)  "
            f"empty={int(p['empty']):2d}  avg_calls={p['calls']/n:4.1f}  "
            f"avg_s={p['sec']/n:5.1f}  runs={int(p['runs'])}"
        )


if __name__ == "__main__":
    summarize()
