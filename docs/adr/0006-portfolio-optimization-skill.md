# ADR 0006: A `portfolio-optimization` skill that chooses and runs portable's `po` from the IPS, computes nothing, and checks every answer

- Status: Accepted (the owner, 2026-12-21, after `portfolio-optimization` shipped on it, 0.1.0 and 0.2.0)
- Date: 2026-12-13
- Related: [ADR 0005](0005-portfolio-management-domain.md) (the domain, whose decisions 2 and 7 this amends); [roadmap.md](../roadmap.md#proposal-portfolio-management); [authoring-skills.md](../authoring-skills.md#financial-skill-conventions); in rtrimble13/portable: ADR 0061 (`po` from first principles, and its as-built sections), `docs/gips-standard.md` (PORT-GIPS-J04, theoretical results)

## Context

ADR 0005 kept a `rebalancing` skill as a candidate that "would read portable's `po`", and left optimization with `po` itself. Since then `po` has grown, through portable 0.28.0, to:

- `po optimize`, with nine objectives (minimum variance, mean-variance, robust and resampled mean-variance, minimum CVaR, log utility, risk parity, HRP, maximum diversification) on historical, equilibrium, supplied or Black-Litterman expected returns, under a constraints file;
- `po frontier`, in variance, CVaR or the worst case;
- `po propose`, the trades that move each account to a model, pro rata or by a tax-aware mixed-integer solve;
- `po rebalance`, one tax-aware solve across every account to the allocation policy or a model, with bands, contributions, withdrawals, asset location and integer limits.

`po` deliberately takes no default for what is the owner's: the objective, the expected-return source, the risk aversion, the tax worth paying per dollar moved, the scenarios. A tool with that many methods and no defaults needs someone to choose among them, and the right choice follows from the investor's IPS, as the CFA Program teaches portfolio construction. The owner asked for a skill that uses that expertise to perform the appropriate optimization for a portfolio and its IPS (2026-12-13).

While this skill was built, `po`'s tax-aware solve was found to return, on some books, an answer worse than not trading, labelled optimal (HiGHS's presolve through CVXPY; portable 0.30.1).

## Decision

1. **One skill, `portfolio-optimization`, in the `portfolio-management` domain**, with two tasks: the target allocation (`po optimize`, `po frontier`) and implementation (`po rebalance`, `po propose`). The roadmap's `rebalancing` candidate becomes Task 2. Rebalancing to a target the same skill chose, against the same IPS, keeps one standard and one plan; a separate skill would split the IPS's reading in two. A third task, factor-aware construction, waits on fafnir's factor platform in `po`.

2. **The IPS chooses the method, in writing.** The skill writes a plan (`portfolio-optimization-plan/1.0`): the IPS's elements in the owner's words, its measurable limits, and each `po` run with its purpose, its rationale and the IPS elements that chose it. The script refuses a run without them. Every parameter `po` will not default comes from the IPS or the owner; the method-selection reference (Section S) maps each IPS element to `po`'s parameters and each situation to an objective.

3. **portable computes every figure; the skill chooses and checks.** As in ADR 0005, the only arithmetic outside portable is a short named list, D1 to D4: the target's weights summed, each IPS limit compared with `po`'s figure, a tax-aware proposal priced against not trading by `po`'s own objective, and a proposal's tax summed over its accounts.

4. **A proposal is shown only when it checks.** It must pass `po`'s own replay, and D3: where not trading is feasible, a correct answer never costs more than it. One that does is withheld, with the reason, and kept in the JSON summary so the defect can be reported. D3 catches the defect above; it is necessary, not sufficient.

5. **Writes, amended from ADR 0005's decision 6.** The skill still writes nothing the owner keeps: `po` never writes a `.port`, and a target is written only into a copy of the owner's `.bmk` in the run folder, so `po propose` and `po rebalance` can read it. Adopting the target into the owner's own model is the owner's write, and the report gives the command.

6. **Theoretical, as portable labels it.** Targets, frontiers and their figures are ex ante estimates, labelled theoretical by `po` (PORT-GIPS-J04), never presented as forecasts that will be met, and never set beside an earned return as if they were one.

7. **Boundaries**, amending ADR 0005's decision 7: optimization is now in this domain, through `po`. Performance reporting stays in `portfolio-analytics`; factor exposures and risk in `factor-analysis`; forecasts and capital-market assumptions in `risk-and-forecasting`. The skill reads the owner's capital-market assumptions as a file, and does not produce them.

## Consequences

- The skill's figures are exactly `po`'s. `build` pins `po-optimize-1.5`, `po-frontier-1.3`, `po-propose-1.2` and `po-rebalance-1.2`, and refuses another major, so a change in portable's contracts stops the skill instead of changing a report.
- The plan is the audit trail of the judgement: a reviewer can see which IPS element chose which method, and rerun it.
- The skill depends on portable 0.28.0 or later and on a `.bmk` holding the book's price history. In claude.ai or the API, without portable, it can plan the runs and explain what is missing.
- Until portable fixes the HiGHS presolve defect, some tax-aware proposals will be withheld. The defect is recorded with a reproduction, for a fix in portable.
- `po`'s floating-point solves can differ in their last digit across CPUs; the report records the machine.

## Alternatives considered

- **A `rebalancing` skill alone, as the roadmap had it.** Rejected: the owner asked for the optimization chosen from the IPS, and a target and the trades to it are one decision.
- **Choose the method in the script.** Rejected: which objective fits an IPS is a judgement, not a rule a script can apply, and an automatic choice would hide it. The script enforces that the judgement is written down.
- **Let the skill default what `po` will not** (for example a risk aversion of 4). Rejected: portable takes no default because the number is the owner's; a skill default would be the same preference nobody stated.
- **Show every proposal `po` returns, with a warning.** Rejected: a trade list labelled optimal that is worse than doing nothing is exactly the silently wrong number portable exists to prevent.
- **Fix the solver defect here.** Not this repository's: the fix belongs in portable.
