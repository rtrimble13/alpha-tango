# Changelog: investment-policy

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

## [0.12.0] - 2026-12-31

The schema is still `ips/1.3`, with new optional fields. A file that was valid for 0.11.0 still is. portable requirements are unchanged (0.34.0 or later).

### Added

- `render --plain`: the policy in two or three pages of plain words, from the same file, with a line to sign for each of `document.owners` (R.7).
- `[risk.total_stocks]`: a limit on all stocks together, in T-5 and K-7 (V26).
- A drawdown limit in dollars, measured with D14.
- `constraints.liquidity.set_aside`: an emergency fund or money for a dated goal, inside the mix or outside it (V27, D15, T-23).
- For each account, who trades, its trading rules and its funds (V28, T-24). `derive` writes `rebalance-vehicles.txt` for `po rebalance`.
- The costs that the cited plan says it does not count, beside the required return (T-22).

### Changed

- T-1 puts payments that differ only by the year in their name in one row.

### Fixed

- No return is shown in T-12 or T-21 when the `po` run used average past returns, or when the IPS does not state their basis. It says "Not tested". A client could have read the average of a few past years as the firm's estimate.

## [0.11.0] - 2026-12-30

The IPS schema is `ips/1.3`. A 1.0, 1.1 or 1.2 file still reads, and is checked as before. portable requirements are unchanged (0.34.0 or later). The limit needs `financial-plan` 0.5.0.

### Added

- `[risk.loss]` holds a loss limit calculated from the plan (`limit`, `limit_case`, `extra_years`), the most in stocks it allows, and what the owners did in past falls. A past sale takes 5 points off the most in stocks (M.4, D13).
- `[risk.loss.exception]`: a mix over the limit needs the owner's written reason, and in a final IPS the date they signed and an approval by someone other than the preparer. It never goes above `capacity_base` (V22).

### Changed

- The interview no longer asks how large a loss the owner could live with. It asks what they would give up first and how many more years they could work (I.6).
- T-4 says where the limit came from. T-21's column is "Against the loss limit".

### Removed

- `accepted` and `accepted_on`, from `ips/1.3`.

## [0.10.0] - 2026-12-28

The IPS and building-blocks schemas are unchanged, and so are the portable requirements.

### Added

- A range beside each estimated compound return, in T-12 and T-21: where the yearly result over ten years would fall nine times in ten, by chance alone (derivation D12).

### Changed

- `expected` and `optimize` accept the firm's set in use to the end of the fourth month after its own. They refused one more than 61 days and 93 days old. The message says until when a set may be used.

## [0.9.0] - 2026-12-27

The IPS and building-blocks schemas are unchanged. portable 0.34.0 or later is still enough without the new option, which needs 0.37.0.

### Added

- `ips_tool.py optimize --correlation`: gives `po` the volatilities of fafnir's assumptions and the correlations of the same run, in place of an estimate from past prices (derivation D11). `mixes` checks that the answer used them, and its `measure.sh` finds each mix's volatility from them.

## [0.8.0] - 2026-12-27

The IPS file's schema is unchanged, `ips/1.2`, and so is `building-blocks/1.0`, which gains an optional key. portable requirements unchanged (0.34.0 or later).

### Added

- `forecast_series` on a class of the building blocks: the fafnir series the optimizer's forecast must be. Rule B9 asks for it on every class of stocks or on none. The template names the series without a valuation term for all three.
- `ips_tool.py optimize` takes more than one file in `--cma`, uses the named series, prints it beside each forecast, and refuses a class that has only another one.
- `assumptions`, `expected` and `optimize` refuse a past average (`ac_cma_trailing`), which `duk` serves for a class with no approved forecast.
- The IPS says, beside T-21, that a municipal bond's return is understated when the plan's tax was taken off it.

## [0.7.0] - 2026-12-25

The IPS file's schema is unchanged, `ips/1.2`. portable requirements unchanged (0.34.0 or later).

