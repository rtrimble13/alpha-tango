# Market risk: Section K (the method)

Part of the `market-risk` skill ([SKILL.md](../SKILL.md)). How each figure of the risk report is asked for, what it assumes, and what portable refuses. `scripts/risk_report.py` implements every rule here. The commands are portable's `risky` (portable ADR 0067, 0069, 0070, 0073 and 0075).

Section numbers (K.1 to K.9) are stable.

## Contents

- [K.1 The commands](#k1-the-commands)
- [K.2 The price history](#k2-the-price-history)
- [K.3 What the owner states](#k3-what-the-owner-states)
- [K.4 Volatility and correlation](#k4-volatility-and-correlation)
- [K.5 Value at risk, backtest, drawdown and tails](#k5-value-at-risk-backtest-drawdown-and-tails)
- [K.6 Stress tests](#k6-stress-tests)
- [K.7 Factors, bonds and options](#k7-factors-bonds-and-options)
- [K.8 What portable refuses, and what the script does next](#k8-what-portable-refuses-and-what-the-script-does-next)
- [K.9 The derivations](#k9-the-derivations)

### K.1 The commands

`collect` runs each once, as of the report date, with `--format json` and, where the command draws, `--charts-dir`.

| Command | Gives | Asked with | Schema |
|---|---|---|---|
| `risky exposure` | Exposure by asset class, sector, industry and country; the largest holdings; concentration | Each option's delta; `--look-through` when given | `risky-exposure-1.2` |
| `risky vol` | Annual volatility, each holding's part of it, correlations | `--covariance sample` over 60 months; stand-ins (K.4) | `risky-vol-1.1` |
| `risky var` | Value at risk and expected shortfall | The history; 95% and 99%; 500 sessions; the riskless rate | `risky-var-1.2` |
| `risky backtest` | Whether losses passed value at risk as often as they should | 250 sessions at 95% | `risky-backtest-1.2` |
| `risky drawdown` | The falls today's weights would have had | The whole history the holdings share | `risky-drawdown-1.1` |
| `risky tail` | How often two holdings share a worst session | The worst 5% of 500 sessions | `risky-tail-1.1` |
| `risky stress` | The change in value under each scenario | K.6 | `risky-stress-1.2` |
| `risky factors`, `risky factor-risk` | Exposure to fafnir's factor model, and the split of risk into factors and each company's own | `-S fafnir`; the production model unless `--model` names another | `risky-factors-1.1`, `risky-factor-risk-1.1` |
| `risky duration` | Yield, duration, convexity, DV01, key rates and curve moves | Only when a bond is held; `--curve` | `risky-duration-1.1` |
| `risky greeks` | Delta, gamma, vega, theta, rho; largest gain and loss | Only when an option is held; run first, because its deltas are used by exposure and the factor commands | `risky-greeks-1.1` |

`build` refuses a schema with another major version, or an older minor one. A newer minor version is accepted with a warning.

### K.2 The price history

`risky` reads past prices from a `.bmk` index file. `prepare` keeps one for this purpose, named "Risk report history":

- It holds every stock and fund held, each stand-in and each stock under an option, from 2007-09-28 or the security's first price, so that the 2008 scenario can be replayed.
- It is read from fafnir through `duk` (`bmk --source fafnir`), and brought up to the report date on each run. Keep the file: the next report only adds to it.
- Its weights mean nothing. It is a list of securities with their prices, splits and dividends, and is never a benchmark.
- `prepare` changes no index of any other name. An owner who keeps their own `.bmk` with every holding in it can pass it to `collect` directly.

The file holds a vendor's prices. Keep it on the owner's machine, and never commit or publish it.

### K.3 What the owner states

`prepare` lists what applies to the portfolio. Each answer is shown in T-21.

| Statement | When | Notes |
|---|---|---|
| `--riskless-rate` | Always | What cash earns. `prepare` prints the 3-month Treasury yield; name the source with `--riskless-source` |
| `--stock-class` | Always, for the stated scenario | Each asset class that is stocks. Without one, that scenario is left out |
| `--stand-in SYMBOL=OTHER` | A bond held directly, or a holding fafnir has no prices for | The holding takes the other's past returns in `vol`, `var`, `backtest`, `drawdown` and `tail`. Name a fund of similar maturity and credit. A holding and its stand-in then move as one, so a fund held beside a bond that takes its returns shows a correlation of 1 |
| `--stress-stand-in SYMBOL=OTHER` | A holding listed after a replay's window | The same, in the replays alone |
| `--credit NAME` or `--credit none` | A bond is held | The classes or symbols whose bonds pay a credit spread; `none` when every bond is a government's |
| `--dividend-yield U=Y` | An option on a stock is held | The stock's annual dividend yield. 0 is an answer; silence is not |
| `--implied-vol`, `--delta` | Rarely | In place of the volatility the option's price implies, or of `risky greeks`' own delta |
| `--look-through FILE` | The owner has a fund's published holdings | A dated, sourced TOML file (portable `docs/look-through.md`) |

**Asking about a stand-in.** Say what the holding is (issuer, maturity, coupon), name one to three funds that resemble it, and say how each differs. The choice is the owner's.

### K.4 Volatility and correlation

- **Volatility** is one standard deviation of a year's return of today's holdings, from their monthly total returns over the last 60 months. It is ex ante. It is not the three-year standard deviation of the performance report, which measures what was held each month.
- **The covariance is the sample's own** (`--covariance sample`), so each volatility and correlation shown is what the holding's returns gave. `risky`'s default, Ledoit and Wolf's shrinkage, is made for an optimizer: it draws every variance toward their average. In a portfolio of stocks and bonds that leaves the total nearly the same, and shows a bond fund as nearly twice as volatile as it was.
- **An IPS volatility limit keeps the default.** `investment-policy` measures and states it by `risky vol` with no option, so T-2 asks the same (`ips-volatility/vol`). The two figures are close, and T-2 says why they differ.
- **With fewer months than holdings** a sample covariance is refused. The script then asks for the default, and section 3 says that calm holdings are overstated.
- **Share of risk** is how much of that volatility each holding accounts for, in this portfolio. Shares sum to 100%. A share below its weight means the holding moves less than the rest, or against it. **A negative share** means the holding offsets the others.
- **Correlation** runs from −1 to +1 over the same months.

### K.5 Value at risk, backtest, drawdown and tails

- **Value at risk** at 95% over one session is the loss that today's holdings, revalued under each of the last 500 sessions' returns, would have passed on 5% of them. It is historical: no distribution is assumed. **Expected shortfall** is the average of the losses past it.
- **The horizon is one session, and nothing is scaled.** Multiplying by the square root of time assumes that returns are independent and alike, which they are not in the periods that matter.
- **The window decides the figure.** Five hundred sessions without a crisis give a small one. That is why stress tests stand beside it.
- **The backtest** asks, over the last 250 sessions, how often the loss passed the value at risk set the evening before, for the portfolio held that evening. Kupiec's test asks if the count is right, Christoffersen's if the breaches came in clusters, and the joint test both. A p-value below 0.05 rejects. Too few breaches is a rejection too: the measure is then too cautious. The backtest runs at 95% only: 250 sessions expect 2.5 breaches at 99%, too few to test.
- **Drawdown** compounds today's weights through every session the holdings share. It is hypothetical, and is not the portfolio's own.
- **Tail dependence** counts how many of one holding's worst sessions were also among the other's worst. Above what their correlation implies, the two fall together more than their correlation shows. At 25 sessions, one more or fewer moves it by 4 points.

### K.6 Stress tests

| Scenario | What moves | Days |
|---|---|---|
| `financial-crisis-2008` | Each stock's and fund's own return; Treasury yields, the credit spread and implied volatility as recorded | 2007-10-09 to 2009-03-09 |
| `covid-2020` | The same | 2020-02-19 to 2020-03-23 |
| `rate-shock-2022` | The same | 2022-01-03 to 2022-10-24 |
| `stocks-down-20` | Each class named with `--stock-class` falls 20% (`--stocks-down`); nothing else moves | Stated |

- The three windows are portable's, stored as data. `--scenario` replaces them; `--scenarios FILE` adds the owner's own, and every scenario in the file is run.
- **Bonds are revalued, not replayed:** each cash flow is discounted at the bond's own yield plus the shock at its date. **Options are revalued** on a tree at their own implied volatility plus its shock.
- **A fund gets its own past return** in a replay, and the return its class is stated to have in a stated scenario. It never responds to a yield shock. A stated scenario that moves rates must therefore state what the bond funds return (rule 6); `build` warns when one does not.
- **A replay moves today's holdings.** A company that has changed since is replayed as it was.
- Scenarios have no probability. Never rank them by likelihood.

### K.7 Factors, bonds and options

- **Coverage first.** fafnir's model covers US stocks held directly. Funds, foreign stocks it does not follow, bonds and cash are not covered, and are not counted as zero. Look-through adds what the owner states of a fund.
- **A style exposure** is in standard deviations from the average company of the model's market. Zero is the average.
- **The model's volatility is another estimate** than section 3's: from factor returns, of the covered stocks alone. The two need not agree.
- **The factor model is a statistical estimate.** Its date and version are in section 7. `build` warns when its date is not the report's.
- **Duration** covers bonds held directly. A callable bond is measured to its worst date. **DV01** is the loss for a rise of one basis point. The curve is the Treasury par curve `prepare` read from `duk yc`; without `--curve` there are no key rates, spreads or curve moves.
- **Greeks** use the option's own price for its implied volatility, the riskless rate and the dividend yield stated. **Unlimited** as the largest loss is exact for a call sold without the shares in the same position: portable reads each position alone, so shares held in another position do not cover it. Say so in the commentary when it applies.

### K.8 What portable refuses, and what the script does next

| Refusal | Why | What the script does |
|---|---|---|
| `vol`, `var`, `drawdown`, `tail` with an option held (`PT-E-RISKY-UNSUPPORTED-INSTRUMENT`) | An option's returns are not proportional to its past prices | Nothing. T-22 says not measured |
| `vol` when a holding has fewer months than the window | A covariance needs the same months of each | Asks again over the months all share (`--ragged common`), at least 24. T-22 says so |
| `vol` with more holdings than months | A sample covariance needs a month for each holding | Asks again with `risky`'s default estimate (K.4). T-22 and section 3 say so |
| `backtest` when the portfolio could not be valued 250 sessions back | It tests the portfolio held on each day | Asks again over 100 sessions. T-22 says so |
| One scenario that does not say what happens to a holding (`PT-E-RISKY-UNSHOCKED`) | A holding is never held at zero without saying so | Asks each scenario alone, then runs together the ones that answer. The rest are named in section 6 and T-22 |
| A bond with no stand-in | It has no price history | Nothing. Ask the owner, and run again |
| `factors`, `factor-risk` with nothing covered, or no model for the date | There is nothing to report | Nothing. Section 7 says so |

### K.9 The derivations

The script computes two things. Both are sums or comparisons of `risky`'s own figures.

| | Derivation | Where |
|---|---|---|
| **D1** | Each holding's weight and share of risk, summed over the asset class recorded for it in the portfolio. A holding split between classes is split by the same weights. One with no class is "Not recorded" | T-7 |
| **D2** | Each limit of the IPS that `risky` measures, set beside `risky`'s figure at the limit's own horizon, confidence and window: within, or breaches. A limit in other terms than the report's gets its own run | T-2 |

D2 compares only like with like. A limit on realized figures names the performance report, and one the optimizer measures names `investment-policy`'s check.
