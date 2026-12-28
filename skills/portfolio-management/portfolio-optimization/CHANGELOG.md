# Changelog: portfolio-optimization

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.4.0] - 2026-12-28

Plans of schema 1.0 and 1.1 are still read, and give the same runs unless the IPS names a vehicle for cash.

### Added

- A run may be a `comparison` (plan schema 1.2): a tax-aware proposal at another tax per dollar moved than the IPS's, shown beside the run at the IPS's value. Until now such a run was refused, so the choices could not be compared when the plan read the IPS. The report marks it (schema 1.2).
- `trade_orders.py orders --agreed`: a comparison, or a tax above the plan's `max_tax`, becomes orders only with the place where the client's written agreement is filed. `choices` now shows a proposal above `max_tax`, and says so, instead of withholding it.

### Fixed

- `rebalance --to policy` with an IPS that names a vehicle for cash. The skill passed it on, and `po` refuses it, so every such run failed.

## [0.3.0] - 2026-12-28

Existing commands, plans and reports are unchanged. The new commands were checked with portable 0.37.0.

### Added

- `scripts/trade_orders.py`, and Phase 8, for a proposal the owner decides to act on (alpha-tango#65):
  - `choices` sets each proposal beside not trading, with groups of classes added up (D5) and a warning when an account keeps too little cash for its estimated tax;
  - `orders` writes the approved orders as JSON, and a sheet with room for the record of each order;
  - `rehearse` enters them in a copy of the `.port`, at the plan's prices or at a later day's closing prices, and reports borrowing, a wash sale, and a tax or class that differs from the plan;
  - `compare` sets the recorded fills beside the orders (D6), and checks that the sheet is complete.

### Changed

- P.9: the solver defect was fixed in portable 0.33.0. D3 still runs on every version.

## [0.2.0] - 2026-12-14

Reads an IPS written by `investment-policy` 0.2.0 or later. portable requirements unchanged (0.28.0 or later).

### Added

- A plan may name the IPS as `ips_file`: the `optimization-ips.json` (`optimization-ips/1.x`, from an `ips/1.x` IPS) that `investment-policy`'s `ips_tool.py derive` writes (S.11). `check` fills the plan's `ips` from the IPS's elements and its `limits` from the IPS's, keeps a tighter plan limit and refuses a looser one, fills the owner's tax per dollar moved and long-term window into each tax-aware run, the IPS's holds into each `propose` and `rebalance`, and its vehicles into `rebalance --to policy`, and refuses a run that contradicts one of the owner's parameters or a plan that also states `ips`. `ips_scope` is `book` by default, or `saa` on a `.bmk` of the class proxies, where only the IPS's portfolio-wide risk limits apply.
- Plan schema `portfolio-optimization-plan/1.1`, which adds `ips_file`; 1.0 plans are still read. `assets/plan-template-ips.json`.
- `collect` hashes the IPS file with the other inputs, copies it into the run, and keeps the plan as written (`plan-source.json`) beside the plan as read (`plan.json`).
- Report schema `portfolio-optimization-report/1.1`: `ips_file` records the IPS's version, status, effective date and SHA-256, each limit's source, the required return and what was filled. T-2 gains a "From" column and lists what was filled; T-19 warns when the IPS is a draft or not yet in force.

## [0.1.0] - 2026-12-13

Requires portable 0.28.0 or later (`po-optimize-1.5`, `po-frontier-1.3`, `po-propose-1.2`, `po-rebalance-1.2`). Checked against portable 0.30.1.

### Added

- First version, Tasks 1 and 2: a CFA-charterholder portfolio manager who turns an IPS into runs of portable's `po` and checks every answer. Decided in ADR 0006.
  - Task 1, the target allocation: `po optimize` with any of its nine objectives, on historical, equilibrium, supplied or Black-Litterman expected returns, and `po frontier` in variance, CVaR or the worst case.
  - Task 2, implementation: `po rebalance` to the allocation policy or a model `.bmk`, and `po propose`, pro rata or tax-aware, with contributions, withdrawals, asset location and integer limits.
- Section S, method selection: each IPS element mapped to `po`'s parameters (S.1), which question (S.2), which objective for which situation (S.3), the risk aversion from the owner or chosen by an IPS limit along the frontier (S.4), estimation (S.5), the constraints file (S.6), the limits `po` cannot impose (S.7), tax-aware implementation (S.8), and how to read an answer (S.10).
- `scripts/optimization_run.py`:
  - `check` reads a plan, `portfolio-optimization-plan/1.0`, and refuses a run without its purpose, rationale or IPS references, a flag `po` does not take, a write, a float where a decimal string belongs, and a parameter `po` takes no default for;
  - `collect` runs `pt`'s reads and each step as of one date, writes a target only into a copy of the owner's `.bmk`, and records each input's SHA-256 before and after and the machine the solves ran on;
  - `build` pins the four `po` schemas, checks the labels, the solver's status and violation, D1 (weights sum), D2 (each IPS limit), D3 (a tax-aware proposal against not trading) and D4 (estimated tax), and writes tables T-1 to T-20 and the JSON summary `portfolio-optimization-report/1.0`.
- D3 withholds a proposal that costs more than not trading in `po`'s own objective. It guards against a defect found while building this skill: in portable 0.30.1, HiGHS's presolve can make `po rebalance` and `po propose --tax-aware` return such an answer with status optimal (P.9).
- Tests on real `po` output from a generated two-account household, including that defect.
