# Factor risk decomposition: Section D (the decomposition method)

Part of the `factor-risk-decomposition` skill ([SKILL.md](../SKILL.md)).

## Contents

- [D.1 The analysis date and its inputs](#d1-the-analysis-date-and-its-inputs)
- [D.2 The formulas](#d2-the-formulas)
- [D.3 The decomposition is fu's](#d3-the-decomposition-is-fus)
- [D.4 Reconciliation](#d4-reconciliation)
- [D.5 What the script checks](#d5-what-the-script-checks)
- [D.6 Reading the result](#d6-reading-the-result)

### D.1 The analysis date and its inputs

- **One close.** The decomposition is a forecast made at the close of the analysis date `D`: the holdings in force at `D` (the latest holdings dated on or before it), the exposures stamped `D`, each security's specific risk at `D`, and the factor covariance in force on `D`.
- **The covariance** is fu's exponentially weighted covariance of the factor returns (half-life in the provenance, `half_life_sessions`), in daily variance units, labelled by factor. It is produced once 252 sessions of factor returns exist. On a day with none stored, duk serves the latest before it and says which; that date is reported.
- **Specific risk** is daily: the exponentially weighted volatility of the security's own specific returns, or a structural estimate from its exposures where its history is short (`specific_risk_structural`).
- **Annualization** is ×252 on variances (×√252 on volatilities), a stated convention, not a measurement.

### D.2 The formulas

With weights `a` (portfolio weights for total risk; portfolio minus benchmark for active risk), exposures `X` (one row per security: 1 for the market, the 0/1 industry membership, the styles' final exposures), factor covariance `F` and specific volatilities `s`:

| Quantity | Formula (daily; ×252 annualizes) |
|---|---|
| Portfolio factor exposures | `x = X'a` |
| Factor variance | `x'Fx` |
| Specific variance | `sum_i a_i^2 s_i^2` (specific returns are uncorrelated across securities in the model) |
| Total variance; total risk | `x'Fx + sum_i a_i^2 s_i^2`; its square root |
| Factor `k`'s contribution to variance | `x_k (Fx)_k`, summing over factors to the factor variance |
| Factor `k`'s marginal contribution to risk | `(Fx)_k / sigma`: the change in total risk per unit of exposure to factor `k` |
| Security `i`'s contribution to variance | `a_i (XFx)_i + a_i^2 s_i^2`, summing over securities to the total variance |

This is the standard Euler decomposition of variance in a linear factor model (Grinold and Kahn, *Active Portfolio Management*, 2nd ed., 2000, ch. 3). With a benchmark, total risk is the active risk, the forecast tracking error. A contribution can be negative: a position that hedges the rest.

### D.3 The decomposition is fu's

`scripts/risk_report.py` calls fu 0.7.0's

```python
risk_decomposition(holdings, exposures, covariance, styles, industry_codes, *,
                   benchmark=None, annualization=252, top=10, context=None)
```

| Argument | From |
|---|---|
| `holdings`, `benchmark` | The user's CSV files: the weights in force on `D`, by `security_id` |
| `exposures` | The exposures read's rows on `D`, joined to the specific read's `specific_risk` and `specific_risk_structural` |
| `covariance` | The covariance read, as a matrix ordered market, industries, styles (fu's order), placed by its labels |
| `styles`, `industry_codes` | The model's style and industry factor codes in position order, from `duk factor models` |
| `context` | The model name, version and config hash, the run ids, the date and the covariance's date |

It returns `total_risk`, `total_variance`, `factor_variance`, `specific_variance`, `factors` (per factor: `exposure`, `contribution_to_variance`, `share_of_variance`, `marginal_contribution_to_risk`), `top_securities` (per security: `weight`, `contribution_to_variance`, `specific_contribution`, `share_of_variance`), `reconciliation` and `limitations`. alpha-tango ADR 0002 decision 3 is the reason the skill does none of this itself.

### D.4 Reconciliation

alpha-tango ADR 0002 decision 7: fu's factor contributions plus the specific variance, and the securities' contributions, must each equal the total variance. The script refuses a result where either misses by more than `1e-9` of the total variance (plus `1e-15`). The two errors go in the report. A miss means the inputs do not belong together (a matrix and exposures of different models or factor orders); it is never reported as a figure.

### D.5 What the script checks

Before calling fu, `scripts/risk_report.py`:

1. refuses reads that name different model versions or config hashes, and a models read that gives the version another hash;
2. refuses a correlation matrix, a covariance dated after `D`, and a matrix whose factor labels are not the model's (or that has an empty cell);
3. joins each security's exposures on `D` to its specific risk and refuses a pair from two runs;
4. takes the holdings in force on `D`, notes when they are dated earlier, and notes weights that do not sum to 1, as given;
5. lists every holding fu will leave out, with its side, weight and reason (`no exposure`, `no specific risk`, `incomplete exposures`), and the weight on names with an imputed exposure.

### D.6 Reading the result

- Report total risk and its factor and specific shares first; then the factors by absolute contribution; then the securities.
- **Share of variance** adds to 100% across factors and specific; it is not a share of volatility. A marginal contribution to risk is per unit of exposure; do not add marginal contributions.
- The market factor's exposure is the net (active) weight of the covered names; for active risk against a fully invested benchmark it is near zero.
- Industry factors are estimated under a constraint (cap-weighted industry returns sum to zero), so industry risk is relative to the market.
- Left-out holdings make the reported risk describe the rest of the portfolio; with them, risk could be higher or lower. Say how much weight is left out.
