# Macro research

Skills for reading the U.S. economy's leading, coincident and lagging indicators as they were known at a date, from fafnir's point-in-time indicator store, without forecasting.

This domain is published as the `macro-research` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below.

| Skill | Use it for |
|---|---|
| [`economic-dashboard`](economic-dashboard/README.md) | What the three panels of indicators and their composites showed as known at a date, with each value's change, age, availability and vintage |
| [`recession-indicators`](recession-indicators/README.md) | What the Sahm rule, term-spread inversions, claims, composites, regime and recession labels showed as known at a date, and how early each has turned in the past |

## Scope

In scope: describing U.S. macro indicators as known at a date. The rules are [ADR 0003](../../docs/adr/0003-macro-research-domain.md):

- data only through `duk macro` or the fafnir MCP tools that wrap it;
- an explicit as-of date on every read, and revised data only on request and labelled;
- history dated by a lag rule left out by default and counted;
- every output traced to its vintages and ingestion runs, and every gap reported rather than filled;
- no forecasts: a request for one is declined, and the skill says what it can report instead.

Out of scope, and covered elsewhere:

- the business-cycle regime as a subject of its own (`business-cycle-regime`, planned in this domain);
- building and fitting yield curves (`fixed-income`, planned);
- screening or valuing stocks (`equity-research`), and factor returns and exposures (`factor-analysis`);
- storing indicators, composites and vintages, which is fafnir's work, and estimating the regime model, which is fu's.
