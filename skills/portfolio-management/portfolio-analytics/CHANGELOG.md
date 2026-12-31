# Changelog: portfolio-analytics

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.6.0] - 2026-12-31

Did the stocks held directly beat the US market, and was it their industries, their styles or the companies? The attribution report answers it with portable 0.58.0. With an older one, or without fafnir, the rest of the report is as before.

### Added

- **§7 of the attribution report, "The stocks held directly, by factor"**: what US stocks held directly added to the return, divided into the US market, their industries, their styles, the companies' own part, and trading and timing, by fafnir's factor model (`pert factor-attribution`). Tables T-9 to T-13 and four charts, every estimate with its standard error.
- It compares with the US market, not with the benchmark, and says so. Funds, bonds and stocks the model does not cover are named with their weights and contributions.
- A portfolio with no stock the model covers has no such section, and the methodology says why.
- `build` refuses the report when the split is not of the report's own return or misses its totals, and warns when dividends look missing from the ledger.
- `collect --no-factors` leaves the split out. The JSON summary is `portfolio-attribution-report/1.1`, with `factors` added.

### Changed

- In the attribution report, the tables after T-8 are renumbered: T-9 to T-13 are now T-14 to T-18.

## [0.5.1] - 2026-12-31

### Fixed

- A drawdown limit in dollars, which `investment-policy` 0.12.0 allows, is "Not measured" in T-24 and points to `ips_tool.py check`. It would have been compared with pert's fraction and always read "Within".

## [0.5.0] - 2026-12-30

Task 3, the attribution report, which requires portable 0.50.0. The performance report's requirement is unchanged (0.30.0), and so are its Markdown and JSON.

### Added

- **The attribution report** ("run portfolio attribution report"), `scripts/attribution_report.py` and Section A: why the portfolio beat or trailed its benchmark, by Brinson and Fachler's allocation, selection and interaction and by fees, over each standard period and fiscal year, by asset class and by sector; how the active return built up month by month; what each holding contributed to the return, for the portfolio and each account; and trading activity. Tables T-1 to T-13, up to 11 charts, and the JSON summary `portfolio-attribution-report/1.0`.
- Its figures are `pert attribution`'s and `pert contribution`'s, and the script computes none. `build` refuses the report when they differ from `pert periods`, from each other, or from their own totals, and leaves out a chart whose file or values are not pert's.
- `render`, in both scripts: the finished `report.md` as one HTML file with its charts inside it, and a PDF (R.9). It refuses while the commentary is not written.
- `scripts/report_kit.py` and `assets/report.css`: what the reports share, for other portfolio reports to carry too.

### Changed

- Rule 12 and R.8 cover the charts that `pert attribution` and `pert contribution` draw of their own results.
- The description names the two reports by the words that ask for them.

## [0.4.0] - 2026-12-14

Sets the portfolio against an IPS kept with `investment-policy` (any `ips/1.x`). portable requirements unchanged (0.30.0). Before 1.0.0 a breaking change is a MINOR bump: the report's sections from 12 on are renumbered.

### Added

- `build --ips ips.json` and §12, "Against the investment policy statement" (M.11): T-22, the IPS's benchmark against the one assigned; T-23, each SAA class's target, tactical range and corridor beside the `.port`'s stored target and band and the class's weight; T-24, each IPS risk limit, the ex-post ones against pert's three-year volatility and tracking error and the since-inception drawdown, the ex-ante ones left to `po` and `risky`; T-25, each annualized time-weighted return beside the required return, when both are nominal and before tax, never linked. A draft IPS, or one not yet in force, is warned in T-20. An IPS of another major is refused.
- D5: a comparison of a pert figure, or the stored policy, with the IPS. It computes no difference and no new figure.
- Report schema `portfolio-performance-report/1.2`, with `ips` (null without `--ips`).

### Changed

- Sections 12 to 15 are now 13 to 16. Table IDs are unchanged. Without `--ips`, §12 says that no IPS was given.

## [0.3.0] - 2026-12-13

Requires portable 0.30.0, the first with `pert chart` (portable ADR 0066). Before 1.0.0 a breaking change is a MINOR bump: this one changes the report schema and refuses older portable.

### Added

- Figures beside the tables, every one drawn by `pert chart` as an SVG file and embedded unchanged (R.8): F-1 growth of 100 and F-2 trailing returns after T-2, F-3 fiscal-year returns and F-4 monthly returns after T-3, F-5 drawdown after T-8, F-6 allocation after T-9, then each account's growth and drawdown after T-12 and T-15. An account's charts carry no benchmark.
- `collect` runs `pert chart` for the portfolio and each account into `charts/<level>/`, and takes `--no-charts`. Under `--estimate` no chart is drawn.
- `build` checks each chart's file against the SHA-256 pert recorded, and the values it plots against the tables (growth against the since-inception return, bars against T-2 and T-3, the monthly chart's years against T-3, the deepest drawdown against T-8, allocation against T-9). A chart that disagrees, or whose file changed, fails the check "charts agree with the tables" and is not embedded. A refused chart keeps its place with pert's reason and is listed in T-19.
- Rule 12: charts are pert's. The skill never draws, redraws or edits one.

### Changed

- **Requires portable 0.30.0 or later.** `build` pins `chart-1.0`; `collect` refuses older `pt` and `pert`.
- The JSON summary is `portfolio-performance-report/1.1`: the portfolio and each account carry `charts`, each with its kind, title, path, SHA-256 and refusal.
- Both test fixtures regenerated with portable 0.30.0, charts included.

## [0.2.0] - 2026-12-13

Requires portable 0.29.0. Before 1.0.0 a breaking change is a MINOR bump: this one renumbers tables and refuses older portable.

### Added

- The risk-adjusted figures portable 0.29.0 computes (portable ADR 0065), every one of them pert's:
  - for the portfolio, its benchmark and each account: downside deviation, the Sortino ratio and the Calmar ratio;
  - for the portfolio against its benchmark: beta, Jensen's alpha, the Treynor ratio, and M² beside the benchmark's M².
- T-7, *Relative to the benchmark*: tracking error, information ratio, capture, beta, Jensen's alpha, Treynor and M², with the line that alpha, Treynor and M² are arithmetic annualized figures, not compounded returns.
- T-1 gives the Sortino ratio beside the Sharpe ratio, and a relative line: tracking error, information ratio, beta and Jensen's alpha.
- The JSON summary carries each new figure with its own refusal, `annualized_return` (Calmar's numerator), `benchmark_m_squared` and pert's `risk_adjusted` definitions.

### Changed

- **Requires portable 0.29.0 or later.** `build` pins `risk-1.2` and `summary-1.3`, and refuses `risk-1.1` because a report without the new columns would not match the standard. `collect` refuses older `pt` and `pert`.
- T-6 has a portfolio row, then a benchmark row, for each period: standard deviation, downside deviation, Sharpe, Sortino, maximum drawdown, Calmar. The relative figures moved to T-7.
- **Table IDs from T-7 on move up by one** (T-1 to T-21). The drawdowns are T-8; the account risk table is T-14, with downside deviation, Sortino and Calmar added; the refusals are T-19.
- An account's beta, alpha, Treynor and M², which pert refuses by design (`PT-E-BENCHMARK-PORTFOLIO-ONLY`), are left out, not listed as refusals.
- Both test fixtures regenerated with portable 0.29.0.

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
