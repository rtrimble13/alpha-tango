# Candidate factor evaluation: Section R (reporting standard)

Part of the `candidate-factor-evaluation` skill ([SKILL.md](../SKILL.md)).

## Contents

- [R.1 The report](#r1-the-report)
- [R.2 The JSON summary](#r2-the-json-summary-candidate-factor-evaluation10)
- [R.3 Source Ledger and registers](#r3-source-ledger-and-registers)
- [R.4 QA checklist](#r4-qa-checklist)
- [R.5 Disclaimer](#r5-disclaimer)

### R.1 The report

In this order:

1. **Header.** The candidate (name, file, how it was built as the user said); the mode; model name and version, config hash, production or not (a non-production version is said first); the dates evaluated; the run ids; the fafnir and fu versions; the date of the reads.
2. **Verdict.** One line, the script's words (C.5), then the bar in a sentence.
3. **Summary.** Three to five sentences: predictive power beyond the model, its premium, its redundancy, its stability. Facts only.
4. **Tables.**
   - **T-1 The bar:** each criterion, fu's figure, the test and threshold, and passed, failed or undecided.
   - **T-2 IC and rank IC by horizon:** mean, t-statistic and count for each.
   - **T-3 Return and fit:** quantile spread and return net of the model (mean, t-statistic, annualized mean and volatility), incremental R-squared.
   - **T-4 Redundancy and stability:** mean variance inflation, correlation with each style, exposure autocorrelation, top-quantile turnover, mean coverage.
5. **Limitations.** How the values were built (C.1); every provenance note; every limitation fu and the script returned; every other run made; the model limitations of F.5 that touch the evaluation.
6. **Provenance.** Run ids, command lines and the Source Ledger.
7. **JSON summary** (R.2), then the disclaimer (R.5).

Correlations and ICs to three decimals; t-statistics to two; returns in percent. Tags: `[F#]` a fafnir read, `[C#]` a figure from the script's output, `[P#]` a parameter.

### R.2 The JSON summary (`candidate-factor-evaluation/1.0`)

```json
{
  "schema": "candidate-factor-evaluation/1.0",
  "generator": {"skill": "candidate-factor-evaluation", "version": "0.1.0"},
  "candidate": {"name": "", "source": "", "construction": ""},
  "mode": "reads",
  "model": {"name": "", "version": "", "status": "", "config_hash": ""},
  "production": true,
  "run_ids": [],
  "fafnir_version": "",
  "fu_version": "",
  "bar": {},
  "verdict": "",
  "result": {},
  "limitations": []
}
```

`result` is the script's output body (`parameters`, `evaluation`, `judgement`), which `scripts/candidate_report.py` writes under its own schema `candidate-factor-evaluation-summary/1.0`. Numbers are decimals.

### R.3 Source Ledger and registers

- **Source Ledger:** ID, command line, read name, model version and config hash, dates, run ids, row count, file saved; the candidate file with its row count; the fu output file, if any.
- **Parameter Register:** each parameter of the Phase 0 table, including every threshold of the bar, its value, and whether the user set it or the default applied; and how the candidate was built.
- **Computation Register:** each reported figure and the file it came from.

### R.4 QA checklist

- [ ] The bar was recorded before the figures were read, and the report uses that bar.
- [ ] Every read names the same model version and config hash, and the script accepted them.
- [ ] The header states the model version, config hash, dates evaluated, run ids, production status, fafnir and fu versions.
- [ ] No statistic was computed or adjusted outside fu.
- [ ] Every criterion of the bar is shown with fu's figure, passed or not; the verdict is the script's.
- [ ] The verdict refers a passing candidate to the owner and does not say it is promoted.
- [ ] How the candidate was built is stated, and look-ahead was asked about.
- [ ] Every run made is reported, not only the one shown.
- [ ] Every provenance note and fu limitation is in the limitations.

### R.5 Disclaimer

> This report evaluates a candidate factor against a statistical factor model over a past window. Its figures are estimates that depend on the model, the data, the window and the bar stated, and a candidate that clears the bar has not been shown to earn a return in future. Whether to add it to a model is the model owner's decision. Nothing here is investment advice.
