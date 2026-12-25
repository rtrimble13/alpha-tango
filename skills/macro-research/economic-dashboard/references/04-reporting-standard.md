# Economic dashboard: Section R (reporting standard)

Part of the `economic-dashboard` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-economic-dashboard10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** The as-of date and basis, in the script's words ("as known before the session of …", or the LATEST label); strict or dated; the fafnir version; the date of the reads.
2. **What the indicators showed.** Three to five sentences: each panel's counts, the composites, and the changes that stand out, each with its series, period and value. If much of a panel could not be read, say so first. No forecast and no verdict.
3. **Tables**, from `tables.md` unchanged.
   - **T-1 Leading, T-2 Coincident, T-3 Lagging:** each series' value, observation date, change, year-on-year change, `age_days`, availability, vintage source, next release and flags.
   - **T-4 Composites:** level, month, change, change over 12 months, vintage, availability, method and version.
   - **T-5 Lag-rule values:** how many were left out or included, by panel.
4. **Data-quality flags.** Every open flag the script returned, or "not read".
5. **Limitations.** Every item in the summary's `limitations`, and the notes of D.7 that touch a series you comment on.
6. **Source Ledger** (R.3), with the lineage of each read.
7. **JSON summary** (R.2), then the disclaimer (R.5).

Tags: `[F#]` a fafnir read, `[C#]` a figure the script computed (`age_days`, a composite's 12-month change, a count), `[P#]` a parameter.

### R.2 The JSON summary (`economic-dashboard/1.0`)

The script writes it. Attach it whole.

| Key | Holds |
|---|---|
| `schema`, `generator` | `economic-dashboard/1.0`; the skill and its version |
| `basis` | `as_of` (a date or `latest`), `label`, `real_time`, `next_session_rule`, `age_measured_on`, `calendar` |
| `panels[]` | For each panel: `series[]`, `counts`, `withheld[]` and `lag_rule` |
| `panels[].series[]` | `code`, `title`, `units`, `frequency`, `status`, `value`, `obs_date`, `change`, `yoy`, `direction`, `age_days`, `available_on`, `release_time_et`, `vintage_source`, `realtime_start`, `next_release`, `flags` |
| `composites` | `status` (`read` or `not_available`, with `reason`), `series[]` with `change_12m_pct`, `derivation` and `derivation_version`, and `withheld[]` |
| `data_quality` | Whether flags were read, and those open |
| `limitations` | Each one in words |
| `lineage` | Each read's lineage block as served, by file name |

Values are exact decimal text. Only the tables round.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line or MCP call, read name, `as_of`, real-time mode, ingestion runs, dismal versions, fafnir version, row count, file saved.
- **Parameter Register:** each parameter of the Phase 0 table, its value, and whether the user set it or the default applied.
- **Computation Register:** each figure the script computed, with its formula (D.2, D.5).

### R.4 QA checklist

- [ ] The header states the as-of date, or the LATEST label, and the script accepted every read.
- [ ] Every number in the prose is in the summary, with the same sign, units and period.
- [ ] No sentence says or implies what will happen.
- [ ] No sentence calls a rise good or bad without saying which way the series runs.
- [ ] Series left out by a lag rule, missing or withheld are each named as what they are.
- [ ] The composites are called fafnir's, with their vintage, or reported as not yet available.
- [ ] Every limitation the script returned is in the report.
- [ ] The lineage, the JSON summary and the disclaimer are included.

### R.5 Disclaimer

> This report describes economic indicators as they were known at the date stated, from public statistics and series derived from them. Many are later revised. It is not a forecast of the economy, and it is not investment advice or a recommendation to buy, sell or hold any security.
