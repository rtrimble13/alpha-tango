# recession-indicators

Reports what the usual U.S. recession indicators showed as known at a date, and how each behaved around past NBER turning points. It never gives the probability of a future recession.

| | |
|---|---|
| **Domain / plugin** | `macro-research` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `recession-indicators/1.0` (Section R.2) |
| **Needs** | **fafnir 3.84.0 or later** with its indicators loaded (`duk macro`, or the fafnir MCP read tools) |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3 and fafnir |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## What it does

| It reports | From | Example request |
|---|---|---|
| The real-time Sahm rule | The unemployment rates known at the date | "Where does the Sahm rule stand?" |
| Inversions of three term spreads | The 10-year less the 3-month, the 2-year and the federal funds rate, with every past inversion | "How long was the curve inverted, as known in August 2024?" |
| Initial claims | A four-week average within one vintage | "What were claims showing on that date?" |
| Composites and regime | fafnir's composites and the stored filtered probability, or not yet available | "What did the regime model say then?" |
| Recession labels | `USREC`, with a flag on any label not known at the date | "Was a recession known at 1 October 2008?" |
| Measured leads and lags | The registry's medians at NBER peaks and troughs | "How early have these turned before past recessions?" |

Ask `economic-dashboard` for all the indicators at once.

## Defaults

| Choice | Default |
|---|---|
| As-of date | Today |
| Basis | As known at the date. Revised data only if you ask |
| History dated by a lag rule | Left out and counted. Ask to include it, and each value is flagged |
| Check against FRED's own Sahm series | Not run. The report gives the command. Ask, and it is run and labelled as live data |

## What it produces

A report with seven tables, a list of limitations, the source of every read, and a JSON summary (`recession-indicators/1.0`) that tools can compare.

## When it stops

| It stops when | What to do |
|---|---|
| fafnir cannot be reached, or is older than 3.84.0 | Set `FAFNIR_API_URL` and `FAFNIR_API_KEY`, or upgrade fafnir |
| A read is not as of the date asked for, or is cut short | It reads again. If that fails, the message says which read |
| You ask only for a forecast, such as the odds of a recession next year | Ask what the indicators showed instead |

## Limitations

- **October 2025 has no unemployment rate.** While that month is in the Sahm rule's window, the figure is a lower bound. The report says so, and says how low the missing rate would have had to be to matter.
- **Labels before 2014 depend on fafnir's table of NBER announcements.** Until it is loaded, a report for an earlier date shows those labels as not known.
- **Early dates are thin.** Initial claims, for example, have no vintages before 2009.
- **Some series need the owner's key.** The leading and coincident composites are served only to a key made with `--third-party`.
- **The leads and lags rest on few turns**, measured on revised data.

## Files

| File | Holds |
|---|---|
| [SKILL.md](SKILL.md) | Rules, reads, workflow and stop conditions |
| [references/02-macro-data-rules.md](references/02-macro-data-rules.md) | Section M: the data rules shared by the domain |
| [references/03-indicator-method.md](references/03-indicator-method.md) | Section I: each rule, its formula and reference |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | Section R: the report, summary, checklist and disclaimer |
| [scripts/recession_report.py](scripts/recession_report.py) | Checks the reads, applies the rules, writes the summary and tables |
