# Market risk: Section R (the reporting standard)

Part of the `market-risk` skill ([SKILL.md](../SKILL.md)). What the report holds and how it is written. `scripts/risk_report.py build` writes everything but the commentary.

Section numbers (R.1 to R.9), table IDs and figure rules are stable. Table and figure IDs are this report's own.

## Contents

- [R.1 Report template](#r1-report-template)
- [R.2 Tables](#r2-tables)
- [R.3 Commentary](#r3-commentary)
- [R.4 Checks](#r4-checks)
- [R.5 The JSON summary](#r5-the-json-summary)
- [R.6 QA checklist](#r6-qa-checklist)
- [R.7 Disclaimer and language](#r7-disclaimer-and-language)
- [R.8 Figures](#r8-figures)
- [R.9 The rendered report](#r9-the-rendered-report)

### R.1 Report template

```text
# [Portfolio]: risk report, [report date]
  Holdings · net market value · portable version · skill version

## 1. Summary                              T-1, the analyst's commentary (R.3), T-2
## 2. What the portfolio is exposed to     T-3 to T-5, charts beside each
## 3. Volatility, and where it comes from  T-6, T-7, correlation chart
## 4. Value at risk                        T-8, T-9
## 5. Falls, and what falls together       T-10, T-11
## 6. Stress tests                         T-12 to T-14
## 7. Factors behind the stocks            T-15, T-16
## 8. Bonds held directly                  T-17, T-18
## 9. Options                              T-19, T-20
## 10. Inputs, refusals and checks         T-21, T-22, T-23
## 11. Methodology and disclosures         risky's own notes, by command
## 12. Command register                    T-24
## 13. Disclaimer                          R.7
```

A quick report keeps sections 1, 3, 4, 6 and 10 to 13, with the same numbers. A section with nothing to measure stays, and says why in a sentence.

### R.2 Tables

| ID | Table | Source |
|---|---|---|
| T-1 | Key figures, each naming its table | T-3 to T-22 |
| T-2 | Each IPS risk limit: its terms, the bound, the figure now, the result | D2 |
| T-3 | Exposure by asset class. Long and short columns appear only when something is short | `risky exposure` |
| T-4 | The 15 largest holdings, with concentration in a sentence | `risky exposure` |
| T-5 | Exposure by sector. Funds are "holdings unknown" unless looked through | `risky exposure` |
| T-6 | Each holding's weight, own volatility, part of the volatility and share of risk | `risky vol` |
| T-7 | The same by asset class | D1 |
| T-8 | Value at risk and expected shortfall, in percent and in money | `risky var` |
| T-9 | The backtest | `risky backtest` |
| T-10 | Drawdown of today's weights, and the worst 1, 3, 6 and 12 months | `risky drawdown` |
| T-11 | The 10 pairs of holdings that most often share a worst session | `risky tail` |
| T-12 | Each scenario's change, split over stocks and funds, bonds, options and cash | `risky stress` |
| T-13 | Each holding's part of each scenario | `risky stress` |
| T-14 | What each scenario assumes | `risky stress` |
| T-15 | Style exposures of the stocks covered | `risky factors` |
| T-16 | The covered stocks' risk: factors, and each company's own | `risky factor-risk` |
| T-17 | Each bond's yield, durations, convexity and DV01 | `risky duration` |
| T-18 | What six moves of the curve would do to the bonds | `risky duration` |
| T-19 | Greeks by option and by underlying stock | `risky greeks` |
| T-20 | Each option position's largest gain and loss to its expiry | `risky greeks` |
| T-21 | What was stated for the report, and its source | the collect folder |
| T-22 | Refusals, and what was measured instead | every command |
| T-23 | Checks (R.4) | `build` |
| T-24 | Command register | `collect` |

Figures are formatted once, in the kit: percentages to two places, money to the cent, a loss in T-8 positive as `risky` states it, and every other fall negative.

### R.3 Commentary

The analyst replaces the placeholder in section 1. It covers, in this order, in four to seven short paragraphs or bullets:

1. **The answer:** the main risk in one sentence, with its size. "This portfolio's risk is mostly that of US stocks: they are 46.15% of its value and 87.01% of its volatility (T-7)."
2. **What a bad day looks like, and what a crisis looks like:** value at risk with expected shortfall (T-8), then the worst stress test (T-12). Say that the second is not a multiple of the first.
3. **Where the risk comes from:** the holdings whose share of risk is far from their share of value (T-6), and the class behind them (T-7).
4. **What diversifies, and when it did not:** correlations and shared worst sessions (T-11), and what the bonds did in the 2022 replay (T-13).
5. **Against the policy:** each breach in T-2 with the IPS's own action, or that every limit measured here is within.
6. **Bonds and options,** when held: the DV01 (T-17), and what an option position could lose (T-20).
7. **Limits:** what was not measured (T-22), what stands in for what (T-21), the share the factor model does not cover, a rejected backtest.

Rules:

- **Every figure is one in a table, written as the table writes it, with the table cited.** A chart (F-n) is cited for what it shows at a glance.
- **Say what a figure means before citing it.** The reader is an owner, not a risk desk: "on about one day in twenty" before "95% value at risk".
- **A cause is something the report measured.** "NORA is 14.68% of the value and 36.96% of the risk" is measured. "The portfolio is too aggressive" is a judgment that belongs to the owner and the IPS.
- **No probability for a scenario, no forecast, no recommendation.** A limit that is breached is reported with the IPS's action, not with a trade.
- **Not being rejected is not proof.** A backtest that passes has not shown that value at risk is right.

### R.4 Checks

`build` refuses the report when:

- an answer's schema is not one the skill reads, or its date is not the report's;
- two answers are about different portfolios, or not at the value `pt holdings` gives;
- the contributions do not sum to the volatility, an exposure table not to the portfolio, or a scenario's holdings not to its change;
- value at risk falls as confidence rises, or expected shortfall is less than value at risk;
- a stand-in was used that the owner did not name;
- every measure was refused.

It leaves a chart out, and says so in T-23 and in the chart's place, when the file is not the one `risky` wrote (SHA-256) or a value it plots is not its table's.

It warns when:

- a holding's price, the factor model or the yield curve is of another day;
- a scenario moves rates and leaves a fund unchanged (rule 6);
- a holding has no asset class;
- some commands read fafnir through its API and others through its database;
- the IPS is a draft, or a limit is breached.

### R.5 The JSON summary

`build --json` writes `portfolio-risk-report/1.1`:

| Key | Holds |
|---|---|
| `schema`, `generator`, `portfolio`, `as_of`, `quick`, `sampled`, `portable_version` | What the report is. `sampled` is false when T-6 uses `risky`'s default covariance (K.4) |
| `fafnir_routes` | How portable read fafnir, `api` or `database`, with the commands that did. Empty when none did, or with a portable before 0.52.0, which does not say |
| `stated`, `history` | T-21: everything the owner stated; the price history's file name and SHA-256 |
| `types` | What each holding is |
| `exposure`, `vol`, `var`, `backtest`, `drawdown`, `tail`, `stress`, `factors`, `factor_risk`, `duration`, `greeks` | Each command's own answer, or null when it was refused or not run |
| `risk_by_class` | D1 |
| `ips` | The IPS's file, SHA-256, version and status, and D2's rows in `limits`; null without one |
| `charts` | By command and kind: `title`, `path` (null when left out), `sha256`, `refusal` |
| `notes`, `refusals`, `checks`, `commands` | Section 11, T-22, T-23, T-24 |

Every value is `risky`'s exact string. Rates are decimals, never percentages.

### R.6 QA checklist

Complete before delivering:

- [ ] `build` passed its checks. Each warning in T-23 is explained in the commentary or is plainly harmless.
- [ ] Every stand-in, yield, credit answer and stock class in T-21 is one the user stated.
- [ ] Every figure in the commentary is in a table and cites it. None is annualized, scaled or combined.
- [ ] Value at risk is given with its horizon, confidence and window, and with expected shortfall beside it.
- [ ] No ex-ante figure is presented as what the portfolio earned or will earn, and no scenario is given a probability.
- [ ] The factor and bond figures are given with the share of the portfolio they cover.
- [ ] No scenario moves rates while a bond fund stands still, or the commentary says so.
- [ ] Every figure not measured is in T-22, and the ones that matter are in the commentary.
- [ ] Each breach in T-2 is named with the IPS's action, and limits on realized figures are left to the performance report.
- [ ] The commentary placeholder is gone, and every page of the rendered report was looked at (R.9).
- [ ] The package is complete: `report.html`, `report.pdf`, `report.md`, `report.json` and the collect folder.

### R.7 Disclaimer and language

Section 13 is written by `build` and is not edited: every figure is theoretical, hypothetical and supplemental, a loss can be larger than any figure, and the report is not investment, tax or legal advice.

- **Use** "would have lost", "would change by", "measured over", "under this scenario". **Avoid** "will", "expect", "safe", "worst case", "maximum possible loss" and "guaranteed".
- **"Largest loss"** is used only for T-20, where the contract sets it.
- **Never** claim or imply that anything here complies with, or is consistent with, the GIPS standards. The notes in section 11 cite portable's own requirement numbers, and are reproduced as `risky` writes them.

### R.8 Figures

The charts are `risky`'s (portable ADR 0075), drawn as SVG from the figures the tables show. `build` links each after its table and numbers them F-1 on, so a number depends on what was measured.

- **A chart is embedded only when it is the file `risky` wrote and shows what its table shows.** T-23 records the result. A chart that fails is left out, and its place says so.
- **A chart `risky` did not draw keeps its place** with its reason.
- **A chart rounds for the eye.** The table carries the figure; quote it from there.

### R.9 The rendered report

`render` turns the finished `report.md` into `report.html`, and into `report.pdf` when asked.

- **It changes no figure and no chart.** The page holds the Markdown's own text and tables, and each SVG byte for byte, inside the file. Nothing is fetched when it is opened.
- **It waits for the commentary.** With the placeholder still in section 1 it refuses, unless `--draft`, which says on the page that the commentary is not written.
- **The PDF** is printed by WeasyPrint, Chrome or Chromium, whichever is installed (`REPORT_CHROME` names a browser that is not on `PATH`). Without one, any browser prints the HTML.
- **Look at every page:** a table cut off, a label over another, a chart that says something its table does not.
