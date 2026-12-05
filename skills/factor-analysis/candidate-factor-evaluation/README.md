# candidate-factor-evaluation

Evaluates a candidate factor against fafnir's equity factor model: what it adds beyond the model's own factors (IC and rank IC by horizon, quantile spread, return net of the model, incremental R-squared, variance inflation, style correlations and turnover, all from fu), judged against a stated bar, ending with a recommendation that leaves the promotion decision to the model's owner.

| | |
|---|---|
| **Domain / plugin** | `factor-analysis` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `candidate-factor-evaluation/1.0` (Section R.2) |
| **Needs** | **fafnir 3.21.0 or later** with the factor read API (`duk factor`), and **fu 0.7.0 or later** |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3, fafnir and fu |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| You ask for | It does | Example request |
|---|---|---|
| Whether a signal adds to the model | fu's research path on the candidate, residualized against the model | "Would this accruals signal be a useful factor? Values are in accruals.csv." |
| Whether it is redundant | Variance inflation and correlation with each style | "Is my quality score just profitability again?" |
| Whether it clears the bar | Each criterion of the stated bar, and a verdict | "Does the candidate fu evaluated last night meet our bar? Output in fu_evaluate.json." |

## Requirements

| Component | Role |
|---|---|
| **fafnir 3.21.0 or later** (`rtrimble13/fafnir`) | Exposures, specific returns, regression weights, the registry and the runs, read with `duk factor` |
| **fu 0.7.0 or later** (`rtrimble13/fu`) | `fu.analysis.evaluate_candidate` (or `fu factor evaluate`) computes every statistic |
| **Python 3** with pandas | `scripts/candidate_report.py` (fu needs pandas anyway) |

The skill never computes a statistic itself, and never decides a promotion.

## Using the skill

Supply the candidate as a CSV of `date`, `security_id`, `value` (each value knowable at that date's close), or the JSON `fu --format json factor evaluate` printed. The skill asks how the values were built, and fixes the bar before it reads any figure: the defaults are a year of dates, t-statistics of 3.0 for the rank IC and the net return, a mean variance inflation of 10, a largest style correlation of 0.7 and 80% coverage, and you can set your own.

## What you get

A report with a header naming the candidate, the model version, config hash and runs; the verdict and the bar; each criterion with fu's figure; IC and rank IC by horizon; return, fit, redundancy and stability; limitations including how the candidate was built; the Source Ledger; and a JSON summary, `candidate-factor-evaluation/1.0`.

## When the skill stops

- fafnir's factor API is missing or older than 3.21.0, or fu 0.7.0 or later is not installed for the reads mode.
- No candidate or fu output is given, or the candidate repeats a security on a date.
- The reads name different model versions, or exposures and returns come from different runs.
- The fu output is an error, or names a model fafnir does not hold.

## Limitations

The evaluation covers one window; a pass is evidence, not proof. Look-ahead in the candidate cannot be seen in its file, so the skill asks. Over fafnir's HTTP API a year of the estimation universe must be read in monthly chunks. The correlation threshold is a house convention, not a cited standard. Section F.5 lists the model's own limits.

## Files in this skill

| File | Contents |
|---|---|
| [SKILL.md](SKILL.md) | Rules, tools, workflow, stop protocol |
| [references/02-factor-data-rules.md](references/02-factor-data-rules.md) | Section F: the factor API and the model's limits (shared across the domain) |
| [references/03-evaluation-method.md](references/03-evaluation-method.md) | Section C: the candidate, the two modes, fu's figures, the bar and the verdict |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: report, JSON summary, QA checklist, disclaimer |
| [scripts/candidate_report.py](scripts/candidate_report.py) | Input checks, the call to fu or the read of its output, the bar, the summary |

## Versions

The skill version is in `metadata.version` in SKILL.md. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
