# client-onboarding

Keeps the record of taking on a new client: it opens the folder, dates the disclosures, says when the agreement may be signed, writes one document request, follows the promised dates, and checks everything before the first trade. It never signs, accepts a client or confirms an identity.

| | |
|---|---|
| **Domain / plugin** | `wealth-planning` |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Procedure it serves** | [Client onboarding SOP](../../../docs/sop/client-onboarding-sop.md) |
| **Needs** | Python 3.11; **portable 0.37.0 or later** (`pt`) for the opening check |
| **Runs best in** | Claude Code, or another agent runtime with a shell, on the computer that holds the client folders |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and [Section M](references/02-method.md).

## What it does

| Task | Example request |
|---|---|
| Open a folder | "Open a folder for a new prospect. Two decision-makers." |
| Record a disclosure | "I handed them both the brochure today." |
| Say when they may sign | "Can the Examples sign on Friday?" |
| Ask for documents | "Write the document request for a balance sheet at the end of May." |
| Follow the dates | "What is still missing for C001, and what is late?" |
| Check before trading | "The review is filled in. Run the opening check." |

## Before you start

1. **A private place for client folders.** Never inside a repository. The script refuses one.
2. **The firm's list of current disclosures.** Copy [`assets/firm-documents.toml`](assets/firm-documents.toml) to the firm's private files. The CCO keeps it up to date.
3. **The CCO's decision** on which services, AI services included, may process client information.

The firm brings its own disclosures and a form of agreement that a lawyer has read. This skill supplies neither.

## What you fill in

| Form | When | Who |
|---|---|---|
| [`agreement-summary.toml`](assets/agreement-summary.toml) | After signing | Operator; the adviser reads it against the agreement |
| [`identity.toml`](assets/identity.toml) | Before the firm signs | Operator |
| [`account-transfer.toml`](assets/account-transfer.toml) | For each account that moves | Adviser |
| [`opening-check-review.toml`](assets/opening-check-review.toml) | Before the first trade | Reviewer |

## When it stops

| It stops when | What to do |
|---|---|
| A disclosure is missing or out of date | Send it. The two business days start again |
| Someone signed too early, or has not signed | The firm does no work until it is put right (SOP, X3 and X6) |
| A name may be on the sanctions list | The CCO decides |
| The book holds an account the agreement does not | Amend the agreement, or take the account out |
| The same person opened the files and checks them on the same day | Check on a later day |

## Limits

It compares what people recorded, and cannot tell whether a date is true. It does not read PDFs or pictures. It knows the regular market holidays, and not a special closing.
