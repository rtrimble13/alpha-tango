# Equity screening: Section R (reporting standard)

Part of the `equity-screening` skill ([SKILL.md](../SKILL.md)). Section numbers (R.1 to R.8) and table IDs (T-1 to T-6) are stable, so reports, reviews and changelogs can cite them.

## Contents

- [R.1 Report template](#r1-report-template)
- [R.2 Provenance tags](#r2-provenance-tags)
- [R.3 Required tables](#r3-required-tables)
- [R.4 Ledgers and registers](#r4-ledgers-and-registers)
- [R.5 The hand-off to equity-valuation](#r5-the-hand-off-to-equity-valuation)
- [R.6 Machine-readable summary](#r6-machine-readable-summary)
- [R.7 Confidence](#r7-confidence)
- [R.8 Language](#r8-language)

## R. Reporting standard

Principles: the conclusion first, then the evidence, then the method. Every number is traceable to a source, a computation or a parameter. The same headings and tables appear in every report, so two screens can be compared side by side. The report, `spec.json`, the screen result, `scored.csv`, `scored_summary.json` and the command lines form one package.

### R.1 Report template

Use these headings in this order. A "quick screen" keeps §1, §3, §5, §8 and §10.

```text
# Screen: [criteria in a few words], as of [as-of date]

## 1. Summary
   The criteria in one sentence; the as-of date requested and resolved (latest,
   or the panel's month-end); the universe and how many matched; the shortlist's
   size and its top names with their composite; confidence (R.7).
## 2. Screen definition                 T-1, with the parameter IDs
## 3. Universe and funnel               T-2
## 4. Method                            T-4: normalization, groups, coverage, winsorizing bounds
## 5. Shortlist                         T-3
## 6. Exclusions and flags              T-5
## 7. Hand-off to equity-valuation      T-6
## 8. Data gaps and limitations
   Always: classification is today's; coverage is U.S.-listed securities with
   SF1 statements; the currency-mismatch policy applied (S.2) and its count;
   any factor under 80% coverage; any requested date served as a month-end.
## 9. Appendices
   A. Source Ledger  B. Computation Register  C. Parameter Register
   D. Files and command lines  E. Generator: skill name and version, the fafnir
      version and route (MCP or duk)
## 10. Disclaimer
   "This screen is for informational purposes. It is not investment advice or a
   recommendation to buy or sell any security. A security's place on the
   shortlist means only that it met the stated criteria on the data listed in
   Appendix A, as known on the as-of date. The criteria, thresholds and weights
   in Appendix C are choices that may not suit any particular purpose."
```

### R.2 Provenance tags

Inline tags follow each value: `0.0734 [F2]`, `1.42 [C3]`, `ROIC above 0.12 [A1]`.

| Tag | Means | Ledger |
|---|---|---|
| `[F#]` | Retrieved from fafnir | Source Ledger: the tool or duk command with every argument, the resolved as-of date, `source`, `refreshed_as_of` |
| `[C#]` | Computed by a saved script | Computation Register: the script, its inputs (IDs) and the output used |
| `[A#]` | A screen parameter: a threshold, direction, weight, group or bound | Parameter Register: value, rationale and anchor (for example, the universe percentile it sits at) |
| `[D#]`, `[S#]`, `[X#]` | dismal, a filing, a reference source: used only for an S.2 conversion or a Phase 4 check | As in `equity-valuation` 9.2 |

### R.3 Required tables

| ID | Table | Columns |
|---|---|---|
| T-1 | Screen definition | Item (universe filter, factor filter, ranked factor, group, winsorizing, weights, shortlist size, mismatch policy), value, direction where ranked, parameter ID, rationale |
| T-2 | **Funnel** | Step, remaining, removed, removed for NULL, as fafnir returned it; then the scoring steps (scored, unscored for coverage or group size), the exclusions after scoring (T-5) and the shortlist size |
| T-3 | Shortlist | Rank, `sid:<security_id>`, symbol on the as-of date, company, sector, industry, market cap (trading currency), each factor's value and z-score, composite, decile, `days_since_filing`, `knowledge_source`, flags |
| T-4 | Method and coverage | Per factor: family, direction, weight, present, scored, coverage, winsorizing bounds. Then the group sizes, with groups under the minimum marked. |
| T-5 | Exclusions and flags | `sid`, symbol, the reason (frozen feed, DQ flag and what the check found, mismatch, value disproved), the evidence ID |
| T-6 | Hand-off | `sid`, symbol, the suggested `equity-valuation` task, the request text (R.5) |

The funnel (T-2) is never summarized away. A step's NULL removals carry their reason where it is known: no basis, currency mismatch, a non-positive denominator.

### R.4 Ledgers and registers

- **Source Ledger:** `ID | Tool or command (all arguments) | As-of requested → resolved | Source relation | refreshed_as_of | Retrieved (UTC) | File`.
- **Computation Register:** `ID | Script and command line | Inputs (IDs) | Output used | Value`.
- **Parameter Register:** `ID | Parameter | Value | Rationale | Anchor`. Every default in Phase 0 that applied is an entry, marked "default".

### R.5 The hand-off to equity-valuation

Each shortlisted name gets one line in T-6 and one entry in `handoff` (R.6):

```text
Quick look at sid:<security_id> (<symbol>) as of <as-of date>: relative value (Task 2).
Context: shortlisted by equity-screening <version> on <criteria>; composite <value>,
decile <d>; screen package <path>.
```

- **Identify by `sid:`.** Tickers are reused, and `sid:` names exactly the security that was screened.
- **Use the same as-of date.** For a month-end screen, the resolved month-end is the as-of date, not the one requested.
- **Suggest Task 2, relative value,** as the first step. It reuses the peers and the panel at the same date. Task 1 (fair value) is the user's call.
- **Hand-offs run only when the user asks.** Each one is a separate `equity-valuation` engagement, with its own gates.

### R.6 Machine-readable summary

Append a fenced JSON block:

```json
{
  "schema": "equity-screening-report/1.0",
  "generator": {"skill": "equity-screening", "version": ""},
  "fafnir": {"version": "", "route": "mcp|duk", "read": "cross_section"},
  "as_of_requested": "YYYY-MM-DD",
  "as_of": "YYYY-MM-DD",
  "as_of_kind": "latest|month_end|exact_date",
  "source": "",
  "refreshed_as_of": "YYYY-MM-DD",
  "lag_days": 0,
  "mode": "bottom_up",
  "universe": {"sector": [], "industry": [], "exchange": null, "currency": null,
               "min_market_cap": null, "max_market_cap": null,
               "exclude_currency_mismatch": false, "exclude_estimated": false,
               "exclude_dq": false},
  "currency_mismatch_policy": "exclude|keep|convert",
  "filters": [{"column": "", "op": ">", "value": 0.0, "parameter": "A1"}],
  "factors": [{"column": "", "family": "", "direction": "higher|lower", "weight": 1.0,
               "coverage": 0.0}],
  "method": {"normalization": "zscore_within_sector", "group": "sector",
             "winsorize": [0.01, 0.99], "min_group": 3, "min_weight_share": 0.5},
  "funnel": [{"step": "", "remaining": 0, "removed": 0, "removed_null": 0}],
  "matched": 0,
  "scored": 0,
  "shortlist": [{"rank": 1, "security_id": 0, "symbol": "", "company_name": "",
                 "sector": "", "industry": "", "composite": 0.0, "decile": 10,
                 "factors": {}, "flags": []}],
  "excluded_after_scoring": [{"security_id": 0, "symbol": "", "reason": ""}],
  "handoff": [{"security_id": 0, "symbol": "", "skill": "equity-valuation",
               "task": "relative_value", "request": ""}],
  "confidence": "high|medium|low",
  "data_gaps": [{"item": "", "impact": "", "treatment": ""}],
  "sources": [{"id": "F1", "locator": "", "retrieved_utc": ""}],
  "parameters": [{"id": "A1", "name": "", "value": "", "rationale": ""}]
}
```

Conventions:

- Factor values are as fafnir returns them: ratios as decimals (0.0734), market cap in the trading currency. Dates are ISO.
- `as_of_requested` is null for a screen at today's snapshot.
- `filters` are the factor filters. Universe filters are in `universe`. A filter-only screen has an empty `factors` and a null `method`.
- `factors` in `shortlist[]` maps each ranked column to its value.
- `generator.version` is the `metadata.version` in this skill's SKILL.md frontmatter. Read that file if the frontmatter is not in context, and never write a version from memory. `fafnir.version` is what `duk --version` printed, or "MCP" when only the MCP route was used and no version is available.

### R.7 Confidence

| Level | When |
|---|---|
| High | The whole cross-section was scored; every ranked factor has at least 80% coverage; the as-of date was served as asked; no unresolved flag on a shortlisted name |
| Medium | Neither high nor low |
| Low | A ranked factor under 60% coverage; the universe had to be narrowed to fit a row cap; a requested date served as a different month-end and the difference matters to the user's question; or more than a fifth of the shortlist excluded after scoring |

### R.8 Language

- Use "passes the screen", "ranks in the top decile of its sector on …", "scores above the sector mean on …". Avoid "cheap", "attractive", "a buy", "undervalued": a screen does not value anything.
- Name the as-of date and the source with every result: "as known at the panel's 2015-06-30 month-end".
- Say that classification is today's whenever a sector or industry is named in a historical screen.
