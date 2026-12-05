# Factor risk decomposition: Section R (reporting standard)

Part of the `factor-risk-decomposition` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-factor-risk-decomposition10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** Total or active risk; model name and version, config hash, production or not (a non-production version is said first); the analysis date and the covariance's date with its half-life; the holdings' date; the fafnir and fu versions; the date of the reads; annualization ×252.
2. **Coverage first.** Every holding left out, with its weight and reason, and the weight on imputed exposures (D.5).
3. **Summary.** Three to five sentences: total (or active) risk, its factor and specific shares, the largest contributing factors and securities. Facts only.
4. **Tables.**
   - **T-1 Risk:** total risk, total variance, factor variance and specific variance, with their shares; the reconciliation errors.
   - **T-2 Factors:** per factor, exposure, contribution to variance, share of variance and marginal contribution to risk, largest absolute contribution first.
   - **T-3 Top securities:** the securities fu ranked, with weight (active weight for active risk), contribution, specific contribution and share.
   - **T-4 Left out:** side, security, weight and reason, every one.
5. **Limitations.** Every provenance note, every limitation fu and the script returned, and the model limitations of F.5 that touch the report.
6. **Provenance.** Run ids, command lines and the Source Ledger.
7. **JSON summary** (R.2), then the disclaimer (R.5).

Risk in percent per year to two decimals; shares in percent; exposures in standard-deviation units to two decimals. Tags: `[F#]` a fafnir read, `[C#]` a figure from the script's output, `[P#]` a parameter.

### R.2 The JSON summary (`factor-risk-decomposition/1.0`)

```json
{
  "schema": "factor-risk-decomposition/1.0",
  "generator": {"skill": "factor-risk-decomposition", "version": "0.1.0"},
  "mode": "active",
  "model": {"name": "", "version": "", "status": "", "config_hash": ""},
  "production": true,
  "date": "",
  "covariance_as_of": "",
  "annualization": 252,
  "run_ids": [],
  "fafnir_version": "",
  "fu_version": "",
  "result": {},
  "limitations": []
}
```

`result` is the script's output body (`total_risk`, `total_variance`, `factor_variance`, `specific_variance`, `factors`, `top_securities`, `reconciliation`, `checks`), which `scripts/risk_report.py` writes under its own schema `factor-risk-decomposition-summary/1.0`. Numbers are decimals; variances are annualized.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line, read name, model version and config hash, date (and the covariance's `as_of`), run ids, row count, file saved; the holdings and benchmark files with their row counts.
- **Parameter Register:** each parameter of the Phase 0 table, its value and whether the user set it or the default applied.
- **Computation Register:** each reported figure and the file it came from.

### R.4 QA checklist

- [ ] Every read names the same model version and config hash, and the script accepted them.
- [ ] The header states the model version, config hash, analysis date, covariance date, production status, fafnir and fu versions, and the annualization.
- [ ] No variance, contribution or marginal contribution was computed or re-aggregated outside fu.
- [ ] The reconciliation errors are reported and within the bound.
- [ ] Every holding left out is listed with its weight and reason before any figure is discussed, and none is described as riskless.
- [ ] Shares of variance are not presented as shares of volatility; marginal contributions are not added.
- [ ] Weights are as given; none was rescaled.
- [ ] Every provenance note and fu limitation is in the limitations.
- [ ] No sentence recommends changing a position.

### R.5 Disclaimer

> This report decomposes a portfolio's forecast risk with a statistical factor model at one close. Risk figures are model forecasts, depend on the model's definitions, data and estimation choices, and are not measured volatilities or predictions of loss. Nothing here is investment advice or a recommendation to take or change any position.
