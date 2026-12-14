# ADR 0007: An `investment-policy` skill that writes the IPS as `ips/1.0` TOML, renders it, and leaves every figure to portable

- Status: Accepted (the owner, 2026-12-14)
- Date: 2026-12-14
- Related: [ADR 0005](0005-portfolio-management-domain.md) (the domain and its read-only rule); [ADR 0006](0006-portfolio-optimization-skill.md) (the optimization skill, the IPS's first consumer); [roadmap.md](../roadmap.md#proposal-portfolio-management); [authoring-skills.md](../authoring-skills.md#financial-skill-conventions); in rtrimble13/portable: ADR 0048 (the allocation policy), ADR 0050 and 0056 (benchmarks), ADR 0051 (the risk-free index), ADR 0061 (`po`), ADR 0064 (presentation is out of portable's scope), ADR 0066 (charts with no dependency), ADR 0067 (`risky`)

## Context

The owner asked for an analyst skill that develops an investment policy statement (IPS) to the CFA Program's standard: the return objective, the risk objective (ability and willingness), the constraints, the strategic asset allocation (SAA) and its tactical ranges, the benchmark, and the rebalancing thresholds. The IPS should be written as a Markdown document, with a PDF, and be usable by the skills downstream of it: optimization, performance and risk.

Neither repository has an IPS format. What exists:

