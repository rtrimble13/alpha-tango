# Changelog: equity-screening

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-11-30

First version: bottom-up screening on fundamentals. Needs fafnir 3.11.0 or later (`factor_screen`, or `duk sc`).

### Added

- **Bottom-up screens** of the U.S.-listed universe on the factor panel:
  - filters, ranks within sector, multi-factor composites and decile sorts;
  - as of today, or at the panel's month-end on or before a past date;
  - exact dates and reporting lags through `duk sc` with a database connection.
- **The funnel in every report** (T-2): how many securities each step removed, and how many for holding NULL.
- **Point-in-time rules:**
  - dead issuers stay in historical universes;
  - estimated knowledge dates are excluded on past dates;
  - today's state is never a filter on a past date;
  - classification is stated as today's.
- **A currency-mismatch policy for ADRs** (S.2): exclude when a price- or EV-based factor is used, keep otherwise, and convert at a cited FX rate only on request.
- **`scripts/screen_calc.py`:** winsorizing, z-scores within the group, composites, deciles and the shortlist, in the standard library only. It refuses a truncated cross-section.
- **A reporting standard** (Section R):
  - tables T-1 to T-6;
  - a JSON summary, `equity-screening-report/1.0`, with a `generator` field (skill and version) and the fafnir version and route;
  - a hand-off of each shortlisted name to `equity-valuation`, by `sid:` at the resolved as-of date;
  - a QA checklist (Section Q).
- fafnir's data rules and factor definitions (Section 2.3), copied word for word from `equity-valuation` 2.3, until shared reference files exist (roadmap R9).
