# Changelog: market-risk

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.2.0] - 2026-12-31

### Added

- **How fafnir was read.** With portable 0.52.0 or later, section 7 and T-23 say whether the factor model came through fafnir's HTTP API, portable's default, or a database connection, and T-23 warns when a report used both. The JSON summary is `portfolio-risk-report/1.1`, with `fafnir_routes`. An older portable does not say, and neither does the report.

## [0.1.0] - 2026-12-30

### Added

- **The risk report** ("run portfolio risk report") on a portfolio kept in portable, as Markdown, HTML and PDF with charts: exposure and concentration; volatility and each holding's part of it; value at risk and expected shortfall, with a backtest; the drawdown of today's weights and the holdings that fall together; stress tests and historical replays; the factors behind the stocks; bonds held directly; options; and the portfolio against its IPS's ex-ante risk limits. Tables T-1 to T-24, and the JSON summary `portfolio-risk-report/1.0`.
- `scripts/risk_report.py`: `prepare` keeps a price history and lists what the owner must state, `collect` runs portable, `build` checks the answers and writes the report, and `render` makes the HTML and the PDF.
- Every figure and chart is that of portable's `risky`, which must be 0.51.0 or later. Two derivations are the skill's: shares of risk summed by asset class (D1), and a figure set beside an IPS limit (D2).
- `scripts/report_kit.py` and the base of `assets/report.css` are `portfolio-analytics` 0.5.0's.
