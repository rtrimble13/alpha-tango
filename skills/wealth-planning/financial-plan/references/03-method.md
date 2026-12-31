# Financial plan: Section M (method)

Part of the `financial-plan` skill ([SKILL.md](../SKILL.md)). What `plan_tool.py` computes and how. Amounts are in today's dollars, and rates exclude inflation, except where a key says nominal.

## Contents

- [M.1 Three market figures](#m1-three-market-figures)
- [M.2 The planning return](#m2-the-planning-return)
- [M.3 The projection](#m3-the-projection)
- [M.4 Results, required return and agreement with the balance sheet](#m4-results-required-return-and-agreement-with-the-balance-sheet)
- [M.5 The scenarios and the poor start](#m5-the-scenarios-and-the-poor-start)
- [M.6 Protection](#m6-protection)
- [M.7 The hand-over](#m7-the-hand-over)
- [M.8 The reserve](#m8-the-reserve)
- [M.9 The rules](#m9-the-rules)
- [M.10 Limits of the method](#m10-limits-of-the-method)
- [M.11 Capacity for loss](#m11-capacity-for-loss)
- [M.12 The plan with the IPS's mix](#m12-the-plan-with-the-ipss-mix)

### M.1 Three market figures

| Figure | Source | Used for |
|---|---|---|
| Discount rate | A TIPS yield, as set in the economic balance sheet | Agreement with the balance sheet; the starting point for the cautious return |
| Planning return | fafnir's capital market assumptions, in the version the owner approved | Telling Conditional from Not funded; the poor start |
| The worst fall | fafnir's price history | The size of the fall in the poor start |

**The cautious return** is the discount rate less `advisory_fee` and `fund_costs`. A client can lock in a TIPS yield, but still pays the firm and the funds. Every projection except the poor start uses it, and so does the test for Secure. State both costs in every plan, even as 0. Tax on investment income in taxable accounts is not taken off.

The scenarios in the balance sheet change the household's own future. They never ask what markets do.

### M.2 The planning return

`[rates.planning]` records fafnir's answer: `model` with its version, `run_id`, `origin` (the month-end of the firm's set in use, whose last day is the end of the fourth month after it), `horizon` (10y), `inflation_assumption`, and for each asset class its weight in the client's mix its `exp_return_geo` and its `volatility`.

- Nominal = the sum of weight × `exp_return_geo`.
- Net = nominal − `advisory_fee` − `fund_costs` − `tax_drag`.
- Planning return = (1 + net) ÷ (1 + `inflation_assumption`) − 1.

Use the compound figure, `exp_return_geo`, not the arithmetic one. The weighted average of compound returns is slightly low, because it leaves out the benefit of diversification. The estimate covers 10 years and the plan runs longer. The plan says both.

**The range.** An estimate is never shown alone. The report gives where the yearly result over ten years would fall nine times in ten, by chance alone, if the estimate were exactly right:

(1 + planning return) × e^(± 1.645 × volatility ÷ √10) − 1

The mix's volatility is taken as the sum of weight × `volatility`. That is what it would be if every class fell at once, so the range is a little too wide, and never too narrow for that reason. The IPS gives the narrower one, from portable's volatility for the mix. Without `volatility` the report says that no range is given.

### M.3 The projection

`project` runs month by month from the as-of date to the end of the horizon. For each month:

1. Balances grow by the month's rate, (1 + annual)^(1/12) − 1.
2. Money in: pay after tax, then benefits. Money out: living costs, the goals at that level, and debt payments.
3. Retirement saving goes into the restricted account that each row names, but no more than what is left that month. The account that opens first is filled first.
4. A shortfall is taken from usable money first, then from restricted money that has opened.
5. If usable money and open restricted money together are below zero, the month is **short**.

Schedules follow the timing `beans economic` uses: the first payment falls one month after a row starts, and growth compounds monthly. A dated goal is paid in its month. Debt payments are fixed in dollars, so in today's dollars they shrink by `inflation`.

A level is **paid for** when no month is short and the ending balance is not negative. Levels are: the needs; the needs and the wants in the balance sheet; then each other goal, in the client's order.

### M.4 Results, required return and agreement with the balance sheet

| Result | Test |
|---|---|
| **Secure** | Paid for at the cautious return in the base case and in every scenario that applies, and paid for after a poor start. Every scenario must have been run |
| **Conditional** | Paid for in the base case, at the cautious return or the planning return, but not Secure |
| **Not funded** | Not paid for in the base case at either |

A goal takes the result of the level that first includes it. Loans are needs, and take the first level's.

The client's documents split Conditional in two: **passes every test so far**, when nothing failed and a test could not be run, and **fails a test**. The result itself is still Conditional.

**Required return:** the one rate at which the starting money and every flow net to zero. It ignores when restricted money opens, so a level can have a low required return and still be short in one month. If no rate between −10% and 25% does it, or more than one does, the script says so.

**Agreement.** `reconcile` discounts the ending balance of the second level, at the discount rate, and compares it with economic net worth less the assets that are kept. It must be within 1% of total economic liabilities. A small difference comes from debts whose interest differs from the discount rate. Look first for a row counted twice, a date that differs, or debt payments left in spending.

**Costs the balance sheet leaves out**, such as tax on investment income, or health insurance between work and Medicare. Its notes list them. Each goes in one of three places:

| Where | Effect |
|---|---|
| `[[spending]]`, or a need in `[[goals]]`, with `in_ebs = false` | Counted in every result, in `capacity` and in the hand-over. `reconcile` leaves it out, because the balance sheet does, and names it in `not_compared` |
| `[[left_out]]`, with the reason | Counted nowhere. The plan lists it for the client, and `capacity` and `handover` repeat it |
| `document.nothing_left_out` | There is none. Say how this was checked |

Count a cost whenever it has an amount. A cost that is only listed makes the required return too low and the loss limit too high.

### M.5 The scenarios and the poor start

| Key | Scenario | Change |
|---|---|---|
| `income_cut` | Lower income | Pay is lower by this share, throughout |
| `earlier_years` | Early stop | Pay stops this many years sooner than the level assumes |
| `spending_rise` | Higher spending | Living costs are higher by this share |
| `benefit_cut` | Lower benefits | Social Security is lower by this share |
| `longer_years` | Longer life | The horizon is longer |
| `poor_start_fall` | Poor start | Every balance falls by this share in the first month without pay, or now if pay has stopped. The planning return applies before and after |

The SOP sets the sizes. `fall` sizes the poor start: it combines month-end adjusted prices of one fund for each class at the client's weights, rebalanced monthly, and finds the largest drop from a high. Use the larger of that and 30%. The history must reach October 2007, so that it includes the fall of 2007 to 2009.

A scenario that cannot apply, such as lower income when nobody works, goes in `[scenarios.not_applicable]` with the reason.

### M.6 Protection

For each earner and each event, the script removes that person's pay and finds the cash which, held today, leaves no month short at the cautious return. It does this for the needs, and for the needs and the wants in the balance sheet.

- **Death:** living costs fall to `spending_share`, and `survivor_benefits` replaces the household's Social Security.
- **Disability:** pay ends and Social Security stays as it is. Living costs stay too, or fall to `disability_spending_share`.
- **Both:** `health_cover` is added each month until `health_cover_end`, when the family's cover comes from this person's job. Saving that names this `person` ends.

A goal to stop work sooner is left out, because the household would choose again. The answer can exceed the lifetime shortfall, because restricted money may not open in time. It is found to the nearest 100. The gap is the need less existing cover; without the policy there is no gap to report, only the need.

### M.7 The hand-over

`handover --level N` writes what `ips.toml` needs for the goals method, on a real, after-tax, net-of-fees basis: `[[goals]]` with priorities, and the derivation's value, date, inflation and flows. The inflation is the planning return's when there is one, so that the required and expected returns share it; otherwise it is `inflation`. Its header holds the `document.plan` entry to paste. Monthly rows become yearly amounts at the average date of their payments. Debt payments are needs, one for each year. The value is all investments, without assets that are kept.

Paste it into `ips.toml`, then run the `investment-policy` skill's `required-return`. Its answer must be within 0.1 point of the plan's required return for that level.

### M.8 The reserve

The standard is a number of months of living costs and debt payments: 3 with two steady incomes, 6 with one income or uneven pay, 12 once investments pay the living costs. `held` is cash set aside, already inside the balances.

### M.9 The rules

| Rule | Refuses |
|---|---|
| V1 | A missing, unknown or wrongly typed field |
| V2 | A named date that is not in `[dates]`; pay without a `stop` date |
| V3 | A goal with two forms, a date outside the plan, no order where one is needed, or a repeated name |
| V4 | Restricted money without an opening date; saving into an account that is not restricted, or by a person without pay |
| V5 | A discount rate that looks nominal; class weights that do not sum to 1; a set of assumptions past its last day; a volatility for only some classes; a planning return without `tax_drag` |
| V6 | A standard scenario with neither a size nor a reason; a fall below 30% |
| V7 | An earner without a `[[loss]]` row; an end to health cover that has no amount |
| V8 | A subject missing from a final plan |
| V9 | A recommendation with no alternative |
| V10 | A recommendation that benefits the firm without its conflict stated |
| V11 | A decision without a date; from `plan/1.1`, a changed recommendation without `as_decided` |
| V12 | A probability of success, anywhere in the text |
| V13 | A final plan that is unreviewed, reviewed by its preparer on the same day, or more than 90 days after its as-of date |
| V14 | A need that is not Secure with fewer than two ways to close the gap. A need whose only fault is a scenario that was not run has no gap to close, and page 1 says which test is missing |
| V15 | A final `plan/1.1` that does not say what the balance sheet leaves out (M.4); a statement that nothing is left out beside a row that is |

### M.10 Limits of the method

- One rate applies to all money. The order of returns is tested only by the poor start.
- Tax on retirement withdrawals is the single amount in the balance sheet, not a yearly calculation.
- Early-withdrawal exceptions are ignored, which is cautious.

### M.11 Capacity for loss

`capacity` finds how much the household could lose today, for good, and still pay for its core goals. The answer is in dollars, for the IPS to set the client's loss limit and compare it with the worst past fall of the mix.

- **Core goals:** the second level, needs and the wants in the balance sheet. `--level` chooses another. A goal added later, such as stopping sooner, can be given up after a loss, so it is not protected.
- **Growth:** the cautious return (M.1). The loss is not recovered. This is stricter than history, where falls have recovered in time.
- **Cases:** the base case and every scenario except the poor start, which is a fall itself. Usable and restricted money lose the same share. Each answer is rounded down to the thousand.

| Figure | Meaning |
|---|---|
| `base` | The largest loss if everything else goes to plan. A mix that has fallen further than this could cost the client a core goal by itself |
| `hardest` | The largest loss if the hardest scenario also happens. Between the two, the fall is affordable only if nothing else goes wrong |

`counted_beside_ebs` and `left_out` name the costs from M.4, so that whoever sets the limit sees what it does not include.

`paid` is false when the goals fail before any loss. The answer is then zero, and the plan comes first.

**The loss limit.** `--extra-years N` adds `limit`: the least capacity over the base case and the scenarios when everyone's work ends N years later. N is the client's own answer, from 0 to 2, the most the firm counts on. Dates that follow `stop` move with it, and dates written out do not. `set_by` names the case that sets it.

| Field | Meaning |
|---|---|
| `limit.amount` | The client's loss limit. Zero, with `paid` false, means that a scenario fails even with the extra years, and the plan comes first |
| `limit.forced_stop` | Early stop, with no extra years, because a person who cannot work cannot work longer. It never sets the limit. When it is not `paid`, no mix can fix it: insurance or a change of goals can |

**What a fall means for them.** `--fall 0.27`, repeated for each mix, adds `falls`: the first year, in the plan's month, in which they could stop work and still pay for the core goals after losing that share for good. It is given for the base case and each scenario but the forced stop. Null means at no date up to 15 years after the planned stop.

### M.12 The plan with the IPS's mix

`project --ips ips.toml --cma cma.csv` tests the plan again with the strategic asset allocation. It takes the weights and worst fall from the IPS, and each class's `exp_return_geo` from the CSV of `duk forecast cma --date MONTH-END --horizon 10y --csv`. The plan file is not changed. The poor start uses the larger of 30% and the IPS's worst fall.

The answer adds `mix`, with every figure used and the SHA-256 of both files, and `compared`, the result of each goal level before and after. A level is `worse` when its result falls, such as from Secure to Conditional.

It refuses when the IPS cites another plan file, when the as-of dates or inflation differ, when a class has no return, or when the assumptions are too old for the plan (V5). Without approved assumptions there is nothing to test.
