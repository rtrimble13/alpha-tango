# factor-risk-decomposition

Decomposes a portfolio's forecast risk, or its active risk against a benchmark, at one close with fafnir's equity factor model: factor and specific variance, each factor's contribution and marginal contribution to risk, and the securities that contribute most, with every figure traced to the model version, covariance date and runs it came from.

| | |
|---|---|
| **Domain / plugin** | `factor-analysis` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `factor-risk-decomposition/1.0` (Section R.2) |
| **Needs** | **fafnir 3.21.0 or later** with the factor read API (`duk factor`) and a stored covariance, and **fu 0.7.0 or later** |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3, fafnir and fu |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| You ask for | It does | Example request |
|---|---|---|
| A portfolio's risk | Annualized total risk split into factor and specific parts | "How risky is my portfolio in factor terms? Holdings are in holdings.csv." |
| Tracking error and its sources | Active risk against a benchmark file, by factor and by position | "What drives my tracking error against this benchmark?" |
| The positions that matter | The securities with the largest contributions to variance | "Which positions add the most risk?" |

## Requirements

| Component | Role |
|---|---|
| **fafnir 3.21.0 or later** (`rtrimble13/fafnir`) | Exposures, specific risk, the factor covariance and the registry, read with `duk factor` |
| **fu 0.7.0 or later** (`rtrimble13/fu`) | `fu.analysis.risk_decomposition` does the decomposition |
| **Python 3** with pandas and NumPy | `scripts/risk_report.py` (fu needs both anyway) |

The skill never multiplies a covariance matrix itself.

## Using the skill

Supply a holdings file (`date`, `security_id`, `weight`, decimal weights) and, for active risk, a benchmark file of the same shape. Name the analysis date, or the skill uses the latest session with a covariance. Every figure is a forecast at that close, annualized ×252.

## What you get

A report with a header naming the model version, config hash, analysis date and covariance date; every holding left out, first; total risk and its factor and specific shares; each factor's exposure, contribution and marginal contribution; the top securities; limitations; the Source Ledger; and a JSON summary, `factor-risk-decomposition/1.0`.

## When the skill stops

- fafnir's factor API is missing or older than 3.21.0, or fu 0.7.0 or later is not installed.
- No covariance exists on or before the date (the model needs 252 sessions of factor returns first).
- No holdings are dated on or before the analysis date.
- The reads name different model versions, the covariance is a correlation matrix or has other factors, or exposures and specific risk come from different runs.
- The contributions do not add up to the total variance.

## Limitations

Holdings without exposures or specific risk (funds, ETFs, ADRs, secondary share classes, new listings) are left out and listed, so the figures describe the rest of the portfolio. Risk is a model forecast with a simple risk model in v1 (exponentially weighted covariance and specific risk, no volatility-regime or eigenfactor adjustments). Industry risk is relative to the market. Section F.5 lists the rest.

## Files in this skill

| File | Contents |
|---|---|
| [SKILL.md](SKILL.md) | Rules, tools, workflow, stop protocol |
| [references/02-factor-data-rules.md](references/02-factor-data-rules.md) | Section F: the factor API and the model's limits (shared across the domain) |
| [references/03-decomposition-method.md](references/03-decomposition-method.md) | Section D: the date and inputs, the formulas, the reconciliation, the checks |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: report, JSON summary, QA checklist, disclaimer |
| [scripts/risk_report.py](scripts/risk_report.py) | Input checks, the matrix in fu's order, the call to fu, the reconciliation gate, the summary |

## Versions

The skill version is in `metadata.version` in SKILL.md. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
