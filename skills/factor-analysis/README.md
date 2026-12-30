# Factor analysis

Skills for analyzing the outputs of fafnir's Barra-style equity factor model: factor returns, security and portfolio exposures, attribution, risk decomposition, candidate factors and model health, all read through fafnir's factor API and computed by fu's tested analysis library.

This domain is published as the `factor-analysis` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below.

| Skill | Use it for |
|---|---|
| [`factor-exposure-report`](factor-exposure-report/README.md) | One security's or a portfolio's style and industry exposures over time, and a portfolio's active exposures against a benchmark |
| [`factor-return-review`](factor-return-review/README.md) | How the model's factors performed over a window: returns, volatility, notable moves with their t-statistics, and factor-mimicking index performance |
| [`factor-performance-attribution`](factor-performance-attribution/README.md) | Where a portfolio's return, or its active return, came from over a period: factor, specific and unattributed parts, linked and reconciled |
| [`factor-risk-decomposition`](factor-risk-decomposition/README.md) | A portfolio's total or active risk at one close, split into factor and specific parts, with marginal contributions and the top contributing positions |
| [`candidate-factor-evaluation`](candidate-factor-evaluation/README.md) | Whether a candidate factor adds to the model, judged against a stated bar, with a recommendation that leaves promotion to the owner |
| [`factor-model-health`](factor-model-health/README.md) | Whether the model's latest runs are sound: fu's diagnostics and breaches, coverage, fit, risk-forecast bias, runs and data-quality flags |

## Scope

In scope: analysis of the factor model's stored outputs, for one security, a portfolio or the model as a whole. The rules are [ADR 0002](../../docs/adr/0002-factor-analysis-domain.md): data only through fafnir's factor API (`duk factor …`), factor math only in `fu.analysis`, every output traced to the model version and runs it read, and every gap reported rather than filled.

Out of scope, and covered elsewhere:

- screening securities on fundamental factors (`equity-research`, `equity-screening`);
- Brinson attribution, rebalancing and portfolio analytics (`portfolio-management`, planned);
- VaR, expected shortfall and stress tests, and the factor risk of a portfolio kept in portable (`risk-management`);
- operating the factor platform: adding or retiring a factor lives in fu, and the daily runs in fafnir.
