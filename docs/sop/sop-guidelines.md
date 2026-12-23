# SOP guidelines

How to write, review, approve and maintain a standard operating procedure (SOP), and how to keep the agent skills in line with it.

## Contents

- [What an SOP must achieve](#what-an-sop-must-achieve)
- [Files and format](#files-and-format)
- [Sections](#sections)
- [Writing the policy](#writing-the-policy)
- [Writing the procedure](#writing-the-procedure)
- [Independent review](#independent-review)
- [References](#references)
- [Records and privacy](#records-and-privacy)
- [Keeping skills in line](#keeping-skills-in-line)
- [Status, versions and approval](#status-versions-and-approval)
- [Workflow for one SOP](#workflow-for-one-sop)
- [Review checklist](#review-checklist)

## What an SOP must achieve

A reader with no knowledge of the tools can say, after reading an SOP once, why the process exists, what standard it is held to, and how it runs from start to finish. An operator can carry it out without asking what was meant.

Three rules follow:

1. **Write what is done.** An SOP describes the process as the firm runs it. If a step depends on something not yet built, describe the manual step that stands in for it today. A written policy that nobody follows is worse than none: clients rely on it, and examiners test against it.
2. **Explain before instructing.** Say what the process is for before what to do.
3. **One SOP, one process.** Creating a document and keeping it current are one process. If a stage is used by several SOPs, it gets its own SOP and the others link to it.

## Files and format

- Markdown, in `docs/sop/`, named `<procedure-name>-sop.md`: lowercase words joined by hyphens, naming the process or its document, such as `economic-balance-sheet-sop.md`. Files here without the `-sop` ending support the SOPs and are not procedures.
- The file name is the SOP's identifier. Do not rename an approved SOP. If you must, record the old name in its revision history.
- Start from the [template](../../templates/sop/sop.md.tmpl).
- Draw flows as Mermaid diagrams, which GitHub renders. Everything in a diagram also appears in the text.
- Prose is not hard-wrapped. The repository's Markdown and link checks (`make check`) apply.

## Sections

Every SOP has these ten sections, in this order, with these headings. If one does not apply, keep the heading and say why in a sentence.

| # | Section | Answers | Main reader |
|---|---|---|---|
| 1 | Summary | What is this process, who is it for, and what does the client receive? Half a page at most. | Client |
| 2 | Concept | Why does it matter, how does it fit the [overall operation](README.md#how-the-processes-fit-together), and what ideas does it rest on? | Client |
| 3 | Policy | What standard is every instance held to? | Client, operator |
| 4 | Process at a glance | Who does what; what triggers it; preconditions, inputs, outputs, postconditions; a diagram | Both |
| 5 | Procedure | What are the steps, from first to last? | Operator |
| 6 | Exceptions | What can go wrong, what happens then, and who decides? | Operator |
| 7 | Records | What evidence is kept, where, and by whom? | Operator, examiner |
| 8 | Skills and tools | Which skill or tool carries each step, and where do they fall short of this SOP? | Operator, skill author |
| 9 | References | What is it based on? | All |
| 10 | Revision history | What changed, when, and why? | All |

Keep tool names and commands out of sections 1 to 3. A client should be able to stop after section 3 and understand the process and its standard.

## Writing the policy

The policy is a numbered list, `P1`, `P2` and so on, so that a review can test each statement on its own.

- One requirement per statement, with who must meet it.
- A stranger could judge whether it was met. "The plan is reviewed regularly" fails. "The adviser reviews the plan with the client at least once every 12 months" passes.
- **Must** is a requirement. **Should** is the expected practice, and a departure is explained in the client's file. **May** is permission.
- Give the basis: a rule, a professional standard, an ADR, or the firm's own judgment. Say "firm policy" when the number or frequency is the firm's choice. Never credit a rule or standard with more than it says.
- State a frequency, a deadline and a tolerance as numbers.
- Every policy statement is met by at least one step in section 5, and the step names it.

## Writing the procedure

**Stages.** Group the steps into lettered stages. An SOP that creates and maintains a client document uses these six:

| Stage | Purpose |
|---|---|
| A. Prepare | Confirm the preconditions and gather the inputs |
| B. Produce | Build the document |
| C. Review and approve | Independent review, then the client's or the firm's approval |
| D. Put into use | Apply it and hand its outputs to the next process |
| E. Monitor | Watch for exceptions between updates |
| F. Update | The periodic review and the updates triggered by events |

Other processes name their own stages.

**Steps.** Number steps within a stage (`A1`, `A2`, `B1`), so skills and reviews can cite them. Never reuse a number. Each step has:

- **One action**, starting with a verb.
- **Who** does it, as a [role](sop-terminology.md#roles).
- **With** the skill, tool or document used, if any.
- **Check**: the result that shows the step is done, which someone else could confirm.
- **If not**: the exception it leads to, a retry, or a stop. No step ends without a next move.

Mark a step **[Critical]** when an error could harm client assets, breach a rule, or corrupt a record. A critical step is never skipped without the CCO's written waiver.

**Conditions.**

- **Preconditions** are true before stage A starts. **Postconditions** are true when the process is complete. Both can be checked.
- **Inputs and outputs** each name their form, their home, and the process they come from or go to.

**Detail.** Name the skill, or the tool and its command (`po frontier`), and link to its documentation for the options. Write out a full command only where the order or an option matters to the policy. Tools change more often than procedures, and a copied command goes stale unnoticed.

**Language.**

- Plain sentences in the active voice. Use the [SOP terminology](sop-terminology.md).
- Spell out an abbreviation at first use in each SOP.
- Give ranges with estimates, and keep facts apart from assumptions.
- Roles, not names. No client facts. Examples use an invented household and say so.

## Independent review

The person who prepares a client document or a trade does not review it. In a firm where one person holds both roles, the second look still happens: on a later day, against the SOP's checks, with its date and findings recorded. An SOP whose control works that way says so plainly.

An agent's check helps the reviewer and does not replace them. The agent that prepared the work is never the only check on it.

### When one person holds the senior roles

The SOPs [assume](README.md#what-the-sops-assume) that one person is CEO, COO and CCO. The SEC expected this in small firms: its [release adopting the compliance rule](https://www.sec.gov/files/rules/final/ia-2204.htm) (IA-2204) says many small advisers will name a principal as CCO. It still removes a check, so each control that would rest on a second person works as follows:

| Control | How it works with one person |
|---|---|
| Approving an SOP | One approval for each role, recorded separately. The CCO's review is on a later day than the COO's approval. |
| Waiving a critical step, or extending a deadline | Written before it is used, with the reason and an end date, and entered in the exception log |
| Telling the CCO | An entry in the exception log on the day it is found |
| Looking back | The COO reads the exception log each quarter. The annual compliance review reads all of it. |

The **exception log** is one dated list, kept in the firm's private files. It names each exception, waiver and extension, who decided, and why.

These controls slow a decision down and leave a record of it. They are weaker than a second person, and an SOP that relies on them tells the client so.

## References

Cite what a reader would need to verify the SOP. Give the exact paragraph, and read the source itself before citing it.

| Kind | How to cite |
|---|---|
| Law and regulation | The rule and paragraph, such as "Advisers Act Rule 204-2(a)(17)". SEC rules are the baseline, because the SOPs [assume](README.md#what-the-sops-assume) SEC registration. |
| Professional standards | CFA Institute's Code and Standards, by standard, such as "Standard III(C), Suitability"; the CFP Board's Practice Standards for financial planning |
| Concepts | The CFA Program curriculum by topic and level, or a named text or paper |
| Decisions in the codebases | Repository, ADR number and title, linked to the file on `main`, such as [portable ADR 0048](https://github.com/rtrimble13/portable/blob/main/docs/adr/0048-policy-allocation-and-drift.md) |
| Methods and commands | The skill's guide or the tool's manual, linked |

These apply to most SOPs:

| Source | Why it matters |
|---|---|
| Advisers Act Rule 206(4)-7 | An SEC-registered adviser adopts written policies and procedures, reviews them at least annually, and names a chief compliance officer |
| Advisers Act Rule 204-2 | The records an adviser keeps, including, at (a)(17), its policies and procedures in effect at any time in the past five years |
| [SEC Release IA-5248](https://www.sec.gov/files/rules/interp/2019/ia-5248.pdf) (2019) | The fiduciary duty: advice in the client's best interest, based on a reasonable understanding of their objectives; monitoring over the relationship |
| Regulation S-P (17 CFR Part 248) | Safeguarding client information, and responding to a breach |
| CFA Institute Standards III(C) and V(A) to V(C) | Suitability; diligence and reasonable basis; communication with clients; record retention |

When an SOP repeats a figure from a tool's document, such as a limit or a default, link to it, so a reader can see whether it has changed.

## Records and privacy

- This repository is public. An SOP never contains a client's data, an account number, a credential, or a detail that weakens security. Those stay in the client folder or the firm's private files.
- Section 7 lists each record, what it proves, where it is kept, who keeps it and for how long. Rule 204-2 generally requires five years from the end of the fiscal year of the last entry. CFA Institute recommends at least seven years where no rule applies. Until `books-and-records-sop.md` sets the firm's period, nothing is destroyed.
- Each client document records its as-of date, its preparer, its reviewer, its approval, and the version of the SOP, skill and tools used.
- Client data goes to an AI agent only as `client-privacy-and-incident-response-sop.md` allows. Until that SOP is approved, the CCO decides case by case.

## Keeping skills in line

An SOP says **what must be true**. A skill says **how an agent does its part**. A tool decides **what a figure means**.

| If these disagree | Follow |
|---|---|
| Law, the advisory agreement or the client's IPS, against an SOP | The law, the agreement or the IPS. Report the difference to the CCO. |
| An SOP and a skill, on policy, sequence or approval | The SOP. Change the skill. |
| An SOP and a tool, on how a figure is calculated or what it means | The tool and its ADRs. Correct the SOP. |

A conflict is never settled quietly while the work is being done. It becomes an issue in the repository that has to change.

**Section 8 is the alignment record.** For each step a skill or tool carries, it states:

- the skill and the task or phase, or the tool and command;
- the fit: **Aligned**, **Partial** or **Manual**;
- for anything short of aligned, what the operator does today, and the linked issue that would close the gap.

**When an SOP changes**, its author checks each skill in section 8 in the same pull request. A small fix to a skill here goes in that pull request, with its version bump. Anything larger, or in another repository, becomes an issue labelled `project:sops`, in the SOP's milestone ([roadmap](roadmap.md)).

**When a skill changes** what it asks, produces or requires, its author checks the SOPs that name it. To find them: `grep -l "<skill-name>" docs/sop/*-sop.md`.

**Do not copy SOP text into a skill.** Skills are packaged without `docs/`, so a link from SKILL.md to an SOP breaks outside this repository. Put the rule the agent needs in the skill's own words, and link the SOP from the skill's README.md, which people read.

## Status, versions and approval

| Status | Meaning |
|---|---|
| **Draft** | Written or being revised. Not in force, and says so at the top. |
| **Approved** | In force from its effective date. |
| **Retired** | No longer in force. The file stays, with a link to what replaced it. |

- Versions are `MAJOR.MINOR`. Drafts are `0.x`, and the first approved version is `1.0`. A change to a policy statement, a role or an approval is MAJOR. A change to steps, tools or wording is MINOR.
- The COO approves every SOP. The CCO also approves its policy, records and regulatory references, on a later day if one person holds both roles. The approvals are recorded on the pull request that sets the status to Approved.
- Every approved SOP is reviewed at least once every 12 months. It is reviewed sooner after a change in the law, a tool or a skill it depends on, or an exception that shows it does not work.
- An approved SOP is changed only by pull request. Git keeps every version, and the revision history says what changed and why.

## Workflow for one SOP

1. **Scope.** Agree on the process, its boundaries with neighboring SOPs, and the open policy choices.
2. **Gather facts.** Read the skill, the tool's manual and the ADRs. Run the commands you will cite. Ask about anything that is the firm's decision. Mark what is still open as `TODO(question): …`; never fill it with a guess.
3. **Draft** from the template, as version 0.1.
4. **Compare with the skills.** Fill in section 8, and open the issues it calls for.
5. **Walk through it.** Carry out the SOP from start to finish for an invented household, exactly as written. Correct what does not work, and note the date and the result in the pull request.
6. **Review** against the checklist below: once as an operator, once as a client who has never seen the tools.
7. **Approve**, set the status and effective date, and update the table in the [SOP index](README.md#the-sops) and the root [changelog](../../CHANGELOG.md).

## Review checklist

- [ ] The file name, header table and ten sections follow this guide.
- [ ] Sections 1 to 3 make sense to a client who knows none of the tools.
- [ ] Every policy statement can be tested, states its basis, and is met by a step.
- [ ] Every step has a role, one action, a check, and a next move if the check fails.
- [ ] Preconditions, inputs, outputs and postconditions are stated, and the outputs match what the next SOP takes in.
- [ ] Creation, monitoring, periodic review and event-driven updates are all covered.
- [ ] Critical steps are marked. Preparer and reviewer are separate, or the substitute control is stated.
- [ ] Every record has a home, a keeper and a retention period.
- [ ] Terms match the terminology. References were read, and links resolve.
- [ ] Section 8 covers every step a skill or tool carries, and each gap has a stand-in and an issue.
- [ ] No client data, credentials or names. No `TODO` remains in an SOP put forward for approval.
- [ ] The walk-through was done and recorded.
