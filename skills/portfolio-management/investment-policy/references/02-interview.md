# Investment policy: Section I (the discovery interview)

Part of the `investment-policy` skill ([SKILL.md](../SKILL.md)). What to ask the owner, in what order, and how to read the answers. Record every answer in the owner's words, with the date, before translating it into `ips.toml`.

## Contents

- [I.1 What not to ask](#i1-what-not-to-ask)
- [I.2 Circumstances](#i2-circumstances)
- [I.3 Goals and flows](#i3-goals-and-flows)
- [I.4 Constraints](#i4-constraints)
- [I.5 Ability to bear risk: the rubric](#i5-ability-to-bear-risk-the-rubric)
- [I.6 Willingness to bear risk](#i6-willingness-to-bear-risk)
- [I.7 Conducting the interview](#i7-conducting-the-interview)

### I.1 What not to ask

The `.port` already knows these; read them with `pt` (SKILL.md Section 2) and confirm rather than ask:

| Fact | Read with |
|---|---|
| Accounts, their names and tax status | `pt account list` |
| Current market value and its date | `pt info`, `pt allocation drift` |
| Asset classes declared, and the policy in force | `pt allocation class list`, `pt allocation target show` |
| Current allocation against that policy | `pt allocation drift` |
| The benchmark and risk-free index assigned | `pt benchmark show`, `pt risk-free show` |

Tax rate schedules are in the `.port` too (`pt account rates set`). Use the owner's statement of their marginal rate for D1, and say where it differs from the stored schedule.

### I.2 Circumstances

| Ask | Why | Lands in |
|---|---|---|
| Ages, household, dependents, health | Horizon and its stages; ability | `[investor]`, `constraints.time_horizon` |
| Employment and how stable the income is | Ability: stable income lets the portfolio bear more | `risk.ability_evidence` |
| Other assets and debts outside the portfolio (home, pension, business, mortgage) | Ability; human capital as a bond-like or equity-like asset | `investor.circumstances` |
| Experience as an investor | Willingness; how much to explain | `risk.willingness_evidence` |
| Stage of life: still saving, about to retire, spending | `investor.stage` | `[investor]` |

### I.3 Goals and flows

For each goal: what it is, the amount, when (once, or each year from a date to a date), whether the amount is in today's dollars (real) or future dollars (nominal), and its priority: a **need** (must be met), a **want**, or a **wish**. Then the flows into the portfolio: savings each year until a date, a bonus, an inheritance expected. And the flows out already known: a tuition payment, a house deposit.

Ask for the **basis** of the required return explicitly (M.2): before or after tax, net or gross of fees, real or nominal. The owner of a taxable portfolio who spends after-tax money usually wants a required return stated before tax and net of fees, and nominal, so it can be set beside portable's nominal, net-of-fees returns.

Choose the D1 method with the owner (M.3): a **spending rate** when the need is a level draw on the portfolio; **goals** when there are dated amounts.

### I.4 Constraints

| Constraint | Ask |
|---|---|
| Time horizon | How many stages, and when each begins: accumulation, a known withdrawal, retirement, a bequest |
| Liquidity | An emergency reserve inside the portfolio or outside it; known withdrawals and contributions with dates and accounts |
| Taxes | The marginal rates; which accounts are taxable, tax-deferred, tax-exempt; embedded gains; how willing to realize gains to rebalance; asset-location preferences |
| Legal and regulatory | Plan rules, trust terms, an employer's trading restrictions, insider status |
| Unique circumstances | Securities or sectors to exclude (ethical, employer stock); legacy or low-basis positions to keep; concentrated positions; preferences about funds or vehicles |

### I.5 Ability to bear risk: the rubric

Score each factor, then take the overall ability as the level most factors support, stating the evidence. Ability is about capacity, not feeling.

| Factor | Below average | Average | Above average |
|---|---|---|---|
| Time horizon to the first large need | Under 5 years | 5 to 15 years | Over 15 years |
| Funded ratio: value plus the present value of planned savings, over the present value of the goals that are needs | Under 1.1 | 1.1 to 1.5 | Over 1.5 |
| Income stability and its share of spending | Variable, or the portfolio funds spending now | Stable, some reliance on the portfolio | Stable, and covers spending |
| Liquidity needs over the next 3 years, as a share of the portfolio | Over 15% | 5% to 15% | Under 5% |
| Other resources (pension, other assets, insurance) | None | Some | Substantial |

**Capacity for loss, in dollars.** Where there is a `financial-plan` file, run its `plan_tool.py capacity`. It gives the largest permanent loss that leaves the core goals paid for: `base`, if all else goes to plan, and `hardest`, if the hardest scenario also happens. Record both in `[risk.loss]` and cite them in `ability_evidence`. Never ask an owner to estimate this, and never take it from a questionnaire.

The funded ratio is the owner's estimate or a figure they give; the skill does not compute it beyond D1. A high required return against a low ability is itself a finding: the goals may need to change.

### I.6 Willingness to bear risk

Ask, and record the answers verbatim:

1. "In a bad year, how large a loss in the portfolio could you live with without changing course?" Ask in dollars as well as percent; people answer differently. Record it in `[risk.loss]` as `accepted`.
2. "What did you do in early 2020, and in 2022?" (and in 2008, for an investor active then). Selling near a low says more than any stated tolerance.
3. "Would you rather have a steadier path or a higher expected end value?"
4. "How often do you look at the portfolio, and what do you do when it is down?"
5. "Have you ever sold an investment because of its losses and regretted it?"

**The questionnaire.** Ask each owner to take the Grable and Lytton risk-tolerance scale, alone and before seeing any mix, on the [University of Missouri's page](https://cafnr.missouri.edu/divisions/division-of-applied-social-sciences/research/investment-risk-tolerance-assessment/). It has 13 questions and is free. Record the score in `[[risk.questionnaires]]`.

| Score | Band |
|---|---|
| 13 to 24 | Below average |
| 25 to 30 | Average |
| 31 to 47 | Above average |

The bands are this skill's: about half a standard deviation (5.48) either side of the mean (27.53) of 160,279 people ([Kuzniak and others, 2015](https://openjournals.libs.uga.edu/fsr/article/view/3240)). Reliability is 0.77, so a score is good to about 5 points either way, and a change of less than 8 points between two years may be chance.

- **It is one input.** It measures willingness only. It never sets a mix, and a high score never raises the tolerance by itself.
- **A score that disagrees** with the answers above, or with the other owner's, is a question to discuss. Record the outcome in `questionnaire_note` (V21).
- **Link to it; never copy it.** The article that prints the questions allows non-commercial use only. Tell the owner that the university keeps the answers anonymously for research, and that they may decline. If they do, use questions 1 to 5.

Score willingness below average, average or above average from the answers taken together, citing them. Where stated tolerance and past behaviour disagree, behaviour weighs more.

### I.7 Conducting the interview

- Ask a few questions at a time, grouped as above; confirm each section's answers back to the owner before moving on.
- Explain why a question matters when the owner asks; a CFA charterholder owner may want the curriculum's term, and should get it.
- Where ability and willingness differ, explain the gap and that the IPS will be governed by the lower one (M.4); record what was agreed in `risk.gap_note`.
- Never suggest an answer. Where the owner is unsure, record "uncertain", propose a value with its reason, and mark it `proposed`.
