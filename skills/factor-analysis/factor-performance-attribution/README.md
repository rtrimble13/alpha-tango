# factor-performance-attribution

Attributes a portfolio's return, or its active return against a benchmark, over a period to the factors of fafnir's equity factor model: market, industries, styles, the specific return and any unattributed part, linked over the period and reconciled to the compounded return, with every figure traced to the model version and runs it came from.

| | |
|---|---|
| **Domain / plugin** | `factor-analysis` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `factor-performance-attribution/1.0` (Section R.2) |
| **Needs** | **fafnir 3.22.4 or later** with the factor read API (`duk factor`), and **fu 0.7.0 or later** |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3, fafnir and fu |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| You ask for | It does | Example request |
|---|---|---|
| Where a return came from | Splits the portfolio's compounded return over the period into factor, specific and unattributed parts | "Attribute my portfolio's return since June 1 to factors. Holdings are in holdings.csv." |
| Where an active return came from | The same for portfolio minus benchmark | "What drove my active return against this benchmark file last quarter?" |
| Which factors helped or hurt | The largest contributions, and the days that drove them | "Which styles cost me the most this month?" |

## Requirements

| Component | Role |
|---|---|
| **fafnir 3.22.4 or later** (`rtrimble13/fafnir`) | Exposures, specific and total returns, factor returns, the registry and the runs, read with `duk factor` |
| **fu 0.7.0 or later** (`rtrimble13/fu`) | `fu.analysis.performance_attribution` does the attribution, the linking and the reconciliation |
| **Python 3** with pandas | `scripts/attribution_report.py` (fu needs pandas anyway) |

The skill never computes or links a contribution itself.

## Using the skill

Supply a holdings file (`date`, `security_id`, `weight`, decimal weights held at each date's close) and, for an active return, a benchmark file of the same shape. Name the period, or the skill uses the holdings' first date through the latest session. For a long window over fafnir's HTTP API, the reads are made in chunks; the skill does this and says so.

## What you get

A report with a header naming the model version, config hash, runs and the linking method; the weight without a return and any imputed returns first; the return and its parts, which add up; each factor's contribution; the days that mattered; limitations; the Source Ledger; and a JSON summary, `factor-performance-attribution/1.0`.

## When the skill stops

- fafnir's factor API is missing or older than 3.22.4, or fu 0.7.0 or later is not installed.
- No holdings are given, or their weights are not decimals.
- The reads name different model versions, or a security's exposures and returns come from different runs.
- The exposures read skips a session, or a factor has no return on a session to be attributed.
- fu reports that the parts do not add up to the return: the inputs do not belong together.

## Limitations

Names without exposures (funds, ETFs, ADRs, secondary share classes) are reported as unattributed or, with no return, listed and excluded, never filled. Delisting returns are imputed from the recorded reason. Carino linking re-weights days with large returns slightly. Industry contributions are relative to the market factor. The model starts in 1999 and its industries come from SEC SIC codes; Section F.5 lists the rest.

## Files in this skill

| File | Contents |
|---|---|
| [SKILL.md](SKILL.md) | Rules, tools, workflow, stop protocol |
| [references/02-factor-data-rules.md](references/02-factor-data-rules.md) | Section F: the factor API and the model's limits (shared across the domain) |
| [references/03-attribution-method.md](references/03-attribution-method.md) | Section A: timing, the three-way split, Carino linking, reconciliation, the checks |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: report, JSON summary, QA checklist, disclaimer |
| [scripts/attribution_report.py](scripts/attribution_report.py) | Input checks, the join of exposures and returns, the call to fu, the summary |

## Versions

The skill version is in `metadata.version` in SKILL.md. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
