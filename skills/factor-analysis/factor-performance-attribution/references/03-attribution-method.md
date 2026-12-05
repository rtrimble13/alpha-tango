# Factor performance attribution: Section A (the attribution method)

Part of the `factor-performance-attribution` skill ([SKILL.md](../SKILL.md)).

## Contents

- [A.1 Holdings and timing](#a1-holdings-and-timing)
- [A.2 The three-way split each day](#a2-the-three-way-split-each-day)
- [A.3 The attribution is fu's](#a3-the-attribution-is-fus)
- [A.4 Linking and reconciliation](#a4-linking-and-reconciliation)
- [A.5 What the script checks](#a5-what-the-script-checks)
- [A.6 Reading the result](#a6-reading-the-result)

### A.1 Holdings and timing

- A holdings file has one row per date and security: `date`, `security_id`, `weight`, decimal weights held at the close of `date`. A benchmark file has the same shape. Both are the user's; never infer them.
- **Weights held at the close of `d` earn the return over the next session `t`.** The exposures used are those stamped `d`; the total, specific and factor returns are those dated `t` (F.4). Between holdings dates the latest earlier weights are held constant, and fu says so.
- The period's first session is the first holdings date; its first attributed session is the next one.
- Returns are decimal and daily. The period's return is compounded from the daily returns, never annualized here.

### A.2 The three-way split each day

On each session `t` every held name (portfolio and benchmark, with active weight `a = w_p - w_b`) falls in one group:

| Group | Condition | How its return is reported |
|---|---|---|
| **Attributed** | Exposures at `d`, and a total and a specific return at `t` | Split exactly into the factors' part, `sum_k a x_k f_k`, and the specific part, `a u` |
| **Unattributed** | A return at `t` but no exposures at `d` or no specific return (outside the coverage universe, a return spanning a halt) | Reported whole as `unattributed`; never spread over the factors |
| **Missing** | No return at `t` | Contributes nothing; listed with its weight; the portfolio return excludes it |

For an attributed name the identity `r = x'f + u` holds by construction of the model's regression (the specific return is the residual), so factor plus specific plus unattributed equals the day's return exactly, up to the float32 rounding of the stored exposures.

### A.3 The attribution is fu's

`scripts/attribution_report.py` calls fu 0.7.0's

```python
performance_attribution(holdings, exposures, factor_returns, styles, industry_codes, *,
                        benchmark=None, context=None, first_observed=None)
```

| Argument | From |
|---|---|
| `holdings`, `benchmark` | The user's CSV files |
| `exposures` | The exposures read's rows joined, per security and session, to the specific read's `total_return`, `specific_return` and `return_imputed` |
| `factor_returns` | The returns read: `factor_code`, `date` (its `trade_date`), `factor_return` |
| `styles`, `industry_codes` | The model's style and industry factor codes in position order, from `duk factor models` |
| `context` | The model name, version and config hash, the run ids and the window |
| `first_observed` | Each factor's first fully observed date |

It returns the linked `contributions` per factor, `groups` (market, industry, style, specific, unattributed), `total_return` (the compounded return, or for active the difference `R_p - R_b`), `portfolio_return`, `benchmark_return`, the `daily` table, `reconciliation` and `limitations`. alpha-tango ADR 0002 decision 3 is the reason the skill does none of this itself: a skill, a portable report and a manual analysis must give the same number.

### A.4 Linking and reconciliation

- **Carino's logarithmic linking.** Day `t`'s contributions are scaled by `k_t / K`, with `k_t = ln(1 + R_t) / R_t` and `K = ln(1 + R) / R` (`R` the period's compounded return; `k = 1` at a zero return). For an active return the coefficients are `(ln(1 + R_p,t) - ln(1 + R_b,t)) / (R_p,t - R_b,t)`, and the same over the period, so the linked contributions add up exactly to `R_p - R_b`. Carino (1999), "Combining attribution effects over time", *Journal of Performance Measurement* 3(4).
- Why fu chose it: it is exact without an optimization step, does not depend on the order of the days, and every term has a closed form a reviewer can check by hand. Its cost is a mild re-weighting of the days with large returns. Say so when a single day dominates the period.
- **Reconciliation** (alpha-tango ADR 0002 decision 7): each day the factor, specific and unattributed parts must equal the day's return within a bound derived from the stored exposures' float32 rounding, and the linked parts must equal the period's return within `1e-8` beyond that linked rounding. fu raises `ReconciliationError` otherwise, and the script refuses. The summary's `reconciliation` block (`daily_max_abs_error`, `linking_error`, `tolerance`) goes in the report.
- **Never re-link.** A contribution over a sub-period is not the sum of the period's daily figures; run the script again on that sub-period.

### A.5 What the script checks

Before calling fu, `scripts/attribution_report.py`:

1. refuses reads (exposures, specific, returns, and the files of a chunked read) that name different model versions or config hashes, and a models read that gives the version another hash;
2. joins each security-session's exposure row to its return row and refuses a pair from two runs, or two different rows for the same security and session;
3. refuses an exposures read that skips a session the specific or returns read holds (fu pairs consecutive exposure dates as consecutive sessions), and a session with no return for some factor;
4. notes holdings dates whose weights do not sum to 1, as given;
5. lists every held name with no return on a session (`checks.no_return`) and every held return fafnir imputed (`checks.imputed_return`), each with its side and weight;
6. with `--runs`, records each run's type, status, fu version and load date, notes a run that is not `daily` or not `promoted`, and refuses a run with another config hash.

### A.6 Reading the result

- Report the groups first, then the five largest factor contributions by absolute size, then the specific return. Contributions are decimals of the portfolio's value; report them in percent or basis points, to two decimals.
- A large specific contribution says the return came from the securities' own news, not from the model's factors; it does not say the manager was skilled.
- A large unattributed part, or a large weight in `no_return`, limits what the attribution explains. Say how much before any interpretation.
- Industry contributions are against the model's constraint (cap-weighted industry returns sum to zero), so an industry's contribution is relative to the market factor, not an absolute industry return.
