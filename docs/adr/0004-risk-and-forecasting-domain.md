# ADR 0004: A risk-and-forecasting domain: four skills that read fafnir's stored forecasts, recompute none of them, and say where they came from

- Status: Accepted (G1, 2026-12-06)
- Date: 2026-12-06
- Related: [ADR 0001](0001-record-architecture-decisions.md); [ADR 0002](0002-factor-analysis-domain.md) (the pattern this follows); [roadmap.md](../roadmap.md#proposal-risk-and-forecasting); [authoring-skills.md](../authoring-skills.md#financial-skill-conventions) (the house conventions); the forecast platform's master roadmap in fafnir ([operation-fafnir-forecasts-master-roadmap.md](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-fafnir-forecasts-master-roadmap.md)), milestones VM-A8, VM-A9 and VM-A13; fafnir's ADR 0038 (`duk forecast` reads), drafted with that roadmap
- R-IDs: RV12, RV13 (the forecast platform's requirement IDs, defined in its master roadmap)

## Context

fafnir is gaining a forecast platform ("Operation Fafnir — Forecasts"). A new Python engine, `norn`, built on fu's pattern, computes return and volatility estimates and forecasts. fafnir stores them, scores every forecast against what actually happened, and serves the results through `duk forecast` and the HTTP API and MCP tools that wrap the same reads. Phase A, independent of the factor platform, produces:

- **realized estimates**: trailing returns and several volatility estimators, for securities and aggregates;
- **volatility forecasts**: EWMA (the benchmark), GARCH(1,1)-t, GJR(1,1)-skew-t and HAR-RV, at horizons from 1 to 252 sessions derived on read from stored state, with VaR and expected shortfall at 95% and 99% for 1 and 10 days;
- **security-return benchmarks**: a James–Stein shrunk mean and a CAPM-implied return, at 21, 63, 126 and 252 sessions, from month-end origins;
- **capital market assumptions (CMAs)** for asset classes, with bands, an asset-class covariance, and a reverse-optimization cross-check;
- **accuracy and diagnostics**: every family scored against its benchmark, fit diagnostics, and the thresholds they breached.

Phase B adds factor-based security risk and factor-implied expected returns once fu's backfill (its M9) is loaded. Phase C adds macro inputs to the CMAs.

The platform's reads are `duk forecast models|series|runs|realized|vol|var|returns|cma|covariance|accuracy|diagnostics`, with `--as-of`, `--horizon`, `--model`, `--level`, `--provenance live|backfilled|any` and `--run`. Every row carries its run. Every run records its model version, configuration hash, code versions and input lineage. Every forecast is labelled `live` (made on its origin's night) or `backfilled` (reconstructed later).

The platform's requirements ask for analyst skills that let an agent read and explain these outputs (RV12), and for the outputs to be usable for CMAs and portfolio work (RV13). Facts that bear on where the skills belong:

- Skills here are analyst skills, distributed to people who hold read access at most. They reach fafnir through `duk` or its MCP read tools, never through SQL and never with a writing role (ADR 0002 decision 2 and decision 6 drew the same line for factor data).
- The planned `risk-management` domain lists `market-risk` (VaR, expected shortfall and stress tests of a portfolio) and `liquidity-risk`. Neither is built. Neither reads stored forecasts.
- `factor-analysis` reads the factor model's outputs, including fu's one-day risk forecasts and their bias statistics. The forecast platform scores those risk forecasts too, once loaded.
- The forecast platform's operations skills are already placed with what they operate: fafnir's `fafnir-forecasts` (the nightly, loads and promotions) and norn's `add-series`, `retire-series` and `promote-model`.
- This repository has no golden fixture of its own. The `factor-analysis` skills were checked on synthetic `duk factor` answers in `tests/fixtures/factor_analysis/` and on manual golden cases.

## Decision

1. **A new domain, `risk-and-forecasting`, holds four analysis skills.**

   | Skill | What it does |
   |---|---|
   | `volatility-outlook` | A security's, aggregate's or ETF's volatility forecasts across horizons, beside the EWMA benchmark and the realized estimates, with VaR and expected shortfall, and how well each model has forecast that series |
   | `capital-market-assumptions` | The stored CMAs per asset class, geometric and arithmetic, with their bands, stated assumptions, the asset-class covariance and correlation, and the reverse-optimization cross-check |
   | `expected-return-review` | The security-return benchmarks (and, in Phase B, the factor-implied returns) for a security or a list, at each horizon, with their track record against realized returns |
   | `forecast-model-health` | Whether the platform's latest runs are sound: accuracy against the benchmarks, fit diagnostics and their breaches, fallback and pending counts, runs served, and the forecast data-quality flags where they can be read |

   Names are fixed here. Each skill's scope is specified in the [roadmap proposal](../roadmap.md#proposal-risk-and-forecasting).

2. **Data comes only through `duk forecast` or fafnir's API.** The `duk forecast …` commands, or the HTTP API and MCP read tools that serve the same reads. Never SQL, never the forecast store's Parquet files, never norn's run artifacts, never a vendor. Prices, identity and the trading calendar come through the existing reads, under the data rules `equity-valuation` states.

3. **Nothing stored is recomputed.** A forecast, a horizon's variance, a VaR, a CMA, a covariance, an accuracy score or a diagnostic is reported as fafnir serves it. Horizons are derived by `duk` on read, never by the skill. A skill's own `scripts/` may shape inputs and outputs, group and sort, and check that what was read is internally consistent. They may also apply the platform's stated display conventions, each stated where used: volatility annualized by √252, returns compounded. They compute no forecast, no score and no threshold of their own. A skill, a `po` run in portable and an analysis by hand must see the same number.

4. **Every figure is traced to its model version and run.** Each report and its JSON summary state the model name, version and configuration hash, the forecast origin and the as-of date of the read, and the `run_id` of every row reported. They also state whether each figure is `live` or `backfilled`. This sits beside the house Source Ledger. Two reads in one engagement that name different model versions or configuration hashes stop the skill.

5. **Each skill states the platform's known limitations that touch its output.** At least:
   - live and backfilled forecasts differ, because prices are not bitemporal and a backfill sees data repaired later. Accuracy is reported for each separately, never pooled;
   - targets that span a delisting stay **pending** until fu's imputed return is loaded, and every accuracy figure states its pending count;
   - CMA inflation and real growth are **fixed assumptions** until Phase C, stated as assumptions;
   - long horizons have few independent observations, so their track record is shown without significance claims;
   - ten-day VaR and expected shortfall scale the one-day distribution;
   - asset classes without a proxy are absent, and the CMA table says so;
   - range-based estimators are refused for mutual-fund NAV bars;
   - nothing exists before the platform's first origin, 2001-01-02.

   A gap is reported. It is never filled with a default, and a missing, pending or flagged forecast is never replaced by another model's.

6. **Each skill has its own semantic version and release**, under [versioning-and-releases.md](../versioning-and-releases.md), released by this repository's existing automation. A change on the platform's side that moves a reported number (a new production model version, a changed accuracy measure) is a MAJOR change for the skill that reports it, even when the skill's text did not change. The skill pins, in its `compatibility` field and its preflight, the minimum fafnir version with the reads it uses.

7. **Testing follows ADR 0002's rule of few, pointed tests.** Each skill's scripts get light checks in `tests/` on synthetic fixtures in `tests/fixtures/risk_and_forecasting/`. These are made-up `duk forecast --json` answers in the shapes fafnir's VM-A9 release returns (`{"provenance", "rows"}`), and they include:
   - a pending target;
   - a backfilled and a live row;
   - a flagged input;
   - an asset class without a proxy;
   - a read naming a second model version, which must stop the skill.

   Each skill also gets one manual golden case on real data with a fixed as-of date, recorded in its pull request as [authoring-skills.md](../authoring-skills.md#testing-a-skill) requires. Report wording is not snapshot-tested. The forecasts and scores themselves are tested in norn and fafnir, where they are made.

8. **The operations skills are not here.** Running, re-running, loading, promoting or purging forecasts is fafnir's `fafnir-forecasts`. Adding or retiring a series and promoting a model are norn's `add-series`, `retire-series` and `promote-model`. A skill here names them when an operation is needed and does none of it, by ADR 0002 decision 6's line: a skill that only reads belongs here.

9. **Relation to the other domains.**
   - `risk-management` keeps `market-risk`, a portfolio's VaR, expected shortfall and stress tests, and `liquidity-risk`. `volatility-outlook` reports the platform's stored forecasts for one series. `market-risk`, when built, may read them.
   - `factor-analysis` keeps the factor model's own outputs and fu's risk-forecast bias statistics. The platform's scores of fu's one-day risk forecasts are read by `forecast-model-health`, which says that fu's own diagnostics are `factor-model-health`'s. Phase B's composed security variance is a forecast the platform serves, so `volatility-outlook` reports it. Splitting it into factor and specific parts stays `factor-risk-decomposition`.
   - `portfolio-management` keeps portfolio analytics and rebalancing. The CMAs are an input to them, and portfolio optimization itself is portable's `po`.
   - `macro-research` keeps economic series. The CMAs' inflation and growth inputs are the platform's until Phase C reads them by vintage.
   - Each skill's description excludes the others' requests.

10. **Sequencing.** The skills are built after fafnir's scoring and diagnostics are stored and loaded (master milestone VM-A8) and `duk forecast` is released (VM-A9), as master milestone VM-A13. They are tried on real data once the pilot backfill exists (VM-A11), and released one by one. No change to `skillkit`, the workflows or the versioning rules is needed.

## Consequences

- The domain depends on a fafnir release with `duk forecast`. On a surface without `duk` or fafnir's MCP tools the skills cannot run, and their preflight says so.
- RV12 is met across three repositories: the four skills here, `fafnir-forecasts` in fafnir, and norn's three lifecycle skills.
- A user who asks for "risk" without saying which kind is routed by the descriptions of `volatility-outlook`, `market-risk` (when built) and `factor-risk-decomposition`.
- Until fu's backfill is loaded, some accuracy figures carry pending counts, and every report says so. Until Phase C, every CMA report carries the fixed-assumption statement.
- The fixtures are this repository's and synthetic. A change to `duk forecast`'s columns is caught by them only when they are updated. Each skill's preflight therefore checks the columns it reads and stops on a missing one.

## Alternatives considered

- **Put the four skills in `factor-analysis`.** One fewer plugin. Rejected: a different data source, different models and different rules. Phase A has nothing to do with factors, and installing factor work should not install CMAs.
- **Put them in the planned `risk-management` domain.** The name fits volatility. Rejected: CMAs and expected returns are not risk, all four share one data source, one set of provenance rules and one known-limitations list, and `risk-management`'s skills are about a portfolio, not a stored forecast.
- **One skill for everything the platform serves.** Simpler to install. Rejected: its description would compete with every neighbouring skill, and four tasks with different inputs, refusals and outputs would share one body over the 500-line budget.
- **Compute forecasts or scores in the skills' scripts**, so they run without fafnir. Rejected: a second implementation would disagree with the platform, could not honour its point-in-time and as-of rules, and would hide which run a number came from.
- **Read the forecast store's files or norn's artifacts directly.** Rejected, as for factor data in ADR 0002: `duk` and `mart` are fafnir's read seam, and a second path would have to restate the as-of, provenance and pending rules.
