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
| Liquidity | An emergency reserve inside the portfolio or outside it, and how far its balance moves in a month; money set aside for a dated goal; known withdrawals and contributions with dates and accounts |
| Taxes | The marginal rates; which accounts are taxable, tax-deferred, tax-exempt; embedded gains; how willing to realize gains to rebalance; asset-location preferences. For each account: who makes the trades. For a workplace plan: its list of funds and its trading rules, such as a wait before buying back or a limit on changes in a quarter |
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

**Capacity for loss, in dollars.** Where there is a `financial-plan` file, run its `plan_tool.py capacity`. It gives the largest permanent loss that leaves the core goals paid for: `base`, if all else goes to plan, and `hardest`, if the hardest scenario also happens. Record both in `[risk.loss]` and cite them in `ability_evidence`. With `--extra-years` it also gives the loss limit, which I.6 asks for. Never ask an owner to estimate this, and never take it from a questionnaire.

The funded ratio is the owner's estimate or a figure they give; the skill does not compute it beyond D1. A high required return against a low ability is itself a finding: the goals may need to change.

### I.6 Willingness to bear risk

Ask, and record the answers verbatim:

1. "If some of this money were lost for good, what would you give up first? And if you had to, how many more years could you each work?" Set the order beside the plan's goals. Record the years, at most 2, in `[risk.loss]` as `extra_years`.
2. "What did you do in early 2020, and in 2022?" (and in 2008, for an investor active then). Check it against statements where there are any. Selling near a low says more than any stated tolerance. Record it as `past_falls`, and `sold_in_fall` as true if any owner sold because prices fell.
3. "Would you rather have a steadier path or a higher expected end value?"
4. "How often do you look at the portfolio, and what do you do when it is down?"
5. "Have you ever sold an investment because of its losses and regretted it?"

**Never ask for the loss limit.** Few people can say in dollars how large a loss they could live with, and a number made up on the spot should not choose the mix. Run `plan_tool.py capacity --extra-years N` and record `limit.amount`, `limit.set_by` and the years. With no `financial-plan` file, there is no limit to calculate: make the plan first. If an owner says unasked that a smaller loss would make them sell, propose less risk and keep their words.

**The questionnaire.** Ask each owner to answer the firm's 12 questions, alone and before seeing any mix. `ips_tool.py questionnaire --investments N --pdf` writes the form, with dollar amounts scaled to what they have invested. Record the answers, not a score, in `[[risk.questionnaires]]`: a number for question 1, then a letter for each. `score` works out the result, and `validate` and `render` do the same from the file.

| Score, 0 to 100 | Band |
|---|---|
| 39 or less | Below average |
| 40 to 60 | Average |
| 61 or more | Above average |

The questions, points, bands and the answers to raise are in `assets/risk-questionnaire-1.0.json`. A website that asks them must read that file, so that both give the same score. Each question gives up to 30 points and counts equally.

- **It is one input.** It measures willingness only. It never sets a mix, and a high score never raises the tolerance by itself.
- **Discuss what it raises.** `score` lists answers that disagree with each other or with the score. Those, and a band that is not the willingness recorded, need an outcome in `questionnaire_note` (V21). Compare the two owners as well.
- **It is not yet tested.** Two questions come from the Federal Reserve's Survey of Consumer Finances. The other ten are the firm's own. The bands rest on the two: households with $500,000 or more in financial assets averaged 50 in 2022, with a standard deviation of 19. Never call the questionnaire validated until its reliability has been measured, on about 100 completed forms, at 0.70 or more.
- **Treat small differences as chance.** Until it is measured, read a score as good to about 10 points either way, and a change of less than 15 points between two years as possibly chance. Both are estimates.
- **An owner may decline.** Then use questions 1 to 5.
- **Never edit a version in use.** A changed question, band or flag is a new file with a new version. Past answers are scored by the version the owner took.

Score willingness below average, average or above average from the answers taken together, citing them. Where stated tolerance and past behaviour disagree, behaviour weighs more.

### I.7 Conducting the interview

- Ask a few questions at a time, grouped as above; confirm each section's answers back to the owner before moving on.
- Explain why a question matters when the owner asks; a CFA charterholder owner may want the curriculum's term, and should get it.
- Where ability and willingness differ, explain the gap and that the IPS will be governed by the lower one (M.4); record what was agreed in `risk.gap_note`.
- Never suggest an answer. Where the owner is unsure, record "uncertain", propose a value with its reason, and mark it `proposed`.
