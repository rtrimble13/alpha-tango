# Risk management

Skills that say what an investor's own portfolio could lose, and what would cause it, with every figure computed by portable from its book of record.

This domain is published as the `risk-management` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below. The domain's boundaries are recorded in [ADR 0010](../../docs/adr/0010-risk-management-domain.md).

| Skill | Use it for |
|---|---|
| [`market-risk`](market-risk/README.md) | The standard risk report with charts: exposure, volatility and its sources, value at risk and expected shortfall, drawdown, stress tests, the factors behind the stocks, bonds held directly, options, and the portfolio against its IPS risk limits |

`liquidity-risk` is a candidate. The [roadmap](../../docs/roadmap.md#proposal-risk-management) describes what may follow.

## Scope

In scope: portfolios kept in [portable](https://github.com/rtrimble13/portable) `.port` files, and what portable's `risky` commands say about the holdings of one date.

Out of scope:

- computing a volatility, a loss, a duration or an exposure outside portable;
- what a portfolio earned, why, and its realized risk, which belong to `portfolio-management`, as do optimizing and rebalancing;
- factor risk of fafnir's own model portfolios, and factor returns, which belong to `factor-analysis`;
- stored forecasts of one security's or index's volatility, which belong to `risk-and-forecasting`.
