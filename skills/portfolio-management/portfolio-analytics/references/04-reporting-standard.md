# Portfolio analytics: Section R (reporting standard)

Part of the `portfolio-analytics` skill ([SKILL.md](../SKILL.md)). Section numbers (R.1 to R.9), table IDs (T-1 to T-25) and figure IDs (F-1 to F-n) are stable, so reports, reviews and changelogs can cite them. R.1 to R.5 are the performance report's; the attribution report has its own in Section A. R.6 to R.9 bind both.

## Contents

- [R.1 Report template](#r1-report-template)
- [R.2 Tables](#r2-tables)
- [R.8 Figures](#r8-figures)
- [R.3 Commentary](#r3-commentary)
- [R.4 The JSON summary](#r4-the-json-summary)
- [R.5 QA checklist](#r5-qa-checklist)
- [R.6 Disclaimer](#r6-disclaimer)
- [R.7 Language](#r7-language)
- [R.9 The rendered report](#r9-the-rendered-report)

Principles:

- **Conclusion first**, then the evidence, then the method.
- **Every figure is pert's**, or one of D1 to D5, and is traceable to a command in T-21.
- **The same sections and tables appear in every report**, so two reports, or two dates, can be compared side by side.
- **The package reproduces the report:** the Markdown, the JSON summary and the collect folder.

### R.1 Report template

`build` writes every section except the commentary. The headings, in this order:

```text
# [Portfolio]: performance report through [report date]
  Currency · inception · fiscal year end · portable version · skill version
  The portfolio's description, as pt holds it.

## 1. Summary                      T-1, then the analyst's commentary (R.3)
## 2. Total portfolio: returns against the benchmark      T-2, F-1, F-2, T-3, F-3, F-4
## 3. Total portfolio: returns by fee basis               T-4
## 4. Total portfolio: change in value                    T-5
## 5. Total portfolio: risk and risk-adjusted return      T-6, T-7, T-8, F-5
## 6. Total portfolio: allocation against policy          T-9, F-6
## 7. Accounts: overview                                  T-10
## 8. Accounts: returns                                   T-11, T-12, then each account's growth
## 9. Accounts: change in value                           T-13
## 10. Accounts: risk                                     T-14, T-15, then each account's drawdown
## 11. Supplemental information                           T-16, T-17
## 12. Against the investment policy statement            T-22, T-23, T-24, T-25 (M.11)
## 13. Data quality, refusals and checks                  T-18, T-19, T-20
## 14. Methodology and disclosures   pert's notes, benchmark and risk-free disclosures, track records
## 15. Command register                                   T-21
## 16. Disclaimer                                         R.6
```

A "quick" report keeps §1, §2, §7, §8 and §13, and says it is quick in its first line. The figures (R.8) sit beside the tables they draw, so a quick report keeps those in its sections.

### R.2 Tables

| ID | Table | Source |
|---|---|---|
| T-1 | Key figures: ending value; quarter to date, year to date, 1 year and since inception, each as return, benchmark and active; the money-weighted return beside the time-weighted since inception; the latest year's risk (standard deviation, Sharpe, Sortino, drawdown) and relative risk (tracking error, information ratio, beta, Jensen's alpha); allocation classes outside their bands; the count of refusals | T-2, T-5, T-6, T-7, T-9, T-19 |
| T-2 | Periods to date, trailing and since inception: return (TWR, net of fees), benchmark, active, ending value, accounts holding value, note (refusal code, "partial", or the benchmark's name where Cash (0%) stood beside some of the period) | `pert periods` |
| T-3 | Fiscal years, in the same columns | `pert periods` |
| T-4 | The time-weighted return at each basis, periods and years | `pert periods` |
| T-5 | Change in value per window: beginning value, net contributions, investment result (D1), ending value, MWR beside TWR | `pert mwr` |
| T-6 | Risk and risk-adjusted figures at each fiscal year end, and at the last month end when the report date is not a year end: for each period a portfolio row, then a benchmark row computed the same way; months counted, standard deviation, downside deviation, Sharpe, Sortino, maximum drawdown, Calmar; note (refusal codes, and on the benchmark row how many months stood beside Cash (0%)) | `pert risk` |
| T-7 | Relative to the benchmark, the same periods: tracking error, information ratio, up and down capture, beta, Jensen's alpha, Treynor, M² and the benchmark's M²; note; then the line that alpha, Treynor and M² are arithmetic annualized figures, not compounded returns | `pert risk` |
| T-8 | Maximum drawdowns: each T-6 row's and since inception, for the portfolio and the benchmark, with the peak, the trough and the recovery (or "not recovered", or "no fall from a peak") | `pert risk` |
| T-9 | Allocation against policy: class, target, band, weight, difference, value, status | `pert summary` |
| T-10 | Accounts: name, type, custodian, status, ending value, share of total (D2) | `pt account list`, `pert periods` |
| T-11 | Each account's time-weighted return by period | `pert periods --account` |
| T-12 | Each account's time-weighted return by fiscal year | `pert periods --account` |
| T-13 | Each account's change in value per window | `pert mwr --account` |
| T-14 | Each account's risk at the latest year end, in T-6's columns (standard deviation, downside deviation, Sharpe, Sortino, maximum drawdown, Calmar), its maximum drawdown since inception, and a note | `pert risk --account` |
| T-15 | Each account's maximum drawdowns, at the latest year end and since inception, with the peak, the trough and the recovery | `pert risk --account` |
| T-16 | Net of all costs, the total portfolio (supplemental) | `pert summary` |
| T-17 | After-tax returns, pre-liquidation and mark-to-liquidation, beside the same row's net-of-fees return, for the portfolio and each account (supplemental) | `pert after-tax`, `pert periods` |
| T-18 | Data disclosures since inception: large-flow days, stale-price days, estimated days, level-5 share, unpriced holdings; then the level-5 share at the latest fiscal year end and the report date | `pert periods`, `pert summary` |
| T-19 | Refusals: level, source, item, code, reason | every command |
| T-20 | Checks: schemas, dates, disclaimers, valuation date, the accounts' sum (D3), each chart's file and figures against its table (R.8) | `build` |
| T-21 | Command register: every command, its exit code and schema | `collect` |
| T-22 | The IPS's benchmark against the one assigned (§12; only with `build --ips`) | The IPS, `pert periods` |
| T-23 | Each SAA class: target, tactical range, corridor; the `.port`'s stored target and band; the weight, inside or outside the range | The IPS, `pert summary` |
| T-24 | Each IPS risk limit: ex post against pert's three-year volatility, tracking error and the since-inception drawdown; ex ante named and left to `po` and `risky` | The IPS, `pert risk` |
| T-25 | Each annualized time-weighted return beside the IPS's required return, above or below, when both are nominal and before tax | The IPS, `pert periods` |

An empty cell is `—`, and its row says why: in the table's note column, or in T-19.

A benchmark figure, and the active return beside it, is marked `†` where pert set some or all of its days beside Cash (0%) because no benchmark was assigned (portable ADR 0030). The mark comes from pert: the period's benchmark label in T-1 to T-3, the `PT-E-RISK-BENCHMARK-DEFAULT` refusal and its month count in T-6 and T-7, and the since-inception label for the since-inception drawdown in T-8. A legend follows each table that carries the mark. pert refuses tracking error, information ratio, capture, beta, alpha, Treynor and M² over such months, so those cells are empty rather than marked.

### R.3 Commentary

The analyst replaces the commentary placeholder in §1. It covers, in this order, in three to seven short paragraphs or bullets:

1. **The absolute result** of the total portfolio over the periods that matter to the reader, normally quarter to date, year to date and since inception, at net of fees.
2. **The relative result**: the portfolio against its benchmark, and the active return, naming the benchmark, and saying where days were set beside Cash (0%). A figure marked `†` is never described as the market's return.
3. **Risk**: the latest standard deviation, Sharpe and Sortino ratios, drawdown and Calmar ratio, with the benchmark's where pert gives them (T-6); the tracking error, information ratio, capture, beta and Jensen's alpha where pert gives them (T-7); the largest drawdown's peak, trough and recovery (T-8). Say what the absence of a figure means where one is missing; a refused Treynor ratio at a negative beta, for example, means the ratio would rank backwards, not that risk was zero.
4. **Contributions and withdrawals**: net contributions, and the gap between the money-weighted and time-weighted returns, which shows the effect of their timing (M.5).
5. **The accounts**, in absolute terms: which stood out, and how they differ in type and size.
6. **Limits** a reader must know: refusals that affect a headline period, estimates, stale prices, a benchmark assigned late, a short record.

Rules:

- Every figure in the commentary is one already in a table, written as the table writes it, with the table cited: "Year to date the portfolio returned 1.51% net of fees against the benchmark's 14.36% (T-2)."
- **No causes.** "The portfolio lagged because of its cash weight" is an attribution claim, which this report does not measure. Say what is shown, for example "cash was 38.67% against a 35.00% target (T-9)", and leave the cause to the attribution report, naming it if the reader has it.
- **No forecasts, no recommendations.** Do not suggest rebalancing.
- **A figure (F-n) is cited for what it shows at a glance, never for a number.** The number is quoted from its table: "the drawdown from the December 2021 peak (F-5) was 12.4% (T-8)".
- **Accounts are never compared with the benchmark.**

### R.4 The JSON summary

`build --json` writes `portfolio-performance-report/1.2`:

| Key | Holds |
|---|---|
| `schema`, `generator` | The schema name; `{"skill": "portfolio-analytics", "version": <metadata.version>, "script": "performance_report.py"}` |
| `portfolio` | Name, description, base currency, inception, fiscal year end, last valuation (from `pt info`) |
| `as_of`, `estimate`, `portable_version`, `headline_basis` | The report's date and settings |
| `gross_equals_net_of_external_costs_only` | D4 |
| `total_portfolio` | `periods`, `fiscal_years` (each with every basis, the headline return, benchmark and active; `benchmark.default` is `whole` or `part` where Cash (0%) stood beside the period), `change_in_value`, `risk` (each row's figures with a refusal per figure, `annualized_return` beside Calmar, the relative figures with `benchmark_m_squared` and the benchmark's up, down and flat months, pert's `risk_adjusted` definitions, `benchmark_default`, and `since_inception` drawdowns with peak, trough and recovery), `allocation`, `valuation`, `supplemental_net_of_all_costs`, `after_tax`, `disclosures`, `notes`, `benchmark_disclosures`, `track_records`, `refusals`, `charts` (R.8) |
| `accounts` | Per account: id, name, type, custodian, status, ending value, share of total (D2), and the same keys as the portfolio, without relative figures |
| `ips` | Null without `build --ips`; else the IPS file's name and SHA-256, the IPS file's own, its schema, version, status, effective date and next review, and `benchmark`, `allocation`, `limits` and `return`: T-22 to T-25 |
| `refusals`, `checks`, `commands` | T-19, T-20, T-21 |
| `disclaimer` | pert's, verbatim |

Every value is pert's exact string, or a D1 or D2 result, or a field the script states. Rates are decimals (`"0.0185"`), never percentages.

`ips` is new in 1.2, and §12 with it; sections 12 to 15 of 1.1 are now 13 to 16. `charts` (new in 1.1) is null when no chart was collected, or `{refusal, charts}`: each chart's `kind`, `title`, `path` (relative to the collect folder; null when it is not embedded), pert's `sha256` and its `refusal`. Nothing in 1.0 changed.

### R.5 QA checklist

Complete before delivering:

- [ ] Every command ran as of the report date, and the report date is not later than the last valuation (T-20).
- [ ] `build` passed its checks. Each warning is explained in §13.
- [ ] With an IPS, §12 compares and never links: no difference is computed, and the required return is never presented as a return the portfolio should have earned.
- [ ] No figure in the report or the commentary is absent from pert's answers, other than D1 to D5.
- [ ] Every return carries its basis and period. None under a year is annualized, and "ann." appears only for periods longer than a year.
- [ ] The money-weighted return appears only beside the time-weighted return over the same days.
- [ ] No account is set beside a benchmark. No account return is combined into the portfolio's.
- [ ] Every refused figure is empty, with its code, and appears in T-19. None is shown as zero.
- [ ] Every benchmark figure over days set beside Cash (0%) carries `†`, with its legend.
- [ ] Jensen's alpha, Treynor and M² are never set beside a time-weighted return as if comparable.
- [ ] Estimated figures, if any, are marked, and the first lines say estimates were allowed.
- [ ] Supplemental information is in §11 and labelled.
- [ ] Every figure is pert's chart: T-20 says the charts agree with the tables, and a chart not drawn is listed in its place with its reason. No chart was drawn, edited or re-styled outside `pert chart`.
- [ ] The commentary placeholder is gone. The commentary follows R.3, and every figure in it cites its table.
- [ ] pert's disclaimer and tax disclaimer are reproduced verbatim (R.6). No prohibited phrase appears (R.7).
- [ ] Every page of the rendered report was looked at (R.9).
- [ ] The package is complete: `report.html`, `report.pdf`, `report.md`, `report.json` and the collect folder, whose `charts/` the report's figures link to.

### R.6 Disclaimer

§16 reproduces, verbatim and in this order:

1. pert's disclaimer, from the envelope's `disclaimer` field (portable `docs/gips-standard.md` §9.3);
2. pert's tax disclaimer, from `pert after-tax`, where after-tax returns are reported;
3. this line: "This report presents figures computed by portable. It is not investment, tax or legal advice, and not a recommendation to buy or sell any security."

### R.7 Language

- **Never write**, about this report, the portfolio or portable:
  - "GIPS-compliant";
  - "in compliance with the GIPS standards", with or without "except for";
  - "calculated in accordance with the GIPS standards";
  - "GIPS-consistent" or "consistent with the GIPS standards";
  - "GIPS-verified";
  - anything implying that CFA Institute endorses portable.

  portable's own wording is "methodology modelled on the 2020 GIPS standards".
- **Use** "returned", "was", "measured", "set beside", "the figures show". **Avoid** "outperformed because", "will", "should", "expect".
- **Name the basis and the method** in prose too: "1.51% net of fees, time-weighted".

### R.8 Figures

The charts are `pert chart`'s (portable ADR 0066), drawn as SVG by portable from the same figures as the tables. `collect` saves them under `charts/<level>/` in the collect folder, and `build` links each one into `report.md` after the table it draws. The skill never draws, edits or re-styles a chart, and never makes one from a table.

| ID | Figure | Beside | What it draws |
|---|---|---|---|
| F-1 | Growth of 100 | T-2 | The current track record's time-weighted growth at month ends, net of fees, beside the benchmark's; Cash (0%) stretches dotted and marked `†` |
| F-2 | Trailing returns | T-2 | T-2's periods beside the benchmark, a refused period hatched and marked "Refused" |
| F-3 | Fiscal-year returns | T-3 | T-3's years beside the benchmark |
| F-4 | Monthly returns | T-3 | Every month's return by fiscal year, with the year's return from T-3 |
| F-5 | Drawdown from peak | T-8 | The fall from the running peak at month ends, at T-6's basis, its deepest point T-8's since-inception figure |
| F-6 | Allocation against policy | T-9 | Each class's weight against its target and band |
| F-7 on | Each account's growth, then each account's drawdown | T-12, T-15 | As F-1 and F-5, in absolute terms: no benchmark |

Rules:

- **A chart is embedded only when it is what pert wrote and shows what its table shows.** `build` checks each file against the SHA-256 pert reported, and each plotted figure against its table: the trailing and fiscal-year bars and the year column against T-2 and T-3, the growth line's end against the since-inception return, the deepest drawdown against T-8 and the weights against T-9. T-20 records the result; a chart that fails is left out and its place says so.
- **A chart pert did not draw keeps its place** with pert's reason, and its refusal is in T-19.
- **No chart is drawn when estimates are allowed** (`--estimate`): pert draws measured figures only, and a chart beside estimated tables would disagree with them.
- **A chart rounds for the eye**: one decimal place, two under 1%. The table carries the figure; quote it from there.

### R.9 The rendered report

`render` turns the finished `report.md` into `report.html`, and into `report.pdf` when asked. Both scripts share it, with one stylesheet (`assets/report.css`), so the two reports look alike.

- **It changes no figure and no chart.** The page holds the Markdown's own text and tables, and each SVG byte for byte, inside the file. Nothing is fetched when it is opened.
- **It waits for the commentary.** With the placeholder still in §1 it refuses, unless `--draft`, which says on the page that the commentary is not written.
- **The PDF** is printed by WeasyPrint, Chrome or Chromium, whichever is installed (`REPORT_CHROME` names a browser that is not on `PATH`). Without one, any browser prints the HTML.
- **Look at every page:** a table cut off, a label over another, a chart that says something its table does not.
- **Rates in the attribution report** are percentages to two places even under 1%, because a reader adds them up (A.2). The performance report keeps pert's basis points.
