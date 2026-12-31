# Changelog: repository

Changes to the repository's structure, tooling, CI and documentation, by date. Each skill has its own versioned `CHANGELOG.md` in its folder. Find them through the [skill catalog](skills/README.md).

## 2026-12-31

### Changed

- [Financial plan SOP](docs/sop/financial-plan-sop.md) 1.2: a cost that the economic balance sheet leaves out is counted in the plan, or listed with the reason. No policy changes.
- [Investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 2.1: the client signs a page in plain words, each workplace plan's funds and rules are collected, and costs that the plan does not count are weighed. No policy changes. In force with 2.0.
- [Client onboarding SOP](docs/sop/client-onboarding-sop.md) 1.1: signed custodian forms are compared before they are sent, trading authority has a start in writing or a hold, and an account in transfer does not hold up the others. Two new exceptions. No policy changes.
- [Economic balance sheet SOP](docs/sop/economic-balance-sheet-sop.md) 1.4: how to date the tax on retirement accounts, and three costs that have no line. Its example is worked out again with beans 1.7.1, which it now needs. No policy changes.
- [Portfolio implementation SOP](docs/sop/portfolio-implementation-sop.md) 1.1: instructions to the client for accounts the firm only advises on, and what a workplace plan buys by itself. No policy changes.

## 2026-12-30

### Added

- `portfolio-analytics` 0.5.0 ([changelog](skills/portfolio-management/portfolio-analytics/CHANGELOG.md)): the attribution report, why a portfolio beat or trailed its benchmark and what each holding contributed, on portable 0.50.0; and both its reports as one HTML file and a PDF.
- [Specimen client documents](docs/sop/specimens/README.md) for a firm that does not exist: relationship summary, brochure, brochure supplement, privacy notice, advisory agreement, and the list of versions the `client-onboarding` skill reads. `scripts/specimens.py` prints them with "SPECIMEN" on every page. They are for testing on invented households only.

### Changed

- [The client folder](docs/sop/client-folder.md#invented-clients): an exception to rule 3. Folders of invented clients, with codes from C901, may be kept in `portable/docs/case-studies/`.

- [Capital market assumptions SOP](docs/sop/capital-market-assumptions-sop.md) 1.0 and [client onboarding SOP](docs/sop/client-onboarding-sop.md) 1.0, approved and in force. Nothing in their policies, steps or records changes from the approved drafts.
- [Financial plan SOP](docs/sop/financial-plan-sop.md) 1.1, [investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 1.3 and [asset allocation SOP](docs/sop/asset-allocation-sop.md) 1.2: the steps that use an expected return take it from the set in use, the one set the firm has released. No policy changes.
- [The client folder](docs/sop/client-folder.md) lists the records of the two new SOPs.
- [Investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 2.0: a client is no longer asked for the largest loss they could live with. The firm calculates the limit from the plan, and only a written reason that the CCO approves goes above it (P6, P24, P25). [Asset allocation SOP](docs/sop/asset-allocation-sop.md) 1.3, the [terminology](docs/sop/sop-terminology.md) and the specimen brochure follow. In force when the CCO approves it.

## 2026-12-29

### Added

- [Client onboarding SOP](docs/sop/client-onboarding-sop.md) 0.1, a draft that is not in force: deciding whether to accept a client, disclosures and the agreement, identity, one request for documents, advice on moving accounts, opening the books, and the check before the first trade. The [terminology](docs/sop/sop-terminology.md#becoming-a-client) has nine new terms. 0.2 uses the new skill.
- [`client-onboarding`](skills/wealth-planning/client-onboarding/README.md) 0.1.0, in the `wealth-planning` domain: the client's folder, the disclosures and the first day the agreement may be signed, one document request, the promised dates, and the check before the first trade.

### Changed

- [Portfolio implementation SOP](docs/sop/portfolio-implementation-sop.md) 1.0, approved and in force. Nothing in its policy, steps or records changes from 0.3.
- [Investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 1.2 and [asset allocation SOP](docs/sop/asset-allocation-sop.md) 1.1: step D3 of each points to it. No policy changes.

## 2026-12-28

### Added

- [`capital-market-assumptions`](skills/risk-and-forecasting/capital-market-assumptions/README.md) 0.1.0 and the `risk-and-forecasting` domain ([ADR 0004](docs/adr/0004-risk-and-forecasting-domain.md)): the firm's quarterly set of expected returns, volatilities and correlations, saved as fafnir serves it, checked, explained, released and watched.
- `financial-plan` 0.4.0 ([changelog](skills/wealth-planning/financial-plan/CHANGELOG.md)) and `investment-policy` 0.10.0 ([changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): a set may be used to the end of the fourth month after its own, and each estimated return has a range beside it.
- [Capital market assumptions SOP](docs/sop/capital-market-assumptions-sop.md) 0.3, a draft that is not in force: approving the method behind the firm's expected returns, and releasing, checking, watching and correcting each quarter's figures.
- [Portfolio implementation SOP](docs/sop/portfolio-implementation-sop.md) 0.1, a draft that is not in force: the trade plan and its tax choices, review, placing orders, recording and checking the fills, and trade errors. 0.2 uses what `portfolio-optimization` 0.3.0 added. 0.3 corrects how the tax choices are compared.
- `portfolio-optimization` 0.4.0 ([changelog](skills/portfolio-management/portfolio-optimization/CHANGELOG.md)): other tax settings can be compared with the IPS's own, and an IPS that names a fund for cash no longer stops a rebalance.
- [The client folder](docs/sop/client-folder.md), proposed and not in force: how a client's files are named and arranged, homes for the records the SOPs leave open, contact notes, and how a finished folder is filed.
- `portfolio-optimization` 0.3.0 ([changelog](skills/portfolio-management/portfolio-optimization/CHANGELOG.md)): the proposals beside not trading, an order list, a rehearsal on a copy of the book, and the fills compared with the orders.

### Changed

- [The client folder](docs/sop/client-folder.md), approved and in force. Nothing in the standard changes.
- [Asset allocation SOP](docs/sop/asset-allocation-sop.md) 1.0, approved and in force. Nothing in its policy, steps or records changes from 0.6.

## 2026-12-27

### Changed

- `investment-policy` 0.9.0 ([changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): the optimizer reads fafnir's volatility forecasts and correlations, with portable 0.37.0. [Asset allocation SOP](docs/sop/asset-allocation-sop.md) 0.6, still a draft, uses it.
- `investment-policy` 0.8.0 ([changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): the optimizer compares all stock classes on forecasts made the same way, and a past average is refused as a forecast.
- [Asset allocation SOP](docs/sop/asset-allocation-sop.md) 0.5, still a draft, uses it. The COO approved 0.4 on 2026-12-27. No policy changes.
- [Investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 1.1: step B4 points to the asset allocation SOP. No policy changes.
- [Investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 1.0, approved and in force. Nothing in its policy, steps or records changes from 0.4.

## 2026-12-25

### Added

- [Asset allocation SOP](docs/sop/asset-allocation-sop.md) 0.1, a draft that is not in force: the firm's asset classes, a client's candidate mixes, tilts, monthly drift checks and reassessment. 0.2 records the owner's decisions on its policies, and adds intermediate Treasuries, municipal bonds and commodities to the class list. 0.3 runs on `investment-policy` 0.7.0. 0.4 divides each mix by the firm's own forecasts with a robust optimizer, and uses no index weights.
- `investment-policy` 0.7.0 ([changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): the firm's asset classes as one file, expected returns borrowed and marked for the classes fafnir gives none, and candidate mixes divided by `po` from the firm's forecasts and measured by the skill.
- [`economic-dashboard`](skills/macro-research/economic-dashboard/README.md) 0.1.0 and the `macro-research` domain ([ADR 0003](docs/adr/0003-macro-research-domain.md)): the leading, coincident and lagging indicators and their composites as known at a date, with no forecast. Its tests ask a synthetic store the same question before and after later news arrives.
- [`recession-indicators`](skills/macro-research/recession-indicators/README.md) 0.1.0: the real-time Sahm rule, term-spread inversions, claims, composites, regime, recession labels and measured leads and lags as known at a date, with no probability of a future recession.
- `investment-policy` 0.6.0 ([changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)) and `financial-plan` 0.3.0 ([changelog](skills/wealth-planning/financial-plan/CHANGELOG.md)): a plan and its IPS share inflation, costs, dates and returns without retyping, and a difference is refused.
- `investment-policy` 0.5.0 ([changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): the candidate mixes side by side, and who prepared and reviewed the IPS. A final IPS must hold them, and the three losses.

### Changed

- [Investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 0.3 and 0.4, still a draft: it uses what `investment-policy` 0.5.0 and 0.6.0 and `financial-plan` 0.3.0 added. No policy changes. The COO approved 0.3 on 2026-12-25.

- [Economic balance sheet SOP](docs/sop/economic-balance-sheet-sop.md) 1.3: the skill in beans 1.6.0 now does the scenarios, the report, the roll-forward and the check against portable. No policy changes.
- [Economic balance sheet SOP](docs/sop/economic-balance-sheet-sop.md) 1.2: corrects the example's result for the loss of the higher earner, from −157 to −37 thousand, and states what it assumes. No policy changes.
- [Economic balance sheet SOP](docs/sop/economic-balance-sheet-sop.md) 1.1: steps A5, B3 and F4 drop the workarounds that beans 1.5.0 makes unnecessary. No policy changes.
- [Economic balance sheet SOP](docs/sop/economic-balance-sheet-sop.md) 1.0 and [financial plan SOP](docs/sop/financial-plan-sop.md) 1.0, approved and in force. Nothing in their policy, steps or records changes from 0.5.

## 2026-12-23

### Added

- The foundation for standard operating procedures in `docs/sop/`: an [index](docs/sop/README.md) with the operating model and the planned SOPs, [authoring guidelines](docs/sop/sop-guidelines.md) and a shared [terminology](docs/sop/sop-terminology.md), with a template in `templates/sop/`.
- [Economic balance sheet SOP](docs/sop/economic-balance-sheet-sop.md) 0.1, a draft that is not in force: building the economic balance sheet with beans, testing it with standard scenarios, and updating it, with the gaps found in the `beans-economic` skill. 0.4 records the owner's decisions on the discount rate, scenarios and update timing, and links the issues filed for the gaps. 0.5 says how reviews and approvals work when one person is CEO, COO and CCO. It is not in force until the CCO approves it.
- [What the SOPs assume](docs/sop/README.md#what-the-sops-assume): SEC registration, and one person as CEO, COO and CCO, with the controls that stand in for a second person.
- [Financial plan SOP](docs/sop/financial-plan-sop.md) 0.1, a draft that is not in force: setting goals with the client, testing them year by year against the economic balance sheet, recommending actions and following them up. 0.3 records the owner's decisions on its policies. 0.4 runs on the `financial-plan` skill, and is approved by the COO. 0.5 tests Secure after the advisory fee and fund costs.
- [`financial-plan`](skills/wealth-planning/financial-plan/README.md) 0.1.0 and the `wealth-planning` domain, with [ADR 0009](docs/adr/0009-wealth-planning-domain.md), accepted by the owner: the skill the financial plan SOP runs on.
- [Investment policy statement SOP](docs/sop/investment-policy-statement-sop.md) 0.1, a draft that is not in force: setting the required return and risk tolerance, choosing the mix with the client, approval, and checking the portfolio against the policy. It uses the firm's own risk questionnaire for willingness, and the financial plan for capacity. 0.2 records the owner's decisions on its policies.
- `investment-policy` 0.4.0 ([changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): the firm's risk questionnaire, and the client's three losses compared in dollars. `financial-plan` 0.2.0 ([changelog](skills/wealth-planning/financial-plan/CHANGELOG.md)): capacity for loss, and Secure tested after the advisory fee and fund costs.
- [SOP roadmap](docs/sop/roadmap.md): the SOP work as a tracked project, `project:sops`, with one milestone for each SOP.
- [ADR 0008](docs/adr/0008-standard-operating-procedures.md), accepted by the owner: SOPs set policy, sequence and approvals, skills implement them, and tools define their figures.

### Changed

- [Authoring skills](docs/authoring-skills.md): a change to a skill checks the SOPs that name it.
- CI compares skill versions with the base commit, not the base branch, so a stacked pull request passes after the one below it merges and its branch is deleted.

## 2026-12-21

### Changed

- [ADR 0005](docs/adr/0005-portfolio-management-domain.md) and [ADR 0006](docs/adr/0006-portfolio-optimization-skill.md) accepted by the owner: both were still marked proposed, though `portfolio-analytics` (0.1.0 to 0.4.0) and `portfolio-optimization` (0.1.0, 0.2.0) shipped on them. The ADR index and the roadmap say so.

## 2026-12-15

### Changed

- `investment-policy` 0.3.0 (see [its changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): Task 3, `collect` and `check`, sets the `.port` and the book against the IPS: policy, allocation against the ranges and corridors, benchmark, accounts, guidelines and each risk limit measured by portable on the book. An approved vehicle is now exempt from the single-security cap in what `derive` writes.
- `tests/test_portfolio_optimization.py`: the sample IPS states no `max_weight` now that its vehicles are exempt.
- Roadmap: the IPS skill's Task 3 is built.

### Added

- `tests/fixtures/portfolio_management/ips/check/`: real `pt`, `pert`, `po` and `risky` answers on a household `.port` of fictional funds, with `ips-check.toml` and `make_check_fixture.py`, which regenerates them.

## 2026-12-14

### Changed

- `portfolio-optimization` 0.2.0 (see [its changelog](skills/portfolio-management/portfolio-optimization/CHANGELOG.md)): a plan may name the IPS kept with `investment-policy` as its `ips_file`. The IPS's elements, limits, parameters, holds and vehicles fill the plan; a plan that loosens a limit or contradicts a parameter is refused. Plan schema 1.1, report schema 1.1.
- `portfolio-analytics` 0.4.0 (see [its changelog](skills/portfolio-management/portfolio-analytics/CHANGELOG.md)): `build --ips` adds §12, the total portfolio against its IPS: the benchmark, allocation against the SAA's ranges and corridors, the ex-post risk limits and the returns earned beside the required return, each a comparison and none linked. Report schema 1.2; sections from 12 on are renumbered.
- `investment-policy` 0.2.0 (see [its changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): the file `derive` writes for `portfolio-optimization` is `optimization-ips/1.0`, with the IPS's elements and status. Task 3 moves to 0.3.0.
- Roadmap: the `portfolio-management` proposal adds the IPS skill's tasks and dependencies, and its consumers are built.

### Added

- `investment-policy` 0.1.0 in `portfolio-management` (see [its changelog](skills/portfolio-management/investment-policy/CHANGELOG.md)): the investment policy statement, developed by interview to the CFA Program's framework and kept as an `ips/1.0` TOML file. It computes the required return, renders the IPS as Markdown, HTML and PDF, measures the SAA through a policy `.bmk` with `po frontier`, `risky vol` and `risky var`, and writes the script the owner runs to set the allocation policy and benchmark in their `.port` (portable 0.34.0 or later).
- [ADR 0007](docs/adr/0007-investment-policy-skill.md), accepted: the IPS skill lives here, not in portable; no new portable CLI; the TOML file is the record and every figure but the required return is portable's.
- `tests/test_investment_policy.py`, on a synthetic household IPS and real `po` and `risky` output for its policy benchmark (`tests/fixtures/portfolio_management/ips/`, with the script that regenerates it).

## 2026-12-13

### Added

- `portfolio-optimization` 0.1.0 in `portfolio-management` (see [its changelog](skills/portfolio-management/portfolio-optimization/CHANGELOG.md)): the optimization a portfolio's IPS calls for, run through portable's `po` (portable 0.28.0 or later). A plan records the IPS and the reason for each run; the report sets each target against the IPS's limits, and withholds a tax-aware proposal that is worse than not trading, which HiGHS's presolve can produce in portable 0.30.1.
- [ADR 0006](docs/adr/0006-portfolio-optimization-skill.md), proposed: optimization joins `portfolio-management`, and the `rebalancing` candidate becomes the new skill's Task 2.
- `tests/test_portfolio_optimization.py`, on real `po` output from a two-account demo book (`tests/fixtures/portfolio_management/demo-2025-12-31.tar.gz`, with the script that builds it).

### Changed

- Roadmap: the `portfolio-management` proposal adds the optimization skill's tasks and dependencies, and the solver defect found while building it.
- `portfolio-analytics` 0.3.0 (see [its changelog](skills/portfolio-management/portfolio-analytics/CHANGELOG.md)): the report embeds the charts portable 0.30.0's `pert chart` draws (portable ADR 0066), growth, returns, drawdown and allocation for the portfolio and growth and drawdown for each account, each checked against its table. Requires portable 0.30.0; the report schema is `portfolio-performance-report/1.1`.
- `portfolio-analytics` 0.2.0 (see [its changelog](skills/portfolio-management/portfolio-analytics/CHANGELOG.md)): the risk-adjusted figures portable 0.29.0 added at this repository's request (portable ADR 0065): downside deviation, Sortino and Calmar for the portfolio, its benchmark and each account; beta, Jensen's alpha, Treynor and M² for the portfolio against its benchmark. Requires portable 0.29.0; table IDs from T-7 on move up by one.
- Roadmap: the delivered statistics leave the list of requests to portable; volatility over other windows stays, deferred by portable.

## 2026-12-12

### Added

- The `portfolio-management` domain and `portfolio-analytics` 0.1.0 (see [its changelog](skills/portfolio-management/portfolio-analytics/CHANGELOG.md)): a standardized performance report for a portfolio kept in portable, with every figure from `pt` and `pert` (portable 0.27.0 or later). It covers the total portfolio against its benchmark and each account in absolute terms. Published as the `portfolio-management` plugin.
- [ADR 0005](docs/adr/0005-portfolio-management-domain.md), proposed: the domain's skills present portable's figures and compute none of them. Accounts are reported in absolute terms. `performance-attribution` becomes `portfolio-analytics`' planned Task 3.
- `tests/test_portfolio_analytics.py`, on real `pert` output from portable's demonstration portfolio and from a copy of it with a benchmark beside every month, so the relative risk figures are tested with values (`tests/fixtures/portfolio_management/`, with the script that regenerates both).

### Changed

- Roadmap: `portfolio-management` is active, with its proposal: tasks, dependencies, possible requests to portable (among them the risk statistics `pert` does not compute yet, such as beta, alpha and the Sortino ratio), and boundaries.

## 2026-12-06

### Added

- [ADR 0003](docs/adr/0003-macro-research-domain.md), proposed and awaiting the owner's Gate B approval: a `macro-research` domain of three analysis skills, `economic-dashboard`, `recession-indicators` and `business-cycle-regime`, on fafnir's point-in-time economic indicators (Operation Fafnir: Economic Indicators, milestone EI-10). Data comes only through `duk macro`, every read has an explicit as-of date, nothing is forecast, storage is fafnir's and estimation is fu's.
- [ADR 0004](docs/adr/0004-risk-and-forecasting-domain.md), accepted at the forecast platform's gate G1 (2026-12-06): a `risk-and-forecasting` domain of four skills on fafnir's forecast platform (`volatility-outlook`, `capital-market-assumptions`, `expected-return-review`, `forecast-model-health`), and its proposal in the roadmap, milestone VM-A13, issues [#15](https://github.com/rtrimble13/alpha-tango/issues/15)–[#18](https://github.com/rtrimble13/alpha-tango/issues/18). Numbered 0004 because the macro effort's ADR 0003 merged first.

### Changed

- Roadmap: the `macro-research` entry becomes a proposal tied to EI-10. It covers the three skills and what each answers, their order after fafnir's `duk macro` (EI-6), composites (EI-13) and regime series (EI-14), the point-in-time rules, the relation to `equity-screening`'s unbuilt top-down mode, exit checks, open questions for Gate B and three draft issues. The tooling table notes the proposed `duk macro`.
- [ADR 0003](docs/adr/0003-macro-research-domain.md) is accepted: the owner approved Gate B on 2026-12-06 with one change, dropping the recession probit. `recession-indicators` reports the real-time Sahm rule (with a cross-check against FRED's `SAHMREALTIME` that the analyst can run, because fafnir's inventory does not include that series), the term-spread inversion history as known at the as-of date, the composites and the filtered regime probability, and the measured lead/lag table labelled as measured on revised data. The lead/lag evidence and the `USREC` hindsight flag come from fafnir's ADR 0033, and `business-cycle-regime` never shows a forward-projected probability.
- Roadmap: `macro-research` is approved at Gate B and its build has not started. The draft issues are opened as [#11](https://github.com/rtrimble13/alpha-tango/issues/11), [#12](https://github.com/rtrimble13/alpha-tango/issues/12) and [#13](https://github.com/rtrimble13/alpha-tango/issues/13) on milestone [EI-10 · macro-research domain](https://github.com/rtrimble13/alpha-tango/milestone/1), and the section links the indicators master roadmap in fafnir. No skill version changes.

## 2026-12-05

### Added

- The rest of the `factor-analysis` domain: `factor-performance-attribution` 0.1.0, `factor-risk-decomposition` 0.1.0, `candidate-factor-evaluation` 0.1.0 and `factor-model-health` 0.1.0 (see their changelogs in [skills/factor-analysis](skills/factor-analysis/README.md)). They need fafnir 3.21.0 or later; all but `factor-model-health` need fu 0.7.0 or later.
- Light checks for the four skills' scripts in `tests/test_factor_performance_attribution.py`, `tests/test_factor_risk_decomposition.py`, `tests/test_candidate_factor_evaluation.py` and `tests/test_factor_model_health.py`, with the reconciliation checks of ADR 0002 decision 7 for attribution and risk where fu is installed, on new synthetic `duk factor` answers in `tests/fixtures/factor_analysis/`.

### Changed

- Roadmap: steps 2 and 3 of the `factor-analysis` proposal are built.
- `factor-performance-attribution`, `factor-risk-decomposition` and `candidate-factor-evaluation` 0.2.0 read specific returns with `duk factor specific --symbols-file`, and so need fafnir 3.22.4 or later.

## 2026-12-04

### Added

- The `factor-analysis` domain and plugin, with its first two skills: `factor-return-review` 0.1.0 and `factor-exposure-report` 0.1.0 (see their changelogs in [skills/factor-analysis](skills/factor-analysis/README.md)). They need fafnir 3.21.0 or later (`duk factor`); the exposure report's portfolio mode needs fu 0.6.0 or later.
- Light checks for both skills' scripts in `tests/test_factor_return_review.py` and `tests/test_factor_exposure_report.py`, on synthetic `duk factor` answers in `tests/fixtures/factor_analysis/`.

### Changed

- Roadmap: `factor-analysis` is active; step 1 of its proposal is built.

## 2026-12-02

### Added

- An ADR log in `docs/adr/`, in fafnir's format ([ADR 0001](docs/adr/0001-record-architecture-decisions.md)). The founding decisions stay in architecture.md.
- [ADR 0002](docs/adr/0002-factor-analysis-domain.md): a planned `factor-analysis` domain of six analysis skills on fafnir's factor data. The factor math lives in fu, and the platform's operations skills live in fu and fafnir.

### Changed

- Roadmap: added the `factor-analysis` domain and its proposal (skills, the reads and fu functions each needs, dependencies on the factor platform's milestones, phases). `performance-attribution` is narrowed to Brinson attribution so factor attribution is listed once. fu joins the tooling table.

## 2026-11-30

### Added

- `equity-screening` 0.1.0 in `equity-research` (see [its changelog](skills/equity-research/equity-screening/CHANGELOG.md)). It needs fafnir 3.11.0 or later. `equity-valuation` 2.2.0 applies T2, T3 and E12.

### Changed

- CI and `make lint` / `make format` run ruff on every skill's `scripts/`, and pytest covers them from `tests/` (`tests/test_equity_screening_calc.py` is the first). `pyproject.toml` includes `skills/**/scripts/**/*.py`.
- Roadmap: equity-screening step 1, T2, T3 and E12 marked applied. T1 moves to a later MINOR timed with duk 4.0.0. R9's interim copy is recorded, with a proposal for shared reference files. fafnir facts re-checked at `590e83d` and the 3.11.0 branch.
- authoring-skills.md, tooling.md and architecture.md say where a skill's scripts are tested.

## 2026-11-25

### Changed

- Roadmap: added a tooling strategy section (duk keeps warehouse reads, vendor reconciliation reads and `rc`, and gains `duk sc`; `ti` moves to a standalone technical-analysis tool; `yc` moves to fit), with alpha-tango follow-ups T1 to T3. Added an `equity-screening` proposal with top-down and bottom-up modes and a phased plan for fafnir tooling, and enhancement R9 (shared reference files). Updated the technical-analysis proposal for the new tool.
- Roadmap: corrected the `duk rc` capabilities to what its CLI exposes, and recorded the definition and source of `feedFrozenOn` in E12.

## 2026-11-24

### Added

- The repository structure: `skills/<domain>/<skill>/`, with one Claude Code plugin per domain, published from `.claude-plugin/marketplace.json`.
- The `equity-research` domain and `equity-valuation` 1.0.0 (see [its changelog](skills/equity-research/equity-valuation/CHANGELOG.md)).
- `scripts/skillkit.py`, with tests, to validate skills, the marketplace, links and the catalog; generate the catalog; enforce version bumps; build deterministic release packages; and publish releases.
- CI (validation, version gate, tests, ruff, markdownlint, `claude plugin validate --strict`, package artifact) and a release workflow that tags and publishes new skill versions from `main`.
- Dependabot, pre-commit and pre-push hooks, a Makefile, EditorConfig and Git attributes.
- Templates for new skills and domains, issue forms, a pull-request template and CODEOWNERS.
- Documentation: README, getting started, architecture, authoring, versioning and releases, tooling, roadmap, contributing and security.

### Changed

- Roadmap: added the planned `market-analysis` domain, with a `technical-analysis` proposal covering data and tools, gaps, conventions and the overlap with `equity-screening`.
