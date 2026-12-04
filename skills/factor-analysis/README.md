# Factor analysis

Skills for analyzing the outputs of fafnir's Barra-style equity factor model: factor returns, security and portfolio exposures, attribution, risk decomposition, candidate factors and model health, all read through fafnir's factor API and computed by fu's tested analysis library.

This domain is published as the `factor-analysis` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below.

| Skill | Use it for |
|---|---|
| [`factor-exposure-report`](factor-exposure-report/README.md) | One security's or a portfolio's style and industry exposures over time, and a portfolio's active exposures against a benchmark |
| [`factor-return-review`](factor-return-review/README.md) | How the model's factors performed over a window: returns, volatility, notable moves with their t-statistics, and factor-mimicking index performance |

## Scope

In scope: analysis of the factor model's stored outputs, for one security, a portfolio or the model as a whole. The rules are [ADR 0002](../../docs/adr/0002-factor-analysis-domain.md): data only through fafnir's factor API (`duk factor …`), factor math only in `fu.analysis`, every output traced to the model version and runs it read, and every gap reported rather than filled.

Planned in this domain (roadmap, M11): `factor-performance-attribution`, `factor-risk-decomposition`, `candidate-factor-evaluation` and `factor-model-health`.

Out of scope, and covered elsewhere:

- screening securities on fundamental factors (`equity-research`, `equity-screening`);
- Brinson attribution, rebalancing and portfolio analytics (`portfolio-management`, planned);
- VaR, expected shortfall and stress tests (`risk-management`, planned);
- operating the factor platform: adding or retiring a factor lives in fu, and the daily runs in fafnir.
