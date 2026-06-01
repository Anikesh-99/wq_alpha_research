# WorldQuant BRAIN alpha research

A disciplined post-mortem of ~400 alpha simulations I ran on WorldQuant's BRAIN
platform. The point of this repo is **not** "here are some high-Sharpe formulas."
It's the selection methodology: how I searched a large space of signals, how I
avoided fooling myself, and what actually survived a robustness gate.

```
259 unique alphas tested
   │
   ├─ 32 passed every WorldQuant platform check
   │
   └─ 30 also held up on a different (sub) universe   ← the survivors
```

## What an "alpha" is here

Each alpha is a formulaic signal in WorldQuant's FASTEXPR language, simulated
over US equities (TOP3000 universe, 2019–2023, delay-1, sub-industry
neutralized). The platform returns in-sample metrics (Sharpe, fitness, turnover,
drawdown) and a battery of checks. I did not run these backtests locally — they
execute on WorldQuant's servers against proprietary data. This repo aggregates
the results I collected and applies my own selection discipline on top.

`analyze.py` reads raw simulation results from `data/raw/`, dedupes by
expression, and writes `results/summary.json` and `results/leaderboard.csv`.
No dependencies — standard library only:

```bash
python analyze.py
```

> **Note:** the raw WorldQuant simulation files and the verbatim FASTEXPR
> formulas are **not** included here — they're platform output covered by WQ's
> terms. This repo shares the methodology and the aggregate metrics. The
> committed `results/` are from my own run; drop your own sims in `data/raw/` to
> reproduce the pipeline.

## How I avoided fooling myself

When you test hundreds of signals, some will look great by pure chance — the
multiple-comparisons problem. Ranking by in-sample Sharpe and presenting the top
one would be exactly the wrong thing to do. Three guards instead:

1. **A robustness gate, not a max.** A signal only counts if it passed *all* of
   WorldQuant's checks **and** kept a sub-universe Sharpe ≥ 1.0 — i.e. it still
   worked on a different slice of names than the one it was scored on. The
   sub-universe test is the cheapest available proxy for out-of-sample.

2. **Report the whole distribution.** Median in-sample Sharpe across the 259 was
   **0.64** (max 2.10, min −1.66). Most ideas were mediocre or worse. The
   funnel, not the winner, is the honest summary.

3. **Prefer convergence over outliers.** I trust a *family* of related signals
   that all survive far more than one lucky formula (see below).

## The funnel: which checks killed ideas

| Check | Pass rate | Reading |
|-------|-----------|---------|
| `LOW_FITNESS` | 21% | The real bottleneck — most signals weren't tradeable (return/turnover too weak) |
| `LOW_SHARPE` | 32% | Most ideas had weak risk-adjusted return |
| `LOW_SUB_UNIVERSE_SHARPE` | 68% | Robustness across universes thinned the rest |
| `CONCENTRATED_WEIGHT` | 73% | A few alphas leaned on too few names |
| `LOW/HIGH_TURNOVER`, `MATCHES_COMPETITION` | 100% | Never the binding constraint |

Fitness — WorldQuant's blend of Sharpe, returns, and turnover — was what
separated "interesting in-sample" from "actually tradeable."

## What survived: one effect, many expressions

Of the 30 survivors, **18 are explicitly volume-weighted intraday reversal**, and
most of the remaining 12 are also reversal-based (close-to-close, multi-lookback).
The search converged on a single, well-documented anomaly: **short-term reversal**,
strongest when weighted by volume and neutralized within sub-industry.

Top survivors by sub-universe Sharpe (full table in `results/leaderboard.csv`):

| Name | IS Sharpe | Sub-univ Sharpe | Fitness | Turnover |
|------|----------:|----------------:|--------:|---------:|
| Vol-weighted intraday reversal, 20d | 2.10 | 1.88 | 3.05 | 0.18 |
| VWC2C-log + multi-intraday | 2.10 | 1.74 | 2.45 | 0.26 |
| VWC2C × analyst-revision tilt | 1.89 | 1.65 | 2.77 | 0.17 |
| VWC2C log-volume weight | 1.88 | 1.61 | 2.74 | 0.17 |
| Multi-lookback vol-intraday (5+20+60) | 2.04 | 1.59 | 2.43 | 0.28 |

### Anatomy of the best one (concept, not the verbatim formula)

The strongest survivor is short-term reversal, built from four ideas:

- **Intraday move** — each day's `(close − open) / open`.
- **Volume weighting** — scale each day by how heavy its volume was relative to
  its 20-day average, so high-conviction moves count more.
- **Reversal over 20 days, negated** — average the volume-weighted move and flip
  the sign: short names that ran up on volume, long those that sold off.
- **Liquidity tilt** — lean toward high dollar-volume names, where reversal is
  cleaner and the trade is actually executable.

Economic story: heavy-volume short-term moves tend to overshoot and mean-revert,
more reliably in liquid stocks. Sub-industry neutralization strips out sector
beta, leaving the stock-specific reversal. None of this is novel — short-term
reversal is a documented anomaly — which is exactly why I trust it more than a
formula I couldn't explain.

## Honest scope and limits

- **In-sample + sub-universe only.** These are WorldQuant's IS metrics plus its
  sub-universe robustness check. True out-of-sample requires submitting the alpha
  on the platform; I treat sub-universe Sharpe as a proxy, not a substitute.
- **Reversal is capacity-limited and crowded.** Sharpe ~2 in-sample on a liquid
  US universe will not survive real costs and competition at scale. This is a
  research signal, not a strategy.
- **One effect.** Convergence is reassuring for robustness but means low
  diversification — these 30 are highly correlated to each other.
- **Survivorship in my own search.** I iterated toward this family over ~80
  rounds; the gate guards against luck within a run, not against my path
  dependence across runs.

## Repo layout

| Path | What |
|------|------|
| `analyze.py` | Aggregate raw sims → funnel + ranked leaderboard (stdlib only) |
| `data/raw/` | Where raw WorldQuant sims go (not committed — see note above) |
| `results/summary.json` | Funnel + distribution stats (generated) |
| `results/leaderboard.csv` | The 30 survivors, ranked (generated) |
