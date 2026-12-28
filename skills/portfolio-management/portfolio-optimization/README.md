# portfolio-optimization

Turns a portfolio's investment policy statement into the right runs of [portable](https://github.com/rtrimble13/portable)'s optimizer, `po`: the target allocation, the efficient frontier, and the tax-aware trades that reach a target or the allocation policy. Every figure comes from portable.

| | |
|---|---|
| **Domain / plugin** | `portfolio-management` ([ADR 0005](../../../docs/adr/0005-portfolio-management-domain.md), [ADR 0006](../../../docs/adr/0006-portfolio-optimization-skill.md)) |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Report schema** | `portfolio-optimization-report/1.2` (R.4); plans are `portfolio-optimization-plan/1.2` (older ones still read) |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3.10 or later, and portable 0.28.0 or later |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) files.

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Using the skill](#using-the-skill)
- [What you get](#what-you-get)
- [How a run is made](#how-a-run-is-made)
- [When the skill stops](#when-the-skill-stops)
- [Limitations](#limitations)
- [Files in this skill](#files-in-this-skill)
- [Versions](#versions)

## What it does

The skill acts as a portfolio manager who holds the CFA charter. It reads your IPS (return objective, risk tolerance, time horizon, liquidity, taxes, legal and unique constraints), chooses the method that fits, and has `po` compute the answer:

| Task | What you get | po commands |
|---|---|---|
| **1. Target allocation** | A target beside your current weights, with its estimated return, volatility and tail risk, every constraint and whether it binds, the frontier it sits on, and a check against each of your IPS's limits | `po optimize`, `po frontier` |
| **2. Implementation** | The trades, per account and per lot, that move you to the target or to your allocation policy, weighing distance from the target against each lot's tax, harvesting losses, excluding wash sales, and placing what is taxed heavily in sheltered accounts | `po rebalance`, `po propose` |

**How the method is chosen** (Section S). The skill starts from how much the expected returns can be trusted. Without credible ones it uses minimum variance, risk parity, HRP or maximum diversification, which read risk alone. With your capital-market assumptions it uses mean-variance at your risk aversion, and with your views on some assets it uses Black-Litterman. Where the means are uncertain it uses robust or resampled mean-variance, and where the IPS cares about bad months it uses minimum CVaR or a CVaR cap. Each choice is written down with the IPS elements that made it.

**portable computes every number.** The skill writes a plan, runs it, checks each answer against your IPS's limits and checks each tax-aware proposal against not trading. It computes nothing itself beyond six small derivations, such as the sum of a proposal's estimated tax (S.9).

## Requirements

| Component | Role |
|---|---|
| **portable 0.28.0 or later** (`po`, and `pt` for a `.port`) | Every figure. Install it with portable's `scripts/bootstrap.sh` |
| **A `.port` valued on the date**, or a custom `.bmk` model | The book. A `.bmk` answers Task 1 only |
| **A `.bmk` holding your securities' price history** | `po` estimates returns and risk from its monthly total returns, 60 months by default |
| **Your IPS** | The `optimization-ips.json` the `investment-policy` skill derives from your `ips.toml`, a document, or your answers to the skill's questions |
| **Python 3.10 or later** | Runs `scripts/optimization_run.py`, and `scripts/trade_orders.py`, which use only the standard library |

Optional: a capital-market-assumptions CSV, a Black-Litterman views file, an allocation policy in the `.port` (`pt allocation target set`) for rebalancing to policy, and a benchmark `.bmk` for a tracking-error limit.

## Using the skill

Ask in plain language, for example:

```text
Optimize household.port as of 2025-12-31 against my IPS (ips.md). History is in history.bmk.
What target allocation fits a 12% volatility ceiling and no stock over 10%? Use model.bmk.
Rebalance household.port to its policy, tax-aware. I'll pay up to 3 cents of tax per dollar moved.
I'm adding $20,000 to the Roth: invest it without selling anything.
Make each account match model.bmk, harvesting losses where it's worth it.
```

If your IPS was written with the `investment-policy` skill, the plan reads it directly (its `ips_file`): the IPS's elements, its limits, your tax trade-off, the positions you hold as they are and your approved vehicles come from it, and a plan that loosens a limit or contradicts a parameter is refused (S.11). A run marked as a comparison may use another tax trade-off, so you can see what it would cost.

It asks for anything `po` will not default: the expected-return source, your risk aversion (or a limit that chooses it from the frontier), the tax you will pay per dollar moved, the riskless rate on cash, and scenarios for a tail measure. It never guesses one.

## What you get

| File | What it is |
|---|---|
| `report.md` | The report: the IPS, the method and why, one section per run (weights, ex ante figures, estimates, constraints, IPS fit; the frontier; trades, tax and the check against not trading), then diagnostics, refusals, checks, the command register and the statements, with the analyst's commentary |
| `report.json` | The JSON summary, `portfolio-optimization-report/1.2`: every figure as `po`'s exact decimal string, every check and every command |
| `plan.json` and the collect folder | The plan, `manifest.json` and every `po` and `pt` answer, so the report can be rebuilt and checked |

An excerpt of T-10, from the test household:

| Limit | Measured as | IPS bound | Target | Status |
| :--- | :--- | ---: | ---: | :--- |
| max_volatility | volatility, ex ante, annualized | 5.00% | 2.71% | pass |
| max_weight | largest weight in any one asset other than cash | 40.00% | 35.00% | pass |
| max_turnover | turnover, one-way, cash included | 30.00% | 30.00% | pass |

**How to read it:**

- Every target and figure beside it is **ex ante and theoretical**: an estimate from stated history and methods, never a forecast that will be met, and never linked to your track record.
- A proposal is shown only when `po`'s replay agrees with it to the cent **and** it costs no more than not trading. One that fails is withheld, with the reason.
- Tax figures are estimates at each lot's rate for its holding period, not tax advice.

## How a run is made

| Phase | What happens |
|---|---|
| 0. Intake | The book, date, IPS and history; every parameter `po` will not default, stated or asked |
| 1. Preflight | Versions; `pt info`, accounts, holdings and drift against policy |
| 2. Plan | The runs chosen from the IPS, each with its rationale; the constraints file; the limits to check; `optimization_run.py check` |
| 3. Collect | `optimization_run.py collect` runs `pt`'s reads and each plan step through `po`, all as of the date, and records each input's SHA-256 before and after |
| 4. Build | `optimization_run.py build` checks every answer against its schema, the IPS's limits (D2) and not trading (D3), then writes the tables and the JSON summary |
| 5. Commentary | What the target changes, what binds, what the trades cost, and what is left to you |
| 6. QA | A checklist (R.5) |
| 7. Deliver | The report, the summary, the plan and the collect folder |
| 8. Orders | Only when you ask to act on a proposal: the choices side by side, an order list, a rehearsal on a copy of your `.port`, and your fills set against the orders |

## When the skill stops

| Stop | What to do |
|---|---|
| portable missing or older than 0.28.0 | Install or update portable |
| The date is after the `.port`'s last valuation | Value the missing days with `pt value`, or choose an earlier date |
| No history `.bmk` holds your securities | Build one with `bmk` |
| No IPS, and the elements are not stated | Give the IPS, or answer the questions |
| Constraints that cannot all hold | `po` names the conflict; you decide which limit gives |
| `build` refuses a schema | portable changed an output contract; update the skill |

## Limitations

- **A solver defect in portable before 0.33.0.** `po rebalance` and `po propose --tax-aware` can return a worse-than-not-trading answer labelled optimal (HiGHS's presolve). The skill catches the worst of it (D3) and withholds such a proposal, but cannot prove an answer that passes is the best one (P.9).
- **No factor model and no forecasts** in `po` yet: expected returns are yours, historical, equilibrium or Black-Litterman (P.8).
- **No volatility target in the constraints file**: a volatility or return limit chooses the risk aversion through the frontier, and is checked afterwards.
- **No transfers between accounts, no bonds or options in a proposal, no commission model**, and a linear tax model (P.8).
- **Floating-point solves** can differ in their last digit on another CPU; the report records the machine (P.7).
- **Not advice:** the report presents what the stated IPS and inputs imply. The decision and the trades are yours.

## Files in this skill

```text
portfolio-optimization/
├── SKILL.md                           Role, tasks, rules, tools, workflow, when to stop
├── references/
│   ├── 02-portable-po-rules.md        Section P: po's commands, books, JSON contract, refusals, limits, defect
│   ├── 03-method-selection.md         Section S: from the IPS to po, objectives, estimation, constraints, D1 to D6
│   └── 04-reporting-standard.md       Section R: template, tables, commentary, JSON summary, QA, statements
├── scripts/
│   ├── optimization_run.py            check, collect and build
│   └── trade_orders.py                choices, orders, rehearse and compare
├── assets/
│   ├── plan-template.json             A plan to start from
│   └── plan-template-ips.json         A plan that reads an IPS written by investment-policy
├── README.md                          This guide (not shipped in release packages)
└── CHANGELOG.md                       Version history (not shipped in release packages)
```

The script's tests run on real `po` output from a generated two-account household: `tests/test_portfolio_optimization.py` and `tests/fixtures/portfolio_management/demo-2025-12-31.tar.gz`, made by `make_optimization_fixture.py`. `tests/test_trade_orders.py` uses the same proposals, with a stand-in for `pt`.

The firm's rules for trading a client's portfolio are in the [portfolio implementation SOP](../../../docs/sop/portfolio-implementation-sop.md).

## Versions

The skill version is in `metadata.version` in SKILL.md, and every report records it in its JSON summary's `generator` field. Changes are recorded in [CHANGELOG.md](CHANGELOG.md). Before 1.0.0 the report's layout may still change between minor versions.

---

*This skill produces analysis for informational purposes. It is not investment, tax or legal advice, or a recommendation to buy or sell any security.*
