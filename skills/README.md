# Skills

Every skill in the repository, grouped by financial domain. Each domain directory is published as one Claude Code plugin of the same name.

<!-- skills-catalog:begin -->
| Skill | Domain | Version | What it does |
|---|---|---|---|
| [`equity-screening`](equity-research/equity-screening/README.md) | equity-research | 0.1.0 | Screens the U.S.-listed equity universe on point-in-time fundamentals and ranks the names that pass, to a CFA-charterholder standard. |
| [`equity-valuation`](equity-research/equity-valuation/README.md) | equity-research | 2.2.0 | Fundamental equity valuation and analysis to a CFA-charterholder standard. |
| [`factor-exposure-report`](factor-analysis/factor-exposure-report/README.md) | factor-analysis | 0.1.0 | Reports factor exposures from the fafnir factor model, to a CFA-charterholder standard - one security's style and industry exposures over time, or a portfolio's exposures and its active exposures against a benchmark, date by date - every figure read through fafnir's factor API, aggregated by fu's analysis library, and traced to the model version and runs it came from. |
| [`factor-return-review`](factor-analysis/factor-return-review/README.md) | factor-analysis | 0.1.0 | Reviews the returns of the fafnir factor model's factors over a window, to a CFA-charterholder standard - recent and cumulative factor returns, volatility, notable moves with their t-statistics, and factor-mimicking index performance - every figure read through fafnir's factor API and traced to the model version and runs it came from. |
<!-- skills-catalog:end -->

## Domains

| Domain | Plugin | Scope |
|---|---|---|
| [equity-research](equity-research/README.md) | `equity-research` | Single-company equity analysis: valuation, financial-statement analysis, earnings quality, capital structure |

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
