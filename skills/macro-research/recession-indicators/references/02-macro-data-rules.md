# Recession indicators: Section M (the macro data rules)

Part of the `recession-indicators` skill ([SKILL.md](../SKILL.md)).

**This section is shared.** Every skill in the `macro-research` domain carries the same Section M, word for word, so that all of them read fafnir's indicators the same way and each stays self-contained for upload. Until shared reference files exist (roadmap R9), a change to one copy is made to all of them in the same pull request.

## Contents

- [M.1 Where the numbers come from](#m1-where-the-numbers-come-from)
- [M.2 Point in time](#m2-point-in-time)
- [M.3 Lag-rule values](#m3-lag-rule-values)
- [M.4 What each value carries](#m4-what-each-value-carries)
- [M.5 Recession labels](#m5-recession-labels)
- [M.6 Licences](#m6-licences)
- [M.7 The lineage block](#m7-the-lineage-block)
- [M.8 No forecasts](#m8-no-forecasts)

<!-- shared-copy: begin economic-dashboard/references/02-macro-data-rules.md section M -->
### M.1 Where the numbers come from

- **Only fafnir's indicator reads.** Every value comes from `duk macro …` or the fafnir MCP read tools that wrap the same reads (`macro_catalogue`, `macro_panel`, `macro_series`, `macro_calendar`, `macro_regime`). Never SQL, never dismal or a vendor for a series fafnir stores, never a number from memory.
- **Vendor modes are not a source.** `duk -S fred|bls|bea macro …` reads the vendor live and stores nothing. Use one only when the user asks for a reconciliation. Label its output as live vendor data that is not point in time, and never use it as a figure in the analysis.
- **A series fafnir does not store is reported as not stored.** Do not try another source: it would not be point in time. Adding a series is fafnir's add-series workflow.
- **Estimated quantities are read, never computed.** The composites are fafnir's, and the regime probabilities are fu's, stored by fafnir. A skill's script applies only stated rules with no estimated parameter.

### M.2 Point in time

The rules are fafnir's (its ADR 0032 and ADR 0033). The skill passes the date and reports what fafnir returns.

1. **Every value read passes an explicit as-of date T** (`--as-of T`). A bare `duk macro` call reads latest, so never make one.
2. **"Now" is a date.** For "now", "today" or "currently", T is today's date, stated in the report.
3. **Latest is only on request.** `--latest` reads the revised history: today's knowledge, which nobody had on a past date. Make a latest read only when the user asks for revised data, label it everywhere, and never mix it with as-of reads.
4. **The next-session rule.** A value published on day d is used only for a session after d. So a read as of T holds what was available before T, and a release on T itself is not in it.
5. **One vintage set.** A change, a year-on-year change or an average compares values that were all known at T. Never subtract a figure of one read from a figure of another as-of date.
6. **A gap is shown, never filled.** No older observation, interpolation or default stands in for a missing value.

### M.3 Lag-rule values

For many series ALFRED's first vintage dates from 2009 to 2014 and carries the whole back history as revised by then. fafnir dates that history by each series' lag rule (`vintage_source` is `lag_rule`): the timing is right, but the value is a revised one.

- **By default they are left out.** A strict read shows such an observation as a gap (`strict_gap`), and the script counts them.
- **On request they are included** with `--real-time dated` on every value read. Each one is then flagged `dated_by_rule`, counted and named.
- **For an early T, expect gaps.** Say how much of the panel could not be read point in time before saying anything about the rest.

### M.4 What each value carries

| Field | Meaning |
|---|---|
| `obs_date` | The period observed. FRED dates a month on its first day |
| `available_on` | The date the value became available; usable from the next session |
| `release_time_et` | The release time, where fafnir knows it. Blank for a series means not known |
| `vintage_source` | `alfred`, `observed`, `calendar`, `lag_rule`, or `derived` for a spread, ratio or composite |
| `realtime_start` | The first date of the vintage read |
| `strict_gap`, `dated_by_rule`, `hindsight` | The flags of M.3 and M.5 |

### M.5 Recession labels

`USREC` is a label, never an input. NBER announces a turn months after it happens. fafnir decides what was known at T and says how in `label_basis`: `vintage`, `announcement`, `stated` or `hindsight`. A label flagged `hindsight` was not known at T, and every label in a latest read is hindsight. Report the flag. Never date a recession yourself.

### M.6 Licences

A series under a `third_party` licence is served only to the owner's own keys. `lineage.withheld` names every series left out, and the composites built on them are withheld too. Report a withheld series as withheld by its licence, never as missing, and say which panels it makes incomplete.

### M.7 The lineage block

Every answer is `{"lineage": {…}, "rows": […]}`, with every value as exact decimal text.

- The script refuses a read whose `as_of` is not the date asked for, a bare read, a truncated answer, and any row available on or after T.
- It copies each read's block into the JSON summary unchanged: ingestion runs, landed documents with their sha256, dismal versions, derivations, flags and what was withheld. The report cites them in its Source Ledger.
- `sources`, `state` and `read_at` describe the warehouse when it was read. The rest depends only on what the rows read.
- The registry (`duk macro series`) and the release calendar have no as-of date. They are as fafnir holds them now, and the report says so.

### M.8 No forecasts

Decline any request for a forecast: a probability of a future recession, a projected value, a next-period regime probability, or a statement that the economy will do something. Say that these skills report what was known at a date, and offer what they can report instead:

- the panels and composites as known at T (`economic-dashboard`);
- the real-time Sahm rule, the spreads' inversion history and the measured leads and lags (`recession-indicators`).

A measured median lead is not a countdown. Never add it to a date.
<!-- shared-copy: end -->
