# Skills

Every skill in the repository, grouped by financial domain. Each domain directory is published as one Claude Code plugin of the same name.

<!-- skills-catalog:begin -->
| Skill | Domain | Version | What it does |
|---|---|---|---|
| [`equity-screening`](equity-research/equity-screening/README.md) | equity-research | 0.1.0 | Screens the U.S.-listed equity universe on point-in-time fundamentals and ranks the names that pass, to a CFA-charterholder standard. |
| [`equity-valuation`](equity-research/equity-valuation/README.md) | equity-research | 2.2.0 | Fundamental equity valuation and analysis to a CFA-charterholder standard. |
| [`candidate-factor-evaluation`](factor-analysis/candidate-factor-evaluation/README.md) | factor-analysis | 0.2.0 | Evaluates a candidate factor against the fafnir factor model, to a CFA-charterholder standard - what the candidate adds beyond the model's own factors, measured by fu's research path as IC and rank IC with their decay by horizon, quantile spreads, the return net of the model, incremental R-squared, variance inflation, correlation with each style and turnover - then judges those figures against a stated bar and ends with a promotion recommendation that leaves the decision to the model's owner. |
| [`factor-exposure-report`](factor-analysis/factor-exposure-report/README.md) | factor-analysis | 0.1.0 | Reports factor exposures from the fafnir factor model, to a CFA-charterholder standard - one security's style and industry exposures over time, or a portfolio's exposures and its active exposures against a benchmark, date by date - every figure read through fafnir's factor API, aggregated by fu's analysis library, and traced to the model version and runs it came from. |
| [`factor-model-health`](factor-analysis/factor-model-health/README.md) | factor-analysis | 0.1.0 | Reviews the health of the fafnir factor model's latest runs, to a CFA-charterholder standard - the diagnostics fu stored and the thresholds it breached, estimation-universe coverage and imputation, regression fit and stability, risk-forecast bias statistics, the runs fafnir promoted and superseded, and the factor data-quality flags where they can be read - every figure read through fafnir's factor API as stored, never recomputed, and traced to the model version and runs it came from. |
| [`factor-performance-attribution`](factor-analysis/factor-performance-attribution/README.md) | factor-analysis | 0.2.0 | Attributes a portfolio's return, or its active return against a benchmark, over a period to the factors of the fafnir factor model, to a CFA-charterholder standard - the market, industry and style contributions, the specific return and any unattributed part, linked over the period by Carino's method and reconciled to the compounded return - every figure computed by fu's analysis library from fafnir's factor API and traced to the model version and runs it came from. |
| [`factor-return-review`](factor-analysis/factor-return-review/README.md) | factor-analysis | 0.1.0 | Reviews the returns of the fafnir factor model's factors over a window, to a CFA-charterholder standard - recent and cumulative factor returns, volatility, notable moves with their t-statistics, and factor-mimicking index performance - every figure read through fafnir's factor API and traced to the model version and runs it came from. |
| [`factor-risk-decomposition`](factor-analysis/factor-risk-decomposition/README.md) | factor-analysis | 0.2.0 | Decomposes a portfolio's total risk, or its active risk against a benchmark, at one close with the fafnir factor model, to a CFA-charterholder standard - factor and specific variance, each factor's exposure, contribution to variance and marginal contribution to risk, and the securities that contribute most - every figure computed by fu's analysis library from fafnir's factor API and traced to the model version, covariance date and runs it came from. |
| [`economic-dashboard`](macro-research/economic-dashboard/README.md) | macro-research | 0.1.0 | The leading, coincident and lagging indicators and composites as known at a date: values, changes, age, availability, vintage and next release, with no forecast. |
| [`recession-indicators`](macro-research/recession-indicators/README.md) | macro-research | 0.1.0 | What the usual recession indicators showed as known at a date: the real-time Sahm rule, term-spread inversions, claims, composites, regime, labels and measured leads, with no forecast. |
| [`investment-policy`](portfolio-management/investment-policy/README.md) | portfolio-management | 0.11.0 | Develops a CFA-standard investment policy statement as a structured ips.toml, rendered to Markdown and PDF, and translated for portable and the other portfolio skills. |
| [`portfolio-analytics`](portfolio-management/portfolio-analytics/README.md) | portfolio-management | 0.5.0 | Standard performance and attribution reports, with charts, for a portfolio kept in portable: how it did against its benchmark, and why. |
| [`portfolio-optimization`](portfolio-management/portfolio-optimization/README.md) | portfolio-management | 0.4.0 | Chooses and runs portable's optimizer to fit a portfolio's IPS: the target allocation, the frontier, and tax-aware trades to a target or the allocation policy. |
| [`capital-market-assumptions`](risk-and-forecasting/capital-market-assumptions/README.md) | risk-and-forecasting | 0.1.0 | Saves, checks, explains, releases and watches the firm's quarterly set of expected returns, volatilities and correlations, as fafnir stores them, and computes none of them. |
| [`market-risk`](risk-management/market-risk/README.md) | risk-management | 0.2.0 | A standard risk report, with charts, for a portfolio kept in portable: volatility, value at risk, stress tests, factors, bonds and options. |
| [`client-onboarding`](wealth-planning/client-onboarding/README.md) | wealth-planning | 0.1.0 | Keeps the record of taking on a client: the folder, the disclosures and when the agreement may be signed, one document request, the promised dates, and the check before the first trade. |
| [`financial-plan`](wealth-planning/financial-plan/README.md) | wealth-planning | 0.5.0 | Tests a household's goals month by month against its economic balance sheet, gives each a result without a probability of success, and writes the plan, the actions and the hand-over to the IPS. |
<!-- skills-catalog:end -->

## Domains

| Domain | Plugin | Scope |
|---|---|---|
| [equity-research](equity-research/README.md) | `equity-research` | Single-company equity analysis: valuation, financial-statement analysis, earnings quality, capital structure |
| [factor-analysis](factor-analysis/README.md) | `factor-analysis` | Analysis of fafnir's equity factor model: factor returns, exposures, attribution, risk decomposition, candidate factors and model health |
| [macro-research](macro-research/README.md) | `macro-research` | U.S. leading, coincident and lagging indicators as known at a date, read from fafnir's point-in-time store, without forecasting |
| [portfolio-management](portfolio-management/README.md) | `portfolio-management` | A portfolio kept in portable: its performance, risk and allocation, for the total portfolio and each account, with every figure computed by portable |
| [wealth-planning](wealth-planning/README.md) | `wealth-planning` | A household's financial plan: goals, lifetime cash flow, protection and the other planning subjects, starting from an economic balance sheet kept in beans |

Planned domains are listed in the [roadmap](../docs/roadmap.md).

## Anatomy of a skill

```text
<skill-name>/
├── SKILL.md        Required. YAML frontmatter (name, description, metadata.version, ...) and the instructions
├── references/     Optional. Detailed material that SKILL.md links to and Claude reads on demand
├── scripts/        Optional. Code the skill runs (deterministic calculations, validators)
├── assets/         Optional. Templates, schemas and other files used in output
├── README.md       Required. The user guide; not shipped in release packages
└── CHANGELOG.md    Required. Version history; not shipped in release packages
```

To add a skill, run `make new DOMAIN=<domain> NAME=<skill-name>` and follow [docs/authoring-skills.md](../docs/authoring-skills.md).
