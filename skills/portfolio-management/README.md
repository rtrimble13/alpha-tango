# Portfolio management

Skills for analyzing an investor's own portfolio: its performance, its risk and its allocation, at the total-portfolio and account levels, with every figure computed by portable from its book of record.

This domain is published as the `portfolio-management` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below. The domain's boundaries are recorded in [ADR 0005](../../docs/adr/0005-portfolio-management-domain.md).

| Skill | Use it for |
|---|---|
| [`portfolio-analytics`](portfolio-analytics/README.md) | A standardized performance report: time-weighted and money-weighted returns, returns against the benchmark, risk and risk-adjusted figures, change in value, allocation against policy and after-tax returns, for the portfolio and each account |

## Scope

In scope: portfolios kept in [portable](https://github.com/rtrimble13/portable) `.port` files, analyzed from what portable's `pt` and `pert` commands compute.

Out of scope:

- computing a return, a risk figure or a valuation outside portable: the skills present portable's numbers and never re-derive them;
- factor attribution and factor exposures, which belong to `factor-analysis`;
- forecasts and capital-market assumptions, which belong to `risk-and-forecasting`;
- single-company valuation and screening, which belong to `equity-research`.
