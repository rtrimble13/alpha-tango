# Candidate factor evaluation: Section C (the evaluation method)

Part of the `candidate-factor-evaluation` skill ([SKILL.md](../SKILL.md)).

## Contents

- [C.1 The candidate](#c1-the-candidate)
- [C.2 Two ways in](#c2-two-ways-in)
- [C.3 What fu computes](#c3-what-fu-computes)
- [C.4 The stated bar](#c4-the-stated-bar)
- [C.5 The verdict, and what it is not](#c5-the-verdict-and-what-it-is-not)
- [C.6 What the script checks](#c6-what-the-script-checks)

### C.1 The candidate

- A CSV with `date`, `security_id`, `value`: the candidate's raw value for each security at the close of `date`. Raw is fine: fu residualizes and standardizes it. A blank value is missing.
- **Point in time.** A value dated `d` must use only what was knowable at the close of `d`: a fundamental from its filing's knowledge date, not its period end; a price no later than `d`. The file cannot show this. Ask how the values were built, record the answer in the Parameter Register, and repeat it in the limitations. A look-ahead candidate earns a high IC that means nothing.
- fu's add-factor workflow writes `candidate.parquet` from a research descriptor; for the reads mode, export its `date`, `security_id` and `value` columns to CSV.

### C.2 Two ways in

| Mode | When | What the script does |
|---|---|---|
| `reads` | The candidate's values are in hand and the model's data is read through `duk factor` | Joins the exposures read (styles, `industry_code`, `in_estu`) to the specific read (`regression_weight`, `total_return`, `specific_return`) per security and session, and calls `fu.analysis.evaluate_candidate` |
| `fu-output` | fu's `factor evaluate` was run against a run artifact the researcher holds (fu's add-factor workflow) | Reads its JSON, checks its model against `duk factor models` and its run against `duk factor runs` |

Both give the same figures for the same data: `fu factor evaluate` calls the same function. The reads mode reads only the model's served data, so it needs the estimation universe's names over the window (SKILL.md, Phase 2), in chunks over the HTTP API.

### C.3 What fu computes

fu 0.7.0's `evaluate_candidate(candidate, exposures, styles, *, horizons=(1, 5, 21), quantiles=5, annualization=252, min_names=20, context=None)`. On each date `d` the universe is the estimation-universe names with a candidate value, exposures and a regression weight in the next session's regression. The candidate is regressed on the model's industries and styles, weighted by the regression weights (the square root of market cap), and the residual scaled to unit standard deviation: **what is left is what the model does not already span.** Then:

| Figure | Definition (on the residual candidate `z`) | Reads as |
|---|---|---|
| **IC, rank IC by horizon** | Pearson and Spearman correlation of `z` at `d` with the specific return summed over the next `h` sessions; non-overlapping dates for `h > 1`; mean, standard deviation, t-statistic, count | Predictive power beyond the model; the horizons show its decay |
| **Quantile spread** | Top minus bottom quantile's mean next-session specific return; and annualized | A simple long-short of the residual |
| **Return net of the model** | The weighted slope of next-session specific returns on `z`: the factor return the candidate would earn beside the model; and annualized | Its premium, with a t-statistic |
| **Incremental R-squared** | The share of the next session's weighted total-return variance the candidate adds, averaged | Explanatory power added to the regression |
| **Variance inflation** | `1 / (1 - R^2)` of the raw candidate on the model's factors, averaged | Redundancy: above 10, the model nearly spans it |
| **Correlation with styles** | Mean cross-sectional correlation of the raw candidate with each style | Which style it resembles |
| **Exposure autocorrelation, top-quantile turnover** | Day-to-day correlation of `z`; share of the top quantile replaced each day | Stability, and so trading cost |

IC and the information coefficient's role in active management: Grinold and Kahn, *Active Portfolio Management*, 2nd ed., 2000, ch. 6 and 10. fu makes no decision with these: "the skill or the person applies their bar" (fu ADR 0008).

### C.4 The stated bar

Fixed in Phase 0, before any figure is read. Each default is a parameter the user may change; whatever applies is recorded and reported.

| Criterion | Default | Why this default |
|---|---|---|
| Dates evaluated | at least 252 (`--min-dates`) | About a year of sessions; fewer cannot carry a verdict |
| \|t\| of the mean rank IC at the lead horizon (1 session, or the shortest given) | at least 3.0 (`--t-min`) | Harvey, Liu and Zhu (2016), "...and the Cross-Section of Expected Returns", *Review of Financial Studies* 29(1), argue for a t-statistic above 3.0 for a newly proposed factor, given how many have been tried |
| \|t\| of the return net of the model | at least 3.0 (`--t-min`) | The same argument, for its premium |
| Rank IC and net return agree in sign | yes | A predictive signal and its premium pointing opposite ways is not one effect |
| Mean variance inflation | at most 10 (`--vif-max`) | The threshold fu's own diagnostics flag (`max_vif`); a common rule of thumb for collinearity |
| Largest \|correlation\| with a style | at most 0.7 (`--corr-max`) | A house convention for "mostly the same as an existing style", not a cited standard; set it if you have one |
| Mean estimation-universe coverage | at least 0.8 (`--coverage-min`) | fu notes coverage below 80%; below it the candidate is mostly imputed for the model's names |

Turnover and the quantile spread are reported, not judged: their cost depends on how the factor would be used, which is the owner's question.

### C.5 The verdict, and what it is not

- **"meets the stated bar: refer to the owner for a decision on a new model version"**: every criterion passed. The owner decides, through fu's `model new` and fafnir's promotion (fu ADR 0009, fu's add-factor skill).
- **"does not meet the stated bar"**: at least one criterion failed; name each.
- **"inconclusive"**: too few dates, or a figure fu could not compute. Never a pass.
- The verdict is about the model's explanatory power, not a trading recommendation. A candidate that passes has cleared one statistical bar on one window; report the window. Every run made is reported, including ones on other windows or with other parameters (fu's add-factor skill: never re-run to make a result look better without reporting every run).

### C.6 What the script checks

1. Refuses reads (and chunks) of different model versions or config hashes, a models read that gives the version another hash, and exposures and returns of one security-session from two runs.
2. Refuses a candidate file without `date`, `security_id`, `value`, a security repeated on a date, or a value that is not finite; counts blank values and values outside the sessions read (or on the last, which has no next session).
3. In fu-output mode: refuses an output that is not `factor evaluate`, an error, or one that names no model; checks the model against `duk factor models`; with `duk factor runs`, notes a run fafnir does not serve and refuses one with another config hash.
4. Refuses an evaluation computed by fu older than 0.7.0.
5. Applies the bar to fu's figures as returned and computes nothing else.
