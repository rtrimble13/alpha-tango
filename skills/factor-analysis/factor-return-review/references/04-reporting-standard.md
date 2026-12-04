# Factor return review: Section R (reporting standard)

Part of the `factor-return-review` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-factor-return-review-report10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** Model name and version, config hash, production or not (a non-production version is said here first), the window, the fafnir version, the date of the reads.
2. **Summary.** Three to five sentences: which factors returned most and least over the window and the recent sub-window, which were most volatile, and whether any moved well beyond their noise. Facts only.
3. **T-1 Factor returns.** One row per factor: role, compounded return (window), compounded return (recent N), mean daily return, daily standard deviation, its sqrt(252) scaling (labelled), share of sessions with `abs(t)` over the threshold, sessions without a return. Returns in percent to two decimals; label the units.
4. **T-2 Notable moves.** Date, factor, return, standard error, t-statistic, run id.
5. **T-3 Mimicking indices.** Factor, method, start and end level, window change, the factor's compounded return, their difference. Name the factors with no index.
6. **T-4 Limitations.** Every provenance note, factors first observed after the window's start, sessions without a return, a window cut at the model's start, and the model limitations of F.5 that touch the review.
7. **Provenance.** The run ids, the command lines and the Source Ledger.
8. **JSON summary** (R.2), then the disclaimer (R.5).

Tags: `[F#]` a fafnir read, `[C#]` a computed figure (from `review.json`), `[P#]` a parameter.

### R.2 The JSON summary (`factor-return-review-report/1.0`)

```json
{
  "schema": "factor-return-review-report/1.0",
  "generator": {"skill": "factor-return-review", "version": "0.1.0"},
  "model": {"name": "", "version": "", "status": "", "config_hash": ""},
  "production": true,
  "window": {"start_date": "", "end_date": ""},
  "run_ids": [],
  "fafnir_version": "",
  "parameters": {"recent_sessions": 21, "t_threshold": 2.0, "top_moves": 10},
  "factors": [],
  "notable_moves": [],
  "indices": [],
  "limitations": []
}
```

`factors`, `notable_moves`, `indices` and `limitations` are copied from `review.json`, which `scripts/return_review.py` writes under its own schema `factor-return-review-summary/1.0`. Numbers are decimals (0.0123 is 1.23%), never percent strings.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line, read name, model version and config hash, dates, run ids, row count, file saved.
- **Parameter Register:** each parameter of the Phase 0 table, its value and whether the user set it or the default applied.
- **Computation Register:** each reported statistic, the script that computed it and its file.

### R.4 QA checklist

- [ ] Every read names the same model version and config hash.
- [ ] The header states the model version, config hash, window and production status.
- [ ] Every number in T-1 to T-3 is in `review.json` or a read; none is typed from memory.
- [ ] The sqrt(252) figure is labelled as a scaling convention.
- [ ] Every provenance note is in T-4.
- [ ] Sessions without a return are counted, not filled.
- [ ] Index differences above 1e-6 are reported, not adjusted.
- [ ] No sentence recommends a factor tilt.
- [ ] The run ids in the JSON summary equal those in the reads.

### R.5 Disclaimer

> This review describes the historical estimated returns of a statistical factor model. Factor returns are estimates with sampling error, are not investable returns, and carry no trading costs. Past factor performance does not indicate future performance. Nothing here is investment advice or a recommendation to take any position.
