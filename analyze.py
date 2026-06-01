"""
Aggregate ~400 WorldQuant BRAIN alpha simulations into one honest picture.

These alphas are formulaic signals (FASTEXPR) simulated on WorldQuant's platform
over USA TOP3000, 2019-2023. Each simulation returns in-sample metrics plus a
set of platform "checks" — including a sub-universe Sharpe test, which is the
closest thing here to out-of-sample robustness.

This script does NOT re-run any backtest (that happens on WQ's servers against
proprietary data). It aggregates the results I already collected and applies a
disciplined selection gate, because the point of this repo is the *selection
methodology*, not a single cherry-picked number.

Outputs:
  results/summary.json     — the full funnel + distribution stats
  results/leaderboard.csv  — survivors ranked by sub-universe Sharpe

Run:
  python analyze.py
"""

import csv
import glob
import json
import os
import statistics as stats

RAW_GLOB = os.path.join(os.path.dirname(__file__), "data", "raw", "simulation_results*.json")
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")

# Selection gate. A signal must clear ALL of WorldQuant's platform checks AND
# hold up on a different (sub) universe than the one it was scored on. The
# sub-universe bar is deliberately strict — it's the cheapest available proxy
# for "does this survive when the data changes underneath it?"
MIN_SUB_UNIVERSE_SHARPE = 1.0


def _num(x):
    return x if isinstance(x, (int, float)) else None


def load_unique_alphas() -> dict:
    """Load every simulation, dedupe by expression, keep the richest record."""
    alphas = {}
    for path in sorted(glob.glob(RAW_GLOB)):
        try:
            records = json.load(open(path))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(records, list):
            continue
        for a in records:
            if not isinstance(a, dict):
                continue
            expr = a.get("expr") or a.get("regular", {}).get("code")
            if not expr:
                continue
            prev = alphas.get(expr)
            # Prefer the record that actually carries a Sharpe / checks.
            if prev is None or (_num(a.get("sharpe")) is not None and _num(prev.get("sharpe")) is None):
                alphas[expr] = a
    return alphas


def check_pass_rates(alphas: dict) -> dict:
    """For each WQ check, what fraction of alphas that ran it passed?"""
    tally = {}
    for a in alphas.values():
        for check, verdict in (a.get("checks") or {}).items():
            t = tally.setdefault(check, {"PASS": 0, "FAIL": 0, "other": 0})
            if verdict in ("PASS", "FAIL"):
                t[verdict] += 1
            else:
                t["other"] += 1
    return {
        c: {**t, "pass_rate": round(t["PASS"] / max(t["PASS"] + t["FAIL"], 1), 3)}
        for c, t in tally.items()
    }


def passes_gate(a: dict) -> bool:
    sub = _num(a.get("sub_sr"))
    return bool(a.get("all_pass")) and sub is not None and abs(sub) >= MIN_SUB_UNIVERSE_SHARPE


def main():
    os.makedirs(RESULTS_DIR, exist_ok=True)
    alphas = load_unique_alphas()
    vals = list(alphas.values())

    sharpes = [s for a in vals if (s := _num(a.get("sharpe"))) is not None]
    survivors = [a for a in vals if passes_gate(a)]
    survivors.sort(key=lambda a: abs(_num(a.get("sub_sr")) or 0), reverse=True)

    summary = {
        "unique_alphas_tested": len(alphas),
        "with_sharpe": len(sharpes),
        "sharpe": {
            "max": round(max(sharpes), 2),
            "median": round(stats.median(sharpes), 2),
            "min": round(min(sharpes), 2),
        },
        "passed_all_wq_checks": sum(1 for a in vals if a.get("all_pass") is True),
        "passed_selection_gate": len(survivors),
        "gate": f"all_pass AND |sub_universe_sharpe| >= {MIN_SUB_UNIVERSE_SHARPE}",
        "check_pass_rates": check_pass_rates(alphas),
    }

    with open(os.path.join(RESULTS_DIR, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    # Note: the raw FASTEXPR formulas are intentionally NOT exported — they're
    # WorldQuant platform output. This repo shares the methodology and metrics,
    # not the verbatim signals.
    cols = ["name", "sharpe", "sub_sr", "fitness", "turnover", "drawdown", "returns"]
    with open(os.path.join(RESULTS_DIR, "leaderboard.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for a in survivors:
            w.writerow({c: a.get(c) for c in cols})

    # Console report
    print(f"Unique alphas tested:      {summary['unique_alphas_tested']}")
    print(f"Passed all WQ checks:      {summary['passed_all_wq_checks']}")
    print(f"Passed selection gate:     {summary['passed_selection_gate']}")
    print(f"  (gate = {summary['gate']})")
    print(f"Sharpe (IS): max {summary['sharpe']['max']}  median {summary['sharpe']['median']}  min {summary['sharpe']['min']}")
    print(f"\nTop {min(10, len(survivors))} survivors by sub-universe Sharpe:")
    print(f"{'IS_SR':>6} {'sub_SR':>6} {'fit':>5} {'turn':>6}  name")
    for a in survivors[:10]:
        print(f"{a.get('sharpe'):>6} {a.get('sub_sr'):>6} {a.get('fitness'):>5} {a.get('turnover'):>6}  {str(a.get('name'))[:46]}")
    print(f"\nWrote results/summary.json and results/leaderboard.csv")


if __name__ == "__main__":
    main()
