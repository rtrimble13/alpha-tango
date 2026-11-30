# equity-screening

Screens the U.S.-listed equity universe on point-in-time fundamentals from the fafnir warehouse, ranks the names that pass within their sector, and hands a shortlist to `equity-valuation`. Every screen reports how it got its result.

| | |
|---|---|
| **Domain / plugin** | `equity-research` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `equity-screening-report/1.0` (Section R.6) |
| **Needs** | **fafnir 3.11.0 or later**: the `factor_screen` MCP tool, or `duk sc` |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3 and fafnir |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) and [`scripts/`](scripts/) files.

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Using the skill](#using-the-skill)
- [What you get](#what-you-get)
- [How a screen runs](#how-a-screen-runs)
- [When the skill stops](#when-the-skill-stops)
- [Limitations](#limitations)
- [Files in this skill](#files-in-this-skill)
- [Versions](#versions)

## What it does

The skill acts as an equity analyst running a quantitative screen to a CFA-charterholder standard. In 0.1.0 it does **bottom-up screening on fundamentals**:

| You ask for | It does | Example request |
|---|---|---|
| A filter | Lists the securities passing your thresholds, as known on the date, with the count each filter removed | "Which U.S. industrials had an earnings yield above 8% and net debt under 2× EBITDA at the end of June 2015?" |
| A ranking | Ranks a universe on one or more factors within each sector, and shortlists the top names | "Rank technology stocks on ROIC and FCF yield, sector-neutral, and give me the top 20." |
| A composite or decile sort | Builds an equal- or custom-weighted composite of sector-relative z-scores, with deciles | "Build a value-plus-quality composite across the market as of today and show the top decile." |
| A shortlist for valuation | Any of the above, handed to `equity-valuation` name by name | "Screen for high-quality, low-leverage consumer staples and set up quick-look valuations for the top five." |

Planned, and not in 0.1.0:

- price factors (momentum, volatility, liquidity) in 0.2, once fafnir has its price-factor panel;
- top-down screening (macro to sector tilts to names) in 0.3.

A request for either gets the nearest bottom-up screen, and the skill says so.

## Requirements

The skill never states a number from memory. It needs live access to fafnir:

| Component | Role | Notes |
|---|---|---|
| **fafnir 3.11.0 or later** (`rtrimble13/fafnir`) | The universe and its factors: the factor panel, point in time and survivorship-free | Through the MCP read profile (`factor_screen`), or the `duk` CLI (`duk sc`). Both run the same read, so they return the same rows. Earlier fafnir versions have neither, and the skill stops. |
| **duk with a database connection** | Only for a screen at an exact date, or with a reporting lag | fafnir computes these on read, so it serves them over a direct connection only. Over MCP or the HTTP API, the skill screens the panel's month-end on or before the date, and says so. |
| **Python 3** | All arithmetic | `scripts/screen_calc.py` uses the standard library only. |
| **dismal** (optional) | FX rates, only if you ask to convert ADRs' statements (S.2) | |

**Where it runs.** Claude Code is the intended host. The skill uploads to claude.ai and the Claude API, but their sandboxes have no fafnir, so there it stops at its preflight.

## Using the skill

Ask in plain language. In Claude Code you can also call it by name: `/equity-research:equity-screening` as a plugin, or `/equity-screening` as a personal skill.

### Example requests

```text
Screen the market for earnings yield above 6% and ROIC above 12%, as of today.
Rank consumer staples on gross profitability, accruals and net debt to EBITDA; top 15.
As of 2015-06-30, a value composite (earnings yield, book-to-price, FCF yield) within sectors, excluding financials.
Top decile on Piotroski F and Altman Z among industrials with market cap above $2bn.
Shortlist 10 quality names in healthcare and hand them to equity-valuation.
```

### What it asks you, and what it assumes

It asks for the criteria if you give none, and offers the factor families (value, quality, safety, growth, investment and issuance, payout). It never picks a theme for you. Everything else has a default, which the report states:

| Parameter | Default if you don't say |
|---|---|
| As-of date | Today (the latest snapshot). A past date reads the panel's month-end on or before it. |
| Universe | Every U.S.-listed security with SF1 statements that traded that week, the dead included in a historical screen |
| Market-cap band | None |
| ADRs reporting in another currency | Excluded when a price- or EV-based factor is used, kept otherwise (S.2). Conversion at a cited FX rate only on request. |
| Estimated knowledge dates | Kept today; excluded for a past date |
| Normalization | z-scores within sector, after winsorizing at the 1st and 99th percentiles |
| Weights | Equal |
| Shortlist | Top 25 |

## What you get

- **A report** in a fixed layout (R.1):
  - the summary;
  - the screen definition (T-1);
  - the **funnel** (T-2): how many securities each step removed, and how many for holding NULL;
  - the method and coverage (T-4);
  - the shortlist (T-3): each name's factors, z-scores, composite and decile;
  - the exclusions (T-5) and the hand-off (T-6);
  - data gaps, the ledgers and a disclaimer.
- **A JSON summary**, `equity-screening-report/1.0`. It records the skill version (`generator`), the fafnir version and route, the as-of date as requested and as resolved, the funnel and the shortlist, so screens can be compared and checked by tools.
- **The files:** `spec.json`, the screen result, `scored.csv`, `scored_summary.json` and the command lines. A re-run of the script on them reproduces the shortlist.
- **Hand-off lines** for `equity-valuation`, one per name, such as `Quick look at sid:1234 (ABC) as of 2015-06-30: relative value (Task 2)`. They run only when you ask.

## How a screen runs

| Phase | What happens |
|---|---|
| 0 Intake | The criteria, and the defaults above |
| 1 Preflight | Finds `factor_screen` or `duk sc` and checks the fafnir version. Resolves the as-of date. Checks sector and industry names. |
| 2 Specify | Each factor's direction and weight; filters and their rationale; the ADR policy; `spec.json` |
| 3 Retrieve | A ranked screen exports the whole cross-section: a z-score on a truncated one would describe only its head |
| 4 Integrity | Reviews the funnel, factor coverage and small sectors. Checks stale or estimated statements, open DQ flags and frozen feeds on shortlisted names. |
| 5 Compute | `scripts/screen_calc.py`: winsorizing, z-scores, the composite, deciles, the shortlist |
| 6 QA | The checklist in Section Q |
| 7 Report | The report, the JSON and the hand-off |

## When the skill stops

| Stop | How to get past it |
|---|---|
| No `factor_screen` and no `duk sc`, or fafnir older than 3.11.0 | Connect fafnir's MCP read profile, or install duk 3.11.0 or later |
| No criteria given | Name the characteristics you want, or pick from the factor families |
| An as-of date before January 1998 | The factor panel starts then |
| A ranked screen truncated at the MCP row cap | Narrow the universe (a sector, a cap floor), or use `duk sc -o` |
| An unknown sector or industry | Use a name from fafnir's list (`list_sectors`, `duk ls --sectors`) |

An empty screen is not a stop. You get the funnel, which says which step emptied it.

## Limitations

- **Coverage** is U.S.-listed securities with Sharadar SF1 statements. Funds, ETFs and secondary share classes have no statements and are not screened.
- **Classification is today's**, in a historical screen too.
- **No consensus estimates,** so no revision or surprise screens.
- **No price factors** yet: momentum, volatility, beta and liquidity arrive in 0.2.
- **No backtests.** A screen is one cross-section. It does not measure what a strategy would have returned, and the warehouse has no delisting returns.
- **Exact-date and lagged screens** need duk with a direct database connection.
- **Financials** do not have every factor (EV, current ratio, Altman Z). The skill screens them on their own factors or leaves them out, and says which.

## Files in this skill

| File | Holds |
|---|---|
| [SKILL.md](SKILL.md) | The rules, the tool map, the workflow and the stop protocol |
| [references/02-fafnir-data-rules.md](references/02-fafnir-data-rules.md) | fafnir's data rules and factor definitions: a word-for-word copy of `equity-valuation` 2.3, kept in step until shared reference files exist (roadmap R9) |
| [references/03-screen-method.md](references/03-screen-method.md) | The method: universe, filters, ADR policy, factor directions, z-scores, composite, deciles, shortlist |
| [references/04-reporting-standard.md](references/04-reporting-standard.md) | The report, its tables, the hand-off and the JSON summary |
| [references/05-qa-checklist.md](references/05-qa-checklist.md) | The checklist completed before every report |
| [scripts/screen_calc.py](scripts/screen_calc.py) | The calculations; tested in `tests/test_equity_screening_calc.py` |

## Versions

The skill version is in `metadata.version` in SKILL.md. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
