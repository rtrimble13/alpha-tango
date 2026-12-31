# market-risk

A standard risk report on a portfolio kept in [portable](https://github.com/rtrimble13/portable), as PDF, HTML and Markdown with charts. It says how much the portfolio could lose, which holdings that comes from, and whether it is within your policy's risk limits. Every figure and chart comes from portable.

| | |
|---|---|
| **Domain / plugin** | `risk-management` ([ADR 0010](../../../docs/adr/0010-risk-management-domain.md)) |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `portfolio-risk-report/1.1` (R.5) |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3.10 or later, and portable 0.51.0 or later |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) files.

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Using the skill](#using-the-skill)
- [What it asks you](#what-it-asks-you)
- [What you get](#what-you-get)
- [How a report is made](#how-a-report-is-made)
- [When the skill stops](#when-the-skill-stops)
- [Limitations](#limitations)
- [Files in this skill](#files-in-this-skill)
- [Versions](#versions)

## What it does

| Section | What it answers |
|---|---|
| Summary | The key figures, the analyst's commentary, and each risk limit in your IPS: within, or breached |
| Exposure | What you hold by asset class and sector, the largest holdings, and how concentrated the portfolio is |
| Volatility | How much today's holdings vary in a year, and each holding's share of that |
| Value at risk | The loss passed on one day in twenty, and in a hundred; the average loss on those days; and a test of whether the measure has worked |
| Falls | How far today's holdings would have fallen over their own past, and which of them fall together |
| Stress tests | What the 2008 crisis, March 2020, the 2022 rate shock and a 20% fall in stocks would do, holding by holding |
| Factors | What moves the stocks, from fafnir's factor model: the market, styles, industries and each company's own risk |
| Bonds | Yield, duration and the loss for a rise in rates, for bonds you hold directly |
| Options | Sensitivities, and the most each position could gain or lose by expiry |

**These figures are theoretical.** They take the portfolio you hold today and measure it over past prices, or under a stated shock. They are not forecasts, and they are not what your portfolio earned. For that, ask for the [performance report](../../portfolio-management/portfolio-analytics/README.md).

**portable computes every number.** Its `risky` command measures the risk and draws the charts. The skill gathers what portable needs, checks the answers against each other, lays them out the same way every time, and writes commentary that cites them. It computes only two things itself: shares of risk added up by asset class, and a figure set beside your policy's limit.

## Requirements

| Component | Role |
|---|---|
| **portable 0.51.0 or later** (`pt`, `bmk`, `risky`) | Every figure and every chart |
| **A `.port` file with a price for every holding on the report date** | What is measured. The skill never writes to it |
| **fafnir's `duk`**, set up for portable | Price history, the Treasury curve and the factor model |
| **Python 3.10 or later** | Runs the script, which uses only the standard library |
| WeasyPrint, Chrome or Chromium, optional | Prints the PDF. Without one, any browser prints the HTML |

## Using the skill

Ask in plain language, for example:

```text
Run portfolio risk report for ~/finance/household.port as of 2025-12-31.
How much could I lose in a bad month for markets? Use household.port.
Stress test household.port against 2008 and 2022.
Is household.port inside the risk limits in our IPS (ips.json)?
Quick risk check on household.port as of the last month end.
Which of my holdings is most of my risk?
```

It asks for the `.port` file and the report date if you don't give them. The defaults:

| Parameter | Default |
|---|---|
| Value at risk | One session, at 95% and 99%, over the last 500 sessions |
| Scenarios | The three historical replays, and stocks down 20%. You can add your own in a file |
| Depth | The full report. Ask for a "quick" one for the summary, volatility, value at risk and stress tests only |
| Your IPS | Not used unless you give its `ips.json` |

## What it asks you

Some things only you can state, and the skill asks for them in one message. Your answers are printed in the report.

| Question | When | Why |
|---|---|---|
| **A similar fund for each bond you hold directly** | You hold bonds | A bond has no daily price history. The fund's past returns are used in its place, for volatility and value at risk only |
| Which bonds pay a credit spread | You hold bonds | Corporate bonds lose in a crisis for a reason Treasuries don't |
| Which asset classes are stocks | Always | For the scenario in which stocks fall 20% |
| The riskless rate | Always | What cash earns. It offers the 3-month Treasury yield |
| A stock's dividend yield | You hold an option on it | An option's value depends on it |

The first run reads several years of prices for each holding and keeps them in a file, which later reports extend.

## What you get

| File | What it is |
|---|---|
| `report.pdf`, `report.html` | The report to read. The HTML is one file, its charts inside it |
| `report.md` | The same report as Markdown: 13 sections in a fixed order, with tables T-1 to T-24, its charts and the commentary |
| `report.json` | The JSON summary, `portfolio-risk-report/1.1`: portable's exact figures, every refusal, every check and every command |
| The collect folder | Each `pt` and `risky` answer and the charts, so the report can be rebuilt and checked |

An excerpt, for an invented household on 2025-12-31:

| Holding | Share of value | Own volatility | Adds | Share of risk |
| :--- | ---: | ---: | ---: | ---: |
| NORA | 14.68% | 25.57% | 3.20% | 36.96% |
| QUAY | 8.50% | 23.20% | 1.55% | 17.95% |
| UST-4-2033 | 6.88% | 3.87% | -0.09% | -1.01% |

| Scenario | Change | In money | Stocks and funds | Bonds |
| :--- | ---: | ---: | ---: | ---: |
| covid 2020 | -21.03% | -186,461.86 | -21.41% | +0.38% |
| rate shock 2022 | -11.94% | -105,899.50 | -10.88% | -1.06% |

**How to read it:**

- **Share of risk against share of value.** NORA is 14.68% of the household's money and 36.96% of its risk. A negative share, as the bond's, means the holding offsets the others.
- **Value at risk is an ordinary bad day, not the worst one.** The average loss past it, the expected shortfall, stands beside it, and the stress tests show what a crisis did.
- **"Not measured" is not zero.** T-22 gives the reason for each.
- **Coverage.** The factor section covers stocks held directly that fafnir's model knows, and the bond section bonds held directly. Each says how much of the portfolio that is.

## How a report is made

| Phase | What happens |
|---|---|
| 0. Intake | The `.port` file, the report date, and the IPS if you keep one |
| 1. Prepare | `risk_report.py prepare` reads what you hold, brings the price history up to date, and lists what to ask you |
| 2. Collect | `collect` runs `pt` and every `risky` command as of the report date. Where portable refuses the first question and names a narrower one, it asks that |
| 3. Build | `build` checks every answer against the schema it was written for, against the other answers and against the charts, then writes the tables and the JSON summary |
| 4. Commentary | The analyst writes what the tables show, citing each figure's table |
| 5. Render and QA | `render` makes the HTML and the PDF, every page is looked at, and a checklist is completed (R.6) |
| 6. Deliver | The report, the summary and the collect folder |

## When the skill stops

| Stop | What to do |
|---|---|
| portable missing or older than 0.51.0 | Install or update portable |
| A holding has no price on the report date | Price it with `pt price load`, or choose a date it has |
| No riskless rate | State one, or accept the Treasury yield offered |
| `build` refuses a schema | portable changed an output contract; update the skill |
| `build` finds figures that disagree | Nothing is delivered. Report the check it names |

A refused figure does not stop the report. It is shown as not measured, with portable's reason in T-22.

## Limitations

- **Options.** With an option in the portfolio, portable does not measure volatility, value at risk, drawdown or tail dependence for the whole. The stress tests and the options section cover it.
- **A bond's stand-in is not the bond.** The figures that use one are the fund's behavior, and the report says which.
- **Bond funds don't respond to a rate shock.** portable gives a fund its own past return in a replay, or the return you state. It does not know what a fund holds.
- **The past may not contain the next crisis.** Value at risk over two calm years is small. That is why the replays are there.
- **Replays use each holding's own past.** A stock listed after a window has none: that scenario is left out, unless you name a stand-in for it.
- **The factor model is a statistical estimate,** and covers stocks held directly only.
- **Market risk only.** Not liquidity, credit default, counterparty or tax risk.
- **Not advice:** the report recommends no trade.

## Files in this skill

```text
market-risk/
├── SKILL.md                           Role, rules, tools, workflow, when to stop
├── references/
│   ├── 02-risk-method.md              Section K: each command, its assumptions and refusals, D1 and D2
│   └── 03-reporting-standard.md       Section R: template, tables, commentary, checks, JSON summary, QA, language
├── scripts/
│   ├── risk_report.py                 prepare, collect, build and render
│   └── report_kit.py                  Numbers, tables, checks, HTML and PDF: the same file as portfolio-analytics'
├── assets/
│   └── report.css                     The report's stylesheet
├── README.md                          This guide (not shipped in release packages)
└── CHANGELOG.md                       Version history (not shipped in release packages)
```

The script's tests run on real portable output for an invented household: `tests/test_market_risk.py` and `tests/fixtures/risk_management/`.

## Versions

The skill version is in `metadata.version` in SKILL.md, and every report records it in its JSON summary's `generator` field. Changes are recorded in [CHANGELOG.md](CHANGELOG.md). Before 1.0.0 the report's layout may still change between minor versions.

---

*This skill produces analysis for informational purposes. It is not investment, tax or legal advice, or a recommendation to buy or sell any security.*
