# The client folder

- Status: **Approved** by the owner, 2026-12-28, and in force. Homes added on 2026-12-30 from the client onboarding and capital market assumptions SOPs. The exception for [invented clients](#invented-clients) added on 2026-12-30.

How one client's files are named and arranged, so that a person or a program can find any of them without being told where it is. The SOPs say what each record is and who keeps it. This page says where the records sit together, and gives a home to those the SOPs leave open.

It supports the SOPs and is not a procedure. Where it differs from an approved SOP, the SOP governs.

## Contents

- [Rules](#rules)
- [Layout](#layout)
- [Homes for the open records](#homes-for-the-open-records)
- [The client file](#the-client-file)
- [Journal notes](#journal-notes)
- [Filing a folder](#filing-a-folder)
- [Live books and closed copies](#live-books-and-closed-copies)
- [The firm's private files](#the-firms-private-files)
- [Invented clients](#invented-clients)

## Rules

1. **One client, one folder.** Nothing about one client is kept in another's folder. A record that covers several clients goes in the firm's private files.
2. **The folder is named by a code, not a name.** The code is short, such as `C001`, says nothing about the client, and is never used again for someone else. It is the client's file label in the exception log.
3. **The folder is private.** It is never a repository, public or private, that holds code or SOPs, and it is never placed inside one. The one exception is for [invented clients](#invented-clients).
4. **Dates are `YYYY-MM-DD`**, months `YYYY-MM` and quarters `YYYY-Qn`. A dated folder takes the as-of date of its document, not the day it was made. `trades/` takes the date of the trade plan.
5. **A folder is made when it is first needed.** An empty one means nothing, so a missing one is not an error.
6. **Nothing is destroyed** until `books-and-records-sop.md` sets the firm's period. A replaced document stays where it is.

## Layout

```text
<client code>/
  client.toml                 who this is, and where the live books are
  agreement/                  advisory agreement and disclosures, as signed
    transfers/<date>/         comparison and reasons for moving an account
    custodian/                the custodian's forms
  journal/<year>/             contact notes, with their attachments
  ebs/<as-of date>/           economic balance sheet
    sources/                  statements and the document checklist
  plan/<as-of date>/          financial plan
    sources/                  insurance, estate and benefit documents, tax return
    tax/                      ouch profile and output
  ips/<version>/              investment policy statement, with its evidence
  ips/checks/<date>/          quarterly checks, and tests of the SAA
  ips/tilts/<date>/           the client's copy of a tilt decision
  trades/<plan date>/         trade plan, orders, instructions to the client, fills, note to the client
  notices/<quarter>/          quarterly notice and any reply
  books/<date>/               closed copies of the .port file and the ledger
```

The file names inside `agreement/` are those in the *Records* section of the [client onboarding SOP](client-onboarding-sop.md#7-records). The file names inside `ebs/`, `plan/`, `ips/` and `trades/` are those in the *Outputs* and *Records* sections of the [EBS](economic-balance-sheet-sop.md#outputs), [financial plan](financial-plan-sop.md#outputs), [IPS](investment-policy-statement-sop.md#outputs), [asset allocation](asset-allocation-sop.md#outputs) and [portfolio implementation](portfolio-implementation-sop.md#outputs) SOPs.

## Homes for the open records

The SOPs ask for these records and say only "client folder" or "client file", or name no file.

| Record | Asked for by | Home |
|---|---|---|
| Advisory agreement and disclosures | Preconditions of the financial plan, IPS and portfolio implementation SOPs | `agreement/` |
| What the agreement allows: scope, authority, fee, who decides | Client onboarding SOP, step B6 | `agreement/summary-<date>.toml` |
| Contact notes, with the answer to "has anything changed?" | EBS, financial plan and IPS SOPs, stage E | `journal/<year>/` |
| Advice declined, and requests outside the firm's scope | Financial plan SOP, section 6; IPS SOP, section 6 | `journal/<year>/` |
| Insurance policies, estate documents, benefit booklets, tax return | Financial plan SOP, inputs | `plan/<date>/sources/` |
| Tax profile and output | Financial plan SOP, inputs | `plan/<date>/tax/` |
| Quarterly progress of the actions, with evidence | Financial plan SOP, step E1 | `plan/<date>/actions-<check date>.md`, beside the action list |
| Client's written confirmation of a balance sheet or plan | EBS SOP and financial plan SOP, step C2 | `confirmation-<date>`, in the document's folder |
| Client's signed approval of an IPS | IPS SOP, step C2 | `approval-<date>`, in `ips/<version>/` |
| Cash expected in or out; accounts held elsewhere, and what they buy | Portfolio implementation SOP, inputs | A journal note on the day the client says it, and a copy in `trades/<date>/` when a plan relies on it |
| Note to the client after trades | Portfolio implementation SOP, step E5 | `trades/<date>/client-note.md` |
| Tilt decision, the client's copy | Asset allocation SOP, outputs | `ips/tilts/<date>/` |
| Quarterly notices and replies | IPS SOP, step E4 | `notices/<quarter>/` |

## The client file

`client.toml` holds only what has no other home. It does not repeat the terms of the agreement, a review date or a balance. Those are read from the document that sets them.

```toml
schema = "client/1.0"
code = "C001"
name = "Example household"
status = "client"            # prospect, client or former
since = 2026-10-15           # the date of the advisory agreement; left out for a prospect
decision_makers = ["Alex Example", "Sam Example"]

[books]                      # the live files, outside this folder
portfolio = "~/books/C001/household.port"
ledger = "~/books/C001/ledger.db"
```

A former client keeps the folder and the code. Add `ended`, with the date.

## Journal notes

One note is one Markdown file, named `<date>-<short-title>.md`. Attachments go in a folder of the same name without `.md`. Two notes on one day differ in their titles.

```markdown
---
date: 2026-12-10
author: Adviser
contact: call                # call, meeting, email, letter, or none for an internal note
changed: "no"                # the client's answer to "has anything changed?": yes, no or not asked
event: false                 # true starts the 30 days for an update
---

What was said, in the client's words where they matter.
```

- `changed` is `yes`, `no` or `not asked`, in quotation marks, so that a program reads it as a word.
- `event` is `true` for anything in the lists of events in the [EBS](economic-balance-sheet-sop.md#e1-watch-for-events), [financial plan](financial-plan-sop.md#e2-watch-for-events) and [IPS](investment-policy-statement-sop.md#e3-watch-for-events) SOPs.
- A note may be edited until the end of the day it is written. After that it is only added to, under a heading `## Added <date>`. The first text stays as it was.

## Filing a folder

The SOPs say that an issued balance sheet, plan or IPS is never changed. To make that checkable, the operator files its folder once the client has confirmed or approved the document, and a `trades/` folder once its last record is in. Filing writes `filed.toml`:

```toml
schema = "filed/1.0"
kind = "ebs"                 # ebs, plan, ips or trades
filed_on = 2026-12-28
filed_by = "Operator"
prepared_by = "Operator"      # these four for ebs and trades only
prepared_on = 2026-12-23
reviewed_by = "Adviser"
reviewed_on = 2026-12-26
confirmed_on = 2026-12-28    # by the client, for ebs and plan only

[files]                      # SHA-256 of every file in the folder on that day
"ebs-2026-11-30-report.md" = "..."
```

- A folder without `filed.toml` is a draft, whatever its files say. This also gives the economic balance sheet a status, which it has nowhere else.
- After filing, no listed file is changed or removed. A file may be **added**, such as the quarterly progress of the actions. A correction is a new folder, as the SOPs require.
- The document in force is the filed one with the latest date, or for an IPS the latest effective date that has arrived. A newer draft beside it does not replace it.
- `plan.toml` and `ips.toml` already say who prepared and reviewed them, and `ips.toml` says when the client approved it. `filed.toml` does not repeat that.

## Live books and closed copies

The live `.port` file and beans ledger are databases that the tools write to. They stay **outside** the client folder, on the computer that runs the tools, because a service that copies files between computers can copy a database halfway through a change.

`books/<date>/` holds closed copies, made with `pt backup` and `beans backup` and never by copying the file. Make one at each month-end, and before and after trades. Anything that only reads, such as a viewer or a report, reads the copy and shows its date.

The live files need a backup of their own. The copies in the client folder are a record, not that backup.

## The firm's private files

These follow the same rules on dates and privacy, in one folder of their own. Their homes are already set: `assumptions/` by the [capital market assumptions SOP](capital-market-assumptions-sop.md#7-records), `allocation/` by the [asset allocation SOP](asset-allocation-sop.md#7-records), `trades/` by the [portfolio implementation SOP](portfolio-implementation-sop.md#7-records), and the exception log by the [guidelines](sop-guidelines.md#when-one-person-holds-the-senior-roles).

## Invented clients

**The exception to rule 3.** The folder of an invented client may be kept in a repository, in `portable/docs/case-studies/` and nowhere else. The owner decided this on 2026-12-30, so that the SOPs can be tested on cases that others can check ([Operation Proving Ground](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-proving-ground-roadmap.md)). Every other rule on this page still applies, except where this section says otherwise.

It holds only while all of these are true:

1. **Everything in the folder is invented.** No person, account, balance or event is taken from a real one, the owner included, and none is a real one with the details changed.
2. **The code runs from `C901` to `C999`.** Real clients never get a code in that range.
3. **It says so.** The case's first page says that the household is invented, and every signature and approval is marked as simulated. The disclosures and the agreement come from the [specimens](specimens/README.md).
4. **It holds no database and no vendor's prices.** The live `.port` file and ledger stay outside, as for any client, and so do their closed copies. In place of `books/<date>/`, the folder keeps the entries and commands that rebuild them.
5. **It is worked on outside the repository**, and copied in when a stage is finished. The skills refuse to open a client folder inside a repository. That refusal protects real clients, and is not switched off.

Keep invented folders in a place of their own, never beside real ones. The `client-onboarding` skill gives the next free code, so an empty folder named `C900` there makes the first one `C901`.

If anything real is found in one of these folders, stop work on it and tell the CCO the same day. Deleting the file is not enough, because the repository's history keeps it. If the repository is ever to be made public, the owner decides first whether the cases stay in it.
