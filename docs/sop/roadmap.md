# Standard operating procedures: roadmap

- Status (2026-12-25): **SOP-1 and SOP-2 are in force. SOP-3 and SOP-4 are drafts.**
  - **Economic balance sheet:** version 1.2. The ten gaps found in beans are filed. Five are closed, the two marked P1 among them, and five remain open.
  - **Financial plan:** version 1.0. Its planning skill is built. Its market-fall test waits for fafnir's capital market assumptions.
  - **Investment policy statement:** version 0.4. The owner decided its policies on 2026-12-23, and approved it as COO on 2026-12-25, as version 0.3. It waits for the CCO's approval, on a later day.
  - **Asset allocation:** version 0.4. The owner decided its policies on 2026-12-25, among them that the firm's forecasts and a robust optimizer divide each mix, and the skill now does so. It waits for the COO's approval, then the CCO's on a later day. The owner asked on 2026-12-25 for the draft to start before SOP-3's last approval.
  - The owner set the [assumptions](README.md#what-the-sops-assume) of SEC registration and one person as CEO, COO and CCO.
- This is the one document that covers the whole project. The [index](README.md) says what each SOP covers, and the [guidelines](sop-guidelines.md) say how one is written and approved.
- The rule for the order of work, set by the owner on 2026-12-23: put each SOP in order before starting the next.

## Mission

Describe how an RIA is run on fafnir, portable, beans and the related projects, so that an operator can follow each process, a client can understand it, and the agent skills carry it out the same way.

## Milestones

| Milestone | Delivers | Repositories | State |
|---|---|---|---|
| SOP-0 | Structure, guidelines, terminology and template; [ADR 0008](../adr/0008-standard-operating-procedures.md) | alpha-tango | Done. The ADR was accepted on 2026-12-23. |
| SOP-1 | [Economic balance sheet](economic-balance-sheet-sop.md) | alpha-tango, beans | In force, 2026-12-25 |
| SOP-2 | [Financial plan](financial-plan-sop.md) | alpha-tango, beans, ouch | In force, 2026-12-25 |
| SOP-3 | [Investment policy statement](investment-policy-statement-sop.md) | alpha-tango | Drafted |
| SOP-4 | [Asset allocation](asset-allocation-sop.md), strategic and tactical | alpha-tango, norn, portable | Drafted |
| Later | The other SOPs in the [index](README.md#the-sops), numbered when they start | As each needs | Not started |

A milestone's gaps are issues in the repository that owns the skill or tool, with the label `project:sops` and a milestone of the same name.

## When an SOP is in order

- [ ] The owner has decided its open questions, and it is approved as version 1.0.
- [ ] Every gap in its section 8 has an issue.
- [ ] The issues marked P1 are closed, and the SOP and skill have been checked against each other again.

Issues marked P2 and P3 may stay open. Until they close, the SOP says what a person does instead.

## SOP-1: Economic balance sheet

| Priority | Issue | Until it is built |
|---|---|---|
| P1 | [beans#45](https://github.com/rtrimble13/beans/issues/45) Sensitivity does not test dated schedules. Closed by [beans#55](https://github.com/rtrimble13/beans/pull/55) | Done |
| P1 | [beans#46](https://github.com/rtrimble13/beans/issues/46) Real and nominal rates can be mixed. Closed by [beans#55](https://github.com/rtrimble13/beans/pull/55) | Done |
| P2 | [beans#47](https://github.com/rtrimble13/beans/issues/47) The automatic estimate counts investment income and loan interest. Closed by beans 1.5.0 | Done |
| P2 | [beans#48](https://github.com/rtrimble13/beans/issues/48) The preflight ignores the as-of date. Closed by beans 1.5.0 | Done |
| P2 | [beans#49](https://github.com/rtrimble13/beans/issues/49) The comparison leaves out debts. Closed by beans 1.5.0 | Done |
| P2 | [beans#50](https://github.com/rtrimble13/beans/issues/50) A standard set of scenarios | One document for each, by hand |
| P2 | [beans#51](https://github.com/rtrimble13/beans/issues/51) Roll-forward, and a horizon set by date | Copy and edit the document |
| P2 | [beans#52](https://github.com/rtrimble13/beans/issues/52) A report file | Write the report by hand |
| P3 | [beans#53](https://github.com/rtrimble13/beans/issues/53) Check balances against the `.port` file | Compare by hand |
| P3 | [beans#54](https://github.com/rtrimble13/beans/issues/54) A separate rate for income | Test lower income |

**Dependencies.** Operation Longevity Planning's LP-3 also changes `beans economic`: a yearly schedule in today's dollars. beans#46 and beans#51 touch the same settings, so whichever is built second follows the first.

## SOP-2: Financial plan

| Priority | Issue | Until it is built |
|---|---|---|
| P1, built | [alpha-tango#33](https://github.com/rtrimble13/alpha-tango/issues/33) A `financial-plan` skill: goals, projection, scenarios, results and report | Done |
| P2 | [beans#56](https://github.com/rtrimble13/beans/issues/56) The schedule by year, by priority | Copy the schedules by hand, with one document for each goal level |
| P2 | [ouch#50](https://github.com/rtrimble13/ouch/issues/50) Tax for a later year | A scenario under today's law |

**Dependencies.** beans#56 and Operation Longevity Planning's LP-3 are the same yearly schedule, and should be built once. The planning return in step B3 comes from fafnir's capital market assumptions, which wait for the forecast history and its approval ([fafnir#371](https://github.com/rtrimble13/fafnir/issues/371)). Until then no plan can call a goal Secure.

## SOP-3: Investment policy statement

| Priority | Issue | Until it is built |
|---|---|---|
| P1, built | [alpha-tango#36](https://github.com/rtrimble13/alpha-tango/issues/36) The candidate mixes side by side, and refusing a final IPS without the three losses | Done, in `investment-policy` 0.5.0 |
| P2, built | [alpha-tango#37](https://github.com/rtrimble13/alpha-tango/issues/37) The preparer, the reviewer and the SOP version in the IPS file | Done, in `investment-policy` 0.5.0 |
| P2, built | [alpha-tango#38](https://github.com/rtrimble13/alpha-tango/issues/38) Shared figures between the plan and the IPS | Done, in `investment-policy` 0.6.0 and `financial-plan` 0.3.0 |
| P2 | [alpha-tango#40](https://github.com/rtrimble13/alpha-tango/issues/40) The risk questionnaire on the firm's website, and its test after about 100 answers | The form `ips_tool.py questionnaire` writes, and a score that only starts a conversation |
| P3 | [alpha-tango#42](https://github.com/rtrimble13/alpha-tango/issues/42) Revisit the questionnaire's questions, weights and bands | Version 1.0 |

**Dependencies.** Expected returns wait for fafnir's capital market assumptions, as in SOP-2. Until then an IPS says that its return was not tested.

## SOP-4: Asset allocation

| Priority | Issue | Until it is built |
|---|---|---|
| P1, built | [alpha-tango#49](https://github.com/rtrimble13/alpha-tango/issues/49) The firm's asset classes as one file, and an expected return for the classes fafnir gives none | Done, in `investment-policy` 0.7.0 |
| P2 | [alpha-tango#50](https://github.com/rtrimble13/alpha-tango/issues/50) The monthly drift sheet for every client | `pt allocation drift` for each client, and a sheet by hand |
| P3 | [alpha-tango#51](https://github.com/rtrimble13/alpha-tango/issues/51) Check a tilt before it goes in the book, and flag its end. P1 before the first tilt | The firm makes no tilts |
| P1 | [portable#132](https://github.com/rtrimble13/portable/issues/132) Read a volatility and covariance forecast in `po` | `po` estimates them from every month of the funds' prices, and the operator compares |
| P2 | [alpha-tango#52](https://github.com/rtrimble13/alpha-tango/issues/52) Repeat an optimizer run with lower forecasts | A second run by hand |
| P3 | [norn#95](https://github.com/rtrimble13/norn/issues/95) Expected returns for foreign stocks and core US bonds. Built, and waiting to be published | Borrow the closest class's estimate |
| P1 | [alpha-tango#57](https://github.com/rtrimble13/alpha-tango/issues/57) Compare foreign stocks and municipal bonds on the same basis as the other classes. Needed before the optimizer uses the first approved assumptions | Divide each mix as the reference mix is |
| P3 | [portable#8](https://github.com/rtrimble13/portable/issues/8) How much of a result came from the tilts | Not needed while there are none |

**Dependencies.** Expected returns wait for fafnir's capital market assumptions, as in SOP-2. Mixes can be built without them, from the reference mix, and the IPS says that its return was not tested. The owner asked on 2026-12-25 for the assumptions to cover every class on the list.

## Operator actions

None. Nothing in this project runs on the fafnir host.

## Names

| Name | Meaning |
|---|---|
| `sops` | The project's key in fafnir's [projects.toml](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/projects.toml); its label is `project:sops` |
| `SOP-` | The prefix of its milestones |
