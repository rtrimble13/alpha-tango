# Changelog: factor-exposure-report

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-04

First version. Needs fafnir 3.21.0 or later (`duk factor`); the portfolio mode needs fu 0.6.0 or later (`fu.analysis.portfolio_exposures`).

### Added

- **Security mode:** one security's style exposures, industry and estimation-universe membership over a window, tabulated as fafnir serves them, with each style's change.
- **Portfolio mode:** a portfolio's exposures and its active exposures against a benchmark, per date, aggregated by `fu.analysis.portfolio_exposures`; the skill does no aggregation itself.
- **Input checks** in `scripts/exposure_report.py`: reads of different model versions are refused; holdings with no exposure row are listed with their weight and never treated as zero; weight sums are reported, never rescaled.
- **Provenance in every output:** model name, version and config hash, the window, the run ids, the fu version, and every note the reads returned.
- **Section F**, the factor data rules shared across the `factor-analysis` domain.
- **A reporting standard** (Section R): tables per mode, a JSON summary `factor-exposure-report/1.0`, a QA checklist and the disclaimer.
