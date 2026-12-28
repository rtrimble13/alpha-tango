# Portfolio optimization: Section S (method selection)

Part of the `portfolio-optimization` skill ([SKILL.md](../SKILL.md)). How an IPS becomes a plan of `po` runs: which question, which method, which inputs, which constraints, and how to read the answer. Section P describes the commands; this section is the judgement.

## Contents

- [S.1 From the IPS to po](#s1-from-the-ips-to-po)
- [S.2 Which question](#s2-which-question)
- [S.3 Which objective](#s3-which-objective)
- [S.4 The risk aversion](#s4-the-risk-aversion)
- [S.5 Estimation](#s5-estimation)
- [S.6 The constraints file](#s6-the-constraints-file)
- [S.7 The plan's limits](#s7-the-plans-limits)
- [S.8 Implementation: tax-aware trades](#s8-implementation-tax-aware-trades)
- [S.9 The permitted derivations, D1 to D6](#s9-the-permitted-derivations-d1-to-d6)
- [S.10 Reading an answer](#s10-reading-an-answer)
- [S.11 An IPS written by investment-policy](#s11-an-ips-written-by-investment-policy)

### S.1 From the IPS to po

The IPS's objectives and constraints, as the CFA Program sets them out, and where each lands in `po`. Record each in the plan's `ips` in the owner's words; the right-hand columns are your translation, and each translation is stated in a run's rationale.

| IPS element (plan key) | What to establish | Where it lands in po |
|---|---|---|
| Return objective (`return_objective`) | Required return (what the goals need) and desired return; real or nominal; before or after tax | The expected-return source (S.5); `min_expected_return` (S.7); the frontier point (S.4) |
| Risk tolerance (`risk_tolerance`) | **Ability** (horizon, wealth against needs, liquidity, stability of income) and **willingness** (stated, and shown in past behaviour). Where they differ, the lower governs and the gap is said | The objective (S.3); the risk aversion δ (S.4); `max_volatility`, `max_cvar` and a `[cvar]` cap; concentration caps |
| Time horizon (`time_horizon`) | Length, and stages (accumulation, a known withdrawal, retirement) | The estimation window (`--months`); `--location-years`; whether a monthly tail measure (CVaR) answers the owner's worry |
| Liquidity (`liquidity`) | Known withdrawals and contributions, and an emergency reserve | `min_cash` and `max_cash`; a box on `cash`; `--raise ACCOUNT=AMOUNT`; `--no-sales` for a contribution; `--cash-weight` |
| Taxes (`taxes`) | Account types and rates, embedded gains, losses to harvest, the owner's tolerance for realizing gains | `--tax-aware` or `po rebalance`; λ (`--tax-per-dollar-moved`, S.8); `--long-term-window`; `--location-years`; `max_tax` |
| Legal and regulatory (`legal_regulatory`) | Plan rules, trust terms, employer restrictions | Box and group limits; `--hold` |
| Unique circumstances (`unique_circumstances`) | Exclusions (ESG, employer stock), legacy and low-basis holdings, preferences | `max_by_asset = { X = 0 }`; `--hold`; group limits; vehicles (`--vehicle`) |

**Ask, never infer**, every parameter `po` will not default (P.3). An IPS that says "moderate risk" sets no δ; it is a reason to run the frontier and ask the owner where on it they belong.

### S.2 Which question

| The owner asks | Task | Runs |
|---|---|---|
| "What should I hold?", "optimize", "a target" | 1 | `po frontier` for the trade-off, then `po optimize` with the chosen method; a second objective as a check where estimation error matters (S.10) |
| "Rebalance to my policy" | 2 | `po rebalance --to policy`, with a vehicle for each class that may need buying |
| "Move to this model", one model for the household | 2 | `po rebalance --to MODEL.bmk`: one solve across accounts, so sales fall where they cost least and assets can be located |
| "Make each account look like the model" | 2 | `po propose --target MODEL.bmk --tax-aware`: each account moves on its own |
| "Optimize and trade" | 1 then 2 | `po optimize` with `write_target`, then `po rebalance --to @run` or `po propose --target @run` |
| "Invest this deposit" or "raise cash for a withdrawal" | 2 | `po rebalance --no-sales`, or `--raise ACCOUNT=AMOUNT` |

Prefer `po rebalance` for a household of several accounts: one solve sees every account, sells where the tax is least (a sheltered account first), and can place what is taxed heavily in a sheltered account. Use `po propose` when each account has its own mandate that the model describes. A `.bmk` book answers Task 1 only.

### S.3 Which objective

Mean-variance optimizers maximize estimation error: small errors in expected returns move the weights far, toward the assets whose means were overestimated (Michaud, 1989; Chopra and Ziemba, 1993, found errors in means roughly ten times as costly as errors in variances). So the first question is how good the expected returns are.

| Situation the IPS and the inputs describe | Objective | Why | Needs |
|---|---|---|---|
| No credible expected returns; the aim is low risk | `minimum_variance` | Reads the covariance alone, the better-estimated input | — |
| No credible expected returns; the aim is diversification of risk | `risk_parity` (equal or stated `--risk-budgets`), `hrp`, or `maximum_diversification` | Risk budgeting (Maillard, Roncalli and Teiletche, 2010); HRP avoids inverting the covariance (López de Prado, 2016); the most diversified portfolio (Choueifaty and Coignard, 2008) | Risk parity and HRP take no constraints file (P.4) |
| The owner holds capital-market assumptions they stand behind, and accepts quadratic utility | `mean_variance`, `--expected supplied` | The curriculum's U = E(R) − ½ A σ², with δ = A | The file, cited in its rationale; δ (S.4) |
| The owner has views on some assets, and a market or benchmark portfolio is a fair prior | `--expected black_litterman` with `mean_variance` (or any objective, which reads its posterior covariance) | Blends views with the equilibrium implied by the prior's weights, so assets without views stay near it (Black and Litterman, 1992; He and Litterman, 1999; Idzorek, 2005 for confidences) | A views file with sources and dates; `--prior`; δ |
| Expected returns are wanted but uncertain, and the owner wants protection from that | `robust_mean_variance` with `--robust-confidence` | Maximizes the worst expected return in an ellipsoid around the means; its Omega is the historical mean's sampling error or the Black-Litterman posterior's | Historical or Black-Litterman expected returns; equilibrium and supplied are refused |
| Same, preferring an average of plausible answers | `resampled_mean_variance` with `--resamples` and `--resample-seed` | Averages the solves of simulated histories (Michaud), and reports each weight's spread | Expected returns; δ |
| The IPS's worry is the size of bad months, or returns are far from normal | `minimum_cvar`, or a `[cvar] max` under another objective | Expected shortfall, a coherent tail measure, solved exactly (Rockafellar and Uryasev, 2000) | `--scenarios`; enough of them that the tail holds several (S.10) |
| Long horizon, growth of wealth the aim, high ability and willingness to bear risk | `log_utility` | Maximizes mean log growth (Kelly). Full Kelly only: it is aggressive, and is a reference point more often than a target | `--scenarios` |
| A benchmark-relative mandate | Any solved objective with `[tracking_error] max` | An active-risk budget against the named `.bmk` | The benchmark `.bmk` (for a `.port`, the assigned one) |

**Historical means** over 60 months are noisy estimates of the future. Use them with `robust_mean_variance` or `resampled_mean_variance`, or as a labelled comparison, and never as the only basis of a target without saying so.

### S.4 The risk aversion

δ is a preference, not market data, and `po` takes no default. In order:

1. **The owner states it**, or the IPS does. Record where it came from.
2. **The IPS states a limit instead**: a volatility ceiling, a return requirement, a CVaR cap. Run `po frontier` under the same constraints and expected returns; the point the limit selects (the highest expected return within `max_volatility`, or the lowest risk with at least `min_expected_return`) is shown in T-11 with "Within IPS limits". Then plan a short ladder of `po optimize` runs at stated δ values (each its own run, with the same inputs) and choose the one whose target meets the limit, saying that the ladder chose it. The choice is a selection among `po`'s answers, never an interpolation.
3. **Neither**: show the owner the frontier and ask.

`po`'s mean-variance objective is E(R) − δ/2 · w′Σw with annualized inputs, so δ is the curriculum's A in the same units. For equilibrium returns, π = δ Σ w; there δ is the market's implied risk aversion, which is the owner's or a stated source's, never assumed.

### S.5 Estimation

| Choice | Default to state | When to choose otherwise |
|---|---|---|
| Covariance | `ledoit_wolf` (`po`'s default, stated): shrinkage toward a structured target, well conditioned when months are few against assets (Ledoit and Wolf, 2004) | `sample` only when months far exceed assets; `oas` as an alternative shrinkage; `ewma` with a stated λ when recent volatility should weigh more |
| Window | 60 months | Shorter only for a stated reason; fewer than 36 is warned of. A window that crosses a regime the owner thinks is gone is a reason to say so, not to cut it silently |
| Expected returns | None: `po` takes none | Supplied CMAs with a cited source and date; equilibrium from a named prior; Black-Litterman with views; historical with the caveat in S.3 |
| Riskless return on cash | None | The owner's rate, or one read from a named source on the date. Never assumed |
| Scenarios | None | `historical` (the months themselves: few, so a small tail); `block_bootstrap` or `monte_carlo` with a stated count and seed for a measurable tail |
| Confidence | 0.95 (`po`'s, stated) | The IPS's, if it states one |

Every estimate is recorded by `po` with its source, window, method and input hash; the report shows them in T-7.

### S.6 The constraints file

Write the IPS's limits that `po` can impose as a TOML constraints file (P.4), one table per limit, with a comment naming the IPS element. Typical translations:

| IPS says | Constraints file |
|---|---|
| No position over 10% | `[box] max = 0.10` |
| Never hold X; keep Y at 5% at least | `[box] max_by_asset = { X = 0 }`, `min_by_asset = { Y = 0.05 }` |
| Equities 50% to 70% | `[[group]] name = "equity"`, `asset_class = "us_equity"` (the `.port`'s class), `min = 0.50`, `max = 0.70` |
| Keep 5% in cash | `[box] min_by_asset = { cash = 0.05 }` |
| A model `.bmk` cannot hold cash | `[box] max_by_asset = { cash = 0 }` when the target will be written back |
| Limit trading | `[turnover] max = 0.20` (one-way, cash included) |
| Stay close to the benchmark | `[tracking_error] max = 0.03`, `benchmark = "index.bmk"` |
| Do not trade small drifts | `[no_trade_band] width = 0.02`, `targets = "model.bmk"` |
| A bad month should not lose more than 6% on average beyond the 5% tail | `[cvar] max = 0.06`, with `--scenarios` and `--confidence 0.95` |

Long-only and fully invested are `po`'s defaults when the file names neither. A constraint the IPS does not state is not added. Where `po` reports that most rows bind, the constraints, not the optimizer, set the target: say so (S.10).

### S.7 The plan's limits

What `po` cannot impose, and what the skill checks every answer against with D2 (S.9), goes in the plan's `limits`, each as a string:

| Limit | Checked against |
|---|---|
| `max_volatility` | The target's ex ante volatility, annualized |
| `min_expected_return` | The target's ex ante expected return, annualized (required return, on the same basis as the expected returns) |
| `max_cvar` | The target's monthly CVaR at the run's confidence (needs `--scenarios`) |
| `max_turnover` | The target's one-way turnover |
| `max_weight` | The largest target weight other than cash |
| `min_cash`, `max_cash` | The target's cash weight |
| `max_tax` | A proposal's estimated tax, in dollars (D4) |

Limits that `po` also imposes (a box, turnover) are worth stating here too: D2 then shows them met in the report, beside the ones `po` could not impose. A limit a run cannot measure is shown as "not measured", never as met.

### S.8 Implementation: tax-aware trades

| Choice | Guidance |
|---|---|
| λ, `--tax-per-dollar-moved` | The tax the owner will pay to move one dollar closer to the target: at 0.05, a lot is sold only where its tax is under 5 cents a dollar it moves. It is the owner's trade-off between tracking the target and paying tax now, with no default. Where the owner cannot name one, plan two or three runs (for example a low, a middle and a high value they agree to see) and show what each moves and costs |
| Pro rata or tax-aware | `--tax-aware` (and every `po rebalance`) whenever a taxable account would sell. Pro rata, under a named `--relief`, is a reference or the fallback when D3 withholds a solve |
| `--long-term-window` | 30 days by default: a gain lot that turns long-term within it is kept. Widen it when the owner's short-term rate is far above the long-term one and the drift can wait |
| `--location-years` | The years of tax drag to weigh, tied to the IPS's horizon; with `--relocate` a class inside its band may move between accounts for its drag. Needs a trailing year of distributions for every instrument a taxable account may trade |
| `--no-sales`, `--raise` | A contribution invested without selling; cash raised in an account for a known withdrawal |
| `--hold` | Legacy, low-basis or restricted holdings the IPS keeps as they are; and bonds and options, which a proposal cannot trade |
| `--vehicle CLASS=SYMBOL` | For `--to policy`: what each class is bought through, from the IPS's approved vehicles |
| `--min-trade`, `--min-position`, `--max-holdings` | Practical limits from the IPS or the owner: no trade too small to bother with, no position too small to keep, a cap on holdings |

Wash sales are excluded by `po` across every account, including sheltered ones, for the same instrument and for what the `.port` declares substantially identical. What it cannot detect is listed on every proposal and in the report.

### S.9 The permitted derivations, D1 to D6

The scripts' only arithmetic on `po`'s figures. Each is exact (`Decimal`, 34 digits, half-even). No other derivation is allowed.

| ID | Derivation | Used in |
|---|---|---|
| D1 | The target's weights summed, against the budget, within 1e-6 | T-19 |
| D2 | Each plan limit compared with the run's own figure (S.7), within `po`'s feasibility tolerance of 1e-7 for a weight or rate, and exactly for dollars. A comparison, never a new figure | T-10, T-11, T-16, T-19 |
| D3 | A tax-aware proposal against not trading, both priced by `po`'s own objective: λ × dollars off target after + tax + cost × dollars traded, against λ × dollars off target before. Where not trading is feasible (no `--raise`, no account already over `--max-holdings`, no `--location-years`), an excess over 1.00 fails, and the proposal is withheld (rule 6, P.9) | T-16, T-19 |
| D4 | A proposal's estimated tax, summed over its accounts from the replay | T-15, T-16 |
| D5 | The weights of a named group of classes, summed, before and after a proposal | `trade_orders.py choices` |
| D6 | An order against its fills and its rehearsal: the quantities filled, summed; their average price, weighted by quantity; the difference between two estimated taxes; and the shares to leave out of a purchase that the cash does not cover, rounded up | `trade_orders.py rehearse`, `compare` |

Formatting is not a derivation. Rates render as `po` renders them: a percentage to two places, or basis points to one place under 1%. Weights render as a percentage to two places. Money renders to two places.

### S.10 Reading an answer

Before writing commentary, read each answer for what it says about itself:

- **Binding constraints** (T-9). Where the box, groups and turnover cap all bind, the target is the constraints' answer; the objective chose little. Say which limits drove it.
- **Corners.** A target all in one or two assets from historical means is estimation error at work (S.3). Compare it with a robust or resampled run, or with minimum variance, and say how far they differ.
- **Turnover.** A target far from the book costs trades and tax; Task 2 prices them. A turnover cap that binds means the target is a step toward the unconstrained one, not the end.
- **The frontier** (T-11). A book below the frontier, at the same risk, is an ex ante shortfall from these estimates only. The frontier moves with its inputs.
- **The tail.** A CVaR over a tail of less than one scenario is the single worst month: `po` warns, and the figure says nothing of the tail beyond it. More scenarios, or a lower confidence, measure one.
- **Conditioning.** A degenerate covariance (`po` reports its rank and condition number) means more than one allocation reaches the optimum.
- **Spread.** A resampled weight whose spread is as large as the weight is not determined by the data.
- **Proposals.** Read the tax by holding period, the lots excluded and why (wash sales, the long-term window, bands), and the classes left outside their bands because λ said the tax was not worth it. D3 must pass (P.9).

### S.11 An IPS written by investment-policy

When the owner's IPS is an `ips.toml` kept by the `investment-policy` skill, the plan names the file its `ips_tool.py derive` writes, `optimization-ips.json` (`optimization-ips/1.x`, from an `ips/1.x` IPS), as `ips_file`, in place of `ips`. `check` then:

| From the IPS | Into the plan | Refused |
|---|---|---|
| Each element, from the IPS's own fields | `ips`, its source naming the IPS's version, status, effective date and SHA-256 | A plan that also states `ips` |
| Its limits (`max_volatility` and `max_cvar` from its `po` limits, `max_weight`, `max_turnover`, `min_cash` and `max_cash`), each with the IPS field it came from | `limits`; the plan adds what the IPS does not state, such as `max_tax` | A plan limit looser than the IPS's. A tighter one is kept and shown as the plan's |
| The owner's tax per dollar moved and long-term window | Every tax-aware run that does not state them | A run that states a different value, or a different risk aversion or minimum trade. The exception is a **comparison**, below |
| Positions held as they are | `--hold` on every `propose` and `rebalance` run | |
| The first approved vehicle for each class except cash | `--vehicle` on `rebalance --to policy`, when the run names none. `po` refuses one for cash: cash is what the trades leave, and a cash fund is bought by hand | |

**Comparison.** The IPS's tax per dollar moved is the owner's trade-off, and a plan never replaces it. To show what other values would give, add a run with `"comparison": true` and its own `tax-per-dollar-moved`. Everything else in it still comes from the IPS. The plan must also hold a run at the IPS's value, the report marks the comparison in T-4, and `trade_orders.py orders` accepts it only with the owner's written agreement.

**Scope.** By default (`"ips_scope": "book"`) the limits apply to a book of securities, a `.port` or a model `.bmk` of them. To choose the SAA itself on a `.bmk` of the class proxies, as `investment-policy` hands it over, set `"ips_scope": "saa"` and name the derived `constraints-saa.toml`: then only the IPS's portfolio-wide risk limits (`max_volatility`, `max_cvar`) apply, because on proxies each class is one holding and cash is a fund, so a single-security cap, turnover and the cash range would be misread.

What it filled is listed in the report under T-2, and each limit's source is in T-2's last column. The IPS's required return is shown but never set as `min_expected_return`, because it is geometric and `po`'s expected return is arithmetic; `investment-policy` compares the two (its D3). Exclusions and tactical ranges are in the derived `constraints-book.toml`, which the runs name as their `--constraints`. A draft IPS is warned in T-19: its limits are proposals until the owner approves it. `collect` hashes the file with the other inputs, and keeps the plan both as written (`plan-source.json`) and as read (`plan.json`).
