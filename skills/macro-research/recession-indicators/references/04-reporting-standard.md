# Recession indicators: Section R (reporting standard)

Part of the `recession-indicators` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-recession-indicators10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** The as-of date and basis, in the script's words ("as known before the session of …", or the LATEST label); strict or dated; the fafnir version; the date of the reads.
2. **What the indicators showed.** Four to six sentences: the Sahm figure against its threshold, each spread's condition, claims, the composites and regime or their absence, and the latest label. State conditions at the date. No forecast and no overall verdict.
3. **Tables**, from `tables.md` unchanged.
   - **T-1 Sahm rule:** month, averages, indicator, threshold, how many earlier averages were known, and the cross-check if it was run.
   - **T-2 Initial claims:** latest week, four-week average, and the average a week and 52 weeks earlier.
   - **T-3 Term spreads:** value, date, condition, since when, and where the history starts.
   - **T-4 Runs of inversion:** those of 21 observations or more, and a count of the shorter.
   - **T-5 Composites and regime:** as stored, with vintage or run date, and method or model version.
   - **T-6 Recession labels:** each recession in the range, with its label basis and flag.
   - **T-7 Measured leads and lags:** medians at peaks and troughs with the number of turns, labelled as measured on revised data.
4. **Limitations.** Every item in the summary's `limitations`.
5. **The Sahm cross-check.** Its result if it was run; otherwise the command the analyst can run.
6. **Source Ledger** (R.3), with the lineage of each read.
7. **JSON summary** (R.2), then the disclaimer (R.5).

Tags: `[F#]` a fafnir read, `[C#]` a figure the script computed, `[P#]` a parameter, `[V#]` live vendor data.

### R.2 The JSON summary (`recession-indicators/1.0`)

The script writes it. Attach it whole.

| Key | Holds |
|---|---|
| `schema`, `generator` | `recession-indicators/1.0`; the skill and its version |
| `basis` | `as_of` (a date or `latest`), `label`, `real_time`, `next_session_rule` |
| `sahm_rule` | `status`, `month`, `latest_rate`, `average`, `low`, `low_month`, `averages_known`, `indicator`, `lower_bound`, `signal`, `would_signal_if`, `recent[]`, the formula, threshold and reference |
| `sahm_cross_check` | `not_run` with the command, or `run` with the vendor's value and the difference |
| `initial_claims` | `status`, `week`, `latest`, `average`, the earlier averages and the change over 52 weeks |
| `term_spreads[]` | For each spread: value, `condition`, `current_run`, `last_inverted_on`, `history_from`, and every run in `runs[]` |
| `composites`, `regime` | As stored, or `not_available` with `reason` |
| `recession_labels` | `recessions[]` with `label_basis` and `hindsight`, the latest label, and the months not known |
| `lead_lag` | `indicators[]` with medians, turns and method, and the label "measured on revised data" |
| `forecast` | Always null: the skill makes none |
| `limitations`, `lineage` | Each limitation in words; each read's lineage block as served, by file name |

Values read are exact decimal text. Computed figures are rounded to four places, or two for claims, after every comparison is made.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line or MCP call, read name, `as_of`, real-time mode, ingestion runs, dismal versions, fafnir version, row count, file saved. A vendor read is marked live and not point in time.
- **Parameter Register:** each parameter of the Phase 0 table, its value, and whether the user set it or the default applied.
- **Computation Register:** each figure the script computed, with its formula and section (I.1, I.4, I.5).

### R.4 QA checklist

- [ ] The header states the as-of date, or the LATEST label, and the script accepted every read.
- [ ] Every number in the prose is in the summary, with the same sign, units and period.
- [ ] No sentence gives or implies the chance or timing of a future recession.
- [ ] The Sahm threshold's calibration on revised data is stated. A lower bound is called one, and the missing month is named.
- [ ] Every inversion is stated as a condition with its dates.
- [ ] The regime probability is called filtered, with its reference month, model version and run id, or reported as not yet available.
- [ ] The labels show fafnir's flags, and the note that NBER announces turns months late.
- [ ] The lead and lag table is labelled as measured on revised data, with its turn counts.
- [ ] A vendor cross-check, if run, is labelled live and changes no figure.
- [ ] Every limitation the script returned is in the report, with the lineage, the JSON summary and the disclaimer.

### R.5 Disclaimer

> This report describes recession indicators as they were known at the date stated, from public statistics and series derived from them. Many are later revised. An indicator at its threshold is a condition that has been observed, not a finding that a recession has begun or will begin. This is not a forecast of the economy, and it is not investment advice or a recommendation to buy, sell or hold any security.
