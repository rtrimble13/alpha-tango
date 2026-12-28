# Portfolio optimization: Section R (reporting standard)

Part of the `portfolio-optimization` skill ([SKILL.md](../SKILL.md)). Section numbers (R.1 to R.7) and table IDs (T-1 to T-20) are stable, so reports, reviews and changelogs can cite them. A table that repeats for each run is cited with its run: T-6 `target`.

## Contents

- [R.1 Report template](#r1-report-template)
- [R.2 Tables](#r2-tables)
- [R.3 Commentary](#r3-commentary)
- [R.4 The JSON summary](#r4-the-json-summary)
- [R.5 QA checklist](#r5-qa-checklist)
- [R.6 Statements](#r6-statements)
- [R.7 Language](#r7-language)

Principles:

- **Conclusion first**, then the evidence, then the method.
- **Every figure is `po`'s or `pt`'s**, or one of D1 to D4, and is traceable to a command in T-20.
- **The IPS is on the page.** A reader sees what the owner asked for (T-1, T-2) before what the optimizer gave.
- **The package reproduces the report:** the Markdown, the JSON summary, the plan and the collect folder.

### R.1 Report template

`build` writes every section except the commentary. The headings, in this order:

```text
# Portfolio optimization: [portfolio name]
  Date · book · portable versions · skill version

## 1. Summary                         the analyst's commentary (R.3); runs, refusals, failed checks
## 2. Investment policy               T-1, T-2, T-3
## 3. Method                          T-4
## 4. onward: one section per run, in the plan's order
     po optimize                      T-5, T-6, T-7, T-8 (Black-Litterman), T-9, T-10; the write-back
     po frontier                      T-11
     po propose, po rebalance         T-12, T-13, T-14 (rebalance), T-15, T-16; or, withheld, T-16 alone
## Solver diagnostics                 T-17
## Refusals                           T-18
## Checks                             T-19
## Commands and environment           T-20, and the machine the solves ran on
## Statements                         R.6
```

### R.2 Tables

| ID | Table | Source |
|---|---|---|
| T-1 | The IPS: its source and each element, as the plan records it | The plan's `ips` |
| T-2 | The measurable limits, with what each is measured as and, with an `ips_file`, where each came from and what was filled into the runs (S.11) | The plan's `limits` |
| T-3 | Allocation against policy before any trade: each class's target, band, value, weight and status | `pt allocation drift` (a `.port` with a policy) |
| T-4 | The runs: command, method, IPS elements, purpose, rationale | The plan |
| T-5 | Weights: each asset's current, target and change; risk share (risk parity, HRP, maximum diversification); spread (resampled); equilibrium and posterior returns (Black-Litterman); the written weight (write-back) | `po optimize` |
| T-6 | Ex ante figures for the book and the target: expected return, volatility, CVaR and VaR (with scenarios), the worst case (robust), log growth (log utility), the diversification ratio, turnover | `po optimize` |
| T-7 | Estimates: the covariance (method, months, window, shrinkage), the expected returns by asset, Black-Litterman's δ, τ and prior, resampling, the robust κ and Omega's source | `po optimize` |
| T-8 | Black-Litterman's views: kind, portfolio, return, confidence, equilibrium and posterior, source and date | `po optimize` |
| T-9 | Constraints: each row, whether stated or `po`'s default, its value at the target, and whether it binds | `po optimize` |
| T-10 | The target against the plan's limits (D2) | `po optimize`, the plan |
| T-11 | The frontier: each point's expected return, volatility, worst case or CVaR, weights, and whether it is within the plan's limits (D2); the book's own figures beneath | `po frontier` |
| T-12 | Trades, in the order they are entered: account, side, symbol, quantity, price, amount, lots by lineage | `po propose`, `po rebalance` |
| T-13 | Accounts, replayed: value, cash before and after, dollars off target before and after (`propose`), tax | `po propose`, `po rebalance` |
| T-14 | Classes, replayed: target, band, weight and status before and after, vehicles | `po rebalance` |
| T-15 | Tax, replayed: each lot sold with its term, days held, gain and estimated tax (or sheltered); lots and buys excluded and why; the total (D4); losses harvested; wash sales | `po propose`, `po rebalance` |
| T-16 | Against not trading (D3): dollars off target, tax and `po`'s objective, each way; the status; `max_tax` (D2) | `po propose`, `po rebalance` |
| T-17 | Solver diagnostics: solver and version, status, iterations, residuals, worst violation, tolerance | Every solve |
| T-18 | Refusals: run, code, message, remedy | Every refused run |
| T-19 | Checks: schema pins, labels, D1 to D3, IPS limits, solver status, estimation window, inputs unchanged | `build` |
| T-20 | Command register: every command line and its exit code | The manifest |

A withheld proposal (rule 6) shows only T-16: its trades, cash and tax are a solver's mistake, not a proposal. They stay in the JSON summary, so the defect can be reported.

### R.3 Commentary

Written by the analyst into §1, in this order, in at most about 400 words:

1. **What was asked, and the answer.** The task, the method chosen and the IPS elements that chose it (T-4). The target in a sentence: what it adds and what it cuts (T-5).
2. **What decided it.** The constraints that bind (T-9), and whether the objective or the constraints set the target. The estimates it rests on and their weakness (T-7, S.10): the window, the source of expected returns.
3. **What it is estimated to do**, ex ante and theoretical: the change in expected return and volatility, and the tail where measured (T-6). Never as a forecast that will be met.
4. **Against the IPS.** Each limit met or not (T-10), and where the target sits on the frontier (T-11).
5. **What it costs to get there.** The trades (T-12), the tax by account and term (T-13, T-15), losses harvested, and the classes left outside their bands (T-14); D3's result (T-16). A withheld proposal is said plainly, with what to do instead.
6. **What the owner decides.** The choices left to them: adopting the target into their model, the trades, the parameters they stated.

Every figure is cited by table and run, such as "volatility 2.71% (T-6 `target`)". No figure appears that is not in a table.

### R.4 The JSON summary

`portfolio-optimization-report/1.2`, written by `build` (1.1 adds `ips_file`, 1.2 a run's `comparison`):

| Field | Holds |
|---|---|
| `schema`, `generator` | The summary's schema; the skill and its version, and the version that collected the run |
| `as_of`, `book`, `versions`, `environment` | The date; the book's kind, path, name, currency, last valuation and value; `po` and `pt` versions; the machine (P.7) |
| `ips`, `limits`, `ips_file`, `drift`, `accounts` | The plan's IPS and limits; with an `ips_file`, the IPS's version, status and SHA-256, the source of each limit, the required return and what was filled (else `null`); `pt`'s drift and accounts |
| `runs[]` | Each run's id, command, purpose, whether it is a comparison, rationale, IPS references, arguments, command line, exit code, schema, warnings, refusal, and `result`: the figures its tables show, as `po`'s exact decimal strings, with D2's limits and, for a proposal, D3's `no_trade` and `withheld` |
| `refusals`, `checks`, `commands`, `inputs` | T-18, T-19, T-20, and each input file's SHA-256 before and after |

### R.5 QA checklist

Before delivery, confirm each:

- [ ] Every run in T-4 cites IPS elements, and its rationale says why that method fits them (rule 2).
- [ ] Every parameter `po` takes no default for came from the IPS or the owner, and the report says which (rule 3).
- [ ] `build` reported no failed check, or each failure is explained in the commentary: a withheld proposal, a limit missed.
- [ ] No proposal that failed D3 is presented as trades to make (rule 6).
- [ ] Every target, frontier and figure beside them is called ex ante and theoretical; none is set beside an earned return (rule 4).
- [ ] Estimation error is named where it bears: fewer than 36 months, historical means, a corner, a small tail (rule 7).
- [ ] The owner's `.port` and `.bmk` files are unchanged (the inputs check in T-19), and a target was written only into the run's copy (rule 5).
- [ ] Each tax figure is called an estimate, and `pt`'s tax disclaimer and the wash sales not detected are in §Statements (rule 9).
- [ ] The commentary recommends nothing; the decisions are left to the owner (rule 10).
- [ ] No compliance claim appears anywhere (rule 12).
- [ ] Every figure in the commentary is in a table, cited by table and run.

### R.6 Statements

The report's last section carries, verbatim:

- `po`'s theoretical statement, from any `optimize` or `frontier` run;
- `po`'s proposal statement and `pt`'s tax disclaimer, from any `propose` or `rebalance` run;
- the wash sales not detected, from every proposal;
- the skill's own: "This analysis is for the owner's information. It is not investment, tax or legal advice, and not a recommendation to buy or sell any security. Every figure is an estimate from stated inputs."

### R.7 Language

- **Ex ante, not promised.** "The target's estimated volatility is", never "the portfolio will have".
- **The owner's choice.** "The IPS's limits select", "a target at δ 4 holds", never "you should".
- **Name the method precisely**: "mean-variance at a risk aversion of 4, historical expected returns over 11 months", not "the optimal portfolio".
- **Optimal is `po`'s status word**, for a solve. Do not call a target "optimal" for the owner: it is the answer to the stated problem.
- **Estimated tax**, never "tax due". **Off target**, in dollars, as `po` measures it.
- **No compliance language**: see rule 12.
