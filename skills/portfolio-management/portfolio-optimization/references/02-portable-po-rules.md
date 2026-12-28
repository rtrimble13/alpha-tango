# Portfolio optimization: Section P (portable's po)

Part of the `portfolio-optimization` skill ([SKILL.md](../SKILL.md)). What `po` computes, how to ask for it, what comes back, and the rules it applies. Checked against portable 0.30.1 (`rtrimble13/portable`, ADR 0061 and its as-built sections).

## Contents

- [P.1 The division of labour](#p1-the-division-of-labour)
- [P.2 The two books, and the history](#p2-the-two-books-and-the-history)
- [P.3 Commands](#p3-commands)
- [P.4 Input files](#p4-input-files)
- [P.5 The JSON contract](#p5-the-json-contract)
- [P.6 Refusals and exit codes](#p6-refusals-and-exit-codes)
- [P.7 Determinism, and the CPU](#p7-determinism-and-the-cpu)
- [P.8 What po does not do](#p8-what-po-does-not-do)
- [P.9 The solver defect fixed in 0.33.0](#p9-the-solver-defect-fixed-in-0330)

### P.1 The division of labour

portable is a family of command-line tools around one accounting core. `pt` keeps the book of record (accounts, an append-only ledger, lots, prices, tax schedules, the allocation policy); `bmk` builds indexes, including model portfolios, in `.bmk` files; `po` optimizes. `po` solves in floating point (CVXPY over Clarabel for continuous problems and HiGHS for integer ones), then checks every answer exactly in `Decimal`: a proposal's trades are replayed through `pt`'s own engines and rolled back, and what it reports is that replay. `po` never writes the ledger.

This skill chooses `po`'s question and inputs from the IPS, checks the answers, and presents them. It changes no number.

### P.2 The two books, and the history

| Book | Global flag | What it holds | What `po` can answer |
|---|---|---|---|
| A `.port` | `--port FILE` | Accounts with their tax status and schedules, open lots, cash per account, the allocation policy and the assigned benchmark, valued by `pt holdings` on the date | A target allocation, and the trades per account and per lot that reach one |
| A custom `.bmk` | `--bmk FILE` | A model's declared weights on the date | A target allocation only: no trades, tax, accounts or lots |

**The history is a `.bmk`.** Returns are each security's monthly total return, walked from the `.bmk`'s stored unadjusted closes, splits and dividends, as `bmk` builds a total-return level. For a `.port`, `--history FILE.bmk` is required, and must hold every security the book holds, matched by fafnir id where both record one and by symbol otherwise. The window is the calendar months to the last month end on or before the date (`--months`, 60 by default). A missing close inside a security's window, or a delisting before its end, is refused.

**Cash** is riskless: its variance is zero and its expected return is what `--riskless-return` states (annual). `po` refuses historical expected returns, scenarios and log utility over a `.port` without it: no price history holds cash's interest.

### P.3 Commands

Every command takes the global options **before** the subcommand: `--port` or `--bmk`, `--as-of YYYY-MM-DD` (the script always passes the plan's date) and `--format json`.

| Command | What it gives | Schema pinned |
|---|---|---|
| `po optimize --objective O` | A target allocation beside the book's weights: each asset's current, target and change; the book's and the target's expected return and volatility, ex ante; every constraint row with its value and whether it binds; turnover; the estimates; the solver's diagnostics; and per objective, risk shares, the diversification ratio, CVaR and VaR, the worst case, log growth or each weight's spread | `po-optimize-1.5` |
| `po optimize ... --write-to M.bmk --reason R` | The same, and the target written into a custom `.bmk` as a membership from `--effective-date` (the date by default), stated to `--precision` (0.0001) by largest remainder so it sums to exactly 1. Added after the file's latest membership; never over it. The skill writes only into a copy (rule 5) | `po-optimize-1.5` (`write_back`) |
| `po frontier --expected E` | The constrained efficient frontier: `--points` (20, from 2 to 200) spaced evenly in expected return from the minimum-variance portfolio to the maximum-return one, each the least risk for at least its expected return; with `--risk cvar` the least monthly CVaR, with `--risk robust` spaced in the worst case. The book is placed by its own figures | `po-frontier-1.3` |
| `po propose --target M.bmk` | The trades that move **each account on its own** to a custom `.bmk`'s weights: pro rata under a relief rule, or with `--tax-aware` chosen by a mixed-integer solve that weighs dollars off target (at `--tax-per-dollar-moved`) against each lot's tax | `po-propose-1.2` |
| `po rebalance --to policy\|M.bmk` | One tax-aware solve **across every account**, each keeping its own cash, to the allocation policy in force (its classes, targets and bands) or a `.bmk`'s members as classes. A class inside its band is never sold. Options for contributions (`--no-sales`), withdrawals (`--raise`) and asset location (`--location-years`, `--relocate`) | `po-rebalance-1.2` |

The flags each command takes, and their meaning, are in `po <command> --help`; `optimization_run.py` holds the list for 0.30.1 and refuses any other. The ones with **no default**, which rule 3 makes the owner's:

| Flag | Command | What it states |
|---|---|---|
| `--objective` | optimize | `minimum_variance`, `mean_variance`, `robust_mean_variance`, `resampled_mean_variance`, `minimum_cvar`, `log_utility`, `risk_parity`, `hrp`, `maximum_diversification` |
| `--expected` | optimize (mean-variance family, Monte Carlo), frontier | `historical`, `equilibrium`, `supplied` (with `--expected-file`), `black_litterman` (with `--views`, `--prior`) |
| `--risk-aversion` | mean-variance, equilibrium, Black-Litterman | δ in E(R) − δ/2 · σ² |
| `--riskless-return` | any run over a `.port` that reads cash's return | Cash's annual return |
| `--scenarios` | minimum CVaR, log utility, a `[cvar]` cap, `--risk cvar` | `historical`, `block_bootstrap` (with count, block length, seed), `monte_carlo` (with count, seed) |
| `--robust-confidence` | robust mean-variance, `--risk robust` | The probability the ellipsoid holds the true mean |
| `--resamples`, `--resample-seed` | resampled mean-variance | Draws and their seed |
| `--views`, `--prior` | Black-Litterman | The views file and the prior's weights (`book`, or a `.bmk`) |
| `--tax-per-dollar-moved` | rebalance, propose `--tax-aware` | λ: the tax worth paying to move one dollar to the target |
| `--location-years` | rebalance | The years of tax drag weighed for asset location |

Defaults `po` does set, and states on its output: `--covariance ledoit_wolf`, `--months 60`, `--confidence 0.95`, `--tau` one over the months read, `--linkage single`, equal risk budgets, `--long-term-window 30`, `--cost-bps 0`, `--tolerance 0.0001`, `--band 0` for a `.bmk` target, `--cash-weight 0`.

### P.4 Input files

Each is read with every number as `Decimal`, and a key it does not know is refused, never ignored.

| File | Flag | Format |
|---|---|---|
| Constraints | `--constraints` | TOML: `[budget] total`; `[box] long_only, max, min_by_asset, max_by_asset`; `[[group]] name` with one of `members`, `asset_class` (a `.port`'s classification) or `sector`, and `min`/`max`; `[turnover] max` (one-way, cash included); `[tracking_error] max, benchmark, assigned` (annualized, against a named `.bmk`, which for a `.port` must be the assigned benchmark unless `assigned = false`); `[no_trade_band] width, targets`; `[cvar] max` (monthly, at the run's confidence). Without a file: fully invested and long-only, marked default |
| Views | `--views` | TOML `[[view]]` tables: `kind` (`absolute` with `asset`, or `relative` with `weights`), `return` (annualized, in excess of the riskless rate), `source`, `date` (not after the book's), optionally `confidence` in (0, 1] for Idzorek's variance |
| Expected returns | `--expected-file` | CSV of exactly `symbol,expected_return`, annual fractions |
| Risk budgets | `--risk-budgets` | CSV of `symbol,budget`, one per asset with variance, each positive, summing to exactly 1 |
| Targets and priors | `--target`, `--to`, `--prior`, `[no_trade_band] targets` | A custom `.bmk`: its declared membership on the date |

Risk parity and HRP take no constraints file: their answer is exact only fully invested and long-only. Cash is held at its current weight by risk parity, HRP and maximum diversification.

### P.5 The JSON contract

Every answer is an envelope: `$schema` (the data contract the skill pins: same major required; a newer minor read with a warning; an older minor or another major refused), `schema_version` (the envelope's), `command`, `as_of`, `portfolio`, `portable_version`, `generated_at`, `data`, `warnings` and `disclaimer`.

- **Decimals are strings.** Weights cross back from the solver quantized to 1e-10; figures `po` computes in `Decimal` (volatility, expected return, CVaR, risk shares) carry full precision. A weight a hair below zero, such as `-0.0000000001`, is solver noise inside the feasibility tolerance.
- **Null is explicit and never zero.**
- **Theoretical.** `po optimize` and `po frontier` carry `theoretical.is_supplemental: true` and its statement, and a null `disclaimer`: they report no return a portfolio earned.
- **Proposals** (`propose`, `rebalance`) carry `is_proposal: true`, `pt`'s tax disclaimer as the envelope's `disclaimer`, `wash_sales_not_detected`, `commissions_modelled: false`, and `check`, the replay's agreement with the proposal's own estimate.
- **An error is JSON too**: `{"data": null, "error": {"code", "message", "remedy", "exit_code", "context"}, "warnings": []}`, with no `$schema`. `build` reports it as a refusal.

### P.6 Refusals and exit codes

| Exit | Meaning |
|---|---|
| 0 | success |
| 2 | usage: a flag `po` does not take, or one without its companion |
| 3 | portfolio or file error |
| 4 | validation: an input refused, or a solve that is infeasible, unbounded, unconverged or violates a constraint |
| 5 | data unavailable: a price missing or stale on the date |
| 6 | reconciliation break: a proposal whose replay disagrees with its own estimate |

| Code | Meaning |
|---|---|
| `PT-E-OPT-INPUT` | An input refused, with what to state instead: a missing riskless return, a flag the objective does not read, a file key it does not know, a history too short |
| `PT-E-OPT-INFEASIBLE` | No allocation meets the constraints. `po` names a minimal conflicting set of rows and how far each would have to give |
| `PT-E-OPT-UNBOUNDED` | Nothing caps the objective, such as a frontier with shorts allowed and no upper bound |
| `PT-E-OPT-UNCONVERGED` | The solver stopped short of a verified optimum, including an inaccurate status |
| `PT-E-OPT-CONSTRAINT-VIOLATED` | A constraint, re-evaluated on the answer, is broken by more than the 1e-7 feasibility tolerance |
| `PT-E-PROPOSAL-DISAGREES` | The replay's cash, weights, tax or limits disagree with the proposal's estimate. Nothing is shown |
| `PT-E-GIPS-THEORETICAL-LINK` | A theoretical return was linked with an earned one. The skill never asks for it |

The list is not exhaustive; report any code as `po` gives it, with its message and remedy.

### P.7 Determinism, and the CPU

`po` pins its solvers, sets no time limit, runs integer solves on one thread and records every seed, so the same inputs give the same answer **on one machine**. numpy and scipy choose their BLAS kernels by CPU, and after an interior-point solve the difference can reach the last digits of an unrounded field and, rarely, the last reported digit of a weight (portable ADR 0061, "As built: the golden files and the CPU", and its pull request 116). `collect` records the CPU, whether it has AVX-512 and `OPENBLAS_CORETYPE`, and the report states them, so two runs on two machines can be told apart from a change of input.

### P.8 What po does not do

- **No factor covariance or factor exposures.** They wait on fafnir's factor platform (portable ADR 0058). Task 3 is planned on it.
- **No forecasts.** Capital-market assumptions and expected returns from fafnir's forecast platform are not read yet (portable ADR 0063). Expected returns are historical, equilibrium, the owner's file, or Black-Litterman.
- **No volatility or return target in the constraints file.** A ceiling on volatility or a floor on expected return is reached by choosing the risk aversion or a frontier point (S.4), and checked by D2.
- **No transfers between accounts.** Each account keeps its own cash; a rebalance never moves money between them.
- **No bonds, options, shorts or multi-leg positions in a proposal.** Each is refused unless `--hold` keeps it as it is.
- **No commission model.** `--cost-bps` weighs a cost in the solve only.
- **A linear tax model.** Each lot's gain at its own rate for its holding period on the date, a loss as a negative tax; no bracket progressivity, loss limitation or carryforward, AMT or other income (`pt`'s disclaimer says so).
- **A mixed-integer solve has no risk term.** `po propose --tax-aware` and `po rebalance` weigh dollars off a target against tax; risk and return enter only through the target, which `po optimize` sets.

### P.9 The solver defect fixed in 0.33.0

**portable 0.33.0 and later check every integer solve against its own bound and against not trading, and refuse a failure with `PT-E-OPT-NOT-OPTIMAL` (portable ADR 0061).** Use one of them for any proposal the owner will act on. What follows applies to older versions.

Found on 2026-12-13 against portable 0.30.1 (CVXPY 1.9.4, highspy 1.16.1): on some books, HiGHS's presolve, reached through CVXPY, returns a point that is not optimal with status `optimal`. `po rebalance` and `po propose --tax-aware` then report trades that cost more, in `po`'s own objective, than not trading: in the test fixture, dollars off target rise from 129,429.39 to 244,896.26 for a tax saving of 86.56. The replay check passes, because it compares the replay with the solve, not the solve with the optimum. Every wrong solve seen reported a negative iteration count (`tax_model.iterations`).

On those versions D3 (S.9) is the guard, and the script still runs it on every version: where not trading is feasible, a correct answer can never cost more than it, so one that does is withheld (rule 6). D3 is necessary, not sufficient: an answer can pass it and still fall short of the optimum. A negative iteration count is warned of in T-19 whatever D3 finds.