### Added

- A building-blocks file, `building-blocks/1.0`: the firm's asset classes, the fund that measures each, the firm's reference mix, its limits and optimizer settings, the classes held only for a purpose, and the class whose expected return each borrows when fafnir gives it none (Section M.11). `assets/building-blocks-template.toml` is the blank file, and `ips_tool.py blocks` checks and prints it.
- `ips_tool.py assumptions`: fills the CSV of `duk forecast cma` with the borrowed returns (derivation D8). `expected`, T-21 and Appendix A name each borrowed return.
- `ips_tool.py optimize`: writes fafnir's return forecasts as Black-Litterman views, the limits of each mix and `optimize.sh`, which has `po` divide the stocks and bonds with a robust objective (Section M.12, derivation D10).
- `ips_tool.py mixes`: rounds the optimizer's answers into candidate mixes, or divides them as the reference mix is when there are no forecasts (derivation D9), and writes `measure.sh`, which builds each mix, runs `po frontier` and `plan_tool.py fall`, and prints the entries to paste into the IPS.

### Fixed

- `expected` refuses a class whose return fafnir leaves blank in words, naming the class. It stopped with "'' is not a decimal number".

## [0.6.0] - 2026-12-25

The IPS file's schema is unchanged, `ips/1.2`. portable requirements unchanged (0.34.0 or later).

### Added

- `ips_tool.py expected`: writes the expected returns `po` reads from the CSV of `duk forecast cma`, less the costs in the cited financial plan, and prints the entries to paste into the IPS (derivation D7).
- Rule V25: an IPS that cites its plan is refused when its date, portfolio value, inflation or costs are not the plan's, or when its expected returns are not the cited fafnir assumptions less the plan's costs.

## [0.5.0] - 2026-12-25

The IPS file's schema is now `ips/1.2`. A 1.0 or 1.1 file still reads, without the new fields and without what 1.2 asks of a final IPS. portable requirements unchanged (0.34.0 or later).

### Added

- `[[allocation.candidates]]` and `ips_tool.py compare`: at least three mixes side by side, each from its own `po frontier` and `plan_tool.py fall` answers, against the required return, the loss the owner accepts and the loss the core goals can absorb. T-21, derivation D6, rule V23 and `allocation.choice_reason`.
- `document.prepared_by`, `reviewed_by`, `reviewed_on`, `sop_version` and `plan`, shown in T-0. Rule V24 refuses a preparer's own review on the same day.

### Changed

- A final `ips/1.2` file must hold the three losses, at least three candidate mixes, questionnaire answers or a note that the owner declined, and the review fields.

## [0.4.0] - 2026-12-23

The IPS file's schema is now `ips/1.1`. A 1.0 file still reads, without the new fields. portable requirements unchanged (0.34.0 or later).

### Added

