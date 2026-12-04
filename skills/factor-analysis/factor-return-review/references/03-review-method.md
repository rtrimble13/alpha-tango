# Factor return review: Section M (the review method)

Part of the `factor-return-review` skill ([SKILL.md](../SKILL.md)).

## Contents

- [M.1 Windows](#m1-windows)
- [M.2 The statistics](#m2-the-statistics)
- [M.3 The index check](#m3-the-index-check)
- [M.4 What is not computed here, and why](#m4-what-is-not-computed-here-and-why)

### M.1 Windows

- **The window** is a range of NYSE sessions, `start_date` to `end_date`, as the returns read reports it. A factor return dated `t` is the return over session `t` (F.4).
- **The recent sub-window** is the window's last N sessions that have a return (default 21, about a month).
- A window that starts before the model's `start_date` is cut to it, and the report says so.

### M.2 The statistics

Computed by `scripts/return_review.py` from the daily `factor_return` values that are present. With `r_1 … r_n` the returns in date order:

| Statistic | Definition | Note |
|---|---|---|
| `compounded_return` | `(1 + r_1)(1 + r_2)…(1 + r_n) − 1` | The return of a factor-mimicking portfolio held over the window, before costs |
| `recent_compounded_return` | The same over the last N returns | |
| `mean_daily_return` | `(r_1 + … + r_n) / n` | Arithmetic mean, not annualized |
| `daily_std` | Sample standard deviation of `r_1 … r_n` (divisor `n − 1`) | Needs at least 2 returns |
| `annualized_std_sqrt252` | `daily_std × sqrt(252)` | A convention, labelled as one: it assumes independent days. Factor returns are autocorrelated to some degree, so treat it as an approximation |
| `share_abs_t_over_threshold` | Share of sessions whose `abs(t_stat)` exceeds the threshold (default 2.0) | With well-specified errors about 5% of sessions exceed 2.0 by chance alone; far more means the factor moved more than its noise |
| `notable_moves` | The largest `abs(t_stat)` sessions across all factors, top N | Ranked by t-statistic, not by return: a large return measured with a large error is not notable |

A session with no return is counted (`sessions_without_return`) and left out. Nothing is filled.

### M.3 The index check

A pure-factor index's level moves by its factor's return: `level_t = level_(t−1) × (1 + f_t)`. So the index's change over the window should equal the factor's compounded return over the same sessions. The script reports both and their `difference`. The window's start level is the level before its first session's return (`level_first / (1 + index_return_first)`).

- A difference within about 1e-6 is rounding.
- A larger difference means the index and the returns came from different runs, or a session is missing from one of them. Report it with both figures; do not adjust either.
- Industries may carry no index; the report says which factors have none.

### M.4 What is not computed here, and why

alpha-tango ADR 0002 decision 3: a skill does no factor-model math, because a skill, a later portable report and an analysis by hand must give the same number, and the model's math is tested in fu. This skill therefore never:

- re-estimates a factor return, a standard error or a t-statistic;
- adjusts t-statistics (for autocorrelation, for multiple testing);
- forecasts volatility, or builds a covariance (that is `duk factor covariance`, fu's EWMA estimate);
- attributes a portfolio's return to factors (`factor-performance-attribution`).

What it does compute (compounding, means, sample standard deviations, counts and a ratio of index levels) is descriptive arithmetic on fu's outputs, in a saved script, so every number can be recomputed from the saved reads.
