# ADR 0010: A `risk-management` domain, and a `market-risk` skill that presents portable's risk figures

- Status: Proposed. Merging the pull request that adds it accepts it
- Date: 2026-12-30
- Related: [ADR 0005](0005-portfolio-management-domain.md) (skills present portable's figures and compute none); [ADR 0002](0002-factor-analysis-domain.md) and [ADR 0004](0004-risk-and-forecasting-domain.md) (which reserved this domain); [ADR 0007](0007-investment-policy-skill.md) (the IPS whose risk limits are read); [roadmap.md](../roadmap.md#proposal-risk-management); in rtrimble13/portable: ADR 0067, 0069, 0070, 0073 (`risky`) and 0075 (its charts and stand-ins)

## Context

The owner asked for a "portfolio risk report" beside the performance and attribution reports: the same standard layout, with charts, from one request. portable's `risky` already computes nearly every figure such a report needs, from the holdings in a `.port` file. The roadmap held a `market-risk` candidate in a `risk-management` domain that did not exist.

Four things were unsettled:

- whether the report belongs in `portfolio-analytics`, which carries the other two;
- what to do about bonds held directly, which have no price history, and options, whose risk is not proportional to past returns;
- where the price history comes from, since a `.port` file holds prices only for the days its holdings were valued;
- how the report meets fafnir's factor model, which `factor-risk-decomposition` already presents.

## Decision

1. **The `risk-management` domain opens, with `market-risk` as its first skill.** The other two reports say what a portfolio earned. This one says what it could lose. It has its own method, its own refusals and its own IPS limits, and the description of `portfolio-analytics` is already close to its limit.

2. **`risky` computes every figure and draws every chart.** The skill adds two derivations: shares of risk summed by asset class (D1), and a figure set beside an IPS limit in the same terms (D2).

3. **The owner names every stand-in.** A bond held directly takes the past returns of a similar fund the owner names, in the volatility, value-at-risk, drawdown and tail figures, and the report says so. The skill may suggest candidates and never chooses one. Under stress a bond is revalued from its own terms.

4. **An option leaves volatility and value at risk not measured** for the whole portfolio. The report says so on its first page, and covers options by revaluing them under stress and by their Greeks.

5. **The skill keeps one price history, a `.bmk` file it alone changes,** read from fafnir through portable. It holds vendor prices, so it stays on the owner's machine. The tests use invented securities.

6. **Volatility is read from the sample covariance,** not `risky`'s default. The default shrinks every variance toward their average, which suits an optimizer. In a report it showed a bond fund at nearly twice its own volatility, while the portfolio's total hardly moved. An IPS volatility limit is still compared on the default, because `investment-policy` states it that way.

7. **Factor risk of a `.port` is reported here,** from `risky factors` and `risky factor-risk`, over the stocks the model covers. `factor-risk-decomposition` keeps fafnir's own model portfolios and the server's stored decompositions.

8. **The report kit is copied, not shared.** `report_kit.py` and the base of `report.css` are the same files as in `portfolio-analytics`, because a skill is installed by itself. A test fails when they differ.

## Consequences

- "Run portfolio risk report" gives the same layout every time, and a report can be rebuilt from its collect folder.
- Needs portable 0.51.0, whose `risky` draws charts and takes stand-ins.
- A portfolio with one option loses four of its measures. Measuring those would need full revaluation over past days, which is portable's to build.
- A change to the kit is made in two skills, with a version of each.
- `liquidity-risk` remains a candidate for this domain.

## Alternatives considered

- **A third task in `portfolio-analytics`.** One skill for "portfolio reports", and no copy of the kit. Rejected: every performance question would load the method of a second subject, and the two sets of limits, realized and ex ante, are easily confused when they sit together.
- **Leave bonds out of the volatility.** No stand-in to choose. Rejected: a portfolio's largest diversifier would be missing from the figure that shows diversification.
- **Value an option at its delta for volatility and value at risk.** One figure for every portfolio. Rejected: it is wrong in the tail, which is where the figure is read.
- **Choose stand-ins by rule**, such as a Treasury fund by maturity. Rejected: portable's rule is that a stand-in is named and never inferred, because a wrong one changes the answer without a trace.
