# ADR 0003: A macro-research domain: three analyst skills on fafnir's point-in-time indicators, read only through `duk macro`, with storage in fafnir and estimation in fu

- Status: Accepted (2026-12-06, Gate B). The owner approved Gate B with one change, "Drop the probit; approve the rest of Gate B", which decision 4 records.
- Date: 2026-12-06
- Related: [ADR 0001](0001-record-architecture-decisions.md); [ADR 0002](0002-factor-analysis-domain.md) (the pattern this follows); [roadmap.md](../roadmap.md#proposal-macro-research); [authoring-skills.md](../authoring-skills.md#financial-skill-conventions) (the house conventions); Operation Fafnir: Economic Indicators, whose master roadmap is in fafnir ([operation-fafnir-indicators-master-roadmap.md](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-fafnir-indicators-master-roadmap.md)), milestone EI-10 ([EI-10 · macro-research domain](https://github.com/rtrimble13/alpha-tango/milestone/1)), and its decision brief in fafnir (`doc/plans/indicators-decision-brief.md`, "Gate A decisions", Q8, Q9, Q11 and Q12); fafnir ADRs 0031 to 0036 and fu ADRs 0011 and 0012, all accepted at Gate B (2026-12-06)
- R-IDs: EI-R1, EI-R2, EI-R3, EI-R4, EI-R5, EI-R12, EI-R15

## Context

Operation Fafnir: Economic Indicators stores U.S. leading, coincident and lagging macro indicators in fafnir with every vintage, never overwritten, and serves them point in time. As approved at Gate B (2026-12-06), and not yet built:

- 27 core series in three panels, plus two recession labels (`USREC`, `USRECM`) that are never used as features (EI-R1, EI-R2);
- reads as known at a date, or latest (revised), at native frequency and on NYSE-session and month-end grids with an `age_days` column, and transforms computed within one vintage (EI-4);
- three composites, leading, coincident and lagging, built in the Conference Board's style from public components and computed per as-of date, so that each composite has vintages (EI-13);
- filtered regime probabilities from a Markov-switching model on the composites, estimated in fu and stored in fafnir as a versioned series (EI-14);
- a lineage block with every read: source, agency release, vintage, ingestion run, landing payload and dismal version (EI-R4);
- `duk macro series|panel|obs|vintages|calendar`, and the same reads over fafnir's HTTP API and its MCP read profile (EI-6, EI-R5).

The project's requirements ask for analyst skills here (EI-R12). At Gate A (Q12, 2026-12-06) the owner chose three for v1: `economic-dashboard`, `recession-indicators` and `business-cycle-regime`.

Facts about this repository that bear on the design:

- The roadmap already lists a planned `macro-research` domain, with `economic-dashboard` ("current conditions from FRED/BLS/BEA with vintages") and `recession-indicators`.
- The house conventions require point-in-time discipline "including vintage macro data", and evidence or nothing: never a fact from memory ([authoring-skills.md](../authoring-skills.md#financial-skill-conventions)).
- The only macro path today is the `dismal` CLI, read live by `equity-valuation` (its `references/02-data-sources.md`, section 2.4). It has vintages, but each skill must restate the rules for using them, and nothing records when a value became available.
- Skills reach fafnir through its MCP read profile or `duk`, never through SQL or a writing role ([ADR 0002](0002-factor-analysis-domain.md), decision 2).
- `equity-screening`'s top-down mode is planned for 0.3, once fafnir has group views, and is not built. The roadmap says a full economic-regime analysis "belongs to a future `macro-research` skill that screening can draw on".

Facts about the data that make point-in-time reading easy to get wrong. These were measured or documented in fafnir's Phase 0 survey:

- FRED dates a monthly observation on the first of its month. November's payrolls are dated 1 November and were first published a median of 35 days later.
- ALFRED's vintage coverage starts between 2009 and 2014 for many core series, and its first vintage carries the whole back history as revised by then.
- ALFRED dates a daily spread on its own day. Using the value only from the next session is therefore required, not merely cautious.
- NBER announces peaks and troughs months after they happen. `USREC`'s vintages start in 2014, so a recession label read from the latest vintage shows recessions that nobody knew of at the time.

## Decision

1. **A new domain, `macro-research`, holds three analysis skills.**

   | Skill | What it does |
   |---|---|
   | `economic-dashboard` | The state of the leading, coincident and lagging panels and the three composites, as known at a date: each series' latest value, its change, its `age_days` and its availability |
   | `recession-indicators` | Four things, as known at a date: the real-time Sahm rule, with its cross-check against FRED's `SAHMREALTIME`; the term-spread inversion history as known at that date; the composites and the filtered regime probability; and the measured lead/lag table, labelled as measured on revised data. Recessions are labelled from `USREC`. The output is descriptive and never a forecast. There is no probit (decision 4) |
   | `business-cycle-regime` | The regime probabilities that fu estimates and fafnir stores, as known at a date. They are filtered probabilities, and the skill says so. It never shows a forward-projected probability |

   Names are fixed when each skill is scaffolded; the three scopes are fixed here. Each skill's issue is on milestone [EI-10](https://github.com/rtrimble13/alpha-tango/milestone/1): [#11](https://github.com/rtrimble13/alpha-tango/issues/11) `economic-dashboard`, [#12](https://github.com/rtrimble13/alpha-tango/issues/12) `recession-indicators` and [#13](https://github.com/rtrimble13/alpha-tango/issues/13) `business-cycle-regime`.

   **What `recession-indicators` reports**, as settled at Gate B (2026-12-06):

   - **The real-time Sahm rule**, computed in the skill's `scripts/` from `UNRATE` as known at T: the three-month average of the unemployment rate less the lowest three-month average of the previous 12 months, against a 0.50 percentage point threshold (Sahm, 2019, for the Hamilton Project; the exact definition is checked against the source when the skill is written). The threshold was calibrated on revised data, and the report says so.
     - **Cross-check against FRED's `SAHMREALTIME`.** That series is not in fafnir's approved inventory (fafnir's `doc/indicators/inventory.toml`), so the skill cannot read it point in time. The report states the cross-check as one the analyst can run: a `duk` vendor-mode read of `SAHMREALTIME` from FRED (EI-6; the exact command is fixed there). The skill runs it only when the user asks, labels it as live vendor data that is not point in time, and never uses it as a figure in the analysis (decision 2). If `SAHMREALTIME` is later added through fafnir's add-series workflow (EI-R7), the skill reads it as of T and reports the comparison instead.
   - **The term-spread inversion history as known at T.** `T10Y3M`, `T10Y2Y` and `T10YFF`: each spread's value and its runs of inversion, from values known at T under the next-session rule.
   - **The composites and the filtered regime probability**, read as stored (EI-13 and EI-14), with the composite vintage and the regime model version, or reported as not yet available.
   - **The measured lead/lag table.** Each indicator's median lead or lag at NBER peaks and troughs, with the number of turns and the method version, read from the registry's empirical classification records, which `duk macro series` serves (fafnir ADR 0033 §6; the records and the method are fafnir ADR 0031 §4). It is labelled as measured on revised data: it is evidence for a classification, not a dating method.

   **Recession labels.** The skill reports fafnir's labels and flags and computes no label dates of its own. As fafnir ADR 0033 §6 decides, `USREC` and `USRECM` read as of T show only the recessions known at T where their vintages reach (from 2014). Before 2014, and in any latest read, a label is flagged `hindsight`. Earlier labels are dated as known at T from NBER's announcement table (fafnir ADR 0031 §4) once fafnir's EI-2 has read it.

2. **Data comes only through `duk macro`.** Skills use the `duk macro …` commands, or the fafnir MCP read tools that wrap the same reads. They never use SQL. They never call a vendor API, or dismal, for a series fafnir stores.
   - `duk`'s vendor modes (`duk -S fred|bls|bea macro …`) are used only when the user asks for a reconciliation. Their output is labelled as live vendor data that is not point in time, and it is never a figure in the analysis.
   - A series fafnir does not store is reported as not stored. Adding a series is fafnir's add-series workflow (EI-R7), not a skill's fallback.
   - This departs on purpose from the house data-gap protocol's "try the next source": for a stored macro series, the next source would not be point in time.

3. **Point in time, inherited from fafnir's ADR 0032, not reimplemented.** The skill passes the as-of date and reports what fafnir returns.
   - **An explicit as-of date T on every read.** The value used is the one fafnir says was known at T: the vintage whose realtime period contains T.
   - **Next session.** A value published on day d is used only for a session after d. If fafnir later offers a same-session option, it is never the skill's default.
   - **The vintage is stated.** Each value carries its availability date (with the release time, where fafnir knows it) and its `vintage_source` (`alfred`, `observed`, `calendar`, `lag_rule` or `derived`).
   - **`lag_rule` values are excluded by default**, as fafnir's real-time reads exclude them. A value dated by a lag rule has the right timing but a revised value. When the user asks to include such values, the skill counts them and names them.
   - **Transforms stay within one vintage.** A year-on-year change as known at T uses both months as known at T.
   - **`age_days` is reported**, and a value is never interpolated forward.
   - **The lineage block is reproduced** in the report and in the JSON summary, beside the house Source Ledger.

   If fafnir changes one of these rules in a later ADR, the skills follow it. A skill does not keep its own copy of the rule.

4. **What a skill refuses.**
   - **Forecasts (EI-R15).** No skill gives a probability of a future recession, a projected value, a next-period regime probability or a statement that the economy will do something. A request for one is declined, and the skill says what it can report instead.
   - **The recession probit: dropped at Gate B (2026-12-06).** The owner's words: "Drop the probit; approve the rest of Gate B." No probit is built, in this repository or anywhere else in the operation: not in a skill's `scripts/`, not in fu and not in fafnir. A request for a recession probability is declined, and `recession-indicators` reports the four things in decision 1 instead. EI-R15 stands.
   - **A forward-projected regime probability.** `business-cycle-regime` never shows one: no next-period probability, no probability for any date after T, and no projection through the model's transition matrix. It shows only the filtered probability at T.
   - **"Latest" standing in for as-of without saying so.**
     - A request about "now" resolves to an explicit as-of date, and the reads are as-of reads.
     - A latest (revised) read is made only when the user asks for one, and the report and the JSON summary label it.
     - `duk`'s CLI defaults to latest, so a skill always passes the as-of date and never relies on the default.
   - **Hindsight presented as knowledge.** This covers smoothed regime probabilities presented as the present state, and recession dates presented as known at T before NBER announced them.
   - **Filled gaps.** A missing value, an unavailable vintage, or a composite or regime series that is not yet released is reported as missing. It is never filled with a default.

5. **Estimated quantities are computed outside the skills.**
   - Anything with estimated parameters is computed elsewhere and read as stored. The composites are fafnir's (EI-13). The regime model is fu's, and fafnir stores its output (EI-14). The indicator diagnostics are fu's (EI-7).
   - A skill's `scripts/` compute only stated rules that have no estimated parameters, applied to as-of values. Examples are a Sahm-style rule, a four-week average of claims, changes over stated horizons, and counts of inverted spreads. Each rule comes with its formula and a cited reference, and is tested in `tests/` as `equity-screening`'s `screen_calc.py` is.
   - The evidence table of leads and lags at NBER turning points is fafnir's empirical classification record (fafnir ADR 0031 §4), read through `duk macro series` (fafnir ADR 0033 §6). It was measured on revised data, and the skill says so. A skill does not re-measure it.
   - The reason is that of ADR 0002 decision 3: a number lives in one place. A composite computed inside a skill would disagree with fafnir's and would have no vintages.

6. **Boundaries.**
   - **fafnir** owns storage, vintages, availability, panels, composites, data quality and the operations skill (`fafnir-indicators`).
   - **fu** owns estimation: the regime model and the time-series and macro diagnostics.
   - **This repository** reads and reports. A skill here never writes to fafnir and never runs fu's estimation. `business-cycle-regime` reads the stored probabilities; it does not run the model.
   - The line is the one ADR 0002 drew: a skill that only reads belongs here, and a skill that changes data or operates a host belongs with what it changes.

7. **Relation to other domains.**
   - **`equity-screening`.** Its top-down mode (0.3) is not built. It may later draw on these skills' outputs, such as the panel state as of a date and the filtered regime probabilities, as cited inputs to tilts that screening computes or registers as assumptions. Nothing here commits it to that, and no interface is designed now.
   - **`fixed-income`.** It keeps curve construction with fit. `recession-indicators` reads term spreads as stored macro series and builds no curve.
   - **`factor-analysis` and fu.** Macro betas and regime-conditional factor premia are fu's diagnostics (EI-7). A skill that presents them, such as the candidate `indicator-evaluation`, is a later decision.
   - **`equity-valuation`.** It keeps its dismal path (section 2.4) for now. Moving it to `duk macro` would be that skill's own change, not decided here.
   - **Capital market assumptions.** A `cma-inputs` skill is a later candidate. The arithmetic of capital market assumptions belongs to portable.
   - **Descriptions.** Each skill's description excludes its neighbours' requests.

8. **Shared text.** The three skills share one statement of the macro data rules in decisions 2 to 4. Until roadmap enhancement R9 lands, each skill carries a word-for-word copy between `shared-copy` markers, as `equity-screening` does today.

9. **Testing.**
   - **A light check per skill**, run against synthetic `duk macro` answers.
   - **A leakage check per skill (EI-R3, EI-R10).** A fixture adds a vintage dated after T, and a revision published after T. The skill's output at T must not change.
   - **The rule scripts** are checked against values computed by hand.
   - **Report wording is not snapshot-tested.** The composites and the regime model are tested where they are computed.

10. **Sequencing and release.**
    - `economic-dashboard` and `recession-indicators` are built after EI-6 (`duk macro`, the HTTP API and MCP). Their composite sections also need EI-13.
    - `business-cycle-regime` is built after EI-14, which includes the owner's review before the first regime model version is published.
    - Each skill is tried on real data once the core load (EI-8) is complete.
    - The skills are released one by one through this repository's existing automation. No change to `skillkit`, the workflows or the versioning rules is needed.

## Consequences

- **The domain depends on fafnir** at a version that has `duk macro`, and at later versions for the composites and the regime series.
  - Each skill's `compatibility` field and its preflight say which version it needs, and the skill stops with a clear message when the version is missing.
  - On a surface without fafnir, such as claude.ai, the skills cannot run.
- **Early history rests on lag rules.** For an as-of date before ALFRED's coverage (2009 to 2014 for many core series), most values in a real-time read are dated by a lag rule and are excluded by default. A report for such a date says how much of each panel it could not read point in time.
- **Recession labels before 2014 are hindsight until fafnir dates them.** `USREC`'s vintages start in 2014. Before then, and in any latest read, fafnir flags the label `hindsight`, and the report shows the flag. NBER's announcement dates are not on FRED; fafnir holds them in a small announcement table (its ADR 0031 §4), whose source and accuracy are unverified until its EI-2 reads NBER's page. Once that table is read, fafnir dates the earlier labels as known at T, and the skills report them without a change of their own.
- **Upstream changes can move a reported number** even when a skill's text is unchanged. Examples are a change in fafnir's vintage rule, its composite method or the regime model version. Such a change is MAJOR for every skill that reports the affected number. Each skill pins the minimum fafnir version it was checked against, and it reports the composite and regime model versions it read.
- **Two macro paths coexist** for a while: dismal in `equity-valuation`, and `duk macro` here. They can disagree on a revised value, because one reads live data and the other reads data as known at a date.
- **Some questions are declined by design.** A user who asks "will there be a recession?" is told what the indicators show as of the date, not given a probability.
- **EI-R12 is met across two repositories.** The analyst skills are here, and the operations skill is in fafnir.

## Alternatives considered

- **Put the skills in `equity-research`, beside the top-down mode.** Rejected:
  - macro analysis is not about a company or a security universe;
  - top-down screening is only one possible consumer;
  - a separate plugin lets a user install macro work alone, and keeps macro requests from triggering valuation skills.
- **Read dismal live, as `equity-valuation` does.** No dependency on fafnir. Rejected:
  - there would be no stored availability date, no lineage block, no composites and no regime series;
  - every skill would have to reimplement vintage selection and the next-session rule;
  - a skill's numbers would then differ from the ones fafnir serves to fu and portable.
- **Compute the composites or a regime model inside a skill.** Self-contained. Rejected for the reasons in decision 5: two definitions of the same composite would disagree, and a skill-side model would have no vintages, no versioning and no owner's review.
- **A term-spread recession probit in `recession-indicators`.** Gate A (Q1) named "a real-time recession probit and Sahm example with a skill". A probit reports the probability of a recession within a future horizon, which is a forecast under EI-R15. **Dropped by the owner at Gate B (2026-12-06).** No probit is built anywhere. The skill reports the real-time Sahm rule, the spreads' inversion history and their measured record at past turning points instead (decision 1). Bringing a probit back would need an explicit exception to EI-R15 and a new ADR.
- **Base `business-cycle-regime` on a stated rule instead of a model.** This was Gate A's first recommendation, which also placed the skill later. Rejected: the owner chose a statistical regime model, estimated in fu and stored in fafnir (Q12). A rule inside the skill would be a second definition of the regime.
- **Show smoothed regime probabilities**, which look cleaner. Rejected: they use data after T. fafnir and fu keep them for evaluation only, under a label.
