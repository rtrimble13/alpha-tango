# Factor exposure report: Section E (the exposure method)

Part of the `factor-exposure-report` skill ([SKILL.md](../SKILL.md)).

## Contents

- [E.1 Holdings](#e1-holdings)
- [E.2 Which exposure is reported](#e2-which-exposure-is-reported)
- [E.3 Aggregation is fu's](#e3-aggregation-is-fus)
- [E.4 Coverage, weights and imputation](#e4-coverage-weights-and-imputation)
- [E.5 Change over time](#e5-change-over-time)

### E.1 Holdings

- A holdings file has one row per date and security: `date`, `security_id`, `weight`. Weights are decimals held at the close of `date` (0.05 is 5%). A benchmark file has the same shape.
- Holdings are the user's. Never infer them, and never fill a benchmark's constituents from memory; a benchmark is used only when the user supplies its weights.
- Exposures stamped on date `d` describe the holdings of `d` (F.4). The report uses the exposure row of each holdings date, not the latest one.

### E.2 Which exposure is reported

- **`<style>`, the final exposure**, is the one the model's regression used: winsorized, standardized to a cap-weighted mean of 0 and an equal-weighted standard deviation of 1 over the estimation universe, orthogonalized where the model says (residual volatility on beta and size; nonlinear size on size), and imputed where missing. It is in standard-deviation units of the universe. This is the default.
- **`<style>__transformed`** is the exposure before orthogonalization and the last re-standardization. Report it only when asked, and say which one each table shows.
- **Industry** is a 0/1 membership: `industry_code` on each date, from SEC SIC codes. A portfolio's industry exposure is the weight it holds in each industry.
- **The market factor** has exposure 1 for every covered security, so a fully covered portfolio's market exposure is its covered weight.

### E.3 Aggregation is fu's

The portfolio mode calls fu 0.6.0's

```python
portfolio_exposures(holdings, exposures, styles, industry_codes, *,
                    benchmark=None, dates=None, context=None, first_observed=None)
```

and reports what it returns. `scripts/exposure_report.py` supplies:

| Argument | From |
|---|---|
| `holdings`, `benchmark` | The user's CSV files: `date`, `security_id`, `weight` |
| `exposures` | The rows of `duk factor exposures --json`, as served: `security_id`, `date`, `industry_code`, `covered`, `imputed` and one column per style (the final exposure) |
| `styles` | The model's style factor codes in position order, from `duk factor models` (the `imputed` bit order follows it) |
| `industry_codes` | The model's industry factor codes in position order, from `duk factor models`; each exposure row's `industry_code` is one of them |
| `context` | The model name, version and config hash, the run ids and the window, from the exposures read's provenance |
| `first_observed` | Each factor's first fully observed date, from `duk factor models` |

Dates are parsed the same way on both sides. On a date between holdings dates fu holds the latest earlier weights, and says so in its limitations. It returns, per date:

- **`factors`:** for each factor (market, industries, styles), `portfolio`, `benchmark` and `active` (portfolio minus benchmark, exactly), `portfolio_covered_basis` and `portfolio_imputed_weight`;
- **`coverage`:** per date and side, the names held and covered, total weight, covered weight and share, imputed weight and share;
- **`uncovered`:** every held name with no exposure that date, with its side and weight;
- **`limitations`.**

alpha-tango ADR 0002 decision 3 is the reason: a skill, a portable report and a manual analysis must give the same number, and the aggregation is tested in fu. The script does not weight, sum or rescale exposures itself.

### E.4 Coverage, weights and imputation

- **Weights are not renormalised.** A factor's portfolio exposure is the weight-sum of the covered names' exposures; an uncovered name adds nothing, and the market exposure is therefore the covered weight. The script also notes any date whose weights do not sum to 1 (beyond 1e-6), as given: cash, leverage or a partial list are the user's facts to explain.
- **The covered-basis figure** (`portfolio_covered_basis`, the exposure divided by the covered weight) is the exposure as if the uncovered weight held the covered names' average. Report it beside the raw exposure, labelled "covered basis", **never in its place**, and only with the covered share next to it.
- **Uncovered names** are funds, ETFs, ADRs, secondary share classes, names without statements, or dates outside the model's history (F.5). Their exposure is unknown, not zero. List every one from `uncovered` with its weight.
- **Imputed exposures:** the weight on imputed values, per style (`portfolio_imputed_weight`) and in total (`coverage`). A style whose imputed weight is large rests partly on the model's imputation rule (size and industry), not on the securities' own data.
- **Factors before their first fully observed date** are named in fu's limitations; repeat them.

### E.5 Change over time

- **Security mode:** each style's first and last observed value in the window and their difference, from the rows as served. A change in industry within the window is reported.
- **Portfolio mode:** the per-date exposures from fu, shown for the first and last holdings dates and any date the user names. A change can come from trades, from the securities' exposures moving, or from the model's re-standardization each day; the report does not separate them (that is attribution, not this skill).
