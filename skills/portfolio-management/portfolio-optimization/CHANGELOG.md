# Changelog: portfolio-optimization

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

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
