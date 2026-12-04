# factor-exposure-report

Reports factor exposures from fafnir's equity factor model: one security's style and industry exposures over time, or a portfolio's exposures and its active exposures against a benchmark, with every figure traced to the model version and runs it came from.

| | |
|---|---|
| **Domain / plugin** | `factor-analysis` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `factor-exposure-report/1.0` (Section R.2) |
| **Needs** | **fafnir 3.21.0 or later** with the factor read API (`duk factor`); the portfolio mode also needs **fu 0.6.0 or later** |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3, fafnir and fu |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| You ask for | It does | Example request |
|---|---|---|
| One stock's exposures | Its style exposures, industry and estimation-universe membership over a window, and how each style changed | "What factor exposures does sid:2 have, and how did they move this quarter?" |
| A portfolio's exposures | Its exposure to each style and industry on each holdings date (not renormalised; a covered-basis figure beside it), with coverage, imputed weight and every uncovered name | "What is my portfolio exposed to? Holdings are in holdings.csv." |
| Active exposures | The portfolio's tilts against a benchmark whose weights you supply | "How does my portfolio tilt against this benchmark file?" |

## Requirements

| Component | Role |
|---|---|
| **fafnir 3.21.0 or later** (`rtrimble13/fafnir`) | The exposures and the model registry, read with `duk factor exposures` and `models` |
| **fu 0.6.0 or later** (`rtrimble13/fu`) | Portfolio mode only: `fu.analysis.portfolio_exposures` aggregates the exposures |
| **Python 3** | `scripts/exposure_report.py` (pandas for the portfolio mode, which fu needs anyway) |

The skill never states an exposure from memory, and never aggregates exposures itself.

## Using the skill

For one stock, name it and a window (default: about three months to today). For a portfolio, supply a holdings file (`date`, `security_id`, `weight`, decimal weights) and, if you want active exposures, a benchmark file of the same shape. The skill reports the final exposure (the one the model's regression used) unless you ask for the transformed one, and states every default it applied.

## What you get

A report with a header naming the model version, config hash and runs read (and the fu version for a portfolio), exposure tables, industry weights, a coverage table listing every holding with no exposure, limitations, the Source Ledger, and a JSON summary, `factor-exposure-report/1.0`.

## When the skill stops

- fafnir's factor API is missing or older than 3.21.0.
- A portfolio report is asked for and fu 0.6.0 or later is not installed; the security mode still works.
- No holdings are given, or their weights are not decimals.
- The reads name different model versions.
- No security in the request has exposures in the window.

## Limitations

Funds, ETFs, ADRs and secondary share classes have no exposures, so a portfolio's figures describe its covered part, and the report says how much that is. Imputed exposures are flagged. Exposures are standardized against the model's universe each day, so they move even when a company does not. The model starts in 1999, and its industries come from SEC-assigned SIC codes. Section F.5 lists the rest.

## Files in this skill

| File | Contents |
|---|---|
| [SKILL.md](SKILL.md) | Rules, tools, workflow, stop protocol |
| [references/02-factor-data-rules.md](references/02-factor-data-rules.md) | Section F: the factor API and the model's limits (shared across the domain) |
| [references/03-exposure-method.md](references/03-exposure-method.md) | Section E: holdings, exposure measures, aggregation, coverage |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: report, JSON summary, QA checklist, disclaimer |
| [scripts/exposure_report.py](scripts/exposure_report.py) | Input checks, the model's factor lists, the call to fu, the summary |

## Versions

The skill version is in `metadata.version` in SKILL.md. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
