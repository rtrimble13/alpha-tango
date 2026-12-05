# Changelog: factor-performance-attribution

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.2.0] - 2026-12-05

Needs fafnir 3.22.4 or later (was 3.21.0): a breaking change, a MINOR bump before 1.0.0.

### Changed

- **Specific returns are read with `duk factor specific --symbols-file`**, which fafnir 3.22.4 added, instead of the securities passed on the command line with `$(cat …)`, the same way the exposures are read. No output changes.

## [0.1.0] - 2026-12-05

First version. Needs fafnir 3.21.0 or later (`duk factor`) and fu 0.7.0 or later (`fu.analysis.performance_attribution`; checked with fu 0.8.0, whose analysis module is unchanged from 0.7.0).

### Added

- **Portfolio and active attribution** over a period: each factor's contribution, grouped into market, industry, style, specific and unattributed, linked by Carino's method and reconciled to the compounded return, all from `fu.analysis.performance_attribution`. The skill computes and links nothing itself.
- **`scripts/attribution_report.py`:** joins each security-session's exposures to its total and specific return and refuses a pair from two runs; accepts a window read in chunks; refuses an exposures read that skips a session and a session with no return for some factor; lists every held name without a return and every imputed (delisting) return with its weight; notes weight sums other than 1 without rescaling; records the runs' type and load dates from `duk factor runs`.
- **Provenance in every output:** model name, version and config hash, the period, the run ids and their lineage, the fafnir and fu versions, and every note the reads and fu returned.
- **Section F**, the factor data rules shared across the `factor-analysis` domain, and **Section A**, the attribution method.
- **A reporting standard** (Section R): tables T-1 to T-4, a JSON summary `factor-performance-attribution/1.0`, a QA checklist and the disclaimer.
