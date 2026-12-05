# factor-model-health

Reviews the health of fafnir's equity factor model as of its latest runs: the diagnostics fu stored and the thresholds it breached, coverage and imputation, regression fit and stability, risk-forecast bias, the runs fafnir is serving, and the factor data-quality flags where they can be read, every figure as stored and traced to the model version and runs it came from.

| | |
|---|---|
| **Domain / plugin** | `factor-analysis` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `factor-model-health/1.0` (Section R.2) |
| **Needs** | **fafnir 3.21.0 or later** with the factor read API (`duk factor`); the data-quality section needs fafnir's MCP ops profile |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3 and fafnir |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| You ask for | It does | Example request |
|---|---|---|
| Whether the latest run is sound | The latest promoted run, its breaches, coverage and whole-run statistics | "Is last night's factor run healthy?" |
| What a breach means | Each breach with its value, threshold and what the statistic measures | "Why is imputed_share flagged on momentum?" |
| Whether coverage drifted | Estimation-universe size and change, thin industries, carried-back and imputed shares | "Has the model's coverage changed this month?" |
| Whether risk forecasts are biased | The bias statistics with their observation counts | "Are the risk model's forecasts biased?" |

## Requirements

| Component | Role |
|---|---|
| **fafnir 3.21.0 or later** (`rtrimble13/fafnir`) | Diagnostics, runs and the registry, read with `duk factor` |
| **fafnir's MCP ops profile** (optional) | The `factor_*` data-quality flags, through `dq_queue` |
| **Python 3** | `scripts/health_review.py`, standard library only |

It needs no fu: the diagnostics and their thresholds are fu's, stored by fafnir. The skill recomputes nothing and adds no threshold.

## Using the skill

Ask about the model's health; name a date or a run if you want one other than the latest. If your session has fafnir's MCP ops tools, the skill reads the factor data-quality flags too; otherwise it says it did not.

## What you get

A report with a header naming the model version, config hash, date and run reviewed; the findings and breaches; coverage; fit and stability; risk-forecast bias; runs and data quality; every undefined diagnostic; limitations; the Source Ledger; and a JSON summary, `factor-model-health/1.0`.

## When the skill stops

- fafnir's factor API is missing or older than 3.21.0.
- No diagnostics exist for the date, or no run is current for it.
- The reads name different model versions, or a run carries another config hash.
- You ask it to re-run, load, promote, purge or resolve something: that is fafnir's `fafnir-factors` or `fafnir-dba` skill, on the host.

## Limitations

The review is only as complete as fu's catalogue and fafnir's checks; a statistic within its threshold is not proof the model is right. Bias statistics need 60 observations before fu judges them. Without the MCP ops profile, data-quality flags are not read. Section F.5 lists the model's own limits.

## Files in this skill

| File | Contents |
|---|---|
| [SKILL.md](SKILL.md) | Rules, tools, workflow, stop protocol |
| [references/02-factor-data-rules.md](references/02-factor-data-rules.md) | Section F: the factor API and the model's limits (shared across the domain) |
| [references/03-health-method.md](references/03-health-method.md) | Section H: fu's diagnostics catalogue and thresholds, runs, data-quality checks, how to read them |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: report, JSON summary, QA checklist, disclaimer |
| [scripts/health_review.py](scripts/health_review.py) | Input checks and the grouping of diagnostics, runs and flags into the summary |

## Versions

The skill version is in `metadata.version` in SKILL.md. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
