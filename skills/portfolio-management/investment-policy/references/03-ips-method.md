# Investment policy: Section M (IPS method)

Part of the `investment-policy` skill ([SKILL.md](../SKILL.md)). How each element of the IPS is set, the one figure the script computes, the conventions every limit is held to, and the rules `ips_tool.py validate` enforces. Section I gathers the facts; this section is the judgement.

## Contents

- [M.1 The IPS's parts](#m1-the-ipss-parts)
- [M.2 The return objective](#m2-the-return-objective)
- [M.3 D1: the required return](#m3-d1-the-required-return)
- [M.4 The risk objective](#m4-the-risk-objective)
- [M.5 Risk limits and their conventions](#m5-risk-limits-and-their-conventions)
- [M.6 Constraints and guidelines](#m6-constraints-and-guidelines)
- [M.7 The strategic asset allocation](#m7-the-strategic-asset-allocation)
- [M.8 Tactical ranges, corridors, benchmark and rebalancing](#m8-tactical-ranges-corridors-benchmark-and-rebalancing)
- [M.9 The rules V1 to V28](#m9-the-rules-v1-to-v28)
- [M.10 The derivations D1 to D15](#m10-the-derivations-d1-to-d15)
- [M.11 The firm's building blocks](#m11-the-firms-building-blocks)
- [M.12 Dividing a mix with the optimizer](#m12-dividing-a-mix-with-the-optimizer)

### M.1 The IPS's parts

The CFA Program's IPS, as `ips/1.3` holds it: scope and governance (`[document]`), the investor (`[investor]`, `[[goals]]`), the objectives (`[return_objective]`, `[risk]`), the constraints (`[constraints]`), the guidelines (`[guidelines]`), the strategic allocation (`[[saa]]`, `[allocation]`), the benchmark (`[benchmark]`), rebalancing (`[rebalancing]`), monitoring (`[monitoring]`), and the owner's preferences for the optimizer (`[implementation]`, optional). `[provenance]` records who decided each section, and when.

### M.2 The return objective

- **Required return**: what the needs require. Computed by D1 (M.3), never estimated. **Desired return**: what the owner would like; stated, not computed. The IPS states both and any gap.
- **Basis**, stated three ways and never left implicit: real or nominal; before or after tax; net or gross of fees. The required return is geometric (a compound growth rate).
- portable's returns are nominal and, by default, net of fees for performance. A required return meant to be set beside them is nominal and net of fees.
- A required return above what the SAA can be expected to earn (M.7) is a finding for the owner: the goals, the savings, the horizon or the risk change. Never lower the requirement to fit.

### M.3 D1: the required return

`ips_tool.py required-return` computes it in `Decimal` at 34 digits. The basis decides which steps apply; each input a step needs is required (no default of zero):

| Step | Applies when | Formula |
|---|---|---|
| Base rate, spending method | `method = "spending_rate"` | s = S / V: annual spending over portfolio value |
| Base rate, goals method | `method = "goals"` | the one rate r at which V + Σ PV(inflows) = Σ PV(goals), dated from `as_of` by Actual/365; real goals inflated to nominal at `inflation` when the requirement is nominal |
| Before tax | `after_tax = false` | r / (1 − t), at `tax_rate` |
| Nominal | `real = false`, spending method | (1 + r)(1 + inflation) − 1 |
| Gross of fees | `net_of_fees = false` | (1 + r)(1 + costs) − 1 |

The goals method solves by bisection on [−50%, 100%] to 1e-12 and refuses when no rate in that range funds the goals, or when the surplus changes sign more than once on a 301-point grid (more than one rate). Its result is rounded half-even to four places and copied into `required`; `validate` recomputes it (V9). The spending method is the curriculum's level-draw approximation; use the goals method for dated needs.

### M.4 The risk objective

- **Ability** (capacity) from the rubric in I.5; **willingness** from the answers in I.6.
- **The lower governs.** Where willingness exceeds ability, the IPS follows ability, and the owner is told why. Where ability exceeds willingness, the IPS follows willingness, and the gap is recorded for review: education may narrow it, but the IPS never assumes it will (V7).
- Overall tolerance is one of below average, average, above average, and is then **quantified** as limits (M.5). A word alone sets no limit.
- **The losses in dollars** (`[risk.loss]`): the loss limit, calculated from the plan (I.6); what the core goals can absorb with no extra work (I.5); and the SAA's worst past fall, from `financial-plan`'s `plan_tool.py fall` on the SAA's funds and weights. V22 compares them. The fall is history, not a forecast or a floor.
- **The most in stocks** (D13). `highest_stocks` is the largest share in stocks, in steps of 5 points, whose worst past fall is within the limit. If `sold_in_fall` is true, 5 points come off. `stock_classes` names the SAA's classes that are stocks.

| The mix is | Then |
|---|---|
| Within the limit and the most in stocks | Allowed. The owner may always choose less risk |
| Over either one | Refused, unless `[risk.loss.exception]` records the owner's written reason and the largest loss it covers. A final IPS also needs the date they signed, and the CCO's approval |
| Over what the core goals can absorb if all else goes to plan (`capacity_base`) | Refused. No exception allows it |
| Over `capacity_hardest` | Allowed once the owner has discussed it. `decision` records what they chose |

A file with schema `ips/1.1` or `ips/1.2` holds the loss the owner stated (`accepted`) in place of the limit, and is still checked against it.

**Stocks in total** (`[risk.total_stocks]`). Several classes of stocks can each be inside its corridor while their total is well past what the owner agreed to. `act_above` is the total at which `action` is taken, and `never_above`, if given, the most it is ever left at. The SAA must be inside it (V26), and `check` measures it from the weights in K-4. `po` cannot enforce it, because a group there names one class, and `constraints-book.toml` says so.

### M.5 Risk limits and their conventions

Every limit is one of these, stated with the fields shown, in the tool's own convention. Anything else is refused (V8), because a limit compared with a figure measured differently is a silently wrong comparison.

| Measure | View | Tool | Must state | Convention |
|---|---|---|---|---|
| `volatility` | ex ante | `po` | `annualized = true` | Annualized, from `po`'s covariance (Ledoit-Wolf over 60 months unless stated) |
| `volatility` | ex ante | `risky` | `annualized = true` | Annualized, `risky vol` |
| `volatility` | ex post | `pert` | `annualized = true`, `months = 36` | The three-year standard deviation of 36 monthly returns (PORT-GIPS-F01) |
| `cvar` | ex ante | `po` | `horizon = "1M"`, `confidence` | Monthly, at one confidence, over the run's scenarios; never annualized |
| `cvar`, `var` | ex ante | `risky` | `horizon` (`1D` or `1M`), `confidence`, `periods` | Historical, one period of the frequency over a window of `periods`; never scaled by time |
| `max_drawdown` | ex post | `pert` | `frequency` | Peak to trough from `pert risk` |
| `tracking_error` | ex ante | `po` | `annualized = true` | Against the policy benchmark, `po`'s `[tracking_error]` |
| `tracking_error` | ex post | `pert` | `annualized = true`, `months = 36` | `pert risk`'s 36 months against the assigned benchmark |

Each limit states exactly one of `value` (a fraction) or `amount` (dollars, only for `risky`'s VaR and CVaR on a `.port`, and for `pert`'s drawdown), and an `action` on breach. Ex-ante limits are tested on the SAA (T-12) and later on the book (Task 3); ex-post limits are monitored on the portfolio's own record.

**A drawdown limit in dollars** stays at the dollars agreed when the portfolio grows, and a percentage does not: a loss agreed as $270,000 of $960,000 is 28%, and 28% of $1,100,000 is $308,000. State the loss limit as an `amount`, and a second limit as a `value` if the owner wants whichever comes first. `check` turns `pert`'s fall into dollars with D14, which leaves out money added or taken out. After a partial recovery it reads a little high.

Choosing values: start from the willingness answers (a stated worst-year loss is close to a high-confidence one-year loss), translate to the measure, and show the owner what the SAA's own figure is before they settle it.

### M.6 Constraints and guidelines

- **Time horizon**: one stage or several, each dated; a multi-stage horizon may justify a glide path, which is a future IPS version, never a silent drift.
- **Liquidity**: a reserve in dollars and known dated flows. A reserve held as cash inside the portfolio belongs in the cash class's target.
- **Money set aside** (`set_aside`): an emergency fund, or money for a dated goal. Say for each whether it counts as cash in the mix.
  - `in_mix = true`: the cash class must be able to hold it (V27). The usual corridor is often too narrow for a bank account that pays the monthly bills. Widen it with the owner's agreement.
  - `in_mix = false`: `check` takes it off cash and off the total before it reads the weights (D15). `pt` and `po` still see it, so keep it in an account the `.port` leaves out, or read their weights with that in mind.
- **Taxes**: account types and location preferences (bonds and high-turnover holdings in tax-deferred accounts first, the highest expected return in tax-exempt ones). These guide `po rebalance --location-years`; the IPS stays portfolio-level (no per-account SAA).
- **What each account can buy**: a workplace plan offers its own list of funds and has its own trading rules. Record them in `constraints.taxes.accounts` as `vehicles` and `trading_rules`, with `traded_by = "client"` where the owner makes the changes. `derive` writes `rebalance-vehicles.txt` from the first fund of each class (P.5).
- **Unique circumstances**: exclusions become `max_by_asset = 0` for `po`; positions held as they are become `--hold`.
- **Guidelines**: permitted classes (every SAA class, V5), prohibited practices, the largest single security, sector caps, approved vehicles per class.
- **An approved vehicle is exempt from the single-security cap.** It is a diversified fund the IPS names to carry a class, so its weight is the class's, governed by the range and corridor, not a concentration in one issuer. `derive` gives each vehicle its own cap of 1 in `po`'s `max_by_asset`, and `check` leaves vehicles out when it finds the largest single security (D4). A fund that is not a named vehicle is a single security.

### M.7 The strategic asset allocation

Approaches, as the curriculum names them, and when each fits:

| Approach | Fits | How here |
|---|---|---|
| Owner-stated | An owner with a considered mix; a revision that keeps the mix | `method = "owner_stated"`; tested by T-12 |
| Mean-variance and its variants (Black-Litterman, robust, resampled) | Credible CMAs, or views on a market prior | Hand over to `portfolio-optimization` Task 1 at class level with `constraints-saa.toml`; cite its `po` run (V16) |
| Risk-based (minimum variance, risk parity, HRP) | No credible expected returns | As above |
| Goals-based | Distinct goals with different horizons and priorities | Sub-portfolios per goal combined into one SAA, stated by the owner; `method = "goals_based"` |
| Liability-relative | A defined liability stream | `method = "liability_relative"`; the liability's proxy is part of the rationale |

**Compare before choosing.** `[[allocation.candidates]]` holds each mix the owner is shown: its `weights` by class, its `po frontier` answer on a `.bmk` of that mix, and its `plan_tool.py fall` answer, each with its SHA-256. `compare` prints them side by side (T-21), the least risky first, and works before an SAA is chosen: put any mix in `[[saa]]` for the class names and proxies. Each mix is compared with the loss limit, the loss the core goals can absorb and the required return. If a less risky mix would also reach the required return, the owner may still choose more risk, and `choice_reason` says why (V23). Returns are shown as not tested when the run used average past returns, or when `[implementation]` does not state their basis.

Expected returns given to `po` are **arithmetic** annual means (mean-variance needs them; `compounding = "arithmetic"` in `[implementation]`). The required return is geometric. T-12 compares them through D3; the IPS states that it is an approximation.

**From fafnir's assumptions.** `expected` writes the file `po` reads: each class's 10-year `exp_return_arith` from `duk forecast cma`, less the plan's advisory fee, fund costs and tax drag, keyed by the class's proxy. The result is nominal, after tax and net of fees, the basis the required return needs. It refuses assumptions whose inflation, date or model is not the plan's, and a class with no return, whether fafnir has no code for it or leaves its return blank. `assumptions` fills those from the firm's building blocks (M.11).

When T-12 shows the SAA **falls short** of the required return or **breaches** a limit, put the trade-off to the owner: more risk (within ability), a lower requirement (goals, savings, horizon), or accept the shortfall knowingly. Record the decision in the rationale.

### M.8 Tactical ranges, corridors, benchmark and rebalancing

- **Tactical range** per class: the band within which the owner may tilt. A tilt is an effective-dated `pt allocation target set` inside it (P.2), never a change to the SAA. Narrow ranges suit an owner who does not intend to time markets.
- **Corridor** per class: the rebalancing band, absolute percentage points, written to `pt` as the class's band. It must sit inside the range (V4). Wider for a class with higher transaction costs, for one that is highly correlated with the rest, and in taxable accounts; narrower for a more volatile class and for an owner with lower risk tolerance. Relative or "5/25" corridors are converted to absolute here and the conversion stated.
- **Rebalancing method**: calendar, corridor, or a calendar review with corridor triggers (the usual proposal: quarterly review). Rebalance back to target, to the corridor's edge, or halfway: to the edge costs least, to target removes the drift; halfway is a common middle. Use contributions and withdrawals first, and rebalance tax-aware.
- **Policy benchmark**: the SAA's proxies at its weights, total return (V11), rebalanced as stated. Check the SAMURAI criteria: specified in advance, appropriate, measurable, unambiguous, reflective of current investment opinions, accountable, investable. A criterion not met is disclosed.

### M.9 The rules V1 to V28

`validate` refuses a file that breaks any of these, naming the rule and the element. The structure is checked first: every required key, every value's type, and **no unknown key** (a misspelt key would drop a limit without a word).

| Rule | What it requires |
|---|---|
| V1 | SAA classes are unique, and `cash` has a row |
| V2 | SAA targets sum to exactly 1 |
| V3 | Each target sits inside its tactical range |
| V4 | Each target ± corridor sits inside the range |
| V5 | Every SAA class is permitted; every vehicle names an SAA class |
| V6 | No proxy is an excluded security |
| V7 | `overall` is the lower of ability and willingness; a gap has a `gap_note` |
| V8 | Every limit is a measurement in M.5's table, with its fields, and one of value or amount |
| V9 | `required` equals D1's figure, rounded to four places |
| V10 | A yearly goal or flow has an end after its start; a one-time one has none |
| V11 | The benchmark is total return |
| V12 | The next review is after the effective date |
| V13 | Every section has its provenance; a final IPS is approved and holds only the owner's decisions |
| V14 | No compliance claim anywhere |
| V15 | Each evidence, CMA, candidate and plan file is present and has the SHA-256 recorded |
| V16 | An optimized SAA cites the `po` run that chose it |
| V17 | A single-security cap is above zero |
| V18 | No position is both held and excluded |
| V19 | Known withdrawals and contributions fall on or after the effective date |
| V20 | Supplied expected returns name their file |
| V21 | Questionnaire answers can be scored, by a version that exists, and were given in the year before `prepared_on`. What the score raises, and a band that is not the willingness recorded, are explained in `questionnaire_note` |
| V22 | The SAA's worst past fall (D5) is within `limit`, and its stocks within D13, or an exception covers it, signed by the owner and approved by someone other than the preparer. No exception goes above `capacity_base`. Each candidate agrees with `highest_stocks`. A fall larger than `capacity_hardest` has a `decision`. Before `ips/1.3`, `accepted` takes the place of `limit`. From `ips/1.2`, a final file must hold the losses, and either questionnaire answers or a `questionnaire_note` that the owner declined |
| V23 | Each candidate's weights sum to 1, use the SAA's classes and match its `po` run. Exactly one has the SAA's targets, and its worst fall is `risk.loss.worst_fall`. `choice_reason` is present when a less risky one also reaches the required return. A final file has at least three, from `ips/1.2` |
| V24 | From `ips/1.2`, a final file states `prepared_by`, `reviewed_by`, `reviewed_on` and `sop_version`, and `plan` (the plan file and its SHA-256) when the goals come from one. The review is not before the work, and a preparer reviews their own on a later day |
| V25 | When a plan is cited: the derivation's date, value, inflation and costs are the plan's. When the assumptions cited are fafnir's, the expected-returns file is exactly those less the plan's costs (D7), and both state the assumptions' date |
| V26 | `risk.total_stocks` names SAA classes, the same as `risk.loss.stock_classes`. The SAA is at or below `act_above`, and `never_above` is not less |
| V27 | Money set aside names a listed account. What counts in the mix fits in the cash class's target plus its corridor, and what does not leaves something to invest |
| V28 | Each fund an account lists is an approved vehicle of that class. V26 to V28 need `ips/1.3` |

### M.10 The derivations D1 to D15

The script's only arithmetic. Everything else is portable's figure, a comparison or formatting.

| ID | Derivation | Used in |
|---|---|---|
| D1 | The required return (M.3) | T-2, T-3, V9 |
| D2 | Each limit compared with the SAA's figure from the cited run, when the run measures it in the limit's convention; otherwise "not measured" | T-12 |
| D3 | A geometric return approximated as the arithmetic expected return less half the variance, from the same `po` run, and compared with the required return only when both are on the same basis. A run on average past returns, or one whose basis the IPS does not state, is "Not tested", and its return is not shown | T-12 |
| D4 | A security's weight in the book: the sum of `pt holdings` weights over the accounts that hold it, cash and approved vehicles left out, compared with the single-security cap | K-6 |
| D5 | The SAA's worst past fall in dollars: `worst_fall` times the value D1 starts from | T-4, V22 |
| D6 | Each candidate's compound return (D3) and worst past fall in dollars, from its own cited answers, compared with the required return and the losses. A run with supplied returns is checked against the weights stated for it | T-21, V23 |
| D7 | Each class's expected return for `po`: fafnir's 10-year arithmetic return less the plan's advisory fee, fund costs and tax drag | `expected`, V25 |
| D8 | The return of a class fafnir gives none: every return figure of the class the building blocks name, at each horizon, with that class in the column `borrowed_from` | `assumptions`, T-21 |
| D9 | A candidate mix's weights: the totals in stocks, bonds and cash, each divided in proportion to the optimizer's answer, or to the reference mix without one, in whole steps. The largest remainders round up, none past its limit, and a tie goes to the class listed first; then each class held for a purpose replaces the one it names | `mixes` |
| D10 | The forecast given to the optimizer: a class's 10-year arithmetic return in fafnir's file, in the series the building blocks name for it if they name one, less cash's | `optimize` |
| D11 | The covariance given to the optimizer: the 10-year volatilities of fafnir's assumptions, and the correlations of the same run. Cash is riskless. `--tau` is 1 over the months behind the correlations | `optimize --correlation` |
| D12 | The range of a compound return: (1 + D3) × e^(± 1.645 × volatility ÷ √10) − 1, from the same `po` run. It is where the yearly result over ten years would fall nine times in ten, by chance alone, if the estimate were exactly right | T-12, T-21 |
| D13 | The most in stocks: `highest_stocks`, less 5 points when an owner sold in a past fall, compared with the SAA's and each candidate's total in `stock_classes` | T-4, T-21, V22 |
| D14 | A drawdown in dollars: the fall ÷ (1 − the fall), times the market value today. It is what the money still held was worth at the high, less what it is worth now | K-7 |
| D15 | The weights without the money set aside outside the mix: that amount off cash and off the total. The corridor is then read by the script, not by `pt` | K-4, K-7 |

### M.11 The firm's building blocks

A firm that keeps more than one IPS keeps one list of the asset classes they may use, so that two clients with the same needs start from the same mix. The list is a TOML file, `building-blocks/1.0`, dated and approved like any policy; start from `assets/building-blocks-template.toml`. It holds no client data. `blocks` checks it and prints it.

Each class has a name (fafnir's class code where it has one), the fund it is measured by, its group (`stocks`, `bonds`, `cash` or `other`) and why it is on the list, and is one of two kinds:

- **a core class** has a weight in the firm's `reference` mix, may have limits on its part of its group (`min_share`, `max_share`), and may be in every mix;
- **a class held for a purpose** states the `purpose` and the core class it `replaces`, and may state a `max`. It is in a mix only when the owner has that purpose.

| Rule | What it requires |
|---|---|
| B1 | No class or fund appears twice |
| B2 | `step`, the smallest move in a weight, divides 1 evenly |
| B3 | The reference weights sum to exactly 1, with something in stocks, in bonds and in cash |
| B4 | A class has a reference weight or a purpose, never both. A class held for a purpose replaces a core class. The group `other` is only for a purpose |
| B5 | A class that `borrows` a return names another class, and says why in `borrows_why` |
| B6 | The reference mix is inside its own limits |
| B7 | A `final` file says who prepared, reviewed and approved it, and when |
| B8 | `[optimizer]` states the risk aversion, above 0, the confidence in the forecasts and the robust confidence, each between 0 and 1, and why |
| B9 | Either every class of stocks names its `forecast_series`, or none does |

The reference mix, the limits and the settings are the firm's own judgement. The skill asks for them, and takes none from an index.

**Borrowed returns.** fafnir may give a class no expected return. `assumptions` takes its CSV and writes another in which each listed class without one has the return of the class it `borrows` (D8). A class fafnir covers always keeps its own, so an estimate stops being borrowed on the first set of assumptions that has one. Keep both files, and cite the filled one as `[allocation.cma]`: `expected`, V25 and `financial-plan`'s `project --cma` all read it. The IPS names each borrowed return beside T-21 and in Appendix A. `assumptions` refuses a class with no return and nothing to borrow.

**Mixes.** `mixes` takes the total in stocks for each mix, the cash, any class held for a purpose (`--hold commodities=0.05`) and the optimizer's answers (`--optimized`, M.12), and writes each mix's weights (D9) into one script, `measure.sh`. It refuses a list more than a year old, a total that is not a multiple of the step, and a purpose class over its maximum or larger than what it replaces. `measure.sh` gets the funds' prices from fafnir, builds a `.bmk` for each mix, runs `po frontier` and `plan_tool.py fall`, and writes `candidates.toml` to paste into the IPS. Pass `EXPECTED`, the file `expected` wrote; without it `po` uses past averages only to find the volatility, and the returns are not to be tested. To write `expected.csv` before the mixes exist, give every class in them an `[[saa]]` row, at the middle mix's weights.

### M.12 Dividing a mix with the optimizer

The owner chooses the total in stocks. `po` divides the stocks and the bonds, by Black-Litterman returns and a robust objective. `portfolio-optimization` S.3 compares the methods; this one is used because plain mean-variance moves a long way on a small change in one forecast.

1. **`optimize`** reads fafnir's assumptions, or the filled copy, and writes `views.toml`, a limits file for each mix and `optimize.sh`. Each class's own forecast becomes an absolute view, in excess of cash (D10), at the building blocks' `view_confidence`. A class with no return, or a borrowed one, gets no view, and Black-Litterman infers its return from the others and the reference mix. It refuses files with no return for cash, more than one date, model or run, two different returns for a class, a class without the series it names, or a set used after its last day, the end of the fourth month after its own.
2. **`optimize.sh`** builds `reference.bmk`, the reference mix, and runs `po optimize --objective robust_mean_variance --expected black_litterman --prior book` once for each mix. Without `--correlation`, the covariance is the sample estimate over every month from `--start`, so give the first month-end from which every fund has a price: with few classes and many months, shrinkage would mostly raise the volatility of bonds and cash.
3. **`mixes --optimized`** checks that each answer is the run `optimize` wrote (its date, method, settings, reference mix, and the SHA-256 of its forecasts and limits), rounds it (D9) and prints the volatility `po` used. Without `--optimized`, the mix is divided as the reference mix is, and the output says that no forecast was used.

**Limits in whole steps.** The limits file gives each class the firm's limit rounded inward to a whole step, so rounding cannot break one.

**Read the answer** as `portfolio-optimization` S.10 says. Name each weight that sits on a limit: there the firm's judgement decided, not the forecast. Repeat each mix with each forecast cut by half a point, and look again at any weight that moves by more than one step.

**One basis for all stocks.** The optimizer sets one class's forecast against another's, so a term that only one of them has would move money between them for no reason. fafnir's main US figure includes a term for how expensive the market is, and its foreign figures have none. The template therefore names a `forecast_series` for each class of stocks: `ac_cma_building_block_exval` for the US, which is the same forecast without that term, and `ac_cma_payout_growth` for the others. fafnir serves the first only when asked by name, so save it as a second file and give both to `--cma`:

```bash
duk forecast cma --model us_cma_v1 --date MONTH-END --horizon 10y --csv > fafnir.csv
duk forecast cma --model us_cma_v1:building_block_exval --class us_equity \
    --date MONTH-END --horizon 10y --csv > us-exval.csv
```

`expected` still reads the first file alone, so the return the owner sees for a mix keeps the valuation term.

**Municipal bonds.** `expected` takes the plan's tax off every class alike. A municipal bond's interest is free of federal income tax, so its return is understated, and the IPS says so beside T-21.

**The volatility forecast.** An arithmetic return holds about half the forecaster's own variance, so a forecast return beside a lower past volatility makes the most volatile class look too good. With portable 0.37.0 or later, save the correlations of the same run as JSON and pass them as `--correlation`:

```bash
duk forecast covariance --model us_cma_v1 --date MONTH-END --correlation --json > correlation.json
```

`optimize` then writes `covariance.toml` (D11), and `po` reads no past prices. `mixes` carries the file along, so `measure.sh` finds each mix's volatility from it too, and with it the compound return (D3). The worst fall is still history. It refuses correlations from another date or run than the returns, and a class with no volatility or correlation. Without the option, compare the volatilities `mixes` prints with fafnir's.

**What it does not do.** `po frontier` and `risky` on the approved SAA (P.4) still measure volatility from past prices. When forecasts all rise together, Black-Litterman moves the most volatile classes furthest, since it reads the rise as one common cause.

In the IPS, set `[allocation] method = "black_litterman"` and cite the chosen mix's `po` run as evidence (V16).
