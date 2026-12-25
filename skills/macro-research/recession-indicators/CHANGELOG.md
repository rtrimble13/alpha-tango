# Changelog: recession-indicators

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.1.0] - 2026-12-25

First version. Needs fafnir 3.84.0 or later (`duk macro`).

### Added

- **The real-time Sahm rule** from the unemployment rates known at a date, with its formula, threshold and reference. A month with no rate makes the figure a lower bound, and the report says how low that rate would have had to be to change the answer.
- **The inversion history** of `T10Y3M`, `T10Y2Y` and `T10YFF` as known at the date: the condition, since when, and every past run.
- **Initial claims** on a four-week average within one vintage set.
- **The composites and the filtered regime probability** as stored, or reported as not yet available.
- **Recession labels** from `USREC` with fafnir's flags, and the registry's **measured leads and lags**, labelled as measured on revised data.
- **The cross-check against FRED's `SAHMREALTIME`**, on request only, labelled as live vendor data.
- **`scripts/recession_report.py`:** refuses a read that is not the one asked for, or that holds anything available on or after the as-of date, applies the rules, and writes the JSON summary and the tables.
- **Section M**, the domain's shared macro data rules, and **a reporting standard** (Section R) with the JSON summary `recession-indicators/1.0`.
- Requests for a forecast or a recession probability are declined. There is no probit.
