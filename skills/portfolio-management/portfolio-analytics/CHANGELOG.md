# Changelog: portfolio-analytics

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-12

### Added

- First version, Task 1: a standardized performance report for a portfolio kept in portable, at the total-portfolio level and, in absolute terms, for each account. Every figure comes from portable 0.27.0 or later (`pt info`, `pt account list`, `pert periods`, `mwr`, `risk`, `summary` and `after-tax`). The report covers:
  - time-weighted returns over every standard period and fiscal year at each fee basis;
  - the portfolio's benchmark and active return beside every period;
  - the money-weighted return beside the time-weighted;
  - change in value, with net contributions and the investment result;
  - risk and risk-adjusted figures, with tracking error, information ratio and capture for the portfolio;
  - maximum drawdowns with their peak, trough and recovery, for the portfolio, its benchmark and each account;
  - a `†` on every benchmark figure, and the active return beside it, over days pert set beside Cash (0%), read from pert's benchmark label and refusal;
  - allocation against policy;
  - after-tax returns as supplemental information;
  - data disclosures, refusals, checks and the command register.
- `scripts/performance_report.py`:
  - `collect` runs every command as of one date and keeps each answer with a manifest;
  - `build` checks the answers against pinned schemas (`periods-2.0`, `mwr-1.0`, `risk-1.1`, `summary-1.2`, `after-tax-1.2`) and writes the Markdown tables and the JSON summary `portfolio-performance-report/1.0`.

  It formats figures as pert does, and computes only the derivations D1 to D4.
- References: Section P (portable), Section M (report method) and Section R (reporting standard: tables T-1 to T-20, commentary rules, QA checklist, disclaimer, language).
