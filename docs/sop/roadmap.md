# Standard operating procedures: roadmap

- Status (2026-12-23): **SOP-1 and SOP-2 wait for the CCO's approval.** The foundation (SOP-0) is merged. The economic balance sheet SOP is a draft, version 0.5. The COO approved it on 2026-12-23. The owner also set the [assumptions](README.md#what-the-sops-assume) of SEC registration and one person as CEO, COO and CCO. It waits for the CCO's approval, on a later day. The ten gaps found in beans are filed, and the two marked P1 are closed. Eight remain open. The financial plan SOP is a draft, version 0.5. The COO approved version 0.4 and the change in 0.5 on 2026-12-23, and its planning skill is built. It waits for the CCO's approval, on a later day. Its market-fall test waits for fafnir's capital market assumptions. The investment policy statement SOP is a draft, version 0.2. The owner decided its policies on 2026-12-23. It waits for the COO's approval. The owner asked for it to start while the first two wait for the later-day review.
- This is the one document that covers the whole project. The [index](README.md) says what each SOP covers, and the [guidelines](sop-guidelines.md) say how one is written and approved.
- The rule for the order of work, set by the owner on 2026-12-23: put each SOP in order before starting the next.

## Mission

Describe how an RIA is run on fafnir, portable, beans and the related projects, so that an operator can follow each process, a client can understand it, and the agent skills carry it out the same way.

## Milestones

| Milestone | Delivers | Repositories | State |
|---|---|---|---|
| SOP-0 | Structure, guidelines, terminology and template; [ADR 0008](../adr/0008-standard-operating-procedures.md) | alpha-tango | Done. The ADR was accepted on 2026-12-23. |
| SOP-1 | [Economic balance sheet](economic-balance-sheet-sop.md) | alpha-tango, beans | In progress |
| SOP-2 | [Financial plan](financial-plan-sop.md) | alpha-tango, beans, ouch | In progress |
| SOP-3 | [Investment policy statement](investment-policy-statement-sop.md) | alpha-tango | Drafted |
| SOP-4 | Asset allocation, strategic and tactical | alpha-tango, portable | Not started |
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
| P2 | [beans#47](https://github.com/rtrimble13/beans/issues/47) The automatic estimate counts investment income and loan interest | Enter amounts |
| P2 | [beans#48](https://github.com/rtrimble13/beans/issues/48) The preflight ignores the as-of date | Use the dated balance sheet |
| P2 | [beans#49](https://github.com/rtrimble13/beans/issues/49) The comparison leaves out debts | Take them from the two balance sheets |
| P2 | [beans#50](https://github.com/rtrimble13/beans/issues/50) A standard set of scenarios | One document for each, by hand |
| P2 | [beans#51](https://github.com/rtrimble13/beans/issues/51) Roll-forward, and a horizon set by date | Copy and edit the document |
| P2 | [beans#52](https://github.com/rtrimble13/beans/issues/52) A report file | Write the report by hand |
| P3 | [beans#53](https://github.com/rtrimble13/beans/issues/53) Check balances against the `.port` file | Compare by hand |
| P3 | [beans#54](https://github.com/rtrimble13/beans/issues/54) A separate rate for income | Test lower income |

**Dependencies.** Operation Longevity Planning's LP-3 also changes `beans economic`: a yearly schedule in today's dollars. beans#46 and beans#51 touch the same settings, so whichever is built second follows the first.

## SOP-2: Financial plan

| Priority | Issue | Until it is built |
|---|---|---|
| P1, built | [alpha-tango#33](https://github.com/rtrimble13/alpha-tango/issues/33) A `financial-plan` skill: goals, projection, scenarios, results and report | `financial-plan` 0.1.0 |
| P2 | [beans#56](https://github.com/rtrimble13/beans/issues/56) The schedule by year, by priority | Copy the schedules by hand, with one document for each goal level |
| P2 | [ouch#50](https://github.com/rtrimble13/ouch/issues/50) Tax for a later year | A scenario under today's law |

**Dependencies.** beans#56 and Operation Longevity Planning's LP-3 are the same yearly schedule, and should be built once. The planning return in step B3 comes from fafnir's capital market assumptions, which wait for the forecast history and its approval ([fafnir#371](https://github.com/rtrimble13/fafnir/issues/371)). Until then no plan can call a goal Secure.

## SOP-3: Investment policy statement

| Priority | Issue | Until it is built |
|---|---|---|
| P1 | [alpha-tango#36](https://github.com/rtrimble13/alpha-tango/issues/36) The candidate mixes side by side, and refusing a final IPS without the three losses. The comparison itself is built, in `investment-policy` 0.4.0 | The reviewer, and a table made by hand from `po frontier` and `plan_tool.py fall` |
| P2 | [alpha-tango#37](https://github.com/rtrimble13/alpha-tango/issues/37) The preparer, the reviewer and the SOP version in the IPS file | The review record |
| P2 | [alpha-tango#38](https://github.com/rtrimble13/alpha-tango/issues/38) Shared figures between the plan and the IPS | Copy by hand, and compare in the review |
| P2 | [alpha-tango#40](https://github.com/rtrimble13/alpha-tango/issues/40) The risk questionnaire on the firm's website, and its test after about 100 answers | The form `ips_tool.py questionnaire` writes, and a score that only starts a conversation |

**Dependencies.** Expected returns wait for fafnir's capital market assumptions, as in SOP-2. Until then an IPS says that its return was not tested.

## Operator actions

None. Nothing in this project runs on the fafnir host.

## Names

| Name | Meaning |
|---|---|
| `sops` | The project's key in fafnir's [projects.toml](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/projects.toml); its label is `project:sops` |
| `SOP-` | The prefix of its milestones |
