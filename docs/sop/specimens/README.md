# Specimen client documents

- Status: prepared 2026-12-30 for [Operation Proving Ground](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-proving-ground-roadmap.md), its stage PG-1.
- **For [invented clients](../client-folder.md#invented-clients) only. Never give one to a real person.**

The [client onboarding SOP](../client-onboarding-sop.md) cannot run without a firm's disclosures and a form of agreement. These stand in for them, so that the procedure can be tested on invented households. They belong to **Example Advisers LLC**, a firm that does not exist. Its one adviser is **Adviser One**, and its custodian is **Example Custodian**.

They are not a starting point for the firm's own documents. No lawyer has read them, and the SEC has not received them.

## The documents

| Document | Follows | File |
|---|---|---|
| Relationship summary | Form ADV Part 3 (Form CRS): its headings, order, required sentences and two-page limit | [relationship-summary.md](relationship-summary.md) |
| Brochure | Form ADV Part 2A, items 1 to 18 | [brochure.md](brochure.md) |
| Brochure supplement | Form ADV Part 2B, items 1 to 6, for Adviser One | [brochure-supplement.md](brochure-supplement.md) |
| Privacy notice | The model form in Regulation S-P, appendix A, without its layout. Its instructions were followed. Its standard sentences were not compared with the official form, which is a picture. | [privacy-notice.md](privacy-notice.md) |
| Advisory agreement | [Step B1](../client-onboarding-sop.md#b1-prepare-the-agreement) and policies P6 to P11 of the onboarding SOP | [advisory-agreement.md](advisory-agreement.md) |
| List of current versions | The `client-onboarding` skill, for its `--documents` option | [firm-documents.toml](firm-documents.toml) |

## Use them in a case

1. **Make the copies the client receives.** This writes one PDF for each document, with "SPECIMEN" across every page. It needs pandoc and Chrome or Chromium.

   ```bash
   python3 scripts/specimens.py --out <folder>
   ```

2. **Fill in the agreement.** Copy `advisory-agreement.md` into the case's `agreement/` folder and replace each `{{blank}}`. Change nothing else. Then print it with the same script:

   ```bash
   python3 scripts/specimens.py --out <folder> <the filled-in file>
   ```

3. **Choose the calendar.** Every version is dated March 31, 2026, an invented date. The skill refuses a delivery dated before the version or later than today, so a case's calendar runs between the two.
4. **Mark each signature and approval as simulated.**

## What each part of step B1 becomes

| Step B1 asks for | Section of the agreement | `agreement-summary.toml` |
|---|---|---|
| Who, and whose word is enough | 1 | `signed`, `trusts`, `decisions.instructions` |
| Services, and what is left out | 2 | `scope` |
| Accounts, and any left alone | 3 | `account` |
| Authority for each account | 5 | `account.discretion`, `account.deduct_fee` |
| Tactical tilts | 6 | `decisions.tilts` |
| Voting | 7 | `decisions.voting`, always `client` |
| Fee, start, payment, other costs | 8 | `fee` |
| The 60 and 120 days | 9 | None. The skill counts them. |
| What the firm relies on | 10 | None |
| Protections: no transfer, change of partners, leaving, refunds | 13 | None |
| Who else sees the information, trusted contact, electronic delivery | 12 | `trusted_contact` |

## The invented terms, and why

| Term | Reason |
|---|---|
| 0.60% a year of the accounts managed | With fund costs of 0.10% it gives the 0.70% that the [financial plan SOP](../financial-plan-sop.md#three-results-instead-of-one-probability) uses for its example household, so the pilot's figures can match |
| At least $1,800 a year | A small account pays a visibly high share, which tests whether the firm should [accept the client](../client-onboarding-sop.md#a3-answer-the-six-questions) |
| Charged each quarter, after it ends | Nothing is ever prepaid, so nothing has to be refunded |
| The client votes on their shares | The firm needs no voting policy |

## What is simulated

The onboarding SOP has [preconditions](../client-onboarding-sop.md#preconditions) that an invented firm cannot meet. A case records them as simulated:

- the CCO's approval of the disclosures and the agreement;
- a lawyer's reading of the agreement;
- the secure route for documents, and the list of outside services, which section 12 of the agreement invents;
- the arrangement with a custodian.

A test of these documents therefore says nothing about whether the firm's own would pass.

## Sources

Read on 2026-12-30: [Form ADV Part 2](https://www.sec.gov/about/forms/formadv-part2.pdf) and [Part 3](https://www.sec.gov/files/formadv-part3.pdf); [Regulation S-P](https://www.ecfr.gov/current/title-17/chapter-II/part-248), 248.6, 248.30 and appendix A to subpart A; the fiduciary wording in section 11 of the agreement, from the Department of Labor's model language in [Prohibited Transaction Exemption 2020-02](https://www.govinfo.gov/content/pkg/FR-2020-12-18/html/2020-27825.htm).
