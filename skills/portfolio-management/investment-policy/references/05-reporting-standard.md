# Investment policy: Section R (reporting standard)

Part of the `investment-policy` skill ([SKILL.md](../SKILL.md)). The rendered IPS, its tables, the language it uses, and the checklist completed before delivery. `ips_tool.py render` writes the document; nothing in it is typed by hand.

## Contents

- [R.1 The document](#r1-the-document)
- [R.2 Tables](#r2-tables)
- [R.3 Language](#r3-language)
- [R.4 Files delivered](#r4-files-delivered)
- [R.5 Quality checklist](#r5-quality-checklist)

### R.1 The document

| Part | Holds |
|---|---|
| Title and T-0 | Investor, version, status, effective, prepared and approved dates, what it supersedes, next review, the TOML file's SHA-256 |
| §1 Purpose and scope | What the IPS governs; review triggers |
| §2 Investor circumstances and goals | Summary, stage, circumstances, goals (T-1) |
| §3 Return objective | Narrative; required and desired returns with their basis (T-2); D1's inputs and steps (T-3) |
| §4 Risk objective | Narrative; ability, willingness, overall (T-4); the gap note; limits with their conventions (T-5) |
| §5 Constraints | Time horizon (T-6), liquidity (T-7), taxes and location (T-8), legal, unique circumstances (T-9) |
| §6 Investment guidelines | T-10 |
| §7 Strategic asset allocation | Rationale; targets, ranges, corridors, proxies (T-11); method and CMAs; the SAA against the objectives (T-12) |
| §8 Benchmark | Composition and series (T-13); SAMURAI (T-14) |
| §9 Rebalancing | T-15 |
| §10 Monitoring and review | T-16 |
| Appendix A | Where each element is applied in portable (T-17); preferences for the optimizer (T-18) |
| Appendix B | Changes from the previous version (T-19), from `--previous` |
| Appendix C | Who decided each element (T-20) |
| Appendix D | The disclaimer, and the approval line for a final IPS |

### R.2 Tables

Table IDs are stable; T-1, T-6, T-7, T-8, T-9, T-18 and T-19 appear only when the IPS has their content. Rates render as percentages to two places (D1's steps to four); dollars to the cent; dates ISO. Every number is the TOML file's, D1's, or a cited run's.

T-12's results: **Meets** or **Falls short** for the required return; **Within** or **Breaches** for a limit measured on the SAA; **Not measured** for an ex-ante limit no cited run measures in its convention; **Monitored** for an ex-post limit, which only the portfolio's own record can test; **Not compared** when the expected returns and the requirement are on different bases.

### R.3 Language

- Neutral: "the owners chose", "the IPS sets", never "you should".
- Every ex-ante figure is called an estimate and theoretical; the paragraph under T-12 says so.
- A proposed element is shown as proposed in T-20, and the T-0 status reads "Draft: not yet approved by the owner" until the owner approves.
- No compliance claim (V14). The disclaimer in Appendix D is rendered verbatim.

### R.4 Files delivered

`ips.toml` (the record), `ips.json` (from `validate`, for other skills), `ips.md`, `ips.html`, `ips.pdf` (from `render`; the PDF from WeasyPrint, Chromium or Chrome), the evidence files and the CMA file cited, and the `derive` folder. The record is the TOML file and its SHA-256; a PDF carries its printer's timestamp and is a presentation copy.

### R.5 Quality checklist

Complete before delivering:

- [ ] `validate` passes; `ips.json` is written from the delivered `ips.toml`.
- [ ] `required` came from `required-return`, on the basis the owner stated, and its inputs are the owner's.
- [ ] Every limit names its measurement and action; none was written without the owner choosing it.
- [ ] Every SAA class maps to a `pt` class the owner uses, cash included, with a total-return proxy.
- [ ] Each evidence run is on the policy `.bmk`, as of the IPS's valuation date, with the riskless return, scenarios and confidence recorded.
- [ ] T-12 read: every shortfall or breach was put to the owner and their decision recorded in the rationale.
- [ ] Every element still `proposed` is listed for the owner; the status is `final` only with their approval date.
- [ ] `apply.sh` was generated from this version, and the owner was told to rehearse it on a copy.
- [ ] No real IPS, amount or account was written into a repository.
