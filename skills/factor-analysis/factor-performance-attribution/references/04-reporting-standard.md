# Factor performance attribution: Section R (reporting standard)

Part of the `factor-performance-attribution` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-factor-performance-attribution10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** Portfolio or active; model name and version, config hash, production or not (a non-production version is said first); the period (first and last attributed session); the fafnir and fu versions; the date of the reads; the linking method (Carino).
2. **Coverage first.** The weight with no return and the imputed returns, if any (A.6), before any contribution.
3. **Summary.** Three to five sentences: the return (or active return), the groups that made it up, the largest factor contributions. Facts only.
4. **Tables.**
   - **T-1 Return and its parts:** portfolio return, benchmark return and total (active) return; then market, industry, style, specific and unattributed, which sum to the total; the reconciliation figures.
   - **T-2 Factor contributions:** every factor's linked contribution, largest absolute first, with its group.
   - **T-3 Daily detail:** the sessions with the largest absolute total, and any session named, from `daily`.
   - **T-4 Names without a return, and imputed returns:** date, side, security and weight, every one.
5. **Limitations.** Every provenance note, every limitation fu and the script returned, and the model limitations of F.5 that touch the report.
6. **Provenance.** Run ids and their lineage (type, load date), command lines and the Source Ledger.
7. **JSON summary** (R.2), then the disclaimer (R.5).

Returns and contributions in percent to two decimals (or basis points, said once). Tags: `[F#]` a fafnir read, `[C#]` a figure from the script's output, `[P#]` a parameter.

### R.2 The JSON summary (`factor-performance-attribution/1.0`)

```json
{
  "schema": "factor-performance-attribution/1.0",
  "generator": {"skill": "factor-performance-attribution", "version": "0.1.0"},
  "mode": "active",
  "model": {"name": "", "version": "", "status": "", "config_hash": ""},
  "production": true,
  "period": {"first_session": "", "last_session": ""},
  "run_ids": [],
  "fafnir_version": "",
  "fu_version": "",
  "linking": "carino",
  "result": {},
  "limitations": []
}
```

`result` is the script's output body (`total_return`, `portfolio_return`, `benchmark_return`, `contributions`, `groups`, `reconciliation`, `checks`, `daily`), which `scripts/attribution_report.py` writes under its own schema `factor-performance-attribution-summary/1.0`. Numbers are decimals.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line, read name, model version and config hash, dates, run ids, row count, file saved; the holdings and benchmark files with their row counts.
- **Parameter Register:** each parameter of the Phase 0 table, its value and whether the user set it or the default applied.
- **Computation Register:** each reported figure and the file it came from.

### R.4 QA checklist

- [ ] Every read names the same model version and config hash, and the script accepted them.
- [ ] The header states the model version, config hash, period, production status, fafnir and fu versions, and Carino linking.
- [ ] No contribution was computed, summed into a new group or re-linked outside fu.
- [ ] The groups sum to the total return; the reconciliation figures are reported.
- [ ] Every held name without a return, and every imputed return, is listed with its weight before the contributions are discussed.
- [ ] Unattributed return is reported as such, not spread over factors.
- [ ] Weights are as given; none was rescaled.
- [ ] Every provenance note and fu limitation is in the limitations.
- [ ] No sentence recommends a trade or a tilt.

### R.5 Disclaimer

> This report attributes a portfolio's past return to the factors of a statistical model. Contributions are model estimates, depend on the model's definitions and data, and describe the past only. Nothing here is investment advice or a recommendation to take or change any position.
