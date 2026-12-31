# alpha-tango

[![CI](https://github.com/rtrimble13/alpha-tango/actions/workflows/ci.yml/badge.svg)](https://github.com/rtrimble13/alpha-tango/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Agent skills for financial analysis.** Each skill packages a professional workflow for Claude: the methods, evidence standards, data-source contracts and report format for one kind of financial work. Claude can then do that work to a consistent, auditable standard.

Skills are organized by financial domain. Each skill is versioned on its own and released as a package you can upload. Each domain is published as a Claude Code plugin from this repository's marketplace.

## Skills

<!-- skills-catalog:begin -->
| Skill | Domain | Version | What it does |
|---|---|---|---|
| [`equity-screening`](skills/equity-research/equity-screening/README.md) | equity-research | 0.1.0 | Screens the U.S.-listed equity universe on point-in-time fundamentals and ranks the names that pass, to a CFA-charterholder standard. |
| [`equity-valuation`](skills/equity-research/equity-valuation/README.md) | equity-research | 2.2.0 | Fundamental equity valuation and analysis to a CFA-charterholder standard. |
| [`candidate-factor-evaluation`](skills/factor-analysis/candidate-factor-evaluation/README.md) | factor-analysis | 0.2.0 | Evaluates a candidate factor against the fafnir factor model, to a CFA-charterholder standard - what the candidate adds beyond the model's own factors, measured by fu's research path as IC and rank IC with their decay by horizon, quantile spreads, the return net of the model, incremental R-squared, variance inflation, correlation with each style and turnover - then judges those figures against a stated bar and ends with a promotion recommendation that leaves the decision to the model's owner. |
| [`factor-exposure-report`](skills/factor-analysis/factor-exposure-report/README.md) | factor-analysis | 0.1.0 | Reports factor exposures from the fafnir factor model, to a CFA-charterholder standard - one security's style and industry exposures over time, or a portfolio's exposures and its active exposures against a benchmark, date by date - every figure read through fafnir's factor API, aggregated by fu's analysis library, and traced to the model version and runs it came from. |
| [`factor-model-health`](skills/factor-analysis/factor-model-health/README.md) | factor-analysis | 0.1.0 | Reviews the health of the fafnir factor model's latest runs, to a CFA-charterholder standard - the diagnostics fu stored and the thresholds it breached, estimation-universe coverage and imputation, regression fit and stability, risk-forecast bias statistics, the runs fafnir promoted and superseded, and the factor data-quality flags where they can be read - every figure read through fafnir's factor API as stored, never recomputed, and traced to the model version and runs it came from. |
| [`factor-performance-attribution`](skills/factor-analysis/factor-performance-attribution/README.md) | factor-analysis | 0.2.0 | Attributes a portfolio's return, or its active return against a benchmark, over a period to the factors of the fafnir factor model, to a CFA-charterholder standard - the market, industry and style contributions, the specific return and any unattributed part, linked over the period by Carino's method and reconciled to the compounded return - every figure computed by fu's analysis library from fafnir's factor API and traced to the model version and runs it came from. |
| [`factor-return-review`](skills/factor-analysis/factor-return-review/README.md) | factor-analysis | 0.1.0 | Reviews the returns of the fafnir factor model's factors over a window, to a CFA-charterholder standard - recent and cumulative factor returns, volatility, notable moves with their t-statistics, and factor-mimicking index performance - every figure read through fafnir's factor API and traced to the model version and runs it came from. |
| [`factor-risk-decomposition`](skills/factor-analysis/factor-risk-decomposition/README.md) | factor-analysis | 0.2.0 | Decomposes a portfolio's total risk, or its active risk against a benchmark, at one close with the fafnir factor model, to a CFA-charterholder standard - factor and specific variance, each factor's exposure, contribution to variance and marginal contribution to risk, and the securities that contribute most - every figure computed by fu's analysis library from fafnir's factor API and traced to the model version, covariance date and runs it came from. |
| [`economic-dashboard`](skills/macro-research/economic-dashboard/README.md) | macro-research | 0.1.0 | The leading, coincident and lagging indicators and composites as known at a date: values, changes, age, availability, vintage and next release, with no forecast. |
| [`recession-indicators`](skills/macro-research/recession-indicators/README.md) | macro-research | 0.1.0 | What the usual recession indicators showed as known at a date: the real-time Sahm rule, term-spread inversions, claims, composites, regime, labels and measured leads, with no forecast. |
| [`investment-policy`](skills/portfolio-management/investment-policy/README.md) | portfolio-management | 0.12.0 | Develops a CFA-standard investment policy statement as a structured ips.toml, rendered to Markdown and PDF, and translated for portable and the other portfolio skills. |
| [`portfolio-analytics`](skills/portfolio-management/portfolio-analytics/README.md) | portfolio-management | 0.5.1 | Standard performance and attribution reports, with charts, for a portfolio kept in portable: how it did against its benchmark, and why. |
| [`portfolio-optimization`](skills/portfolio-management/portfolio-optimization/README.md) | portfolio-management | 0.4.0 | Chooses and runs portable's optimizer to fit a portfolio's IPS: the target allocation, the frontier, and tax-aware trades to a target or the allocation policy. |
| [`capital-market-assumptions`](skills/risk-and-forecasting/capital-market-assumptions/README.md) | risk-and-forecasting | 0.1.0 | Saves, checks, explains, releases and watches the firm's quarterly set of expected returns, volatilities and correlations, as fafnir stores them, and computes none of them. |
| [`market-risk`](skills/risk-management/market-risk/README.md) | risk-management | 0.2.0 | A standard risk report, with charts, for a portfolio kept in portable: volatility, value at risk, stress tests, factors, bonds and options. |
| [`client-onboarding`](skills/wealth-planning/client-onboarding/README.md) | wealth-planning | 0.2.0 | Keeps the record of taking on a client: the folder, the disclosures and when the agreement may be signed, one document request, the promised dates, and the check before the first trade. |
| [`financial-plan`](skills/wealth-planning/financial-plan/README.md) | wealth-planning | 0.6.0 | Tests a household's goals month by month against its economic balance sheet, gives each a result without a probability of success, and writes the plan, the actions and the hand-over to the IPS. |
<!-- skills-catalog:end -->

The table is generated from each skill's frontmatter by `make catalog`. Planned domains and skills are in the [roadmap](docs/roadmap.md).

## Quick start

### Claude Code (recommended)

Add this repository as a plugin marketplace, then install the domain you need:

```bash
claude plugin marketplace add rtrimble13/alpha-tango
```

```bash
claude plugin install equity-research@alpha-tango
```

You can do the same from inside a session with the `/plugin` command. Then ask for the work in plain language ("Value MSFT as of today"), or call a skill by name: `/equity-research:equity-valuation`.

### claude.ai or the Claude API

Download `<skill>-<version>.zip` from the [Releases](https://github.com/rtrimble13/alpha-tango/releases) page and upload it as a custom skill. Some skills depend on local tools and data. Check the requirements in each skill's guide first: `equity-valuation`, for example, needs the fafnir, dismal and fit tools, which claude.ai's sandbox does not have.

The [getting-started guide](docs/getting-started.md) covers every installation route, including copying a skill into `~/.claude/skills/` and checking that it loaded.

## Repository layout

```text
alpha-tango/
├── .claude-plugin/marketplace.json   Claude Code marketplace: one plugin per domain
├── skills/
│   ├── README.md                     Skill catalog
│   └── <domain>/                     A financial domain, e.g. equity-research
│       ├── README.md                 Domain scope
│       └── <skill>/                  One skill
│           ├── SKILL.md              Instructions for Claude (frontmatter + body)
│           ├── references/           Detail Claude loads when needed
│           ├── scripts/, assets/     Optional code and files the skill uses
│           ├── README.md             User guide (not shipped in packages)
│           └── CHANGELOG.md          Version history (not shipped in packages)
├── templates/                        Scaffolds: skills and domains (`make new`), SOPs
├── scripts/skillkit.py               Validation, catalog, versioning, packaging, releases
├── tests/                            Tests for skillkit
├── docs/                             User and contributor documentation, and the SOPs (docs/sop/)
└── .github/                          CI, release workflow, issue and PR templates
```

See [docs/architecture.md](docs/architecture.md) for the design and the reasons behind it.

## Versioning and releases

- Every skill has its own [semantic version](docs/versioning-and-releases.md), set in `metadata.version` in its SKILL.md. Each version has an entry in the skill's CHANGELOG.md.
- CI rejects a pull request that changes a skill's shipped files without a version bump and a changelog entry.
- When a new version reaches `main`, the release workflow tags it `<skill>-v<version>` and publishes a GitHub release with the zip and its SHA-256 checksum.

## Documentation

| Guide | For |
|---|---|
| [Getting started](docs/getting-started.md) | Installing and using skills in Claude Code, claude.ai and the API |
| [Architecture](docs/architecture.md) | How the repository, domains, skills and plugins fit together |
| [Authoring skills](docs/authoring-skills.md) | Writing a new skill or changing an existing one |
| [Versioning and releases](docs/versioning-and-releases.md) | What MAJOR, MINOR and PATCH mean for a skill; how releases happen |
| [Tooling](docs/tooling.md) | `skillkit`, `make` targets, pre-commit hooks and CI checks |
| [Roadmap](docs/roadmap.md) | Planned domains, skills and enhancements |
| [Standard operating procedures](docs/sop/README.md) | How an RIA is run on these skills and tools, for operators and clients |
| [Decision records](docs/adr/README.md) | Why a domain or a rule is the way it is |
| [Contributing](CONTRIBUTING.md) | Workflow for proposing and reviewing changes |

## Disclaimer

The skills here produce analysis for informational and educational purposes. Their output is not investment, legal, tax or accounting advice, nor a recommendation to buy or sell any security. Output quality depends on the data sources and models each skill uses. Review it before relying on it.

## License

[MIT](LICENSE)
