# Changelog: candidate-factor-evaluation

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.2.0] - 2026-12-05

Needs fafnir 3.22.4 or later (was 3.21.0): a breaking change, a MINOR bump before 1.0.0.

### Changed

- **Specific returns are read with `duk factor specific --symbols-file`**, which fafnir 3.22.4 added, instead of the securities passed on the command line with `$(cat …)`, the same way the exposures are read. No output changes.

## [0.1.0] - 2026-12-05

First version. Needs fafnir 3.21.0 or later (`duk factor`) and fu 0.7.0 or later (`fu.analysis.evaluate_candidate`, or `fu factor evaluate`; checked with fu 0.8.0, whose analysis module is unchanged from 0.7.0).

### Added

- **Two ways in:** from the candidate's values and saved `duk factor exposures` and `specific` reads (fu's `evaluate_candidate` called on them), or from the JSON `fu --format json factor evaluate` printed.
- **fu's figures as returned:** IC and rank IC by horizon, quantile spread, return net of the model, incremental R-squared, variance inflation, correlation with each style, turnover and limitations. The skill computes no statistic itself.
- **A stated bar** (Section C.4): fu's figures judged criterion by criterion against thresholds the user may set (defaults: 252 dates, |t| of 3.0 for the rank IC and the net return, mean VIF of 10, a largest style correlation of 0.7, ESTU coverage of 80%, and the rank IC and net return agreeing in sign). The verdict is "meets the stated bar: refer to the owner", "does not meet the stated bar" or "inconclusive"; promotion is the owner's decision through a new model version.
- **`scripts/candidate_report.py`:** refuses reads of different model versions, exposures and returns from two runs, duplicated candidate values, and an evaluation fu could not complete; says which candidate values fall outside the sessions read; checks the fu output's model against `duk factor models` and its run against `duk factor runs`.
- **Section F**, the factor data rules shared across the `factor-analysis` domain, and **Section C**, the evaluation method and the bar.
- **A reporting standard** (Section R): tables T-1 to T-4, a JSON summary `candidate-factor-evaluation/1.0`, a QA checklist and the disclaimer.
