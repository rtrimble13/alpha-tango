# ADR 0002: A factor-analysis domain, with the factor math in fu and the operations skills elsewhere

- Status: Accepted
- Date: 2026-12-02
- Related: [ADR 0001](0001-record-architecture-decisions.md); [roadmap.md](../roadmap.md#proposal-factor-analysis); [authoring-skills.md](../authoring-skills.md#financial-skill-conventions) (the house conventions); the factor platform's master roadmap in fafnir ([operation-fafnir-master-roadmap.md](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-fafnir-master-roadmap.md)), milestones M7, M8, M10 and M11
- R-IDs: R6, R7, R8, R10, R12, R15

## Context

fafnir is gaining a factor database: a Barra-style cross-sectional equity model, estimated daily from 1999 by a new tool, `fu`, and stored and served by fafnir. Its outputs are security-level factor exposures, factor returns, specific returns, a factor covariance matrix and specific risk, factor-mimicking index levels, and diagnostics. `duk` gains a factor read API for them (`duk factor exposures|returns|specific|covariance|indices|models|runs|diagnostics`).

The platform's requirements ask for skills that let an agent analyze that data and operate the platform (R15). Nine skills were proposed: six that analyze, three that operate (add a factor, retire a factor, run and triage the daily pipeline).

Facts about this repository that bear on where they belong:

- Skills here are analyst skills. They are distributed through a marketplace and release zips to people who hold read access at most; they reach fafnir through its MCP read tools or `duk -S db`, never through SQL and never with a writing role.
- Nothing here covers portfolios, attribution or risk yet. The roadmap listed `performance-attribution` ("Brinson and factor attribution") under `portfolio-management`, and `market-risk` under `risk-management`, both unbuilt.
- The only tested calculation code is `equity-screening`'s `scripts/screen_calc.py`. There is no regression or risk code to reuse.
- fafnir already keeps its operations skill (`fafnir-dba`) in its own repository, beside the playbooks and runbooks it cites, for use on the database host.

## Decision

1. **A new domain, `factor-analysis`, holds six analysis skills.**

   | Skill | What it does |
   |---|---|
   | `factor-exposure-report` | A portfolio's or security's exposures, its active exposures against a benchmark, and how they changed over time |
   | `factor-performance-attribution` | Splits portfolio or active return over a period into factor contributions and specific return, with a recorded method for linking periods |
   | `factor-risk-decomposition` | Splits total and active risk into factor and specific parts, with marginal contributions and the top contributors |
   | `factor-return-review` | Recent and cumulative factor returns, volatility, notable moves with their t-statistics, and mimicking-index performance |
   | `candidate-factor-evaluation` | Evaluates a candidate factor against the production model: IC and rank IC with decay, quantile spreads, return net of the model's factors, incremental R², correlation with existing factors, turnover; ends with a promotion recommendation |
   | `factor-model-health` | Summarizes the latest diagnostics and data-quality results, and flags threshold breaches and coverage gaps |

   Names are fixed when each skill is scaffolded; the six scopes are fixed here.

2. **Data comes only through fafnir's factor read API.** The `duk factor …` commands, or the fafnir MCP read tools that wrap the same reads. Never SQL, never the Parquet files, never a vendor. Prices, statements and identity come through the existing reads, under the data rules `equity-valuation` already states.

3. **No factor math is reimplemented in a skill.** Attribution, risk decomposition and candidate-factor statistics are tested functions in `fu.analysis`; a skill calls them (through the `fu` CLI or the library) and reports what they return. A skill's own `scripts/` may shape inputs and outputs and check reconciliations, nothing more. The reason is that a skill, a later portable report and an analysis by hand must give the same number.

4. **Every output is traceable.** Each report and its JSON summary state the model name and version, the as-of date, and the run ids of the data it read, as the factor API returns them, alongside the house Source Ledger.

5. **Each skill says what it cannot do with the data it found.** At least: securities with no exposures (funds, ETFs, secondary share classes, names outside the coverage universe), imputed exposures, factors whose history starts after the requested period, delisting returns that are imputed and not observed, industries taken from SEC-assigned SIC codes, and a period that reaches before the model's first date. A gap is reported; it is never filled with a default.

6. **The three operations skills are not in this repository.** `add-factor` and `retire-factor` live in fu, because the work is mostly a change to fu's code, tests and registry and must follow that repository's layout exactly. Daily factor operations lives in fafnir beside `fafnir-dba`, because it runs on the host against the loader, the timers, the data-quality queue and the runbooks. A skill shipped from here would reach analysts who cannot run it and would drift from the code it drives. The line between the two kinds: a skill that only reads belongs here; a skill that changes code or operates a host belongs with what it changes.

7. **Testing follows the platform's rule of few, pointed tests.** Each skill gets one light check that it runs against the platform's golden fixture and produces its expected sections. The attribution and risk skills also get a reconciliation check: factor and specific contributions sum to the total return, or to the total variance, within a stated tolerance. Report wording is not snapshot-tested. Calculations are tested in fu, where they live.

8. **Relation to the domains already planned.**
   - `portfolio-management` keeps `portfolio-analytics`, `rebalancing`, and `performance-attribution` narrowed to Brinson (allocation and selection) attribution. Factor attribution is `factor-performance-attribution` here, and is listed once.
   - `risk-management` keeps `market-risk` (VaR, expected shortfall, stress tests) and `liquidity-risk`. Factor risk decomposition is here; `market-risk` may later call it.
   - `equity-screening` keeps screening on the fundamental panel. Ranking a universe on a factor is screening; evaluating whether a factor belongs in the model is `candidate-factor-evaluation`.
   - Each skill's description excludes the others' requests, as the roadmap already requires of neighbouring skills.

9. **Sequencing and release.** The skills are built after fafnir's factor read API (M7) and fu's diagnostics and analysis library (M8) exist, as master milestone M11, and are released one by one through this repository's existing automation. No change to `skillkit`, the workflows or the versioning rules is needed.

## Consequences

- The domain depends on two tools at stated minimum versions: a fafnir with the factor read API, and fu. Each skill's `compatibility` field and preflight say so, and a skill stops with a clear message when either is missing. On a surface with neither tool the skills cannot run.
- Requirement R15 is met across three repositories, not one. The platform's definition of done reads accordingly: the six analysis skills are released here; the add-factor and retire-factor skills are exercised from fu and the daily operations skill from fafnir.
- A change to an `fu.analysis` function that moves a reported number is a MAJOR change for the skill that reports it, under this repository's versioning rules, even though the skill's text did not change. The skill pins the minimum fu version it was checked against.
- `performance-attribution` in the roadmap is narrower than it was. A user who asks for "attribution" without saying which kind must be routed by the two skills' descriptions.
- The golden fixture is owned by the factor platform (fafnir and fu), not by this repository; the skills' checks read it and do not copy it.
- The limitations of the first model (survivorship floor of 1998, imputed delisting returns, market cap that steps at filing dates, SIC-based industries) appear in every skill's data-gap section until the platform removes them.

## Alternatives considered

- **All nine skills here**, as first proposed. One catalogue. Rejected for the reasons in decision 6: the operations skills would ship to people who cannot run them and would live apart from the code, CLI and runbooks they depend on.
- **Put the six skills in the planned `portfolio-management` and `risk-management` domains.** Fewer domains. Rejected: four of the six (return review, candidate evaluation, model health, and exposure reports for a single security) are not about a portfolio, all six share one data source, one set of data rules and one tool pair, and a single plugin lets a user install factor work without the rest.
- **Implement the math in each skill's `scripts/`**, as `equity-screening` does for its composites. Self-contained on every surface. Rejected: attribution and risk decomposition would then exist in two or three places and would disagree; the functions need the model's own objects; and they are already tested where the model is built.
- **Let skills read the Parquet store or SQL directly for speed.** Rejected: fafnir's rule is that `mart` and `duk` are the read seam, the files are fafnir's to move, and a second read path would have to restate the point-in-time and lineage rules.