- portable already stores, effective-dated in the `.port`, every IPS element that changes a number it computes: the asset classes, one portfolio-level target and absolute band per class (`pt allocation`, ADR 0048), the assigned benchmark (`pt benchmark`, ADR 0050, 0056), the risk-free index (`pt risk-free`, ADR 0051), the tax rate schedules, and the large-flow policy.
- `po` reads limits from a TOML constraints file and takes no default for what is the owner's: the risk aversion, the tax per dollar moved, the expected-return source, the scenarios.
- `risky` and `pert` report volatility, VaR, CVaR, tracking error and drawdown, each in its own convention (`po`'s CVaR is monthly; `risky var` is daily over 500 sessions by default; `pert risk` uses 36 calendar months), and check no limit.
- `portfolio-optimization` 0.1.0 asks for the IPS and records it in its plan as free text in the owner's words, with string limits it compares against `po`'s figures.
- alpha-tango is public, so a real IPS can never be committed here.

## Decision

1. **A skill, `investment-policy`, in the `portfolio-management` domain.** Its tasks are drafting an IPS (Task 1), revising one at a review or after a life event (Task 2), both in 0.1.0, and checking the `.port` and the book against an IPS (Task 3), planned for a later minor version. It is an analyst skill: a CFA charterholder who drafts and reasons, while the owner decides. Each element the skill proposes is marked as proposed until the owner accepts it.

2. **The IPS is one TOML file, `ips.toml`, schema `ips/1.0`, and it is the source of truth.** The Markdown, HTML and PDF documents are renderings of it. A JSON Schema in the skill's `assets/` describes it, and `ips_tool.py validate` writes `ips.json`, a canonical copy with every number as a string and the TOML file's SHA-256, for other skills to read and pin. TOML because the owner edits it by hand, comments carry the reasons, numbers parse as `Decimal`, and `po`'s constraints file is TOML already.

3. **No new portable command, and no second store of a number portable keeps.** The skill has one standard-library script, `scripts/ips_tool.py`, with `validate`, `required-return`, `render`, `derive` and `diff`; `check` follows with Task 3. Targets, bands, the benchmark and the risk-free index stay in the `.port`: `derive` writes the `pt` and `bmk` commands that put the IPS there, and the owner runs them, since no skill in this domain writes a `.port` (ADR 0005 decision 6). This is revisited only when a portable command itself must read the IPS, for example `po --ips` or `risky` reporting a breach; the schema then moves to portable's `schemas/` behind a portable ADR.

4. **The SAA is a custom `.bmk`, and it is the policy benchmark.** Its classes' proxies, at the SAA's weights, rebalanced by the IPS's rule, built by `bmk` and assigned with `pt benchmark assign`. The same file is the book on which `po frontier` and `risky vol` and `risky var` measure the SAA's ex-ante return and risk. The SAA is stated by the owner or chosen through `portfolio-optimization` Task 1 at class level; this skill never optimizes.

5. **Tactical ranges live in the IPS and in `po`'s constraints, not in the `.port`.** `pt allocation target set` holds the current target: the SAA, or the SAA with a tilt the owner approved inside its range, each row's note citing the IPS version and saying which it is. The band is the IPS's corridor. The benchmark stays at SAA weights, so a tilt shows as active return.

6. **Every risk limit names how it is measured.** The measure, value, ex ante or ex post, horizon, confidence, window and the tool that measures it, in that tool's convention; a limit without them is refused. A limit cannot be compared with a figure measured another way.

7. **The script computes one figure: the required return**, from the goals and flows by a stated formula, in `Decimal`, and refused where no single rate funds the goals. Everything else it does is a check, a comparison, a translation or formatting. The SAA's expected return and risk are read from the `po` and `risky` answers the IPS cites, each verified against its recorded SHA-256. Setting `po`'s arithmetic expected return beside the geometric required return uses the named approximation, arithmetic less half the variance, labelled as such.

8. **PDF from the HTML, with no dependency added anywhere.** `render` writes Markdown and a self-contained HTML document from the same model. The PDF is printed from the HTML by WeasyPrint where it is installed, or headless Chromium or Chrome; with neither, the script says so and the Markdown and HTML stand. The record is `ips.toml` and its hash; the PDF is a presentation copy.

9. **Consumers pin the schema.** `portfolio-optimization` 0.2.0 reads an `ips_file` in its plan in place of the free-text block, and `portfolio-analytics` 0.4.0 adds an optional section against the IPS. A future `market-risk` skill reads the limits whose tool is `risky`. Each records the IPS version and hash it read and refuses an unknown major.

10. **Deferred, not decided:** a reference to the IPS in force stored in the `.port` (so `pert summary` could name it), and TAA ranges shown by `pt allocation drift`. Neither is needed until a consumer asks.

## Consequences

- An IPS is reproducible from one file, and every downstream run can say which IPS version it read.
- The `.port` and the IPS can disagree if the owner does not run the commands `derive` writes. Task 3 reports such a disagreement; until then the skill reminds the owner at delivery.
- The skill depends on portable 0.34.0 or later for the SAA's figures (`po frontier`, `risky vol`, `risky var` on a custom `.bmk`), and on Python 3.11 or later, for `tomllib`. Without portable it can draft, validate and render an IPS, and says which figures are missing.
- Capital-market assumptions come from a cited, dated file the owner supplies, until fafnir's forecast platform and the `capital-market-assumptions` skill exist (ADR 0004).
- The schema is owned by a skill. A change to it is a version of this skill, and a new major is a change for every consumer.

## Alternatives considered

- **A portable CLI, `ips validate|render|check`, with the schema in portable.** One owner for the contract, and `po` could read it directly. Rejected for now: it would store again what the `.port` already stores, put presentation into a tool whose ADR 0064 excludes it, and need a PDF dependency that ADR 0066 avoided.
- **New tables in the `.port`.** Effective-dated with the book, but a migration for what is mostly prose, most of whose numbers already have tables. Rejected.
- **The skill in portable's `.claude/skills/`.** portable's skills are runbooks that write the `.port`; this is analysis whose consumers are here. Rejected.
- **Markdown as the source, parsed for its numbers.** Rejected: a document's layout is not a contract, and a number moved by an edit would be read wrongly without a word.
- **Convert the Markdown to PDF with pandoc and LaTeX.** A large install, and SVG needs another converter. Rejected in favour of rendering both from the model.
- **Store TAA ranges in portable's allocation policy.** A schema change for a figure only `po` and the check need. Deferred (decision 10).
