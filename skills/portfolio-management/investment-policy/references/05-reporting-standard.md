# Investment policy: Section R (reporting standard)

Part of the `investment-policy` skill ([SKILL.md](../SKILL.md)). The rendered IPS, its tables, the language it uses, and the checklist completed before delivery. `ips_tool.py render` writes the document; nothing in it is typed by hand.

## Contents

- [R.1 The document](#r1-the-document)
- [R.2 Tables](#r2-tables)
- [R.3 Language](#r3-language)
- [R.4 Files delivered](#r4-files-delivered)
- [R.5 Quality checklist](#r5-quality-checklist)
- [R.6 The check report (Task 3)](#r6-the-check-report-task-3)
- [R.7 The page in plain words](#r7-the-page-in-plain-words)

### R.1 The document

| Part | Holds |
|---|---|
| Title and T-0 | Investor, version, status, effective, prepared and approved dates, who prepared and reviewed it, the procedure and plan it was made under, what it supersedes, next review, the TOML file's SHA-256 |
| §1 Purpose and scope | What the IPS governs; review triggers |
| §2 Investor circumstances and goals | Summary, stage, circumstances, goals (T-1) |
| §3 Return objective | Narrative; required and desired returns with their basis (T-2); the costs the plan leaves out (T-22); D1's inputs and steps (T-3) |
| §4 Risk objective | Narrative; ability, willingness, overall (T-4); the gap note; limits with their conventions (T-5) |
| §5 Constraints | Time horizon (T-6), liquidity (T-7) and money set aside (T-23), taxes and location (T-8), what each account can buy (T-24), legal, unique circumstances (T-9) |
| §6 Investment guidelines | T-10 |
| §7 Strategic asset allocation | Rationale; targets, ranges, corridors, proxies (T-11); method and CMAs; the mixes considered (T-21), and why this one; the SAA against the objectives (T-12) |
| §8 Benchmark | Composition and series (T-13); SAMURAI (T-14) |
| §9 Rebalancing | T-15 |
| §10 Monitoring and review | T-16 |
| Appendix A | Where each element is applied in portable (T-17); preferences for the optimizer (T-18) |
| Appendix B | Changes from the previous version (T-19), from `--previous` |
| Appendix C | Who decided each element (T-20) |
| Appendix D | The disclaimer, and the approval line for a final IPS |

### R.2 Tables

Table IDs are stable; T-1, T-6, T-7, T-8, T-9, T-18, T-19 and T-21 to T-24 appear only when the IPS has their content. Rates render as percentages to two places (D1's steps to four); dollars to the cent; dates ISO. Every number is the TOML file's, D1's, or a cited run's. T-1 puts payments that differ only by the year in their name in one row.

T-12's results: **Meets** or **Falls short** for the required return; **Within** or **Breaches** for a limit measured on the SAA; **Not measured** for an ex-ante limit no cited run measures in its convention; **Monitored** for an ex-post limit, which only the portfolio's own record can test; **Not tested** when the run used average past returns or the IPS does not state their basis, and then no return is shown; **Not compared** when the expected returns and the requirement are on different bases.

### R.3 Language

- Neutral: "the owners chose", "the IPS sets", never "you should".
- Every ex-ante figure is called an estimate and theoretical; the paragraph under T-12 says so.
- A proposed element is shown as proposed in T-20, and the T-0 status reads "Draft: not yet approved by the owner" until the owner approves.
- No compliance claim (V14). The disclaimer in Appendix D is rendered verbatim.

### R.4 Files delivered

`ips.toml` (the record), `ips.json` (from `validate`, for other skills), `ips.md`, `ips.html`, `ips.pdf` and, with `--plain`, the same three for `ips-plain` (from `render`; the PDF from WeasyPrint, Chromium or Chrome), the evidence files and the CMA file cited, and the `derive` folder. The record is the TOML file and its SHA-256; a PDF carries its printer's timestamp and is a presentation copy.

### R.5 Quality checklist

Complete before delivering:

- [ ] `validate` passes; `ips.json` is written from the delivered `ips.toml`.
- [ ] `required` came from `required-return`, on the basis the owner stated, and its inputs are the owner's.
- [ ] Every limit names its measurement and action; none was written without the owner choosing it.
- [ ] Every SAA class maps to a `pt` class the owner uses, cash included, with a total-return proxy.
- [ ] Each evidence run is on the policy `.bmk`, as of the IPS's valuation date, with the riskless return, scenarios and confidence recorded.
- [ ] `ips-plain` read as the owner would read it, and each owner has a line to sign.
- [ ] T-21 read: the owner saw at least three mixes, and any extra risk has their reason. Any borrowed return was named to them.
- [ ] T-12 read: every shortfall or breach was put to the owner and their decision recorded in the rationale.
- [ ] Every element still `proposed` is listed for the owner; the status is `final` only with their approval date.
- [ ] `apply.sh` was generated from this version, and the owner was told to rehearse it on a copy.
- [ ] No real IPS, amount or account was written into a repository.

### R.6 The check report (Task 3)

`ips_tool.py check ips.toml --in DIR --out OUT` writes `check.md` and `check.json` (`ips-check/1.0`), from the answers `collect` gathered (P.7). It refuses answers collected for another IPS, by SHA-256. Every figure is portable's; the only arithmetic is D4, D14 and D15. It opens with the IPS, the `.port` and its SHA-256, the tools' versions and the count of items needing the owner's attention, each listed with the action the IPS names for it.

| Table | Sets beside each other | Results |
|---|---|---|
| K-1 | The IPS's status, effective date and next review, and the date the `.port` is valued through | Approved or Draft; In force or Not yet in force; Not yet due or Overdue; Yes or No |
| K-2 | Each account's tax status in the IPS and in the `.port` | Same, Differs, Not in the IPS, Not in the `.port`, Not measured |
| K-3 | The `.port`'s allocation policy against the SAA | The SAA, A tilt inside the range, Outside the range, Missing, Not measured; the band named when it is not the corridor; a class in the `.port` but not the IPS |
| K-4 | Each class's weight from `pt allocation drift` against its range, with `pt`'s band status | Inside; Inside the range, outside the corridor: rebalancing is due; Outside the range |
| K-5 | The benchmark and risk-free series in effect against the IPS's | Same, Differs (or no benchmark assigned), Not measured |
| K-6 | Exclusions held, the largest single security (D4, vehicles exempt) against the cap, positions held as they are | Not held, Held: breaches; Within, Breaches; Held, Not held |
| K-7 | Each risk limit against the book's figure in the limit's convention, from the answer named | Within, Breaches, Not measured with the reason |
| K-8 | Each command portable refused or did not answer | Only when there is one |
| K-9 | Every command run, with its exit code | |

Ex-ante figures are labelled theoretical. The report decides nothing: what to do about an item is the owner's, by the IPS's action. It carries its own disclaimer, rendered verbatim.

Before delivering a check: the IPS is the one in force; the answers are as of the date the owner named and the `.port` was valued through it; the `.port`'s SHA-256 did not change; every "Not measured" has its reason; every item needing attention was put to the owner with the IPS's action, and none was resolved for them.

### R.7 The page in plain words

`render --plain` writes `ips-plain` from the same `ips.toml`, so the two cannot differ. The owners sign it, with the full version behind it. It has six parts: what the money is for and the return it needs; how much they could lose; the mix, and when the firm acts; what the firm will do; what it will not do or buy; and the approval, with a line for each name in `document.owners`, for the firm, and for the CCO when there is an exception.

It repeats the owner's own fields, such as `summary`, `action`, `prohibited` and `review_triggers`, word for word. Write those so that the client can read them. If the return was not tested, the page says so directly under the goals.
