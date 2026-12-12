# Portfolio analytics: Section R (reporting standard)

Part of the `portfolio-analytics` skill ([SKILL.md](../SKILL.md)). Section numbers (R.1 to R.7) and table IDs (T-1 to T-18) are stable, so reports, reviews and changelogs can cite them.

## Contents

- [R.1 Report template](#r1-report-template)
- [R.2 Tables](#r2-tables)
- [R.3 Commentary](#r3-commentary)
- [R.4 The JSON summary](#r4-the-json-summary)
- [R.5 QA checklist](#r5-qa-checklist)
- [R.6 Disclaimer](#r6-disclaimer)
- [R.7 Language](#r7-language)

Principles:

- **Conclusion first**, then the evidence, then the method.
- **Every figure is pert's**, or one of D1 to D4, and is traceable to a command in T-18.
- **The same sections and tables appear in every report**, so two reports, or two dates, can be compared side by side.
- **The package reproduces the report:** the Markdown, the JSON summary and the collect folder.

### R.1 Report template

`build` writes every section except the commentary. The headings, in this order:

```text
# [Portfolio]: performance report through [report date]
  Currency · inception · fiscal year end · portable version · skill version
  The portfolio's description, as pt holds it.

## 1. Summary                      T-1, then the analyst's commentary (R.3)
## 2. Total portfolio: returns against the benchmark      T-2, T-3
## 3. Total portfolio: returns by fee basis               T-4
## 4. Total portfolio: change in value                    T-5
## 5. Total portfolio: risk and risk-adjusted return      T-6
## 6. Total portfolio: allocation against policy          T-7
## 7. Accounts: overview                                  T-8
## 8. Accounts: returns                                   T-9, T-10
## 9. Accounts: change in value                           T-11
## 10. Accounts: risk                                     T-12
## 11. Supplemental information                           T-13, T-14
## 12. Data quality, refusals and checks                  T-15, T-16, T-17
## 13. Methodology and disclosures   pert's notes, benchmark and risk-free disclosures, track records
## 14. Command register                                   T-18
## 15. Disclaimer                                         R.6
```

A "quick" report keeps §1, §2, §7, §8 and §12, and says it is quick in its first line.

### R.2 Tables

| ID | Table | Source |
|---|---|---|
| T-1 | Key figures: ending value; quarter to date, year to date, 1 year and since inception, each as return, benchmark and active; the money-weighted return beside the time-weighted since inception; the latest year's risk; allocation classes outside their bands; the count of refusals | T-2, T-5, T-6, T-7, T-16 |
| T-2 | Periods to date, trailing and since inception: return (TWR, net of fees), benchmark, active, ending value, accounts holding value, note (refusal code or "partial") | `pert periods` |
| T-3 | Fiscal years, in the same columns | `pert periods` |
| T-4 | The time-weighted return at each basis, periods and years | `pert periods` |
| T-5 | Change in value per window: beginning value, net contributions, investment result (D1), ending value, MWR beside TWR | `pert mwr` |
| T-6 | Risk at each fiscal year end: months counted; standard deviation, Sharpe ratio and maximum drawdown beside the benchmark's; tracking error, information ratio, up and down capture; note | `pert risk` |
| T-7 | Allocation against policy: class, target, band, weight, difference, value, status | `pert summary` |
| T-8 | Accounts: name, type, custodian, status, ending value, share of total (D2) | `pt account list`, `pert periods` |
| T-9 | Each account's time-weighted return by period | `pert periods --account` |
| T-10 | Each account's time-weighted return by fiscal year | `pert periods --account` |
| T-11 | Each account's change in value per window | `pert mwr --account` |
| T-12 | Each account's risk at the latest year end, and its maximum drawdown since inception | `pert risk --account` |
| T-13 | Net of all costs, the total portfolio (supplemental) | `pert summary` |
| T-14 | After-tax returns, pre-liquidation and mark-to-liquidation, beside the same row's net-of-fees return, for the portfolio and each account (supplemental) | `pert after-tax`, `pert periods` |
| T-15 | Data disclosures since inception: large-flow days, stale-price days, estimated days, level-5 share, unpriced holdings; then the level-5 share at the latest fiscal year end and the report date | `pert periods`, `pert summary` |
| T-16 | Refusals: level, source, item, code, reason | every command |
| T-17 | Checks: schemas, dates, disclaimers, valuation date, the accounts' sum (D3) | `build` |
| T-18 | Command register: every command, its exit code and schema | `collect` |

An empty cell is `—`, and its row says why: in the table's note column, or in T-16.

### R.3 Commentary

The analyst replaces the commentary placeholder in §1. It covers, in this order, in three to seven short paragraphs or bullets:

1. **The absolute result** of the total portfolio over the periods that matter to the reader, normally quarter to date, year to date and since inception, at net of fees.
2. **The relative result**: the portfolio against its benchmark, and the active return, naming the benchmark, and saying where days were set beside Cash (0%).
3. **Risk**: the latest standard deviation, Sharpe ratio and drawdown, with the benchmark's where pert gives them. Say what the absence of a figure means where one is missing.
4. **Contributions and withdrawals**: net contributions, and the gap between the money-weighted and time-weighted returns, which shows the effect of their timing (M.5).
5. **The accounts**, in absolute terms: which stood out, and how they differ in type and size.
6. **Limits** a reader must know: refusals that affect a headline period, estimates, stale prices, a benchmark assigned late, a short record.

Rules:

- Every figure in the commentary is one already in a table, written as the table writes it, with the table cited: "Year to date the portfolio returned 1.51% net of fees against the benchmark's 14.36% (T-2)."
- **No causes.** "The portfolio lagged because of its cash weight" is an attribution claim that pert has not measured. Say what is shown, for example "cash was 38.67% against a 35.00% target (T-7)", and leave the cause unstated.
- **No forecasts, no recommendations.** Do not suggest rebalancing.
- **Accounts are never compared with the benchmark.**

### R.4 The JSON summary

`build --json` writes `portfolio-performance-report/1.0`:

| Key | Holds |
|---|---|
| `schema`, `generator` | The schema name; `{"skill": "portfolio-analytics", "version": <metadata.version>, "script": "performance_report.py"}` |
| `portfolio` | Name, description, base currency, inception, fiscal year end, last valuation (from `pt info`) |
| `as_of`, `estimate`, `portable_version`, `headline_basis` | The report's date and settings |
| `gross_equals_net_of_external_costs_only` | D4 |
| `total_portfolio` | `periods`, `fiscal_years` (each with every basis, the headline return, benchmark and active), `change_in_value`, `risk`, `allocation`, `valuation`, `supplemental_net_of_all_costs`, `after_tax`, `disclosures`, `notes`, `benchmark_disclosures`, `track_records`, `refusals` |
| `accounts` | Per account: id, name, type, custodian, status, ending value, share of total (D2), and the same keys as the portfolio, without relative figures |
| `refusals`, `checks`, `commands` | T-16, T-17, T-18 |
| `disclaimer` | pert's, verbatim |

Every value is pert's exact string, or a D1 or D2 result, or a field the script states. Rates are decimals (`"0.0185"`), never percentages.

### R.5 QA checklist

Complete before delivering:

- [ ] Every command ran as of the report date, and the report date is not later than the last valuation (T-17).
- [ ] `build` passed its checks. Each warning is explained in §12.
- [ ] No figure in the report or the commentary is absent from pert's answers, other than D1 to D4.
- [ ] Every return carries its basis and period. None under a year is annualized, and "ann." appears only for periods longer than a year.
- [ ] The money-weighted return appears only beside the time-weighted return over the same days.
- [ ] No account is set beside a benchmark. No account return is combined into the portfolio's.
- [ ] Every refused figure is empty, with its code, and appears in T-16. None is shown as zero.
- [ ] Estimated figures, if any, are marked, and the first lines say estimates were allowed.
- [ ] Supplemental information is in §11 and labelled.
- [ ] The commentary placeholder is gone. The commentary follows R.3, and every figure in it cites its table.
- [ ] pert's disclaimer and tax disclaimer are reproduced verbatim (R.6). No prohibited phrase appears (R.7).
- [ ] The package is complete: `report.md`, `report.json` and the collect folder.

### R.6 Disclaimer

§15 reproduces, verbatim and in this order:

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
