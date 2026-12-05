# Changelog: factor-risk-decomposition

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.2.0] - 2026-12-05

Needs fafnir 3.22.4 or later (was 3.21.0): a breaking change, a MINOR bump before 1.0.0.

### Changed

- **Specific returns are read with `duk factor specific --symbols-file`**, which fafnir 3.22.4 added, instead of the securities passed on the command line with `$(cat …)`, the same way the exposures are read. No output changes.

## [0.1.0] - 2026-12-05

First version. Needs fafnir 3.21.0 or later (`duk factor`) and fu 0.7.0 or later (`fu.analysis.risk_decomposition`; checked with fu 0.8.0, whose analysis module is unchanged from 0.7.0).

### Added

- **Total and active risk decomposition** at one close: total risk, factor and specific variance, each factor's exposure, contribution, share and marginal contribution to risk, and the largest contributing securities, all from `fu.analysis.risk_decomposition`. The skill multiplies no matrix itself.
- **`scripts/risk_report.py`:** orders the covariance matrix for fu by its labels; refuses a correlation matrix, a covariance dated after the analysis date, a matrix whose factors are not the model's, and exposures and specific risk from two runs; takes the holdings in force on the date and notes weight sums other than 1 without rescaling; lists every holding left out (no exposure, no specific risk) with its weight, and the weight on imputed exposures; refuses a result whose contributions do not sum to the total variance within 1e-9 of it.
- **Provenance in every output:** model name, version and config hash, the analysis date and the covariance's date, the run ids, the fafnir and fu versions, and every note the reads and fu returned.
- **Section F**, the factor data rules shared across the `factor-analysis` domain, and **Section D**, the decomposition method.
- **A reporting standard** (Section R): tables T-1 to T-4, a JSON summary `factor-risk-decomposition/1.0`, a QA checklist and the disclaimer.
