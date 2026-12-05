# Factor model health: Section R (reporting standard)

Part of the `factor-model-health` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-factor-model-health10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** Model name and version, config hash, production or not (a non-production version is said first); the date reviewed; the run reviewed and its type; the fafnir version; the date of the reads; whether data-quality flags were read.
2. **Findings and breaches.** The script's `findings`, then the count of breaches by scope, in one paragraph.
3. **Tables.**
   - **T-1 Breaches:** date (or whole run), scope, name, factor, value and threshold, every one, with what the statistic measures (H.2).
   - **T-2 Coverage:** the coverage rows on the date reviewed, and the per-style imputed shares.
   - **T-3 Fit and stability:** the whole-run return and exposure statistics that were read (R-squared, condition number, Breusch-Pagan rejection share, VIF, autocorrelation and turnover by style).
   - **T-4 Risk-forecast bias:** each bias statistic, its observations, and whether fu judged it.
   - **T-5 Runs and data quality:** the latest promoted run; promoted and superseded counts by type; fu versions; the `factor_*` flags by check and severity, or "not read".
4. **Undefined diagnostics.** Every one, by name.
5. **Limitations.** Every provenance note and every limitation the script returned; the model limitations of F.5 that touch the review.
6. **Provenance.** Run ids, command lines and the Source Ledger.
7. **JSON summary** (R.2), then the disclaimer (R.5).

Values as stored, to sensible precision (shares in percent, near-zero algebra checks in scientific notation). Tags: `[F#]` a fafnir read, `[C#]` a figure from the script's output, `[P#]` a parameter.

### R.2 The JSON summary (`factor-model-health/1.0`)

```json
{
  "schema": "factor-model-health/1.0",
  "generator": {"skill": "factor-model-health", "version": "0.1.0"},
  "model": {"name": "", "version": "", "status": "", "config_hash": ""},
  "production": true,
  "date_reviewed": "",
  "run_ids": [],
  "fafnir_version": "",
  "data_quality_read": false,
  "breaches": 0,
  "result": {},
  "limitations": []
}
```

`result` is the script's output body (`runs`, `diagnostics`, `data_quality`, `findings`), which `scripts/health_review.py` writes under its own schema `factor-model-health-summary/1.0`.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line or MCP call, read name, model version and config hash, date or run, run ids, row count, file saved.
- **Parameter Register:** each parameter of the Phase 0 table, its value and whether the user set it or the default applied.
- **Computation Register:** each reported figure and the file it came from.

### R.4 QA checklist

- [ ] Every read names the same model version and config hash, and the script accepted them.
- [ ] The header states the model version, config hash, date and run reviewed, production status and fafnir version.
- [ ] Every breach is fu's, with its stored threshold; no threshold was added and no value re-judged.
- [ ] Every undefined diagnostic is listed as undefined, not zero.
- [ ] Bias statistics below 60 observations are reported as not yet judged.
- [ ] The data-quality section says whether flags were read, and whether the read was truncated.
- [ ] No operation (re-run, load, promote, purge, resolve) was performed or presented as done.
- [ ] Every provenance note and limitation is in the limitations.

### R.5 Disclaimer

> This report summarizes the stored diagnostics of a statistical factor model's runs. The diagnostics and their thresholds are the model's own; a statistic within its threshold is not proof that the model is right, and one outside it is a signal to investigate, not a finding of error. Nothing here is investment advice.
