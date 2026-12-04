# Changelog: factor-exposure-report

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-04

First version. Needs fafnir 3.21.0 or later (`duk factor`); the portfolio mode needs fu 0.6.0 or later (`fu.analysis.portfolio_exposures`).

### Added

- **Security mode:** one security's style exposures, industry and estimation-universe membership over a window, tabulated as fafnir serves them, with each style's change.
- **Portfolio mode:** a portfolio's exposures and its active exposures against a benchmark, per date, from `fu.analysis.portfolio_exposures` (fu 0.6.0): raw exposures, never renormalised, with the covered-basis figure beside them, coverage and imputed weight per date and side, and every uncovered name with its weight. The skill does no aggregation itself.
- **`scripts/exposure_report.py`:** refuses reads of different model versions; takes the model's styles, industry factor codes and first fully observed dates from `duk factor models`; passes the model version, config hash and run ids to fu as context; notes weight sums other than 1, never rescaling them.
- **Provenance in every output:** model name, version and config hash, the window, the run ids, the fu version, and every note the reads returned.
- **Section F**, the factor data rules shared across the `factor-analysis` domain.
- **A reporting standard** (Section R): tables per mode, a JSON summary `factor-exposure-report/1.0`, a QA checklist and the disclaimer.
