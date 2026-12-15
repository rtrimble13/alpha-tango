# Changelog: investment-policy

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow Semantic Versioning, with the meaning of MAJOR, MINOR and PATCH for a skill defined in [docs/versioning-and-releases.md](../../../docs/versioning-and-releases.md).

## [Unreleased]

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
