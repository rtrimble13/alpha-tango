# Changelog: factor-model-health

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-05

First version. Needs fafnir 3.21.0 or later (`duk factor`). It calls no fu function: the diagnostics and their thresholds are fu's, stored by fafnir.

### Added

- **A health review of the model's latest runs:** fu's stored diagnostics on a date and for the whole run, every breach fu recorded, coverage and imputation, regression and risk-forecast statistics, the runs fafnir promoted and superseded, and the factor data-quality flags when the reader has fafnir's MCP ops profile.
- **`scripts/health_review.py`** (standard library only): refuses diagnostics of different model versions and a run whose config hash is not the model's; lists undefined diagnostics as undefined, never zero; says when the data-quality flags were not read or were truncated; adds no threshold of its own.
- **Section F**, the factor data rules shared across the `factor-analysis` domain, and **Section H**, the diagnostics catalogue and how to read it.
- **A reporting standard** (Section R): tables T-1 to T-5, a JSON summary `factor-model-health/1.0`, a QA checklist and the disclaimer.
