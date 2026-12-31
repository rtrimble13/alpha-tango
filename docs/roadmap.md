# Roadmap

Planned domains and skills, the tooling strategy they depend on, and proposed enhancements to the repository and to `equity-valuation`. Everything here is a proposal unless it is marked as applied. Each item becomes an issue, then a pull request, when work starts.

## Contents

- [Domains](#domains)
- [Tooling strategy](#tooling-strategy)
- [Repository enhancements](#repository-enhancements)
- [Proposed changes to equity-valuation](#proposed-changes-to-equity-valuation)

## Domains

The taxonomy is meant to grow one domain at a time. A domain is created by the first skill in it (`make new DOMAIN=… NAME=…`).

| Domain (plugin) | Status | Candidate skills |
|---|---|---|
| `equity-research` | Active | `equity-valuation` (released). `equity-screening` 0.1.0 (bottom-up on fundamentals; released with fafnir 3.11.0; 0.2 and 0.3 planned, see the [proposal](#proposal-equity-screening)). Candidates: `earnings-review` (a quarter's results against history, guidance and the prior model); `sum-of-the-parts` for conglomerates |
| `fixed-income` | Planned | `treasury-curve` (curve construction and forward analysis with fit and dismal); `corporate-bond-relative-value` (z-spread against rating and sector curves); `credit-analysis` (issuer credit profile, covenants, recovery) |
| `macro-research` | Active (EI-10) | Three skills on fafnir's point-in-time economic indicators, read through `duk macro`: `economic-dashboard` 0.1.0 and `recession-indicators` 0.1.0 (built), and `business-cycle-regime` (planned, after the regime model is published). Decided in [ADR 0003](adr/0003-macro-research-domain.md); see the [proposal](#proposal-macro-research). |
| `market-analysis` | Planned | `technical-analysis`: trend, momentum, volatility and volume indicators, support and resistance, and relative strength against a benchmark or sector ETF. Runs on fafnir daily prices; signals are stated as conditions, not forecasts. See the [proposal](#proposal-technical-analysis). |
| `factor-analysis` | Active | Six skills on fafnir's factor data: `factor-exposure-report`, `factor-performance-attribution`, `factor-risk-decomposition`, `factor-return-review`, `candidate-factor-evaluation`, `factor-model-health`. Decided in [ADR 0002](adr/0002-factor-analysis-domain.md); see the [proposal](#proposal-factor-analysis). |
| `risk-and-forecasting` | Active | Four skills on fafnir's forecast platform: `capital-market-assumptions` 0.1.0 (built: the firm's quarterly set, saved, checked, explained, released and watched, under the [capital market assumptions SOP](sop/capital-market-assumptions-sop.md)), and `volatility-outlook`, `expected-return-review` and `forecast-model-health` (planned). Accepted in [ADR 0004](adr/0004-risk-and-forecasting-domain.md); see the [proposal](#proposal-risk-and-forecasting). |
| `portfolio-management` | Active | `portfolio-analytics` 0.6.0: an attribution report, with the part of US stocks held directly by factor, and a standardized performance report on portable's `pert`, with `pert chart`'s figures beside the tables, for the total portfolio and, in absolute terms, each account, and the portfolio against its IPS; holdings and concentration are its planned task. `portfolio-optimization` 0.2.0: the optimization an IPS calls for, reading the IPS `investment-policy` keeps, on portable's `po`, the target allocation and the tax-aware trades to it; the `rebalancing` candidate became its Task 2. `investment-policy` 0.12.0: the IPS itself, written by interview as an `ips/1.0` file and rendered, its SAA measured by `po` and `risky` and applied to the `.port` by the owner, and the book checked against it. Accepted in [ADR 0005](adr/0005-portfolio-management-domain.md), [ADR 0006](adr/0006-portfolio-optimization-skill.md) and, for the IPS, [ADR 0007](adr/0007-investment-policy-skill.md); see the [proposal](#proposal-portfolio-management). |
| `risk-management` | Active | `market-risk` 0.2.0: the standard risk report on a portfolio kept in portable, with charts: exposure, volatility, value at risk, stress tests, factors, bonds, options and the IPS's risk limits. Decided in [ADR 0010](adr/0010-risk-management-domain.md); see the [proposal](#proposal-risk-management). Candidate: `liquidity-risk` |
| `wealth-planning` | Active | `financial-plan` 0.6.0: a household's goals tested month by month against its economic balance sheet, with cover, reserve, recommendations and the hand-over to the IPS, under the [financial plan SOP](sop/financial-plan-sop.md). Tax-aware withdrawals are a later task of it. `client-onboarding` 0.2.0: the record of taking on a client, from the folder and the disclosures to the check before the first trade, under the [client onboarding SOP](sop/client-onboarding-sop.md). Accepted in [ADR 0009](adr/0009-wealth-planning-domain.md). |

When a new domain arrives, check that its skills' descriptions and the existing ones don't overlap. For example, `equity-valuation` 2.1.0 stopped listing curve work ahead of a `fixed-income` skill (item E5 below).

### Proposal: equity-screening

**Status.** Step 1 is built:

- fafnir 3.11.0 ships `duk sc`, the `cross_section` read and the MCP `factor_screen` tool (fafnir's plan, `doc/plans/duk-screen.md`);
- `equity-screening` 0.1.0 screens bottom-up on fundamentals;
- `equity-valuation` 2.2.0 applies T2 and T3.

Steps 2 and 3 are planned. The fafnir facts below are as checked at `590e83d` and the 3.11.0 branch.

**Recommendation.** Build a separate skill in `equity-research`, in the same plugin, rather than extending `equity-valuation`:

- The unit of work and the output differ: a universe and a ranked shortlist, against one company and a fair-value report.
- `equity-valuation`'s per-company gates, such as reconciling three figures to the 10-K, don't scale to thousands of names. A screen needs universe-level gates instead: data-quality flags, stale statements and coverage counts.
- `equity-valuation`'s description is already 866 of 1,024 characters. Adding screening would blur its triggering, and every valuation would load screening instructions it doesn't use.
- Screening changes would force version bumps on a skill whose versions signal whether valuation reports are comparable.

Names on the shortlist are handed to `equity-valuation` for full or quick-look valuations.

**Modes.**

- **Bottom-up:** screen the universe on fundamentals and, from 0.2, on price-based factors; rank within sectors; report the shortlist.
- **Top-down:** go from macro conditions (dismal) to sector and industry tilts, then to names within the favored groups. Every tilt is either computed from data, for example sector sensitivity to rates or growth estimated from sector ETF prices and dismal series, or registered as an assumption. A tilt is never asserted from memory. A full economic-regime analysis belongs to a future `macro-research` skill that screening can draw on.

**What fafnir provides today.** Checked at `632e8a6`. The panel, snapshot, industry-quartile and `market_cap_history` items were re-checked at `590e83d`.

- `mart.fundamental_panel`: monthly from 1998, about 45 factors per security, survivorship-free.
- `mart.fn_fundamental_snapshot(D, lag)` for any date, and `mart.security_fundamentals_latest` for current screens. From 3.11.0, `factor_screen` and `duk sc` serve them as one read. Exact-date and lagged screens compute on read, so fafnir answers them over a direct database connection only.
- `mart.v_industry_fundamentals`: quartiles of 16 factors by sector and industry at each month-end.
- dismal macro series with vintages, sector ETF prices, and `market_cap_history` for up to 1,000 securities a call.

**What it needs.**

| Need | Where | Why |
|---|---|---|
| **Done (3.11.0).** A cross-sectional screen: `duk sc`, and an MCP `factor_screen` tool | One served read in `duk.datasource.db`, the duk CLI, and the fafnir MCP server | The read profile has only per-security factor rows. `screen_securities` filters metadata and market cap, with no as-of date. `sql_read` is ops-only and capped at 500 rows. A served read reaches the CLI, the HTTP API and MCP with one implementation. It filters on an allowlist of columns (no free SQL), sorts, limits, aggregates by group, and counts what each filter removes. The MCP tool returns capped shortlists (a default of about 50 rows, and at most 5,000 with the `truncated` flag); `duk sc -o` exports the full cross-section. `screen_securities` stays unchanged, because `equity-valuation` B.1 uses it. |
| The universe on a date | fafnir `mart` | Listing status, market cap and panel factors as known on the date. `is_actively_trading` is today's flag, so it gives look-ahead in a historical screen. |
| A price-factor table | fafnir `mart` | Monthly 12-month-minus-1 momentum, volatility, beta against SPY, and average daily dollar volume. The panel is fundamentals-only. |
| Sector aggregates | fafnir `mart` | Cap-weighted sector valuations and returns for top-down. Quartiles describe the typical member, not the sector. |
| A calculation library | The skill's `scripts/` | Outlier trimming, z-scores within sector, composite scores, neutralization, deciles, and turnover against the previous screen. fafnir leaves outlier handling to the user on purpose. **0.1.0 has** winsorizing, z-scores within the group, composites, deciles and the shortlist (`scripts/screen_calc.py`, tested in CI). Turnover is still to come. |

**Each screen reports:**

- the resolved as-of date, and whether it is a panel month-end or an exact-date snapshot;
- the snapshot's refresh time and the universe definition;
- the count each filter removed, with NULLs counted as n.m. and currency-mismatch exclusions shown;
- for each row: `security_id`, fiscal date, knowledge source, days since filing, the currency-mismatch flag, open data-quality flags, and `feedFrozenOn`.

**Scope and limits.**

- The universe is U.S.-listed securities with Sharadar SF1 statements.
- ADRs that report in another currency have NULL price-based ratios. Either convert them at a cited FX rate, as `equity-valuation` 2.3.1 does, or exclude them and say so.
- Sector labels are today's, not historical.
- There are no consensus estimates, so there are no revision or surprise screens.
- Backtests come later, opt in, and disclose their biases, including the missing delisting returns.

**Boundaries.**

- When this skill ships, `equity-valuation`'s description gains "Not for screening a universe" (T3).
- `equity-screening`'s description excludes single-company valuation and chart signals.
- `technical-analysis` excludes cross-sectional ranking.

**Phases.**

| Step | fafnir work | Skill release |
|---|---|---|
| 1 | `duk sc` and `factor_screen` over the existing panel; deprecate `ls -S fmp` (**done: fafnir 3.11.0**) | `equity-screening` 0.1: bottom-up on fundamentals (**done: 0.1.0**) |
| 2 | The price-factor table | 0.2: momentum, volatility and liquidity screens |
| 3 | Sector aggregates and returns | 0.3: top-down mode |

**Shared material.** The skill shares fafnir's data rules (2.3), its factor definitions (2.3.3) and the peer statistics (B.1, B.3) with `equity-valuation`. 0.1.0 carries a word-for-word copy of 2.3 (with 2.3.3) in `references/02-fafnir-data-rules.md`, kept in step by hand until R9 lands. See R9.

### Proposal: technical-analysis

**Domain.** Keep it out of `equity-research`, because technical analysis applies to anything with a price history, not just single companies. Separate plugins also stop chart requests from picking up fundamental skills, and the reverse. If it will only ever cover equities and ETFs, putting it in `equity-research` is an acceptable, simpler choice.

**Data and tools.** Checked against fafnir at `632e8a6`.

- fafnir `price_history`: adjusted prices for indicators; raw prices for price levels such as support, resistance and gaps.
- A standalone technical-analysis tool replaces `duk ti`; see [Tooling strategy](#tooling-strategy). `duk ti` offers four indicators today: SMA, EMA, RSI and MACD. The new tool also needs the others skills use, such as ATR, Bollinger bands, stochastics, ADX and on-balance volume.
- `duk rc` stays in duk for returns: simple, log, price difference, cumulative and annualized. The tool's own return functions must pass the shared conformance fixture, so the two can't disagree.
- Volume is stored. `core.daily_price.volume` is raw (shares, in that day's share terms). `mart.v_daily_price_adjusted` back-adjusts it to post-split terms, which volume indicators need across a split. NAV-priced funds carry volume 0, so volume indicators are n.m. for them.
- Charts are built in Python and saved with the report.

**Gaps.** The data is daily only, so there is no intraday analysis. There is no options, positioning or sentiment data.

**Conventions.** The house standard in [authoring-skills.md](authoring-skills.md#financial-skill-conventions) applies:

- state each indicator's definition and parameters;
- keep point-in-time discipline, and compute in code;
- use neutral language, and end with the disclaimer;
- for any backtest, disclose look-ahead and survivorship bias, and that delisting returns aren't in the warehouse.

**Overlap with `equity-screening`.** Momentum as a cross-sectional ranking factor belongs to screening. Chart-based signals on one instrument belong to technical analysis. Each skill's description should exclude the other's requests.

### Proposal: factor-analysis

**Status.** Built: step 1 (2026-12-04), `factor-return-review` 0.1.0 and `factor-exposure-report` 0.1.0; steps 2 and 3 (2026-12-05), `factor-performance-attribution`, `factor-risk-decomposition`, `candidate-factor-evaluation` and `factor-model-health`, 0.1.0 each, written against fafnir's factor API as released in 3.21.0 and fu's analysis library as released in 0.7.0 (checked with 0.8.0). All six are to be tried on real data once the backfill is loaded (M9). Decided in [ADR 0002](adr/0002-factor-analysis-domain.md). It is milestone M11 of the factor platform, whose master roadmap is in fafnir: [operation-fafnir-master-roadmap.md](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-fafnir-master-roadmap.md). Milestone and requirement IDs below (M7, R15 and so on) are that roadmap's.

**What the platform is.** fafnir gains a Barra-style cross-sectional equity factor model, `us_equity_v1`: a market factor, about 30 industries and 14 style factors, estimated every session from January 1999 by a new tool, `fu`. fafnir stores security-level exposures, factor returns, specific returns, a factor covariance matrix, specific risk, factor-mimicking index levels and diagnostics, each traceable to the run that produced it. `duk` serves them through `duk factor …`.

**Skills and what each needs.** "Reads" are fafnir's factor API; "functions" are `fu.analysis`, which holds the calculations so that no skill reimplements them.

| Skill | duk factor reads | fu functions | R-IDs |
|---|---|---|---|
| `factor-exposure-report` | `exposures`, `models` | Portfolio and active exposure aggregation | R7, R15 |
| `factor-performance-attribution` | `exposures`, `returns`, `specific`, `models`, `runs` | Attribution of portfolio and active return to factors and specific return, with multi-period linking | R6, R7, R15 |
| `factor-risk-decomposition` | `exposures`, `covariance`, `specific`, `models` | Total and active risk decomposition, marginal contributions | R7, R15 |
| `factor-return-review` | `returns`, `indices`, `models` | None beyond summary statistics | R7, R15 |
| `candidate-factor-evaluation` | `exposures`, `returns`, `specific`, `diagnostics` | IC and rank IC with decay, quantile spreads, return net of the model's factors, incremental R², correlation and turnover (`fu factor evaluate`) | R8, R9, R15 |
| `factor-model-health` | `diagnostics`, `runs`, `models` | None; reads stored diagnostics and data-quality results | R8, R15 |

Every skill also uses the existing reads for prices, identity and the trading calendar, under fafnir's data rules as `equity-valuation` states them (R9 below covers sharing that text).

**Rules.** From [ADR 0002](adr/0002-factor-analysis-domain.md):

- data through the factor API only, never SQL and never the stored files;
- calculations in `fu.analysis`, not in the skill;
- every output states the model version, the as-of date and the run ids it read;
- every skill states what it could not do: names with no exposures, imputed exposures, factors that start after the requested period, and the model's known limitations.

**Not here.** The platform's three operations skills live with what they change: `add-factor` and `retire-factor` in fu, daily factor operations in fafnir beside `fafnir-dba`.

**Depends on.**

| Dependency | Milestone | Needed by |
|---|---|---|
| fafnir's factor read API (`duk factor …`), released | M7 | All six |
| fu's diagnostics and analysis library, released | M8 | Attribution, risk decomposition, candidate evaluation, model health |
| Full-history backfill loaded and reviewed | M9 | Trying each skill on real data before release |
| The platform's golden fixture | M5, M6 | Each skill's light check |

**Phases.** Each row is a pull request and a release of the named skills at 0.1.0.

| Step | Skills | Why this order |
|---|---|---|
| 1 | `factor-return-review`, `factor-exposure-report` (**built: 0.1.0 each**) | Reads only, no fu functions beyond aggregation; they prove the data path and the provenance rules |
| 2 | `factor-performance-attribution`, `factor-risk-decomposition` (**built: 0.1.0 each**) | Need `fu.analysis`; each ships with its reconciliation check (contributions sum to total return, or to total variance, within tolerance) |
| 3 | `factor-model-health`, `candidate-factor-evaluation` (**built: 0.1.0 each**) | Need stored diagnostics and `fu factor evaluate` |

**Testing.** One light check per skill against the golden fixture, plus the two reconciliation checks. No snapshot tests of wording. Trigger and no-trigger cases join the domain's evaluation suite when R1 lands.

**Boundaries.**

- `portfolio-analytics` (in `portfolio-management`) covers a `.port`: Brinson attribution against its benchmark, and what its US stocks added beyond the US market by factor, as portable computes them. Factor attribution of fafnir's own portfolios, active return included, is here.
- `equity-screening` ranks a universe on a factor; `candidate-factor-evaluation` judges whether a factor belongs in the model.
- `market-risk` covers a `.port`'s VaR, expected shortfall and stress tests, and its factor exposures and factor risk as portable reads them; the factor risk of fafnir's own model portfolios is here.
- `technical-analysis` covers chart signals on one instrument and excludes factor returns.

**Scope and limits.** U.S. common stocks with Sharadar statements, primary share class; funds, ETFs and secondary classes have no exposures in the first model. History starts in 1999. Delisting returns are imputed from the recorded reason, market cap steps at filing dates, and industries come from SEC-assigned SIC codes. Each skill repeats the limits that touch its output.

### Proposal: macro-research

**Status.** Approved at Gate B, 2026-12-06. Steps 1 and 2, `economic-dashboard` 0.1.0 and `recession-indicators` 0.1.0, are built (2026-12-25). The owner approved with one change: the recession probit is dropped (see [Settled at Gate B](#settled-at-gate-b)). The work is milestone [EI-10 · macro-research domain](https://github.com/rtrimble13/alpha-tango/milestone/1), with one issue per skill.

This is milestone EI-10 of Operation Fafnir: Economic Indicators, whose master roadmap is in fafnir: [operation-fafnir-indicators-master-roadmap.md](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-fafnir-indicators-master-roadmap.md). That project stores U.S. leading, coincident and lagging macro indicators in fafnir with their full revision history, and serves them point in time through `duk macro`. The owner's Gate A decisions (2026-12-05 and 2026-12-06) are in fafnir's `doc/plans/indicators-decision-brief.md`. Milestone IDs (EI-6, EI-13 and so on) and requirement IDs (EI-R1 and so on) below are that project's.

The domain's rules are [ADR 0003](adr/0003-macro-research-domain.md), accepted at Gate B (2026-12-06). This section says what is planned and in what order; the ADR says why.

**What the project provides.** Approved for fafnir and fu at Gate B (2026-12-06). As of 2026-12-25 fafnir serves all of it except the regime probabilities: their read is built, and no run is loaded.

- **Panels.** Three panels (leading, coincident, lagging) of 27 core U.S. series, plus the recession labels `USREC` and `USRECM`. Every vintage is stored and never overwritten (EI-R1, EI-R2).
- **Reads.** Each read is as known at a date, or latest (revised). Reads come at native frequency, or on NYSE-session and month-end grids with an `age_days` column. Transforms are computed within one vintage (EI-4).
- **Composites.** Leading, coincident and lagging composites, built in the Conference Board's style from public components. They are not the Conference Board's own indexes, which are proprietary. Each is computed per as-of date, so each has vintages (EI-13).
- **Regime probabilities.** Filtered probabilities from a Markov-switching model on the composites, estimated in fu and stored in fafnir as a versioned series (EI-14).
- **Lineage.** A lineage block comes with every read: source, agency release, vintage, ingestion run, landing payload and dismal version (EI-R4).
- **The read surface.** `duk macro series|panel|obs|vintages|calendar`, and the same reads over fafnir's HTTP API and its MCP read profile (EI-6).

**Skills and what each answers.** The `duk macro` reads are named as fafnir's ADR 0033 names them; their exact flags are fixed by EI-6. Each skill prefers the MCP read profile and falls back to `duk`, as `equity-screening` does.

| Skill | Question it answers | Reads | Computed in the skill's `scripts/` | Needs |
|---|---|---|---|---|
| `economic-dashboard` | What do the leading, coincident and lagging panels and the composites show, as known at date T? | `panel leading`, `panel coincident` and `panel lagging` as of T; `series` (the registry and catalogue); `calendar`; the composites | Changes over stated horizons, within one vintage; counts of rising and falling series in each panel | EI-6; EI-13 for the composites |
| `recession-indicators` | What did the usual recession indicators show as known at T, and how did each behave around past NBER turning points? | `T10Y3M`, `T10Y2Y`, `T10YFF`, `ICSA` and `UNRATE` as of T; the composites; the stored regime series; `USREC` as a label, with fafnir's `hindsight` flag; the registry's empirical lead and lag records (`duk macro series`) | The real-time Sahm rule from `UNRATE` as known at T; the four-week average of claims; runs of inverted spreads | EI-6; EI-13 for the composites; EI-14 for the regime probability |
| `business-cycle-regime` | Which regime does the stored regime model assign to the present, with what filtered probability, as known at T? | The stored regime series, with its model version and run | None beyond shaping the output | EI-14 |

- **`economic-dashboard`.**
  - For each series, it shows the latest value known at T and its observation date.
  - It shows the change over its native period, and year on year, both within one vintage.
  - It shows `age_days` and the series' availability: the date, and the release time where fafnir knows it, on which the value became available; its `vintage_source`; and the next scheduled release from the calendar.
  - For each composite, it shows the level, the change and the composite's vintage.
  - It flags values dated by a lag rule and any open data-quality flags.
  - It forms no overall verdict on the economy beyond counting what rose and what fell.
- **`recession-indicators`.** It reports four things, as known at T, and no probit (dropped at Gate B):
  - **The real-time Sahm rule.** It compares the three-month average of the unemployment rate with the lowest three-month average of the previous 12 months, and signals at 0.50 percentage point (Sahm, 2019, for the Hamilton Project), computed from `UNRATE` as known at T. The exact definition is checked against the source when the skill is written. The threshold was calibrated on revised data, and the report says so. FRED's `SAHMREALTIME` is the cross-check. fafnir's approved inventory does not include it, so the report states the cross-check as one the analyst can run, a `duk` vendor-mode read from FRED, and the skill runs it only on request, labelled as live vendor data that is not point in time. If `SAHMREALTIME` is later added through fafnir's add-series workflow, the skill reads it as of T instead.
  - **The term-spread inversion history as known at T.** `T10Y3M`, `T10Y2Y` and `T10YFF`, each shown as a condition at T: for example, the spread is inverted and has been for a stated number of months.
  - **The composites and the filtered regime probability**, as stored, with the composite vintage and the regime model version, or reported as not yet available.
  - **The measured lead/lag table.** Each indicator's median lead or lag at NBER peaks and troughs, with the number of turns and the method, from the registry's empirical classification records, which `duk macro series` serves (fafnir ADR 0033). It is labelled as measured on revised data. It is evidence for a classification, not a dating method.
  - Recessions are labelled from `USREC` with fafnir's flags, as fafnir ADR 0033 decides: as known at T where `USREC`'s vintages reach (from 2014); flagged `hindsight` before that and in any latest read; dated from NBER's announcement table once fafnir's EI-2 has read it. The skill computes no label dates of its own.
  - The output is descriptive. It never gives a probability of a future recession, and it never says a recession is coming.
- **`business-cycle-regime`.**
  - It reports the filtered probability of each regime at T, and says that it is filtered: each probability uses data to T only, from as-of panels, with the parameters re-estimated on an expanding window ending at T.
  - It reports the regime model version and the run it read.
  - It never presents smoothed probabilities as the present state; they use later data and are evaluation output.
  - It never shows a forward-projected probability: no next-period probability, no probability for any date after T, and no projection through the model's transition matrix. That would be a forecast (EI-R15).
  - NBER dates appear as labels only.

**Rules every skill follows.** From [ADR 0003](adr/0003-macro-research-domain.md):

- **Point in time, with an explicit as-of date.** Every read passes the as-of date T. A latest (revised) read is made only when the user asks for one, and it is labelled in the report and the JSON summary. It never stands in for an as-of read without saying so. `duk`'s CLI defaults to latest, so a skill never relies on the default.
- **The vintage, stated.** Each value carries its availability date and its `vintage_source`. Values dated by a lag rule are excluded by default and counted.
- **The next-session rule.** A value published on day d is used only for a session after d, as in fafnir's ADR 0032.
- **The lineage block**, reproduced in the report and the JSON summary, beside the house Source Ledger.
- **No forecasts (EI-R15).** A request for one is declined, and the skill says what it can report instead.
- **Data only through `duk macro`** or the MCP tools that wrap it. Never SQL, and never a vendor or dismal for a series fafnir stores. A series fafnir does not store is reported as not stored.
- **Gaps reported, never filled.**

**Relation to the top-down mode.**

- `equity-screening`'s top-down mode (0.3) is not built. It waits for fafnir's group views.
- When it is planned, it could draw on this domain for macro conditions as known at the screen's date: the panel state and, once EI-14 is done, the filtered regime probabilities. These would be cited inputs to tilts that screening computes from data or registers as assumptions. The "macro conditions (dismal)" in its mode description above would then be read through `duk macro` instead.
- This proposal does not commit to that, and designs no interface for it. The decision belongs to the plan for 0.3.

**Not here.**

- **fafnir** owns storage, vintages, the panels, the composites, data quality and the operations skill (`fafnir-indicators`).
- **fu** owns estimation: the regime model and the indicator diagnostics.
- **`fixed-income`** owns curve construction, with fit.
- **Later candidates** named at Gate A but not in v1:
  - `indicator-evaluation`, after fu's diagnostics (EI-7);
  - `cma-inputs`, whose arithmetic belongs to portable.
- **`equity-valuation`** keeps its dismal path (2.4) until a change of its own.

**Depends on.**

| Dependency | Milestone | Needed by |
|---|---|---|
| `duk macro`, the HTTP API reads and the MCP read tools, released (with the panels, EI-4, and their data-quality checks, EI-5) | EI-6 | All three |
| The three composites, with vintages | EI-13 | The composite sections of `economic-dashboard` and `recession-indicators` |
| The regime model, its first version reviewed by the owner, stored nightly and served | EI-14 | `business-cycle-regime`; the regime section of `recession-indicators` |
| NBER's announcement table, read by fafnir | EI-2 | `USREC` labels before 2014 dated as known at T in `recession-indicators`; until then they are flagged `hindsight` |
| The core load, complete and reviewed | EI-8 | Trying each skill on real data before release |

**Phases.** Each row is a pull request and a release of the named skill at 0.1.0.

| Step | Skill | Why this order |
|---|---|---|
| 1 (built, 0.1.0) | `economic-dashboard` (creates the domain) | Reads only. It proves the data path, the as-of rules and the lineage block. If EI-13 is not released by then, it reports the composites as not yet available, and a MINOR release adds them |
| 2 (built, 0.1.0) | `recession-indicators` | Adds the rule scripts and the evidence table on the same data path |
| 3 | `business-cycle-regime` | Waits on EI-14 and the owner's review of the first regime model version |

**Testing.** Synthetic `duk macro` answers go in `tests/fixtures/macro_research/`. Report wording is not snapshot-tested. Trigger and no-trigger cases join the domain's evaluation suite when R1 lands. Each skill gets:

- a light check that it runs on the fixtures and produces its expected sections;
- a leakage check: adding a vintage dated after T, and a revision published after T, must leave the output at T unchanged (EI-R3, EI-R10);
- a check that a latest read is labelled as one.

The rule scripts are also checked against values computed by hand.

**Exit checks for EI-10.**

- [ADR 0003](adr/0003-macro-research-domain.md) is accepted. Done at Gate B, 2026-12-06.
- The three skills are released at 0.1.0 or later through the existing automation, with `make check` green.
- Each skill's script gives the same JSON summary for the same fixtures and as-of date.
- Each skill passes its leakage check.
- Each output states:
  - the as-of date and whether the reads were as of that date or latest;
  - the vintage and `vintage_source` of each value;
  - the next-session rule;
  - the lineage block.
- Each skill declines a forecast request, on a recorded trial.
- Each skill was tried on real data after EI-8, on one as-of date before ALFRED's coverage and one after, and the report counted the values dated by a lag rule.
- The domain README lists the three skills.
- The three skills' descriptions exclude the requests of `equity-screening`, `fixed-income` and `factor-analysis`.
- This section marks the skills built.

#### Settled at Gate B

The owner approved Gate B on 2026-12-06 with one change: "Drop the probit; approve the rest of Gate B."

- **The probit is dropped.** No recession probit is built, in a skill, in fu or in fafnir. A probit gives the probability of a recession within a future horizon, which is a forecast under EI-R15, and EI-R15 stands. `recession-indicators` reports the four things above instead: the real-time Sahm rule with its `SAHMREALTIME` cross-check, the term-spread inversion history as known at T, the composites and the filtered regime probability, and the measured lead/lag table labelled as measured on revised data. A request for a recession probability is declined.
- **The lead/lag evidence** comes from fafnir. Its ADR 0033 has `duk macro series` serve each series' classification records, the empirical evidence included. The skill reads them there and never re-measures them.
- **The Sahm cross-check.** fafnir's approved inventory does not include `SAHMREALTIME`, so the cross-check is stated as one the analyst can run through `duk`'s FRED vendor mode, and run by the skill only on request and labelled as live vendor data.
- **`USREC` hindsight.** fafnir's ADR 0033 flags a label `hindsight` before `USREC`'s vintages begin (2014) and in any latest read, and dates the earlier labels from NBER's announcement table once its EI-2 has read it. The skills report the flag and compute no label dates.
- **No forward-projected probability.** `business-cycle-regime` shows only the filtered probability at T, never a next-period or later one.

**Issues.** On milestone [EI-10 · macro-research domain](https://github.com/rtrimble13/alpha-tango/milestone/1), labelled `skill-proposal`. Each issue holds the goal, acceptance criteria, dependencies, R-IDs, the files likely touched and the docs to update.

| Step | Issue | Skill |
|---|---|---|
| 1 | [#11](https://github.com/rtrimble13/alpha-tango/issues/11) Add economic-dashboard 0.1.0, creating the macro-research domain | `economic-dashboard` |
| 2 | [#12](https://github.com/rtrimble13/alpha-tango/issues/12) Add recession-indicators 0.1.0 | `recession-indicators` |
| 3 | [#13](https://github.com/rtrimble13/alpha-tango/issues/13) Add business-cycle-regime 0.1.0 | `business-cycle-regime` |

### Proposal: risk-and-forecasting

**Status.** One skill of four is built: `capital-market-assumptions` 0.1.0. The others are planned (VM-A13), not started. Accepted in [ADR 0004](adr/0004-risk-and-forecasting-domain.md). It is milestone VM-A13 of the forecast platform ("Operation Fafnir — Forecasts"), whose master roadmap is in fafnir: [operation-fafnir-forecasts-master-roadmap.md](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-fafnir-forecasts-master-roadmap.md). Milestone and requirement IDs below (VM-A9, RV12 and so on) are that roadmap's.

**What the platform is.** A new engine, `norn`, computes return and volatility estimates and forecasts from fafnir's data; fafnir stores them, scores every forecast against what happened, and serves them through `duk forecast`. Phase A covers:

- realized estimates;
- volatility forecasts: EWMA as the benchmark, GARCH(1,1)-t, GJR(1,1)-skew-t and HAR-RV, at 1–252 sessions, with VaR and expected shortfall at 95% and 99% for 1 and 10 days;
- security-return benchmarks (a James–Stein shrunk mean and a CAPM-implied return) at 21, 63, 126 and 252 sessions from month-end origins;
- capital market assumptions for asset classes, with an asset-class covariance;
- accuracy and fit diagnostics.

Phase B adds factor-based security risk and factor-implied expected returns after fu's backfill. Phase C adds inflation and growth inputs to the CMAs. Forecast origins start on 2001-01-02. Every row carries its run, and is `live` or `backfilled`.

**Skills and what each needs.** "Reads" are fafnir's forecast API, `duk forecast …`, or the HTTP API and MCP tools that serve the same reads.

| Skill | duk forecast reads | Status | RV-IDs |
|---|---|---|---|
| `volatility-outlook` | `vol`, `var`, `realized`, `accuracy`, `models`, `runs` | planned (VM-A13), not started ([#15](https://github.com/rtrimble13/alpha-tango/issues/15)) | RV12, RV13 |
| `capital-market-assumptions` | `cma`, `covariance`, `vol`, `accuracy`, `models`, `runs` | 0.1.0 built, not yet tried on a real run; the track record and the cross-check are still to come ([#16](https://github.com/rtrimble13/alpha-tango/issues/16)) | RV12, RV13 |
| `expected-return-review` | `returns`, `realized`, `accuracy`, `models`, `runs` | planned (VM-A13), not started ([#17](https://github.com/rtrimble13/alpha-tango/issues/17)) | RV12, RV13 |
| `forecast-model-health` | `runs`, `models`, `series`, `diagnostics`, `accuracy`; the forecast data-quality flags through fafnir's MCP ops profile | planned (VM-A13), not started ([#18](https://github.com/rtrimble13/alpha-tango/issues/18)) | RV3, RV6, RV12 |

**`volatility-outlook`** (planned (VM-A13), not started). *Inputs:* `duk forecast vol` for one security, aggregate or ETF, by model and horizon (`--horizon`, `--model`, `--level`, `--as-of`). `duk forecast var` for VaR and expected shortfall. `duk forecast realized` for the realized estimators over recent windows. `duk forecast accuracy` for that series' and its family's record against the EWMA benchmark. `models` and `runs` for provenance. *Outputs:* the term structure of each model's forecast beside the EWMA benchmark, as `duk` derives it from stored state, with volatility annualized by √252 where shown and the convention stated. The cap and blend that applies above 63 sessions is named. Also: VaR and expected shortfall, the realized estimates, which model is in production for the series and whether the stored forecast is a fallback, the accuracy record with live and backfilled shown separately, and a JSON summary. *Refuses:*

- to fill a missing, pending or flagged forecast with another model's, or a series the platform does not cover with anything;
- to derive a horizon or a VaR itself;
- range-based estimators for mutual-fund NAV bars;
- origins before 2001;
- to read a forecast with an origin after the as-of date;
- to advise a trade.

**`capital-market-assumptions`** (0.1.0 built: the table, its parts, the assumptions, the correlations and the checks. The track record and the cross-check are still to come). *Inputs:* `duk forecast cma` for each asset class's expected return at 3, 5 and 10 years, geometric and arithmetic, with its bands, building blocks and stated assumptions. `duk forecast covariance` for the asset-class covariance, Ledoit–Wolf and EWMA. `duk forecast vol --level` for asset-class volatility at the long horizons. `duk forecast accuracy` for the track record over rolling vintages. `models` and `runs`. *Outputs:*

- the CMA table, each class with both return forms and its band;
- the building blocks as stored: equity building blocks; Treasuries by yield and roll-down; cash;
- an Assumption Register that states the fixed inflation and real-growth assumptions as assumptions;
- the covariance, with correlations derived from it by the stated formula and labelled as derived;
- the reverse-optimization cross-check with its stated reference weights;
- the track record, without significance claims;
- a JSON summary.

*Refuses:*

- to report a class without a proxy (it is listed as absent);
- to splice proxies;
- to report a covariance the platform refused or flagged, or to repair one;
- to treat the fixed assumptions as forecasts;
- to turn the CMAs into an allocation, which is portable's `po` or `portfolio-management`'s work.

**`expected-return-review`** (planned (VM-A13), not started). *Inputs:* `duk forecast returns` for a security or a list. That is the James–Stein shrunk mean and the CAPM-implied return (rf + Vasicek β × ERP) at 21, 63, 126 and 252 sessions; in Phase B, also the factor-implied return. `duk forecast realized` for trailing returns. `duk forecast accuracy` for each benchmark's record against realized returns. `models` and `runs`. *Outputs:*

- each security's expected returns by horizon from the latest month-end origin at or before the as-of date;
- the stored components (β, ERP, risk-free rate), the realized context and the track record, with live and backfilled separately and the pending count stated;
- a JSON summary.

*Refuses:*

- to present a benchmark as an alpha forecast or a recommendation;
- to estimate a return for a security the platform does not cover;
- to use an origin after the as-of date;
- to score a pending target;
- to stand a Phase A benchmark in for a factor-implied return that is not yet served.

**`forecast-model-health`** (planned (VM-A13), not started). *Inputs:* `duk forecast runs` and `models` for the runs promoted and superseded. `duk forecast series` for the registry's active and retired series. `duk forecast diagnostics` for the fit diagnostics and the thresholds norn recorded as breached. `duk forecast accuracy` for each family against its benchmark by horizon: the stored statistics, VaR exception counts, and the fallback, pending and refused counts. The forecast data-quality flags come through fafnir's MCP ops profile, when it is available. *Outputs:*

- the latest runs and what fafnir serves;
- every recorded breach with its value and threshold;
- accuracy against the benchmarks for live and backfilled forecasts separately;
- the fallback, pending and refused counts and their change;
- the data-quality flags, or a statement that they were not read;
- a JSON summary.

*Refuses:*

- to add a threshold of its own or re-judge a stored one;
- to pool live and backfilled accuracy;
- to present an unread data-quality section as clean;
- to run, re-run, load, promote or purge anything (it names `fafnir-forecasts` or norn's skills);
- to review fu's own factor diagnostics, which are `factor-model-health`'s.

**Rules.** From [ADR 0004](adr/0004-risk-and-forecasting-domain.md):

- data through `duk forecast` or fafnir's API only, never SQL, the forecast store's files or norn's artifacts;
- nothing stored is recomputed; scripts shape, group and check, and apply only the platform's stated display conventions;
- every figure states its model name, version and configuration hash, its origin, the as-of date, its `run_id`, and whether it is live or backfilled;
- every skill states the known limitations that touch its output: live against backfilled, pending targets, fixed CMA assumptions, few independent long-horizon observations, scaled ten-day VaR, classes without a proxy;
- each skill has its own semantic version and release.

**Not here.** The platform's operations skills live with what they operate: `fafnir-forecasts` in fafnir; `add-series`, `retire-series` and `promote-model` in norn.

**Depends on.**

| Dependency | Milestone | Needed by |
|---|---|---|
| Scoring and diagnostics stored and loaded in fafnir | VM-A8 | All four; `forecast-model-health` most |
| `duk forecast`, released, with its as-of and provenance rules | VM-A9 | All four |
| The pilot backfill loaded | VM-A11 | Trying each skill on real data before release |
| Factor-based security risk; factor-implied returns | VM-B2, VM-B3 | The Phase B parts of `volatility-outlook` and `expected-return-review` (a MINOR release each) |
| Inflation and growth read by vintage | VM-C1, VM-C3 | Replacing `capital-market-assumptions`' fixed-assumption statement |

**Phases.** Each row is a pull request and a release of the named skills at 0.1.0.

| Step | Skills | Why this order |
|---|---|---|
| 1 | `volatility-outlook`, `forecast-model-health` | Daily families and the accuracy reads; they prove the data path and the provenance and pending rules |
| 2 | `expected-return-review`, `capital-market-assumptions` | Month-end families, asset classes and the covariance |

**Testing.** Light checks of each skill's scripts on synthetic `duk forecast --json` answers in `tests/fixtures/risk_and_forecasting/`, in the shapes fafnir's VM-A9 release returns. The fixtures include a pending target, a live and a backfilled row, a flagged input, a class without a proxy, and a second model version that must stop the skill. Each skill also gets one manual golden case on real data with a fixed as-of date. No snapshot tests of wording. Trigger and no-trigger cases join the domain's evaluation suite when R1 lands.

**Boundaries.**

- `market-risk` (in `risk-management`) covers a portfolio's VaR, expected shortfall and stress tests; the platform's stored forecasts for one series are here.
- `factor-risk-decomposition` splits risk into factor and specific parts; `volatility-outlook` reports the composed forecast as served.
- `factor-model-health` reviews fu's diagnostics; `forecast-model-health` reviews the forecast platform's, including its scores of fu's one-day risk forecasts.
- `technical-analysis` describes volatility indicators on a chart; it does not forecast.

**Scope and limits.** Common stock, ETFs and funds while they trade; aggregates (the market and point-in-time size buckets; SIC sectors once fafnir ADR 0028's history is loaded); the CMA asset classes that have a proxy. Origins from 2001-01-02. Prices are not bitemporal, so backfilled forecasts saw repaired data, and accuracy is reported for live and backfilled forecasts apart. Delisting returns are fu's imputation, and targets spanning a delisting stay pending until it is loaded. CMA inflation and real growth are fixed assumptions until Phase C. Each skill repeats the limits that touch its output.

### Proposal: portfolio-management

Decided in [ADR 0005](adr/0005-portfolio-management-domain.md), with optimization added by [ADR 0006](adr/0006-portfolio-optimization-skill.md). Skills that analyze and optimize a portfolio kept in [portable](https://github.com/rtrimble13/portable). portable computes every figure: `pt` keeps the book of record, `pert` measures performance and `po` optimizes. The skills choose and present those figures to one standard and compute none of them.

| Task (in `portfolio-analytics`) | Status | Reads |
|---|---|---|
| 1. Performance report: time-weighted and money-weighted returns, the portfolio against its benchmark, risk and risk-adjusted figures (Sharpe, Sortino, Calmar, beta, alpha, Treynor, M²), change in value, allocation against policy, after-tax returns (supplemental), and pert's charts of them; accounts in absolute terms; with the owner's IPS, the portfolio against it: benchmark, allocation against the SAA's ranges and corridors, ex-post limits, and returns beside the required return (§12) | 0.4.0 | `pt info`, `pt account list`, `pert periods`, `mwr`, `risk`, `summary`, `after-tax`, `chart` |
| 2. Holdings and concentration | Planned | `pt holdings` |
| 3. Attribution report: the active return split into allocation, selection, interaction and fees (Brinson-Fachler) over each period, by asset class and sector, and through each month; what each holding contributed, for the portfolio and each account; from 0.6.0, what US stocks held directly added beyond the US market, by factor; with pert's charts. HTML and PDF for this report and Task 1's | 0.6.0 | `pert attribution`, `contribution`, `factor-attribution`, `periods`; `pt info`, `account list`, `benchmark show` |

**Depends on.** portable 0.30.0 or later, and 0.50.0 for Task 3, 0.58.0 for its split by factor; the output schemas `periods-2.0`, `mwr-1.0`, `risk-1.2`, `summary-1.3`, `after-tax-1.2` and `chart-1.0`, and for Task 3 `attribution-1.1`, `contribution-1.1` and `factor-attribution-1.0`. A new major of any of them is a skill update.

| Task (in `portfolio-optimization`) | Status | Reads |
|---|---|---|
| 1. Target allocation: the method the IPS calls for (minimum variance, mean-variance, Black-Litterman, robust or resampled mean-variance, minimum CVaR, risk parity, HRP, maximum diversification, log utility), under the IPS's limits, with the frontier, each limit checked; the IPS read from `investment-policy` as the plan's `ips_file` from 0.2.0 | 0.2.0 | `po optimize`, `po frontier` |
| 2. Implementation: tax-aware trades to a target or the allocation policy, across accounts, with contributions, withdrawals and asset location; a proposal worse than not trading is withheld | 0.1.0 (the former `rebalancing` candidate) | `po rebalance`, `po propose`; `pt info`, `account list`, `holdings`, `allocation drift` |
| 3. Factor-aware construction | Planned, once `po` reads fafnir's factor covariance (portable ADR 0058) | `po` |

**Depends on** (optimization). portable 0.28.0 or later; the output schemas `po-optimize-1.5`, `po-frontier-1.3`, `po-propose-1.2` and `po-rebalance-1.2`.

**Found while building it**, for portable: in 0.30.1, HiGHS's presolve, reached through CVXPY, can make `po rebalance` and `po propose --tax-aware` return an answer worse than not trading with status optimal. The skill withholds such an answer (its D3 check); the fix belongs in portable.

| Task (in `investment-policy`) | Status | Reads |
|---|---|---|
| 1. Develop the IPS: the interview, the required return computed from the goals (D1), ability and willingness, every risk limit in a portable tool's convention, constraints, the SAA (owner-stated, or chosen by `portfolio-optimization` Task 1), tactical ranges, corridors and the policy benchmark; rendered as Markdown, HTML and PDF | 0.1.0 | `pt info`, `account list`, `allocation class list`, `allocation target show`, `allocation drift`, `benchmark show` |
| 2. Measure the SAA and apply it: the policy `.bmk` built by `bmk`, measured by `po frontier`, `risky vol` and `risky var` against the IPS's return and risk objectives; `apply.sh` for the owner (allocation policy, benchmark) and the constraints and limits files `po` and `portfolio-optimization` read | 0.1.0 | `bmk`, `po frontier`, `risky vol`, `risky var`; written by the owner: `pt allocation`, `pt benchmark` |
| 3. Check the book against the IPS: the stored policy and benchmark, drift against the ranges and corridors, the guidelines, each ex-ante limit on the book, each ex-post limit on the track record, the review date | 0.3.0 | `pt info`, `account list`, `allocation target show`, `allocation drift`, `holdings`, `benchmark show`, `risk-free show`, `pert risk`, `po frontier`, `risky var`, `risky vol` |

**Depends on** (investment policy). portable 0.34.0 or later; the output schemas `po-frontier-1`, `risky-vol-1` and `risky-var-1`, and for Task 3 `holdings-2`, `allocation-drift-1` and `risk-1`. The IPS file's schema is `ips/1.3`. `portfolio-optimization` 0.2.0 reads it through `derive`'s `optimization-ips/1.0` as its plan's `ips_file`, and `portfolio-analytics` 0.4.0 through `ips.json` and `build --ips`, its §12. Deferred, to revisit: a reference to the IPS from the `.port`, and tactical ranges in `pt allocation drift`.

| Task (spending plan, Operation Longevity Planning) | Status | Reads |
|---|---|---|
| 1. The yearly spending plan by ARVA (Sharkansky 2025, *FAJ* 81:4): the owner's floor of essential spending from beans' schedule, a TIPS ladder for it built by fit, the sleeve's target from `po`, the year's budget from `spend`, and the withdrawal raised by `po rebalance --raise`; the plan presented with its inputs' hashes, its `d` and its source, and the notes `spend` carries | Planned (LP-9, [#47](https://github.com/rtrimble13/alpha-tango/issues/47)) | `beans economic` (the schedule, beans#56), fit (the ladder file), `po optimize`, `spend budget`, `po rebalance --raise` |

**Spending plan.** The owner approved [Operation Longevity Planning](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-longevity-master-roadmap.md) on 2026-12-19, and decided that this domain runs the ARVA analysis. portable computes the plan in `spend` ([portable ADR 0068](https://github.com/rtrimble13/portable/blob/main/docs/adr/0068-spend-the-arva-budget.md)). portable does not call beans or fit; the skill chains them. Each tool writes a file that the next reads by path, and `duk` stays the only route to fafnir. The skill computes no figure itself. The owner placed it in this domain. Its ADR at LP-9 settles which skill holds it, and how it meets `financial-plan` in `wealth-planning` ([ADR 0009](adr/0009-wealth-planning-domain.md)), which tests the same household's goals against the same balance sheet and hands over to the IPS. The spending plan starts where that hand-over ends: the floor is the plan's essential goals, and the budget is what the book can pay each year. A first version needs portable's LP-4 ([portable#126](https://github.com/rtrimble13/portable/issues/126), the floor), [beans#56](https://github.com/rtrimble13/beans/issues/56) and fit's LP-6 ([fit#12](https://github.com/rtrimble13/fit/issues/12)). The whole needs portable's LP-7 ([portable#127](https://github.com/rtrimble13/portable/issues/127), TIPS in the book) and LP-8 ([portable#128](https://github.com/rtrimble13/portable/issues/128), the confidence check). Gate G4 is the owner's review of the whole plan through the skill.

**Possible requests to portable**, none needed for 0.3.0:

- benchmarks assigned to accounts, for account-level relative figures;
- `pert summary` for one account;
- volatility over windows other than 36 months (12 or 60 months, or since inception), which portable ADR 0065 deferred. Beta, Jensen's alpha, Sortino, Treynor, M² and Calmar, asked for here, arrived in portable 0.29.0 and are in `portfolio-analytics` 0.2.0;
- an option for `pert mwr` to refuse a `--from` before the track record, as `pert periods` does, instead of starting the window at the record's first day. The skill refuses such windows itself (M.5).

**Not here.**

- Factor attribution and exposures: `factor-analysis`.
- Forecasts and capital-market assumptions: `risk-and-forecasting`.
- Forecasts for `po`'s expected returns: `risk-and-forecasting`, and portable once it reads fafnir's forecast platform (portable ADR 0063).

### Proposal: risk-management

Decided in [ADR 0010](adr/0010-risk-management-domain.md). Skills that say what a portfolio could lose. portable's `risky` computes every figure, from the holdings in a `.port` file.

| Task (in `market-risk`) | Status | Reads |
|---|---|---|
| 1. Risk report: exposure and concentration, volatility and its sources, value at risk and expected shortfall with a backtest, drawdown and tail dependence, stress tests and replays, factors, bonds and options, the IPS's ex-ante limits; with risky's charts, as HTML and PDF | 0.1.0 | `risky exposure`, `vol`, `var`, `backtest`, `drawdown`, `tail`, `stress`, `factors`, `factor-risk`, `duration`, `greeks`; `pt info`, `holdings`, `instrument` |
| 2. What changed: two risk reports of one portfolio side by side, and the holdings behind the difference | Candidate | two `report.json` files |

**Depends on.** portable 0.51.0 or later; the output schemas `risky-exposure-1.2`, `risky-vol-1.1`, `risky-var-1.2`, `risky-backtest-1.2`, `risky-drawdown-1.1`, `risky-tail-1.1`, `risky-stress-1.2`, `risky-factors-1.1`, `risky-factor-risk-1.1`, `risky-duration-1.1` and `risky-greeks-1.1`. A new major of any of them is a skill update.

**Possible requests to portable**, none needed for 0.1.0:

- volatility and value at risk for a portfolio that holds options, by revaluing them over past days;
- effective duration of a bond fund, as the owner states it from a source, so that a rate scenario moves it.

**Not here.**

- What a portfolio earned, and its realized risk: `portfolio-management`.
- Factor risk of fafnir's own model portfolios: `factor-analysis`.
- Stored forecasts for one series: `risk-and-forecasting`.

## Tooling strategy

The skills rely on four tools, and the `factor-analysis` skills on a fifth. This is the agreed division of labor, as of 2026-11-25; the fu row was added on 2026-12-02. fafnir facts were checked at `632e8a6`.

| Tool | Role | Changes |
|---|---|---|
| **duk** (fafnir's CLI) | Reads the warehouse, locally or over fafnir's HTTP API. The same functions back the fafnir MCP read tools. | Gains `duk sc`. Loses `ti`, `yc` and FMP in `ls`. Keeps vendor reconciliation reads and `rc`. Approved at Gate B (EI-6, 2026-12-06): gains `duk macro`, the point-in-time read of economic indicators that the `macro-research` skills use ([ADR 0003](adr/0003-macro-research-domain.md)). |
| **fit** | Fixed-income computation | Takes over Treasury-curve work from `duk yc` |
| **technical-analysis tool** (new, standalone) | Indicators computed on price series | Replaces `duk ti` |
| **dismal** | Macro and rates data | Unchanged. Approved at Gate B (2026-12-06): the `macro-research` skills read stored indicators through `duk macro`, not dismal; `equity-valuation` keeps its dismal path for now |
| **fu** (new, from the factor platform) | Factor modeling: the calculations behind attribution, risk decomposition and candidate-factor evaluation | Used only by the `factor-analysis` skills ([ADR 0002](adr/0002-factor-analysis-domain.md)) |

### duk after the change

| | |
|---|---|
| **Warehouse reads** | Every command, with `-S db` as the default |
| **Vendor reads** | `ph` and `mc` only, through an explicit `-S fmp` or `-S sharadar`, in the CLI only |
| **Computation** | `rc`, frozen at return transforms |
| **Added** | `duk sc`, and a matching MCP `factor_screen` tool ([equity-screening](#proposal-equity-screening)). Later, from the factor platform: `duk factor …`, the factor read API ([factor-analysis](#proposal-factor-analysis)) |
| **Removed** | `ti` (to the technical-analysis tool); `yc` and its FMP fallback (to fit); `ls -S fmp`, FMP's lists and the FMP-only dividend filter, which the panel's derived `dividend_yield_ttm` replaces; FMP identifier search |

Rules that go with this:

- **Vendor reads exist for reconciliation.** `scripts/reconcile.sh` uses them, and so does `equity-valuation` Phase 2's `duk -S sharadar ph` check. duk shapes every source into the same frame, so a check is a diff of two duk outputs.
  - A vendor is read only when `-S` names it. No command falls back to a vendor.
  - Vendor reads are never served over the HTTP API or MCP. API keys stay on the client, and agents read only the warehouse.
  - Identity is resolved with `-S db`, and the ticker is then passed to the vendor.
  - Both vendors stay while both subscriptions run, because they catch different errors. A Sharadar read checks the warehouse against its own feed; FMP is an independent second source.
- **`rc` is frozen at return transforms.** Volatility, Sharpe ratio, drawdown and indicators belong to the technical-analysis tool. Total returns come from adjusted closes, which already include dividends, so dividends are never added again.
- **A conformance fixture keeps the two return implementations in step.** It is a CSV of prices with the expected output of every return type, including annualization over 252 and 12 periods, and both duk's and the technical-analysis tool's test suites run it. duk annualizes over 252 periods by default, compounding simple returns and scaling log returns; a tool that chose differently would fail the fixture.
- **Deprecate before removing.** `ls -S fmp` warns for one release before it goes.
- **Coverage is U.S.-listed for now.** New warehouse objects keep currency explicit: thresholds in the trading currency, labelled, and filtered to USD-traded securities for now. If non-U.S. coverage is needed later, it comes from a vendor loaded into the warehouse with tracked provenance (ADR 0015), not from a vendor screener in duk.

### Follow-ups in alpha-tango, timed with the duk release

| ID | Change | Bump |
|---|---|---|
| T1 | `equity-valuation` tool map (a later MINOR, timed with duk 4.0.0; 2.2.0 went to T2 and T3): drop the `duk yc` row, since curve work is already fit's. Drop `duk ti` from the "Returns and indicators" row, since no module uses indicators. Keep `duk rc` and Phase 2's `duk -S sharadar ph`. | MINOR: the tool map changes, outputs don't |
| T2 | `equity-valuation` B.1: once `factor_screen` ships, peer screens may use it beside `screen_securities`. **Applied in 2.2.0.** | MINOR |
| T3 | `equity-valuation` description: add "Not for screening a universe" when `equity-screening` ships. **Applied in 2.2.0.** | MINOR |

## Repository enhancements

| ID | Enhancement | Why | Notes |
|---|---|---|---|
| R1 | **Evaluation suites** per domain under `evals/`, run with `claude plugin eval` | Today CI checks structure only. Evals check whether a skill triggers on the right requests, and whether its outputs meet the standard. Comparing a run with and without the plugin shows what the skill adds. | Start with trigger and no-trigger cases. Then add golden cases with a fixed as-of date and graders for the QA checklist. Runs cost tokens, so run on demand or nightly, not on every PR. |
| R2 | **Reviewer subagent** shipped in the `equity-research` plugin | equity-valuation already calls for "a separate reviewer agent" for high-stakes work. Shipping one makes that review repeatable. | A Claude Code agent definition listed in the plugin entry. It reruns Section 8 and recomputes the summary from the saved script and data. |
| R3 | **Shared, tested calculation library** | Prime directive 5 sends all arithmetic to code, but every engagement writes that code from scratch. A tested library removes a large source of variance and error, and saves tokens. | Per-skill `scripts/` first, for example WACC, DCF with stub and mid-year handling, LMDI DuPont attribution, TTM contiguity, harmonic means, beta regression, treasury-stock iteration. Promote to a shared package once two skills need the same code. |
| R4 | **JSON Schemas for machine-readable outputs** | Turns `equity-valuation-report/1.1` into something a tool can check, in the QA phase and in downstream systems. | `assets/report.schema.json`, plus a validation script that the skill runs before reporting |
| R5 | **Release provenance** | Lets users verify that a release zip was built by this repository's workflow | Add `actions/attest-build-provenance` to the release job |
| R6 | **Documentation site** | Search and navigation once there are several domains | MkDocs or GitHub Pages built from `docs/` and each skill's README |
| R7 | **Per-domain code owners** | Methodology review by someone who knows the domain | Extend `.github/CODEOWNERS` as domains gain maintainers |
| R8 | **House configuration** | Several skills will need firm-level settings: rating vocabulary, house ERP, approved vendors, output folder | A documented config file (for example `.alpha-tango/config.yaml` in the user's project) that skills read during intake. See E8. |
| R9 | **Shared reference files** | `equity-screening` and `equity-valuation` share fafnir's data rules, factor definitions and peer statistics. Copies kept by hand drift apart. | **Interim (applied):** `equity-screening` 0.1.0 carries a word-for-word copy of `equity-valuation` 2.3, between `shared-copy` markers. Both are changed in the same pull request. Proposal below. |

### R9 proposal: shared reference files

The interim copy works for one shared section and two skills. It will not scale to the next shared section or the next skill. Proposed:

1. **One source per domain.** Shared text lives once in `skills/<domain>/_shared/`, for example `skills/equity-research/_shared/fafnir-data-rules.md`. The folder has no SKILL.md, so it is not a skill, and is never packaged on its own.
2. **Markers in each copy.** A skill includes it between `<!-- shared-copy: begin <domain>/_shared/<file> -->` and `<!-- shared-copy: end -->`, as `equity-screening` does now. The text between the markers is the source's, byte for byte. Each skill keeps its own heading and its own note on what the copy is.
3. **`skillkit sync-shared`** rewrites every marked block from its source. `make catalog` runs it, so the pre-commit hook keeps copies current.
4. **`skillkit validate`** fails when a marked block differs from its source, naming the skill and the file. A skill stays self-contained, because the copy is in its folder and in its zip.
5. **Versions.** A change to a shared source changes every skill that copies it, so the version gate applies to each one. The bump is each skill's own: a definition that moves outputs is MAJOR for a skill that uses it, and PATCH for one that only cites it.
6. **Migration.** Move `equity-valuation` 2.3 into `_shared/fafnir-data-rules.md`. Mark the block in both skills. Expect no text change, so no version bump in either.

Cost: one source folder per domain, about 60 lines in `skillkit` with tests, and a rule in authoring-skills.md. Proposed as its own pull request. It changes the tooling, not a skill.

## Proposed changes to equity-valuation

A review of the 1.0.0 text found the items below. Each changes methodology or behavior and needed the author's decision, and each lists the version bump it needs. The 1.0.0 release itself only fixed a broken cross-reference and Markdown rendering. See the [changelog](../skills/equity-research/equity-valuation/CHANGELOG.md) for what each release changed. Tool-related follow-ups are T1 to T3 under [Tooling strategy](#tooling-strategy).

| Status | Items |
|---|---|
| **Applied in 2.0.0** | E1 to E4 (methodology) |
| **Applied in 2.1.0** | E5 (description scope), E7 (skill version in reports) |
| **Applied in 2.2.0** | E12 (`feedFrozenOn` defined), with T2 and T3 |
| Open | E6, E8 to E11, E13, E14 |

### Methodology (applied in 2.0.0)

| ID | Where | Observation | Proposal | Bump |
|---|---|---|---|---|
| E1 | D.2 | `FFO = CFO − ΔNWC`, but Phase 4 defines ΔNWC as NWC_t − NWC_t−1. An increase in working capital lowers CFO, so FFO (cash flow before working-capital changes) is CFO **+** ΔNWC under that definition. | Use CFO + ΔNWC. Better still, use CFO less the cash-flow statement's working-capital lines from the filing: the balance-sheet ΔNWC includes acquisition and FX effects that CFO does not. | MAJOR (moves FFO/debt) |
| E2 | A.4 | Under the mid-year convention, the explicit flows are discounted at t − 0.5, but the perpetuity-growth terminal value is discounted at N. A Gordon TV built from FCFF_{N+1} assumes year-end flows, so this understates TV by a factor of about (1 + WACC)^0.5, roughly 4% at an 8% WACC, on the largest part of the value. | State the TV timing explicitly. Discount the perpetuity-growth TV at N − 0.5 under the mid-year convention, and an exit-multiple TV at N. | MAJOR (moves values) |
| E3 | A.5 vs A.3 | A.3 makes mid-year discounting the default, but the FCFE formula in A.5 uses end-of-year exponents. | Align A.5 with A.3, or state why FCFE differs | MAJOR |
| E4 | C.1, Section 8, Section 11 | Log attribution `ln ROE = Σ ln factor_i` fails when any factor is zero or negative: a loss year, a tax benefit, EBT < 0 with EBIT > 0. Its terms also sum to ln(ROE₁/ROE₀), not to ΔROE, which the QA checklist requires. | Scale the log contributions by the logarithmic mean L = ΔROE / ln(ROE₁/ROE₀) (LMDI), so that they sum to ΔROE in points. When a factor is ≤ 0, fall back to Shapley (average sequential substitution) and disclose it. | MINOR |

### Behavior and triggering (E5 and E7 applied in 2.1.0)

| ID | Where | Observation | Proposal | Bump |
|---|---|---|---|---|
| E5 | Frontmatter `description` | "Fixed-income work (Treasury curve construction …) runs in fit" can make the skill load for standalone bond or curve requests. Those will belong to a future `fixed-income` skill. | Reword it as inputs to the equity work: "uses fit to build the Treasury curve and value the company's own debt." Optionally add "Not for standalone bond or curve analysis." | MINOR |
| E6 | Phase 0 | "If any of the first three are missing or ambiguous, ask", but the third row (as-of date) has a default of "Today". | Ask only for company and task. Default the as-of date to today, and ask only when the request implies a historical date ambiguously. | PATCH |
| E7 | Section 9.8, Appendix F | The report records tool versions but not the skill version, so reports made under different skill versions can't be told apart. | Add `"generator": {"skill": "equity-valuation", "version": "<metadata.version>"}` to the JSON (schema 1.1) and list it in Appendix F | MINOR |
| E8 | Prime directive 9, Phase 0 | "The vocabulary the user has configured" has no defined configuration mechanism. The same is true of a house ERP and approved Tier 4 vendors. | Define where house settings come from (R8). Until then, say "the vocabulary the user specifies in the request or project instructions". | MINOR |
| E9 | Phase 3, Phase 7 | Outputs go to "the working directory", with no layout, so repeated runs can overwrite each other. | Standard layout `reports/<TICKER>/<as-of>/` with `report.md`, `model.py`, `data/` and `summary.json` | MINOR |
| E10 | Phase 0 | Tool availability is discovered mid-workflow (`dismal doctor` in 2.4, `fit --version` in 2.5), so a long engagement can fail late. On claude.ai none of the tools exist. | Add a preflight step to Phase 0: check fafnir (MCP or `duk`), `dismal doctor`, `fit --version` and web access, then report which routes are available before starting. A small script in `scripts/` could do this. | MINOR |

### Clarity

| ID | Where | Observation | Proposal | Bump |
|---|---|---|---|---|
| E11 | 9.7 | The confidence rubric defines only High and Low columns. | Add a Medium column, or define Medium as "neither High nor Low" | PATCH |
| E12 | B.1 | **Applied in 2.2.0.** `feedFrozenOn` is used as a peer screen but is not defined, and the tool that returns it is not named. | Define it in B.1: it is fafnir's own column (ADR 0020), the last session the warehouse holds for a security no vendor feeds. `screen_securities` returns it, from `mart.security_latest` joined to `mart.v_security_profile`; this was checked against fafnir at `632e8a6`. | PATCH |
| E13 | 2.5 and 9.8 | fit reports rates in percent, while the JSON summary uses decimals | Add a Section 8 checklist item: fit percent outputs are converted to decimals in the JSON summary | PATCH |
| E14 | A.2.3 | Bottom-up beta unlevers with D/E but doesn't adjust for peers' cash holdings | Optionally use Damodaran's cash-adjusted unlevered beta, β_U / (1 − cash/firm value), for cash-rich peers, stated as a choice | MINOR |
