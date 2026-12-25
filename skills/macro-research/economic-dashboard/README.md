# economic-dashboard

Reports what the leading, coincident and lagging indicators of the U.S. economy, and fafnir's composites of them, showed as known at a date. It never forecasts.

| | |
|---|---|
| **Domain / plugin** | `macro-research` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `economic-dashboard/1.0` (Section R.2) |
| **Needs** | **fafnir 3.84.0 or later** with its indicators loaded (`duk macro`, or the fafnir MCP read tools) |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3 and fafnir |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| You ask for | It does | Example request |
|---|---|---|
| The state of the economy now | Reads the three panels and the composites as known today | "Give me an economic dashboard." |
| The same for a past date | Reads only what was known then, with the figures as first published or revised by then | "What did the leading indicators show on 15 June 2007?" |
| The revised history | Reads latest values and labels them as revised throughout | "Show me the coincident indicators on revised data." |

For each series you get the latest value, its change and year-on-year change, how old it is, when it became available, its vintage, its next scheduled release and any flag.

Ask `recession-indicators` for the Sahm rule and yield-curve inversions.

## Defaults

| Choice | Default |
|---|---|
| As-of date | Today |
| Basis | As known at the date. Revised data only if you ask |
| History dated by a lag rule | Left out and counted. Ask to include it, and each value is flagged |
| Panels | All three, and the composites |

## What it produces

A report with five tables, a list of limitations, the source of every read, and a JSON summary (`economic-dashboard/1.0`) that tools can compare.

## When it stops

| It stops when | What to do |
|---|---|
| fafnir cannot be reached, or is older than 3.84.0 | Set `FAFNIR_API_URL` and `FAFNIR_API_KEY`, or upgrade fafnir |
| A read is not as of the date asked for, or is cut short | It reads again. If that fails, the message says which read |
| You ask only for a forecast | Ask what the indicators showed instead |

## Limitations

- **Early dates are thin.** For many series, vintages begin between 2009 and 2014. A dashboard for an earlier date leaves those series out, and says how many.
- **Some series need the owner's key.** Series under a third-party licence, and the leading and coincident composites built on them, are served only to a key made with `--third-party`. Any other key gets the rest, and the report names what is withheld.
- **Release dates run out.** fafnir holds them only as far as FRED has published them, so "not held" is common late in a year.
- **The composites are fafnir's**, in the Conference Board's style. They are not the Conference Board's indexes.

## Files

| File | Holds |
|---|---|
| [SKILL.md](SKILL.md) | Rules, reads, workflow and stop conditions |
| [references/02-macro-data-rules.md](references/02-macro-data-rules.md) | Section M: the data rules shared by the domain |
| [references/03-dashboard-method.md](references/03-dashboard-method.md) | Section D: what each figure is |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: the report, summary, checklist and disclaimer |
| [scripts/dashboard.py](scripts/dashboard.py) | Checks the reads and writes the summary and tables |
