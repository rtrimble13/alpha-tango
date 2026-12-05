# Factor model health: Section H (the diagnostics and how to read them)

Part of the `factor-model-health` skill ([SKILL.md](../SKILL.md)).

## Contents

- [H.1 Where the diagnostics come from](#h1-where-the-diagnostics-come-from)
- [H.2 The catalogue](#h2-the-catalogue)
- [H.3 Runs and data-quality checks](#h3-runs-and-data-quality-checks)
- [H.4 Undefined values and unjudged statistics](#h4-undefined-values-and-unjudged-statistics)
- [H.5 What the script does](#h5-what-the-script-does)
- [H.6 Reading the result](#h6-reading-the-result)

### H.1 Where the diagnostics come from

- fu computes its diagnostics as each run goes, and writes one row per statistic: `trade_date` (null for a whole-run statistic), `scope` (`exposure`, `return`, `risk`), `name`, `factor_code` (null for a model-wide one), `value`, `threshold` and `breached`. fafnir stores them; `duk factor diagnostics` serves them.
- **Thresholds are fu's diagnostics configuration**, separate from the model's: they decide what is flagged, not what is computed, and changing one makes a new run, not a new model version (fu ADR 0008). `breached` is fu's judgement against the stored `threshold`. A row with no threshold is never breached; this skill does not supply one.
- Every row is a summary per date or per run, never per security.

### H.2 The catalogue

fu's catalogue (`fu.diagnostics.factor`), with the default thresholds fu ships. A run may carry others; the stored `threshold` is the one that applies.

**Exposure, per date, model-wide**

| Name | Measures | Default threshold |
|---|---|---|
| `covered_count`, `estu_count` | Names with exposures; names in the estimation universe | none |
| `estu_count_change` | Relative change of the estimation universe on the previous session | \|value\| > 0.10 |
| `max_abs_estu_cap_mean` | Largest cap-weighted ESTU mean over styles (should be 0) | > 1e-6 |
| `max_abs_estu_std_dev` | Largest distance of an ESTU standard deviation from 1 | > 1e-6 |
| `max_vif` | Largest variance inflation over styles | > 10 |
| `max_winsor_hit_rate` | Largest share of a descriptor's values clipped | > 0.10 |
| `thin_industries` | Industries with ESTU members but fewer than 20 | none |
| `estu_cap_share_carried_back` | ESTU cap on an industry code carried back before a first filing | > 0.05 |
| `estu_cap_share_estimated` | ESTU cap on estimated fundamental knowledge dates | none |

**Exposure, per date, per style:** `imputed_share`, the share of the style's ESTU values imputed (> 0.50). **Per run, per style:** `estu_skew_mean`, `estu_kurtosis_mean`, `exposure_autocorrelation_mean`, `exposure_turnover_mean`, `vif_mean`, `max_abs_correlation_mean`, `winsor_hit_rate_mean` (no thresholds).

**Return, per date, model-wide**

| Name | Measures | Default threshold |
|---|---|---|
| `share_abs_t_gt_2` | Share of factors with \|t\| > 2 | none |
| `bp_p_value` | Koenker's Breusch-Pagan test of the residuals | none |
| `max_cooks_distance`, `share_high_cooks` | Influential observations; the share with Cook's distance above 4/n | share > 0.10 |
| `constraint_residual` | The industry constraint's residual (should be 0) | \|value\| > 1e-10 |
| `pure_factor_max_error` | The pure-factor portfolios' largest algebra error | > 1e-8 |

**Return, per run:** per factor `t_abs_gt_2_share`, `volatility_annualized`, `return_autocorrelation`, `ljung_box_p_value`, `cumulative_return` (and `cumulative_return_year`); model-wide `sessions_estimated`, `r2_mean`, `adj_r2_mean`, `condition_number_max` (> 1e6), `bp_reject_share`, `index_consistency_max_error` (> 1e-9).

**Risk, per run:** `bias_statistic` per factor, and `bias_statistic_cap_weighted_estu` and `bias_statistic_equal_weighted_estu` for two test portfolios, each with its `..._observations`: the standard deviation of realized returns over the previous close's forecast volatility. A correctly specified forecast gives about 1. fu judges it only from 60 observations, against a band of `1 ± 2·sqrt(2/T)`. Per date, `bias_z_<portfolio>`; per run, `bias_missing_weight_max_<portfolio>` and `bias_sessions_skipped_<portfolio>`.

The near-zero thresholds (cap mean, standard deviation, constraint residual, pure-factor error, index consistency) test the estimator's own algebra: a breach there is a defect in a run, not a market condition, and goes to the operator.

### H.3 Runs and data-quality checks

- **Runs** (`duk factor runs`): `run_type` is `daily`, `backfill` or `research`; `status` is `promoted` or `superseded` (a later run of the same dates replaced it). Only the current run of each date is ever read (F.4). Report the latest promoted run, the count of superseded ones, and any change of fu version between runs.
- **Factor data-quality checks** (fafnir, `ops.data_quality_flag`, check names `factor_*`): `factor_coverage`, `factor_estu_size`, `factor_standardization`, `factor_industry_constraint`, `factor_index_consistency`, `factor_return_outlier`, `factor_imputation_rate`, `factor_store_register`, `factor_run_gap`. They are read through the MCP ops profile's `dq_queue`; an analyst without it reports the section as not read. Resolving a flag is the operator's (`fafnir-dba`), never this skill's.

### H.4 Undefined values and unjudged statistics

- A `value` of null is undefined: a statistic with too few names or observations, a regression that did not run, a variance of zero. It is listed by name, never shown as 0.
- A bias statistic below 60 observations has no threshold and is not breached: report it as "not yet judged (T observations)".
- A row with no threshold is described, not judged.

### H.5 What the script does

`scripts/health_review.py`:

1. refuses diagnostics files of different model versions or config hashes, a models read that gives the version another hash, and a run of the model with another config hash;
2. merges the diagnostics files without duplicating a row;
3. groups the rows: every breach (by scope), every undefined value, the latest date's rows, the whole-run rows, the coverage rows (H.2's coverage names) and the bias rows;
4. summarizes the runs: promoted, superseded, by type, the fu versions, the latest promoted run;
5. finds a later promoted run than the diagnostics read, and fu versions that differ between runs;
6. counts the `factor_*` data-quality flags by check and severity, and says when they were not read or the read was truncated;
7. lists the model's styles whose first fully observed date is not yet measured.

It adds no threshold, and computes no statistic.

### H.6 Reading the result

- Lead with the latest run and whether its date breached anything. Then coverage, then fit and stability, then risk-forecast bias, then data-quality flags.
- One breach is a fact, not a diagnosis. Say what the statistic measures, its value and threshold, and whether it also breached on earlier dates (read `--run` for the run's dates). Do not attribute a cause the data does not show.
- A falling estimation universe, a rising imputed share or a carried-back share near its threshold are the coverage signals; a condition number or VIF near its threshold, the collinearity signals; a bias statistic outside its band, the risk model's.
