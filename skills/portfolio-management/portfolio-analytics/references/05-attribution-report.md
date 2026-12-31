# Portfolio analytics: Section A (the attribution report)

Part of the `portfolio-analytics` skill ([SKILL.md](../SKILL.md)). Task 3: why the portfolio beat or trailed its benchmark, and which holdings earned its return. `scripts/attribution_report.py` implements every rule here. Section P describes portable and its JSON, and Section R's language, disclaimer and figure rules (R.6 to R.9) bind this report too.

Section numbers (A.1 to A.8) are stable. Table and figure IDs are this report's own: its T-4 is not the performance report's.

## Contents

- [A.1 What it needs](#a1-what-it-needs)
- [A.2 The figures](#a2-the-figures)
- [A.3 Periods](#a3-periods)
- [A.4 Report template and tables](#a4-report-template-and-tables)
- [A.5 Commentary](#a5-commentary)
- [A.6 Checks](#a6-checks)
- [A.7 The JSON summary](#a7-the-json-summary)
- [A.8 QA checklist](#a8-qa-checklist)

### A.1 What it needs

| Need | Why | When it is missing |
|---|---|---|
| portable 0.50.0 or later | The first whose `pert attribution` and `pert contribution` draw their charts (portable ADR 0074) | `collect` refuses |
| **The `.bmk` file of each benchmark in effect** (`--index`, once for each) | The `.port` holds a benchmark's levels, not what it was made of. `pt benchmark show` names the benchmarks | `PT-E-ATTRIBUTION-INDEX`: ask the user for the file |
| Every constituent of the benchmark in the portfolio's security master | Each needs an asset class or a sector. None need be held | `PT-E-ATTRIBUTION-UNMATCHED`, naming them: the user adds them with `pt instrument add` |
| Asset classes declared (`pt allocation classify`) | The segments. A holding without one is *Not recorded*, never guessed | Disclosed in T-10 and T-12 |
| Sectors, optional | §4. A fund usually has none | §4 says so |

The user runs every remedy: the skill never writes to a `.port` file (rule 8).

### A.2 The figures

Every figure is `pert`'s, and the script computes none. It selects, compares and formats.

- **Active return:** the portfolio's return, net of fees, less the benchmark's, over the same days.
- **The effects** are Brinson and Fachler's, computed by portable for each day and linked by Carino's coefficients (portable ADR 0072). With `W` a segment's weight, `R` its return, `p` the portfolio, `b` the benchmark and `R` alone the benchmark's whole return:

  | Effect | Per day | Says |
  |---|---|---|
  | Allocation | (Wp − Wb) × (Rb − R) | What came of holding more or less of a segment than the benchmark |
  | Selection | Wb × (Rp − Rb) | What came of what was held inside it |
  | Interaction | (Wp − Wb) × (Rp − Rb) | The two together |
  | Fees | — | Fees and margin interest, which no segment earned |

  Their sum is the active return, to the residual that pert reports (T-12).
- **A segment the benchmark does not hold is all allocation.** Cash is usually one: in a rising market, holding it subtracts.
- **The segmentation decides the split.** By asset class and by sector the active return is the same, and the effects are not.
- **Average weights do not reproduce the effects,** which use each day's own.
- **Contribution** is what each holding added to the portfolio's own return (portable ADR 0071). Contributions sum to that return, and say nothing about the benchmark.
- **Effects and returns are shown as percentages to two places,** not as basis points under 1%, because a reader adds them up. pert's charts of them do the same.

### A.3 Periods

- **One headline period,** ending on the report date: year to date unless the user asks for quarter to date, one year or since inception (`--period`), or names another first day (`--from`). §1, §3, §4, §6 and §7 cover it.
- **§2 covers every standard period and fiscal year** that `pert periods` measures, by asset class. A period pert refuses keeps its row, with the code.
- **Nothing is annualized.** Attribution effects are cumulative, so a period longer than a year shows its cumulative return here and its annualized return in the performance report. Both are right. Say which is which when both reports are read.
- **Effects of two periods do not add** to those of the period that holds both. The same is true of two rows of T-6.

### A.4 Report template and tables

`build` writes every section except the commentary:

```text
# [Portfolio]: attribution report through [report date]
  Headline period · benchmark · basis · currency · portable version · skill version

## 1. Summary                               T-1, F: what made up the active return, commentary (A.5)
## 2. Active return by period               T-2, T-3
## 3. By asset class: [headline]            T-4, F: effects, weights, returns
## 4. By sector: [headline]                 T-5, F: effects, weights, returns
## 5. How the active return built up        T-6, F: headline period, since inception
## 6. What earned the return                T-7, F: contributors, gain; T-8
## 7. Accounts                              T-9
## 8. Data quality, refusals and checks     T-10, T-11, T-12
## 9. Methodology and disclosures           pert's notes, the benchmark's changes, the index files
## 10. Command register                     T-13
## 11. Disclaimer                           R.6, without the tax disclaimer: no figure here is after tax
```

| ID | Table | Source |
|---|---|---|
| T-1 | Key figures: the three returns, the four effects, the asset classes with the highest and lowest total effect, the largest and smallest contributors, the gain, the count of refusals | T-4, T-7, T-11 |
| T-2 | Periods to date, trailing and since inception: portfolio, benchmark, active, the four effects | `pert attribution`, `pert periods` |
| T-3 | Fiscal years, in the same columns | the same |
| T-4 | Asset classes: average weights, returns and effects | `pert attribution --by asset-class` |
| T-5 | Sectors, in the same columns | `pert attribution --by sector` |
| T-6 | From the period's start through each month end, or each quarter end when there are more than 24 months: returns and effects | `pert attribution`'s `path` |
| T-7 | Holdings: contribution, own return, gain, and its income, realized, unrealized and fees. Past 20 holdings, the 10 largest, the 10 smallest and the rest as one | `pert contribution` |
| T-8 | Trading activity: turnover, purchases, sales, win rate, average gain and loss, days held | `pert contribution` |
| T-9 | Each account's contributions, the 5 largest and 5 smallest | `pert contribution --account` |
| T-10 | Data disclosures: large-flow days, stale-price days, bridged sub-periods, level-5 share, unpriced holdings, holdings with no asset class | `pert attribution` |
| T-11 | Refusals | every command |
| T-12 | Checks (A.6) | `build` |
| T-13 | Command register | `collect` |

A benchmark figure, and the active return beside it, is marked `†` where some of its days are set beside Cash (0%), as in R.2.

**Accounts have no attribution** (rule 5). An account has no benchmark of its own, so §7 shows contributions only.

### A.5 Commentary

The analyst replaces the placeholder in §1. It covers, in this order, in three to six short paragraphs or bullets:

1. **The result:** the portfolio's return, the benchmark's and the active return for the headline period, cumulative and net of fees, naming the benchmark.
2. **The effects, largest first,** and the segments behind them: "Allocation subtracted 0.46%, of which cash was −2.10% and US bonds +1.28% (T-4)."
3. **Selection,** with the holdings that explain it where T-7 shows them.
4. **How it built up** (T-6), and whether the headline period is like the longer ones (T-2, T-3).
5. **What earned the return:** the largest and smallest contributors, and what the gain was made of (T-7).
6. **Limits:** refusals, holdings *Not recorded*, days set beside Cash (0%), a residual worth a mention.

Rules:

- **Every figure is one in a table, written as the table writes it, with the table cited.** A chart (F-n) is cited for what it shows at a glance.
- **A cause is an effect the report measured, and nothing past it.** "Holding 16.12% in cash subtracted 2.10%" is measured. "The manager was cautious" and "bonds fell because rates rose" are not.
- **An effect is not skill.** One period's selection effect says what happened, and is no evidence that it will happen again.
- **Never mix contribution with attribution.** A holding can add to the return and still have trailed the benchmark's holding of the same class.
- No forecast and no recommendation. R.7's language binds.

### A.6 Checks

`build` refuses the report when:

- an answer's schema, date or disclaimer is not what the skill reads (P.4);
- a portfolio, benchmark or active return differs from `pert periods`' for the same days and basis;
- the effects miss the active return by more than pert's own tolerance, or the last point of the path does;
- the two segmentations explain different active returns;
- the contributions do not sum to the portfolio's return.

It leaves a chart out, and says so in T-12 and in the chart's place, when the file is not the one pert wrote (SHA-256) or any value it plots is not its table's.

It warns when some days are set beside Cash (0%), a holding has no class or sector, or the last valuation is before the report date.

### A.7 The JSON summary

`build --json` writes `portfolio-attribution-report/1.0`:

| Key | Holds |
|---|---|
| `schema`, `generator`, `portfolio`, `as_of`, `portable_version`, `basis` | As R.4 |
| `indexes` | Each `.bmk` read: its file name and SHA-256 |
| `headline` | The headline period's id, label, first and last day |
| `by_asset_class`, `by_sector` | The headline attribution: the three returns, `effects`, `segments`, `path`, `residual`, `tolerance`, `not_recorded`, `disclosures`; or its `refusal` |
| `periods` | Every period and fiscal year, each with its `attribution` or its `refusal` |
| `contribution`, `accounts` | `rows` (as T-7), `total`, `activity`; an account's by account |
| `charts` | By group (`asset-class`, `sector`, `since-inception`, `contribution`) and kind: `title`, `path` (null when left out), `sha256`, `refusal` |
| `notes`, `refusals`, `checks`, `commands`, `disclaimer` | §9, T-11, T-12, T-13, §11 |

Every value is pert's exact string. Rates are decimals, never percentages.

### A.8 QA checklist

- [ ] `build` passed its checks. Each warning in T-12 is explained in the commentary or is plainly harmless.
- [ ] The headline period is the one asked for, and the commentary names it.
- [ ] Nothing is annualized, and no cumulative figure is set beside an annualized one from the performance report.
- [ ] Every figure in the commentary is in a table and cites it. No cause goes past a measured effect.
- [ ] Contribution and attribution are not mixed, and no account is set beside a benchmark.
- [ ] Every refused figure is empty, with its code, and appears in T-11.
- [ ] Each chart was looked at in the rendered page. T-12 says the charts agree with the tables.
- [ ] pert's disclaimer is reproduced verbatim, and no prohibited phrase appears (R.7).
- [ ] The package is complete: `report.html`, `report.pdf`, `report.md`, `report.json` and the collect folder.
