# Risk and forecasting

Skills that read the forecasts fafnir stores, compute none of them, and say where each figure came from.

This domain is published as the `risk-and-forecasting` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below. The domain's boundaries are recorded in [ADR 0004](../../docs/adr/0004-risk-and-forecasting-domain.md).

| Skill | Use it for |
|---|---|
| [`capital-market-assumptions`](capital-market-assumptions/README.md) | The firm's quarterly set of expected returns, volatilities and correlations by asset class: saved, checked, explained, released and watched |

Three more are planned: `volatility-outlook`, `expected-return-review` and `forecast-model-health`. The [roadmap](../../docs/roadmap.md#proposal-risk-and-forecasting) describes them.

## Scope

In scope: what fafnir's forecast platform serves through `duk forecast`, with its model version, run and known limits.

Out of scope:

- making, loading or promoting a forecast, which belongs to norn and fafnir;
- choosing a mix or optimizing a portfolio, which belongs to `portfolio-management` and portable;
- a portfolio's value at risk and stress tests, which belong to the planned `risk-management`;
- factor exposures and factor risk, which belong to `factor-analysis`;
- economic data, which belongs to `macro-research`.
