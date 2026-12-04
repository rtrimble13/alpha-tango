# factor-return-review

Reviews how the factors of fafnir's equity factor model performed over a window (returns, volatility, notable moves with their t-statistics, and factor-mimicking index performance), with every figure traced to the model version and runs it came from.

| | |
|---|---|
| **Domain / plugin** | `factor-analysis` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `factor-return-review-report/1.0` (Section R.2) |
| **Needs** | **fafnir 3.21.0 or later** with the factor read API (`duk factor`), and a loaded factor model |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3 and fafnir |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| You ask for | It does | Example request |
|---|---|---|
| Factor performance | Compounded returns over the window and its last 21 sessions, per factor | "How did the style factors do over the last quarter?" |
| Factor volatility | Daily standard deviation, and its sqrt(252) scaling, labelled | "Which factors were most volatile in March 2020?" |
| Notable moves | The largest daily moves ranked by t-statistic | "Were there any unusual momentum days this month?" |
| Index performance | Each factor-mimicking index's change beside the factor's compounded return | "How did the value index do this year?" |

## Requirements

| Component | Role |
|---|---|
| **fafnir 3.21.0 or later** (`rtrimble13/fafnir`) | The factor model's stored outputs, read with `duk factor models`, `returns` and `indices` |
| **Python 3** | `scripts/return_review.py` (standard library only) |

Without fafnir's factor API the skill stops at its preflight. It never states a factor return from memory.

## Using the skill

Name a window (or accept the default of about three months to today), the factors (default: all), and optionally a model version. The skill states every default it applied: the window, 21 recent sessions, a t-statistic threshold of 2.0 and 10 notable moves.

## What you get

A report with a header naming the model version, config hash and runs read; a factor returns table (T-1); notable moves (T-2); mimicking-index performance with a consistency check against the factor returns (T-3); limitations (T-4); the Source Ledger; and a JSON summary, `factor-return-review-report/1.0`.

## When the skill stops

- fafnir's factor API is missing or older than 3.21.0.
- The window holds no factor returns.
- The reads name different model versions.
- A factor you name is not in the model; it lists the factors that are.

## Limitations

Factor returns are fu's estimates, read as they are: the skill compounds, averages and counts, and estimates nothing. The model starts in 1999. Factors first fully observed after the window's start rest partly on imputed exposures. Industries come from SEC-assigned SIC codes, and delisting returns are imputed. Section F.5 lists the rest.

## Files in this skill

| File | Contents |
|---|---|
| [SKILL.md](SKILL.md) | Rules, tools, workflow, stop protocol |
| [references/02-factor-data-rules.md](references/02-factor-data-rules.md) | Section F: the factor API and the model's limits (shared across the domain) |
| [references/03-review-method.md](references/03-review-method.md) | Section M: the statistics and the index check |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: report, JSON summary, QA checklist, disclaimer |
| [scripts/return_review.py](scripts/return_review.py) | The summary statistics |

## Versions

The skill version is in `metadata.version` in SKILL.md. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
