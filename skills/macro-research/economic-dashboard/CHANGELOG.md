# Changelog: economic-dashboard

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-25

First version. Needs fafnir 3.84.0 or later (`duk macro`).

### Added

- **The dashboard:** the leading, coincident and lagging panels and fafnir's three composites as known at a date. Each series shows its value, change, year-on-year change, `age_days`, availability, vintage source, next scheduled release and flags.
- **Point in time by default:** every value read passes an as-of date. Revised data is read only on request, and labelled in the report, the tables and the JSON summary.
- **Lag-rule values** left out by default and counted, or included and flagged on request.
- **`scripts/dashboard.py`:** refuses a read that is not the one asked for, or that holds anything available on or after the as-of date, and writes the JSON summary and the tables.
- **Section M**, the macro data rules shared across the `macro-research` domain.
- **A reporting standard** (Section R): five tables, the JSON summary `economic-dashboard/1.0`, a QA checklist and the disclaimer.
- Requests for a forecast are declined.
