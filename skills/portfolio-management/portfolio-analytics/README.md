# portfolio-analytics

A standardized performance report for a portfolio kept in [portable](https://github.com/rtrimble13/portable): returns, returns against the benchmark, risk, change in value, allocation and after-tax returns, for the total portfolio and each account. Every figure comes from portable.

| | |
|---|---|
| **Domain / plugin** | `portfolio-management` ([ADR 0005](../../../docs/adr/0005-portfolio-management-domain.md)) |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `portfolio-performance-report/1.2` (R.4) |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3.10 or later, and portable 0.30.0 or later |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) files.

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Using the skill](#using-the-skill)
- [What you get](#what-you-get)
- [How a report is made](#how-a-report-is-made)
- [When the skill stops](#when-the-skill-stops)
- [Limitations](#limitations)
- [Files in this skill](#files-in-this-skill)
- [Versions](#versions)

## What it does

The skill acts as a portfolio analyst who holds the CFA charter. Its first task, and the only one built so far, is a performance report to a fixed standard:

| Level | Absolute performance | Relative performance |
|---|---|---|
| **Total portfolio** | Time-weighted returns over month, quarter and year to date, 1, 3, 5 and 10 years, since inception and every fiscal year, at each fee basis; the money-weighted return beside it; change in value; three-year standard deviation and downside deviation, the Sharpe, Sortino and Calmar ratios, and maximum drawdown with its peak, trough and recovery; allocation against policy | The benchmark's return and the active return beside every period; the benchmark's figures computed the same way; tracking error, information ratio, up and down capture, beta, Jensen's alpha, the Treynor ratio and M² |
| **Each account** | The same returns, change in value and risk, Sortino, Calmar and drawdown dates included | None: portable assigns a benchmark to the portfolio, not to an account |

After-tax returns, before and after liquidation, are reported for both levels as supplemental information.

**Against your IPS.** If you keep your investment policy statement with the `investment-policy` skill, the report sets the total portfolio against it (§12): the benchmark it names against the one assigned, each class's weight and stored target against the SAA's tactical range and corridor, the ex-post risk limits against pert's figures, and the returns earned beside the required return. Each is a comparison, and the required return is never linked to a past return (M.11).

Charts sit beside the tables: growth of 100, trailing and fiscal-year returns against the benchmark, monthly returns, drawdown and allocation for the portfolio, and growth and drawdown for each account. portable's `pert chart` draws every one as an SVG file; the skill checks each against its table and embeds it unchanged, and never draws one itself (R.8).

**portable computes every number.** Its `pert` command measures performance with methodology modelled on the 2020 GIPS standards. The skill chooses the figures, lays them out the same way every time, checks them, and writes commentary that cites them. It computes nothing itself beyond five small derivations, such as the investment result: ending value less beginning value less net contributions (M.6).

Planned next: holdings and concentration (Task 2), and attribution once portable's `pert` has it (Task 3).

## Requirements

| Component | Role |
|---|---|
| **portable 0.30.0 or later** (`pt`, `pert`) | Every figure and every chart. Install it with portable's `scripts/bootstrap.sh`. |
| **A `.port` file valued through the report date** | `pert` measures only stored valuations. Value missing days with `pt value` first; the skill never writes to your portfolio. |
| **Python 3.10 or later** | Runs `scripts/performance_report.py`, which uses only the standard library |

A benchmark is optional. Without one, pert sets the portfolio beside Cash (0%) and says so, and the relative risk figures are left out. Tracking error, information ratio, capture, beta, alpha, Treynor and M² need a benchmark beside each of the 36 months, so a benchmark assigned recently gives them only three years later. Every benchmark figure that includes days set beside Cash (0%) is marked `†`.

## Using the skill

Ask in plain language, for example:

```text
Prepare the performance report for ~/finance/household.port as of 2025-12-31.
Quick performance check on household.port as of the last valuation.
How did the Roth IRA do this year? Use household.port.
Performance report for household.port as of 2025-09-30, risk figures net of fees.
Performance report for household.port against our IPS (ips.json).
```

It asks for the `.port` file and the report date if you don't give them, and offers the last valuation date. The defaults:

| Parameter | Default |
|---|---|
| Accounts | All of them |
| Basis | Net of fees for returns; gross of fees for risk (the convention pert follows) |
| Estimates | Off. Ask for them to value unpriced days at the last known price; such figures are marked ESTIMATED |
| After-tax returns | Included, as supplemental information |
| Depth | The full report. Ask for a "quick" report for the summary, returns and refusals only |

## What you get

| File | What it is |
|---|---|
| `report.md` | The report: 16 sections in a fixed order, with tables T-1 to T-25, figures F-1 to F-n and the analyst's commentary |
| `report.json` | The JSON summary, `portfolio-performance-report/1.2`: every figure as pert's exact decimal string, every refusal, every check and every command |
| The collect folder | `manifest.json`, each `pt` and `pert` answer and the `charts/` folder `report.md` links to, so the report can be rebuilt and checked |

An excerpt of T-2, from portable's demonstration portfolio as of 2025-12-31:

| Period | From | To | Return (TWR, net of fees) | Benchmark | Active | Ending value | Accounts | Note |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| Quarter to date | 2025-10-01 | 2025-12-31 | 1.85% | 3.28% | -1.43% | 819,681.51 | 3 |  |
| Year to date | 2025-01-01 | 2025-12-31 | 1.51% | 14.36% † | -12.85% † | 819,681.51 | 3 | benchmark: Cash (0%) then Example cap-weighted five, quarterly |
| 3 years | 2023-01-01 | 2025-12-31 | 11.12% ann. | 4.58% ann. † | 6.54% ann. † | 819,681.51 | 3 | benchmark: Cash (0%) then Example cap-weighted five, quarterly |
| 5 years | 2021-01-01 | 2025-12-31 | — | — | — | — | — | PT-E-PERIOD-OUTSIDE-RECORD |

† Cash (0%) stood beside some or all of these days: no benchmark was assigned, so pert sets them beside a return of exactly zero, not a market's (portable ADR 0030).

**How to read it:**

- A period under a year is never annualized; exactly a year is the year's return; longer periods are annualized and marked "ann.".
- An empty cell is a figure pert would not measure, with the reason beside it. It is never a zero. The 5-year row is empty because the record began in 2021.
- A `†` marks a benchmark figure that is partly a return of zero. The sample's benchmark was assigned on 2025-01-03, so even the year to date includes two days of Cash (0%).
- The money-weighted return always sits beside the time-weighted return over the same days. The first reflects when you added or withdrew money; the second measures the investments.

## How a report is made

| Phase | What happens |
|---|---|
| 0. Intake | The `.port` file, report date, accounts and options |
| 1. Preflight | portable's version; the portfolio's last valuation, which the report date may not pass |
| 2. Collect | `performance_report.py collect` runs `pt info`, `pt account list`, `pert summary`, and for the portfolio and each account `pert periods`, `risk`, `after-tax`, `mwr` per window and `pert chart`, all as of the report date |
| 3. Build | `performance_report.py build` checks every answer against the schema it was written for, checks each chart against its table, then writes the tables, the figures and the JSON summary |
| 4. Commentary | The analyst writes what the tables show, citing each figure's table |
| 5. QA | A checklist (R.5): labels, refusals, no account set beside a benchmark, no compliance claim, the disclaimers |
| 6. Deliver | The report, the summary and the collect folder |

## When the skill stops

| Stop | What to do |
|---|---|
| portable missing or older than 0.30.0 | Install or update portable |
| The report date is after the last valuation | Value the missing days with `pt value`, or choose the last valuation date |
| `build` refuses a schema | portable changed an output contract; update the skill |
| Every portfolio period is refused | Check the record with `pt info` and `pt validate` |

Individual refusals don't stop the report. Each refused figure is shown empty, with pert's reason and remedy in T-19.

## Limitations

- **No attribution and no account benchmarks:** portable doesn't measure them yet. The commentary describes results; it doesn't explain their causes.
- **Only pert's risk statistics,** over pert's 36 months. There is no volatility over other windows (12 or 60 months, or since inception) until portable computes it; portable ADR 0065 deferred it.
- **One currency:** portable's.
- **No holdings or concentration tables yet** (Task 2).
- **Not advice:** the report makes no recommendation. After-tax figures are estimates, not tax advice.
- **No compliance claim:** portable's methodology is modelled on the GIPS standards, which a portfolio or an individual cannot claim compliance with. The report says so in pert's own words.

## Files in this skill

```text
portfolio-analytics/
├── SKILL.md                           Role, tasks, rules, tools, workflow, when to stop
├── references/
│   ├── 02-portable-rules.md           Section P: portable's commands, JSON contract, refusal codes, standard
│   ├── 03-report-method.md            Section M: which figure each table shows, and the derivations D1 to D5
│   └── 04-reporting-standard.md       Section R: template, tables, commentary, JSON summary, QA, disclaimer
├── scripts/
│   └── performance_report.py          collect and build
├── README.md                          This guide (not shipped in release packages)
└── CHANGELOG.md                       Version history (not shipped in release packages)
```

The script's tests run on real pert output from portable's demonstration portfolio: `tests/test_portfolio_analytics.py` and `tests/fixtures/portfolio_management/`.

## Versions

The skill version is in `metadata.version` in SKILL.md, and every report records it in its JSON summary's `generator` field. Changes are recorded in [CHANGELOG.md](CHANGELOG.md). Before 1.0.0 the report's layout may still change between minor versions.

---

*This skill produces analysis for informational purposes. It is not investment, tax or legal advice, or a recommendation to buy or sell any security.*
