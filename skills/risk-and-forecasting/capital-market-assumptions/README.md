# capital-market-assumptions

Keeps the firm's quarterly set of capital market assumptions: it saves what fafnir's forecast platform stores, checks it, explains what changed, and helps people release it. It computes no return and edits no figure.

| | |
|---|---|
| **Domain / plugin** | `risk-and-forecasting` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Procedure it serves** | [Capital market assumptions SOP](../../../docs/sop/capital-market-assumptions-sop.md) |
| **Needs** | **fafnir 3.88.0 or later** (`duk forecast`), a loaded run for the month-end, and Python 3.11 |
| **Runs best in** | Claude Code, or another agent runtime with a shell |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and [Section M](references/02-method.md).

## What it does

| Task | Example request |
|---|---|
| Prepare a set | "Save and check the capital market assumptions for the end of June." |
| Explain a figure or a change | "Why did our expected return on core bonds go up this quarter?" |
| Release a set | "The note is filled in. Release the June set." |
| Watch the set in use | "Has anything moved enough since June to release early?" |

## Before you start

1. **A method file.** Copy [`assets/method-template.toml`](assets/method-template.toml), confirm each value, and add your sources and reasons. A draft can be saved and checked, and never released. The COO's approval goes in its `[approval]` table.
2. **A run in fafnir** for the month-end. `duk forecast runs` lists them.
3. **A private folder**, `assumptions/`. A set holds no client data, but it is the firm's work and does not belong in a public repository.

## Each quarter

| Step | Who | Command |
|---|---|---|
| Save the figures | Operator, or an agent | `cma_set.py save` |
| Run the eight checks, and read what changed | Operator, or an agent | `cma_set.py check` |
| Fill in the [release note](assets/release-note-template.toml) | Preparer and reviewer, on different days if they are one person | |
| Release | Portfolio manager | `cma_set.py release` |
| Check each later month-end | Operator, or an agent | `cma_set.py watch` |

An agent may draft the summary and the reasons. It is never the preparer, the reviewer or the person who releases.

## What you get

| File | For |
|---|---|
| `check.md` | Reading: the figures with their ranges, the checks, what changed and why, the stated assumptions, the parts of each figure, the correlations and the limits |
| `release.md` | The file: who prepared, reviewed and released the set, and until when it may be used |
| `cma.csv`, `cma-optimizer.csv`, `correlation.json` | `financial-plan` and `investment-policy` |
| `checks.csv` | The monthly check, one line for each month-end |
| `check.json`, `release.json` | Programs |

## When it stops

| It stops when | What to do |
|---|---|
| fafnir has no run for the month-end | Find out why. The set in use stays until it is four months old |
| A check fails | Find the cause. An error is corrected at its source and the set is saved again. A sound figure needs the reviewer's reason |
| A file has changed since it was saved | Save the set again in a new folder |
| The review is on the day of the work, by the same person | Review it on a later day |
| A class has moved by more than one point | The COO approves the set first |
| The method is a draft, or was approved more than 12 months ago | Review and approve the method |

## Limitations

- **It has not been tried on a real run.** fafnir holds none of this model yet. The tests use invented figures in the shapes norn and fafnir produce.
- **It does not cover the yearly review of the method:** the record of past forecasts and the reverse-optimization cross-check come later.
- **It cannot tell a wrong figure from a surprising one.** The checks find figures that disagree with each other or with their inputs. A person decides.
- **It counts weekdays, not trading days,** when it says a release is late.
- **It needs `duk`.** It does not read fafnir's other interfaces.

## Files

| File | Holds |
|---|---|
| [SKILL.md](SKILL.md) | Rules, workflow and stop conditions |
| [references/02-method.md](references/02-method.md) | Section M: files, checks, the split of a change, release rules, limits |
| [scripts/cma_set.py](scripts/cma_set.py) | Every command |
| [assets/method-template.toml](assets/method-template.toml) | The firm's method file |
| [assets/release-note-template.toml](assets/release-note-template.toml) | The release note |
