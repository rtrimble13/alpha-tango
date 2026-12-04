# Changelog: factor-return-review

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-04

First version. Needs fafnir 3.21.0 or later (`duk factor`).

### Added

- **A review of factor returns over a window:** compounded returns over the window and its recent sessions, mean and daily standard deviation (with its sqrt(252) scaling labelled as a convention), the share of sessions with a large t-statistic, and the largest moves ranked by t-statistic.
- **Factor-mimicking index performance** beside each factor's compounded return, with their difference reported as a consistency check.
- **Provenance in every output:** model name, version and config hash, the window, the run ids, and every note the reads returned.
- **`scripts/return_review.py`:** the summary statistics, standard library only; it refuses reads that name different model versions.
- **Section F**, the factor data rules shared across the `factor-analysis` domain.
- **A reporting standard** (Section R): tables T-1 to T-4, a JSON summary `factor-return-review-report/1.0`, a QA checklist and the disclaimer.
