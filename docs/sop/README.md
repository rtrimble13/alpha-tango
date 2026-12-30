# Standard operating procedures

How to run a registered investment adviser (RIA) on fafnir, portable, beans and their companion tools, with the agent skills in this repository: what each process is for, the standard it is held to, and the steps from start to finish. "The firm" is the adviser that adopts these procedures.

The procedures (SOPs) are written for two readers:

- **Operators**, who carry out the processes.
- **Clients and prospective clients**, who want to understand how the firm operates or are conducting due diligence. The first three sections of every SOP are written for you, and need no knowledge of the tools.

An SOP says how the firm intends to work. It is not a contract, and not investment, tax or legal advice. Where an SOP differs from a client's advisory agreement, their investment policy statement (IPS) or the firm's Form ADV, that document governs.

## Contents

- [How the processes fit together](#how-the-processes-fit-together)
- [What the SOPs assume](#what-the-sops-assume)
- [Where each fact is kept](#where-each-fact-is-kept)
- [The SOPs](#the-sops)
- [What the tools do not do](#what-the-tools-do-not-do)
- [Writing and changing an SOP](#writing-and-changing-an-sop)

## How the processes fit together

Advice starts from the client's whole economic position, not from the portfolio. Each document answers one question and feeds the next.

```mermaid
flowchart LR
    EBS["Economic balance sheet<br/>What does the client have and owe,<br/>today and over a lifetime?"]
    FP["Financial plan<br/>What are the goals,<br/>and can they be met?"]
    IPS["Investment policy statement<br/>What return is needed,<br/>and what risk is acceptable?"]
    AA["Asset allocation (SAA/TAA)<br/>Which mix of assets<br/>fits the policy?"]
    IMP["Implementation<br/>Which holdings and trades<br/>get there, after tax?"]
    MON["Monitoring and reporting<br/>Is the portfolio within policy,<br/>and is the plan on track?"]
    EBS --> FP --> IPS --> AA --> IMP --> MON
    MON -->|"scheduled review, or a change<br/>in the client's life"| EBS
```

| Step | Takes in | Passes on |
|---|---|---|
| Economic balance sheet (EBS) | The household's books, and the client's expected income, spending, pensions and obligations | Economic net worth, its range, and the assumptions it depends on most |
| Financial plan | The EBS and the client's goals | Dated, prioritized goals, the savings and spending they need, and recommended actions |
| Investment policy statement (IPS) | The plan's goals and cash flows; the client's circumstances and tolerance for risk | The required return, risk limits, constraints, target allocation, ranges and policy benchmark |
| Asset allocation (SAA/TAA) | The IPS's objectives and limits; capital market assumptions | A strategic allocation for the IPS to adopt, and any tactical tilt within its ranges |
| Implementation | The target allocation; current holdings, tax lots and cash needs | Proposed trades, and the updated book of record |
| Monitoring and reporting | The book of record, the IPS and market data | Performance and risk against policy, exceptions, and the agenda for the next client review |

The chain is drawn in one direction, but the work goes back and forth. The IPS sets the limits an allocation must meet, and the strategic allocation is then written into the IPS and approved with it. A goal the IPS shows to be out of reach goes back to the plan.

Two things sit under every step: **market data and models** (fafnir and its companions), and **compliance and records**.

## What the SOPs assume

The owner set two working assumptions on 2026-12-23. They decide which rules the SOPs cite and how approvals work.

| Assumption | What follows | If it is not so |
|---|---|---|
| The firm is registered with the U.S. Securities and Exchange Commission (SEC) | The Investment Advisers Act and the SEC's rules are the regulatory baseline | A state-registered adviser follows its state's rules. The CCO corrects the references and the record periods in every SOP. |
| One person is chief executive officer (CEO), chief operating officer (COO) and chief compliance officer (CCO) | Nobody else in the firm's management checks that person's decisions, so the SOPs use [other controls](sop-guidelines.md#when-one-person-holds-the-senior-roles): later-day review, written reasons, and a log | Different people give the approvals, and the later-day rule is no longer needed |

These are assumptions for writing procedures. They do not state that any firm is registered. A firm's registration can be checked on the SEC's [Investment Adviser Public Disclosure](https://adviserinfo.sec.gov/) site. The CCO confirms the registration before the firm uses an SOP with a client.

## Where each fact is kept

Each fact has one home. A procedure reads it from there and never keeps a second copy to maintain.

| Fact | Kept in | Read or changed with |
|---|---|---|
| Household income, spending, assets and debts | The client's beans ledger | `beans` |
| Assumptions behind the EBS | A dated `beans economic` document, one per scenario | `beans economic`, the `beans-economic` skill |
| Goals and planning decisions | `plan.toml`, with the dated goals list and action list of the [financial plan](financial-plan-sop.md#outputs) | `financial-plan` |
| Investment policy | The client's `ips.toml`; its Markdown and PDF are copies | The [`investment-policy`](../../skills/portfolio-management/investment-policy/README.md) skill |
| Strategic allocation, tactical ranges | The IPS | As above |
| Target allocation in force today | The allocation policy in the client's `.port` file | `pt allocation` |
| Policy benchmark | A `.bmk` file, assigned in the `.port` file | `bmk`, `pt benchmark` |
| Accounts, holdings, tax lots, transactions | The client's `.port` file, reconciled to the custodian | `pt` |
| Prices, fundamentals, economic indicators, factors, forecasts | The fafnir warehouse | `duk` |

Two consequences:

- **The custodian's record is the outside check.** The `.port` file is the firm's book of record, and it is trusted once it reconciles to the custodian.
- **Investment accounts can appear twice.** They are assets in the beans ledger and holdings in the `.port` file. Any document that uses both must take their value from one of them and say which.

## The SOPs

**Status** is *Planned* (not written), *Draft* (written, not in force) or *Approved* (in force). **Tool support** says how much of the process today's tools and skills carry: *Good*, *Partial*, or *Manual* (people and documents). The first four were requested by the owner, the rest are proposed, and the list can change as the work proceeds.

### Advice and portfolio management

| Order | SOP file | Covers | Tools and skills | Tool support | Status |
|---|---|---|---|---|---|
| 1 | [`economic-balance-sheet-sop.md`](economic-balance-sheet-sop.md) | Building the client's EBS, testing its assumptions, updating it | beans, `beans-economic` | Good | Approved |
| 2 | [`financial-plan-sop.md`](financial-plan-sop.md) | Goals, cash flow, funding, protection, tax and estate topics; the written plan; its periodic update | `financial-plan`, `ouch` (tax estimates), the EBS | Partial | Approved |
| 3 | [`investment-policy-statement-sop.md`](investment-policy-statement-sop.md) | Developing, approving, reviewing and amending the IPS; checking the portfolio against it | `investment-policy`, `financial-plan`, `po`, `bmk` | Partial | Approved |
| 4 | [`asset-allocation-sop.md`](asset-allocation-sop.md) | Setting the firm's asset classes, producing the SAA for an IPS, deciding tactical tilts, monitoring drift, periodic reassessment | `portfolio-optimization`, `investment-policy`, `po`, `pt` | Partial | Approved |
| 5 | [`portfolio-implementation-sop.md`](portfolio-implementation-sop.md) | Rebalancing, tax-aware trade plans, approval, placing orders, recording and checking the fills, trade errors | `portfolio-optimization`, `investment-policy` (its book check), `po`, `pt` | Partial | Approved |
| Later | `security-research-sop.md` | Screening, valuing and approving securities and funds | `equity-screening`, `equity-valuation` | Partial | Planned |
| Later | `performance-and-risk-reporting-sop.md` | Reports against benchmark and policy; exceptions | `portfolio-analytics`, `investment-policy` (its book check), the `factor-analysis` skills | Good | Planned |

### Client relationship

| Order | SOP file | Covers | Tools and skills | Tool support | Status |
|---|---|---|---|---|---|
| 7 | [`client-onboarding-sop.md`](client-onboarding-sop.md) | Accepting a client, disclosures, the agreement and its authority, fact-finding, moving accounts, opening the client's files | `client-onboarding`, `pt` | Partial | In force |
| Later | `client-review-sop.md` | The scheduled review, life events, updating each document in order | The skills of the SOPs it calls | Partial | Planned |
| Later | `fees-and-billing-sop.md` | Calculating, checking and recording advisory fees | `pt` records fees paid; it does not calculate them | Manual | Planned |

### Books, data and models

| Order | SOP file | Covers | Tools and skills | Tool support | Status |
|---|---|---|---|---|---|
| Later | `book-of-record-sop.md` | Importing custodian data, reconciling, pricing and valuing | `pt`, portable's `broker-import` | Good | Planned |
| Later | `market-data-operations-sop.md` | The nightly load, data-quality review, recovery | fafnir, dorq, `fafnir-dba`, `fafnir-stand-to` | Good | Planned |
| 6 | [`capital-market-assumptions-sop.md`](capital-market-assumptions-sop.md) | Approving the method behind the firm's expected returns, volatilities and correlations; releasing, checking and correcting each quarter's figures | `capital-market-assumptions`, norn, `duk forecast cma` | Partial | In force |
| Later | `model-governance-sop.md` | Approving, monitoring and retiring factor and forecast models | fu, norn, `factor-model-health`, `fafnir-factors`, `fafnir-forecasts` | Partial | Planned |

### Compliance and resilience

| Order | SOP file | Covers | Tools and skills | Tool support | Status |
|---|---|---|---|---|---|
| Later | `compliance-program-sop.md` | The annual compliance review, code of ethics, conflicts, supervision | None | Manual | Planned |
| Later | `books-and-records-sop.md` | What is kept, where, for how long, and how it is retrieved | Git, the tools' own records | Manual | Planned |
| Later | `client-privacy-and-incident-response-sop.md` | Protecting client data, use of AI agents with it, responding to a breach | None | Manual | Planned |
| Later | `business-continuity-sop.md` | Backup, recovery and succession | fafnir's backups, file copies | Partial | Planned |

**Why this order.** The first four follow the chain above, so each SOP can cite the outputs of the one before. The EBS comes first because the plan and the IPS both draw on it, and its tool and skill already exist.

**Boundary between the IPS and allocation SOPs.** The IPS SOP covers the policy document and the client's approval of it. The allocation SOP covers how the SAA is produced and measured, tactical decisions within the ranges, and drift.

## What the tools do not do

These limits shape the procedures. Each SOP says what a person does instead.

- **One household at a time.** A beans ledger and a `.port` file each hold one household. Nothing adds up assets, exceptions or trades across clients.
- **Planning stops at the numbers.** The `financial-plan` skill tests goals and sizes insurance cover, and `ouch` estimates this year's tax. People review policies and estate documents, and refer the client to a specialist ([financial plan SOP](financial-plan-sop.md#8-skills-and-tools)). Retirement-spending support is planned as [Operation Longevity Planning](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-longevity-master-roadmap.md), whose build has not started.
- **No order entry.** `po` proposes trades. People place them with the custodian, then record them in the `.port` file.
- **Capital market assumptions are not in use yet.** The `capital-market-assumptions` skill saves them from fafnir, and the `financial-plan` and `investment-policy` skills read its files. No set has been released yet. The model's first version is to cover the nine classes on the firm's list. The [asset allocation SOP](asset-allocation-sop.md#a4-set-the-forecasts) says what is used until then.
- **No claim of GIPS compliance.** portable's methods are modelled on the GIPS standards, and it says that no compliance is claimed. Presenting reports to other readers is outside [its scope](https://github.com/rtrimble13/portable/blob/main/docs/adr/0064-the-standard-binds-what-changes-a-number.md), so client reports need the firm's own review.
- **No client-relationship, billing, document-signing or records-archive system.**

## Writing and changing an SOP

| Document | Use it to |
|---|---|
| [SOP guidelines](sop-guidelines.md) | Write, review, approve and maintain an SOP, and keep skills in line with it |
| [SOP terminology](sop-terminology.md) | Use the same words for the same things, and translate the tools' words |
| [SOP template](../../templates/sop/sop.md.tmpl) | Start a new SOP |
| [The client folder](client-folder.md) | Find or file any of a client's records: folder names, contact notes and filed documents |
| [Specimen client documents](specimens/README.md) | Test the client onboarding SOP on an invented household. Never for a real client. |
| [SOP roadmap](roadmap.md) | See what is being worked on, and what each SOP still waits for |
| [ADR 0008](../adr/0008-standard-operating-procedures.md) | Read why SOPs live here and how they relate to skills |