- The firm's risk questionnaire, version 1.0, in `assets/risk-questionnaire-1.0.json`: 12 questions, their points, the bands and the answers to discuss, in one file that a website can read too. `ips_tool.py questionnaire` writes the form for a client, and `score` scores the answers. It informs willingness and sets nothing. It is not yet tested (Section I.6).
- `[[risk.questionnaires]]`: each owner's answers. The score is always worked out from them.
- `[risk.loss]`: the loss the owner accepts, the loss the core goals can absorb (`financial-plan` 0.2.0, `capacity`) and the SAA's worst past fall, all in dollars, in T-4. Derivation D5.
- Rules V21 (the questionnaire's answers, and what they raise) and V22 (the three losses).

## [0.3.0] - 2026-12-15

Task 3, checking the book against the IPS. portable requirements unchanged (0.34.0 or later).

### Added

- `ips_tool.py collect`: runs portable's read-only commands on the `.port` as of one date (`pt info`, `account list`, `allocation target show`, `allocation drift`, `holdings --by instrument`, `benchmark show`, `risk-free show`; `pert risk` for an ex-post limit; with `--history`, `po frontier` and `risky var` or `vol` for an ex-ante one) into a new folder, with a manifest of the IPS's and the `.port`'s SHA-256, the tools' versions and every command. It refuses a portable older than 0.34.0, and a `.port` that changed while it ran.
- `ips_tool.py check`: the `.port` and the book against the IPS, in `check.md` and `check.json` (`ips-check/1.0`): the IPS's status and review date, accounts, the stored policy against the SAA, the allocation against the tactical ranges and corridors, the benchmark, exclusions, the largest single security, positions held, and each risk limit on the book; every item needing the owner listed with the action the IPS names. It pins each answer's schema, and a refused command leaves its limits "Not measured".
- Derivation D4, a security's weight summed over the accounts that hold it; Section P.7, what `collect` runs; Section R.6, the check report.

### Changed

- An approved vehicle is exempt from the single-security cap (M.6). `derive`'s `constraints-book.toml` gives each vehicle `max_by_asset = 1`, and `optimization-ips.json` no longer states `max_weight` when the IPS names a vehicle; its new `max_single_security` records the cap, the vehicles it exempts and where it is applied. Under 0.2.0 a book holding its vehicles could not meet the cap.

## [0.2.0] - 2026-12-14

For `portfolio-optimization` 0.2.0, which reads the IPS through its plan's `ips_file`. portable requirements unchanged (0.34.0 or later).

### Added

- `derive`'s `optimization-ips.json` is now `optimization-ips/1.0`: it names its format, adds the IPS's status and effective date, each IPS element in a sentence or two for the plan's `ips` block, the exclusions, the expected-return source with its file, citation, date and basis, and `saa_limits` and `proxies`, for choosing the SAA on the class proxies (`portfolio-optimization`'s `ips_scope = "saa"`), where only the portfolio-wide risk limits apply. A file from 0.1.0 has no format and is refused by `portfolio-optimization`; derive it again.

### Changed

- Task 3, checking the book against the IPS, is planned for 0.3.0.

## [0.1.0] - 2026-12-14

Requires portable 0.34.0 or later for the SAA's measurement (`po-frontier-1`, `risky-vol-1`, `risky-var-1`). Checked against portable 0.34.0. The IPS file's schema is `ips/1.0`.

### Added

- First version, Tasks 1 and 2: a CFA-charterholder adviser who develops and revises an investment policy statement by interview, the owner deciding every element. Decided in ADR 0007.
- Section I, the discovery interview: what portable already knows, circumstances, goals and flows, constraints, an ability rubric and willingness questions.
- Section M, IPS method: the return objective and its basis, the required return (D1), ability against willingness, the limit conventions of `po`, `risky` and `pert` (M.5), constraints and guidelines, SAA approaches, tactical ranges, corridors, the policy benchmark and SAMURAI, rebalancing, and the rules V1 to V20.
- Section P, where each element lands in portable, the evidence runs and `apply.sh`; Section R, the document's sections and tables T-0 to T-20 and the QA checklist.
- `scripts/ips_tool.py`, standard library only:
  - `required-return` computes D1 in `Decimal`, by the spending-rate or the goals method, refusing a missing input or a rate that is not unique;
  - `validate` checks the structure, refusing an unknown key, and rules V1 to V20, and writes canonical `ips.json`;
  - `render` writes Markdown, HTML and, with WeasyPrint, Chromium or Chrome, PDF; it reads the cited `po frontier`, `risky vol` and `risky var` answers, refuses one run on another book, and sets the SAA against the required return (D3) and each limit (D2);
  - `derive` writes `apply.sh` (allocation policy, benchmark build, benchmark assignment; printed unless `--yes`), `constraints-book.toml`, `constraints-saa.toml` and `optimization-ips.json`;
  - `diff` lists the changes between two versions; `schema` writes the JSON Schema.
- `assets/ips-template.toml`, `assets/ips-1.0.schema.json` and `assets/ips.css`.
