# Factor exposure report: Section R (reporting standard)

Part of the `factor-exposure-report` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-factor-exposure-report10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** Mode; model name and version, config hash, production or not (a non-production version is said first); the window or holdings dates; the fafnir version and, for a portfolio, the fu version; the date of the reads.
2. **Summary.** Three to five sentences: the largest style exposures (or active exposures), the industry weights that matter, and how they changed. Facts only.
3. **Security mode tables.**
   - **T-1 Latest exposures:** each style's final exposure on the last date, with its imputed flag; the industry; whether the security was in the estimation universe.
   - **T-2 Change over the window:** each style's first and last value and their difference.
4. **Portfolio mode tables.**
   - **T-1 Exposures on the latest holdings date:** per style, the portfolio, benchmark and active exposure (raw, not renormalised), then the portfolio's covered-basis exposure in a column headed "covered basis" with the covered share, and the imputed weight. The covered-basis figure never replaces the raw one.
   - **T-2 Industry weights:** portfolio, benchmark and active weight per industry, and the market exposure (the covered weight).
   - **T-3 Over time:** the active exposures on the first and last holdings dates and any date named.
   - **T-4 Coverage:** per date and side, total weight (as given), covered weight and share, imputed weight and share.
   - **T-5 Uncovered names:** date, side, security and weight, every one.
5. **Limitations.** Every provenance note, every uncovered holding, imputed shares, factors first observed after the window's start, and the model limitations of F.5 that touch the report.
6. **Provenance.** Run ids, command lines and the Source Ledger.
7. **JSON summary** (R.2), then the disclaimer (R.5).

Exposures are in standard-deviation units of the estimation universe, to two decimals; industry weights in percent. Say which exposure measure each table shows (E.2). Tags: `[F#]` a fafnir read, `[C#]` a figure from the script's output, `[P#]` a parameter.

### R.2 The JSON summary (`factor-exposure-report/1.0`)

```json
{
  "schema": "factor-exposure-report/1.0",
  "generator": {"skill": "factor-exposure-report", "version": "0.1.0"},
  "mode": "security",
  "model": {"name": "", "version": "", "status": "", "config_hash": ""},
  "production": true,
  "window": {"start_date": "", "end_date": ""},
  "run_ids": [],
  "fafnir_version": "",
  "fu_version": null,
  "exposure_measure": "final",
  "result": {},
  "limitations": []
}
```

`result` is the script's output body (`series` and `change` for a security; `checks`, `factors`, `coverage` and `uncovered` for a portfolio), which `scripts/exposure_report.py` writes under its own schema `factor-exposure-report-summary/1.0`. Numbers are decimals.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line, read name, model version and config hash, dates, run ids, row count, file saved; the holdings and benchmark files with their row counts.
- **Parameter Register:** each parameter of the Phase 0 table, its value and whether the user set it or the default applied.
- **Computation Register:** each reported figure and the file it came from.

### R.4 QA checklist

- [ ] The exposures and models reads name the same model version and config hash.
- [ ] The header states the model version, config hash, window and production status, and the fu version for a portfolio.
- [ ] No exposure was averaged or summed outside fu.
- [ ] Every uncovered holding is listed with its weight, and no uncovered holding is shown as a zero exposure.
- [ ] The covered-basis figure, where shown, is labelled as such and sits beside the raw exposure, never in its place.
- [ ] Weights are as given; none was rescaled.
- [ ] Imputed exposures are flagged and their share reported.
- [ ] Every provenance note is in the limitations.
- [ ] Each table says which exposure measure it shows.
- [ ] No sentence recommends changing an exposure.

### R.5 Disclaimer

> This report describes a security's or a portfolio's estimated exposures in a statistical factor model. Exposures are model estimates, standardized against the model's universe, and depend on the model's definitions and data. Nothing here is investment advice or a recommendation to take or change any position.
