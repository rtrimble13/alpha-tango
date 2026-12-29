# Changelog: capital-market-assumptions

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-28

### Added

- **`scripts/cma_set.py`**, which reads only `duk forecast` and computes no return, volatility or correlation:
  - `save` reads each class from the calculation the firm approved, never the default, with the correlations and covariance of the same run. It keeps the answers as served, with checksums, and writes the CSV files that `financial-plan` and `investment-policy` read;
  - `check` runs eight checks for every class, and splits each change since the set in use into the parts fafnir stores;
  - `release` writes a release note. It is refused without a preparer, a review by another person or on a later day, a reason for each failed check and large change, and the COO's approval when a class has moved by more than one point;
  - `watch` compares a later month-end with the set in use, and adds one line to the monthly log.
- **A method file** (`cma-method/1.0`): the approved model version, the calculation for each class, and every stated assumption with its source and review date. A past average is refused as a calculation.
- **Section M**, the method: the files, each check with its limit, the split of a change, and the rules of a release.

### Not yet

- The record of past forecasts, and the reverse-optimization cross-check, for the yearly review of the method.
- A trial on real figures. fafnir holds no run of the model yet.
