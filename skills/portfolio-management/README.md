# Portfolio management

Skills for analyzing and managing an investor's own portfolio: its performance, its risk and its allocation, at the total-portfolio and account levels, and the target allocation and trades its IPS calls for, with every figure computed by portable from its book of record.

This domain is published as the `portfolio-management` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below. The domain's boundaries are recorded in [ADR 0005](../../docs/adr/0005-portfolio-management-domain.md), optimization's place in it in [ADR 0006](../../docs/adr/0006-portfolio-optimization-skill.md), and the investment policy statement's in [ADR 0007](../../docs/adr/0007-investment-policy-skill.md).

| Skill | Use it for |
|---|---|
| [`investment-policy`](investment-policy/README.md) | Developing the investment policy statement: the interview, the required return, risk tolerance and limits, constraints, the strategic and tactical allocation, the policy benchmark and rebalancing, rendered as Markdown and PDF and applied to portable by the owner |
| [`portfolio-analytics`](portfolio-analytics/README.md) | Two standard reports with charts. Attribution: why the portfolio beat or trailed its benchmark, and what each holding contributed. Performance: time-weighted and money-weighted returns, returns against the benchmark, risk and risk-adjusted figures, change in value, allocation against policy and after-tax returns, for the portfolio and each account |
| [`portfolio-optimization`](portfolio-optimization/README.md) | The optimization an IPS calls for: the target allocation by the method that fits it, the efficient frontier, and tax-aware trades to a target or the allocation policy across accounts |

## Scope

In scope: portfolios kept in [portable](https://github.com/rtrimble13/portable) `.port` files, and model portfolios in its `.bmk` files, analyzed and optimized from what portable's `pt`, `pert`, `po` and `risky` commands compute, against an IPS the owner sets.

Out of scope:

- computing a return, a risk figure, a weight, a trade or a valuation outside portable: the skills present portable's numbers and never re-derive them;
- factor attribution and factor exposures, which belong to `factor-analysis`;
- forecasts and capital-market assumptions, which belong to `risk-and-forecasting`;
- single-company valuation and screening, which belong to `equity-research`.
