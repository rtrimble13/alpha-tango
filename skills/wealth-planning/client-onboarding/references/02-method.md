# Client onboarding: Section M (method)

Part of the `client-onboarding` skill ([SKILL.md](../SKILL.md)). The rules come from the [client onboarding SOP](../../../../docs/sop/client-onboarding-sop.md). Where they differ, the SOP governs.

## Contents

- [M.1 The files](#m1-the-files)
- [M.2 Counting the days](#m2-counting-the-days)
- [M.3 What `start` requires](#m3-what-start-requires)
- [M.4 The request and the promised dates](#m4-the-request-and-the-promised-dates)
- [M.5 The opening check](#m5-the-opening-check)
- [M.6 What the script cannot see](#m6-what-the-script-cannot-see)

## M.1 The files

| File | Written by | Holds |
|---|---|---|
| `client.toml` | `open`, then `start` | The code, the name, the status and the decision-makers, as the [client folder standard](../../../../docs/sop/client-folder.md#the-client-file) defines |
| `agreement/deliveries.toml` | `open`, then `deliver` | The people who will advise the client, and one entry for each document sent to each person |
| `agreement/summary-<date>.toml` | A person, from `assets/agreement-summary.toml` | What the agreement allows. The latest date is used |
| `agreement/identity.toml` | A person, from `assets/identity.toml` | Who was checked, how and when |
| `agreement/transfers/<date>/transfer.toml` | A person, from `assets/account-transfer.toml` | The dates and reasons for moving one account |
| `ebs/<date>/sources/document-request.csv` | `request`, then a person marks it | One row for each document |
| `agreement/opening-check-<date>.md` and `.json` | `check` | The result of the nine points. A second one on the same day gets a number |
| `firm-documents.toml` | The CCO, in the firm's private files | The disclosures in use, with their dates |

Codes run `C001`, `C002` and on. The next one is one more than the highest folder found, so keep every folder, also after a client leaves.

Names are compared exactly. "Alex Example" and "A. Example" are two people to the script.

## M.2 Counting the days

A business day is one on which the New York Stock Exchange is open. The script works out the regular holidays. It does not know a special closing, such as a day of mourning: then add a day by hand.

Two **full** business days must pass between the last disclosure and a signature. Neither the day of delivery nor the day of signing counts.

| Last disclosure | Full business days | First day to sign |
|---|---|---|
| Wednesday, January 6, 2027 | January 7 and 8 | Monday, January 11 |
| Thursday, January 7, 2027 | January 8 and 11 | Tuesday, January 12 |
| Friday, January 15, 2027 | January 19 and 20. Monday the 18th is a holiday | Thursday, January 21 |

Every decision-maker must have the current relationship summary, brochure and privacy notice, and a supplement for each adviser named in `deliveries.toml`. The first delivery of the current version counts. An older version does not. If the firm issues a new version after a delivery, `ready` asks for it, also if the old one was current that day.

## M.3 What `start` requires

- Everything `ready` requires, and each signature on or after that person's first day.
- The firm's signature on or after every client's.
- For each decision-maker and each trust: the kind of document, who saw it and when, and a sanctions search, none of them later than the firm's signature. A document that had expired when it was seen is refused. `searched_in` names the list that was searched, and its date. `clear` without it is refused. A result of `someone_else` needs a reason. A result of `possible` or `not_searched` stops here.
- A summary that names who may instruct, who decides tilts and who votes; shows the fee in dollars; starts an asset-based fee no earlier than the investment policy; gives each account a yes or no on discretion and fee deduction; allows no payment to a third party; and has a trusted contact or a refusal for each person.

It then sets the status to `client` and `since` to the firm's signature. Nothing else in `client.toml` changes.

## M.4 The request and the promised dates

`request` writes the list from `assets/request-items.toml`, with a row for each person where the document is personal. Use `--skip` for what does not apply. It is refused for a prospect, because the firm asks for no documents before the agreement.

| Mark | Meaning |
|---|---|
| `received` | It is in the folder. Say where in `filed_in` |
| `does_not_exist` | There is none. For a will or a policy, this is a finding for the plan |
| `not_applicable` | It does not apply to this household |
| `outstanding` | It is still to come. `expected` must hold a date |

`status` counts from `since`: 60 days for the balance sheet, 120 for the plan and the investment policy. A document counts as done on the `confirmed_on` or `filed_on` date in its `filed.toml`. `status` exits with 1 if anything is late.

## M.5 The opening check

| # | Point | Who judges | Fails when |
|---|---|---|---|
| 1 | Signatures and disclosures | Script | Anything in M.2 or a signature in M.3 is wrong |
| 2 | Identity and sanctions | Script | As in M.3 |
| 3 | The summary matches the agreement | Reviewer; the script tests that it is complete | The reviewer finds a difference, or a part is missing |
| 4 | The custodian's forms | Reviewer | A form gives the firm more authority than the agreement does |
| 5 | The accounts | Script, with `pt` | The open accounts in the book are not those in the summary, `pt validate` has a problem or a warning, or `pt reconcile` finds a difference |
| 6 | Holdings, dates and cost | Reviewer | A line differs from the old firm's last statement, or an unknown cost is not listed for the client |
| 7 | Accounts that moved | Script | For an account marked `moves`: no comparison, dates out of order, a comparison before the client confirmed a balance sheet, no reasons, or for a retirement account no fiduciary statement |
| 8 | The document request | Script | An item has no mark, or is outstanding with no date |
| 9 | The folder | Script and reviewer | A text file seems to hold a Social Security number, an account number or a password, or a file looks like a copy of an identity document |

The review must say who opened the files and who checked them. If they are the same person, the check must be dated on a later day, and the result says so.

The check passes only if all nine points do. Until then no investment policy is approved and no trade is made.

`pt reconcile` compares prices too, so load prices before the check.

**An account still in transfer** does not hold up the others. List it in the review under `[[on_its_way]]`, with a statement less than 30 days old and the date it is expected. Point 5 then does not look for it in the book. The result names it as not covered, and nobody trades in it until the check has been repeated with it.

**Accounts that the policy counts and the firm does not manage** are added to the book after the check. If the check is repeated later, name them in the review's `counted_only`.

**A comparison that came too early** stays in the record with its own date. It passes point 7 only with a `[repeated]` part, which shows that it was given again after the balance sheet was confirmed, that the client answered, and that the CCO accepted it (X13).

**A full account number** is more than its last four characters. The script looks for the words "account number", "account no." or "account #" with five digits or more behind them. The reviewer looks for the rest.

The result prints what the identity record says beside each result, so that `clear` is never read alone.

## M.6 What the script cannot see

- Whether a date in a file is true. It compares what people recorded.
- Anything inside a PDF or a picture, the signed agreement included.
- Whether the client understood, was free to decide, or should have been accepted.
- The yearly repeat of the sanctions search, which belongs to the yearly review.
