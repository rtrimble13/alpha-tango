# ADR 0008: Standard operating procedures live here, set the policy, and the skills follow them

- Status: Accepted (the owner, 2026-12-23)
- Date: 2026-12-23
- Related: [SOP index](../sop/README.md), [SOP guidelines](../sop/sop-guidelines.md), [SOP terminology](../sop/sop-terminology.md); [ADR 0005](0005-portfolio-management-domain.md), [ADR 0006](0006-portfolio-optimization-skill.md) and [ADR 0007](0007-investment-policy-skill.md) (the skills the first SOPs use); in rtrimble13/portable: ADR 0064 (what portable leaves to others)

## Context

The owner asked for standard operating procedures for running a registered investment adviser on fafnir, portable, beans and their companions (2026-12-23). They are to be Markdown files in `docs/sop/`, named `<procedure-name>-sop.md`. Each gives the concept, the policy and the end-to-end procedure. They serve the operators who carry them out and clients conducting due diligence, and they are to keep the agent skills consistent with the firm's workflows.

What exists:

- The skills hold detailed workflows, but they are written for an agent. Nothing explains to a person how the processes connect.
- The processes cross repositories. The economic balance sheet is a skill in beans, custodian import a skill in portable, and the IPS and optimization skills are here.
- The tools and skills are written for an "owner" who manages their own portfolio. In an adviser, that one role splits into the client, the adviser and the operator, with different rights.
- This repository is public.

## Decision

1. **SOPs live in `docs/sop/`.** The folder also holds an index, authoring guidelines and a shared terminology. The template is in `templates/sop/`, with the repository's other scaffolds. One set of SOPs covers every repository; the tools' repositories keep their manuals and runbooks.
2. **An SOP sets policy, sequence and approvals. A skill implements its part. A tool defines its figures.** Where an SOP and a skill disagree on the first, the skill changes. Where an SOP and a tool disagree on a calculation, the SOP is corrected. Law, the advisory agreement and the client's IPS come before all three.
3. **Each SOP records its fit with the skills**, step by step, with an issue for every gap. That section is how the skills are kept in line.
4. **Skills do not link to or copy SOPs in their shipped files.** A skill is packaged without `docs/`. Its README.md may link the SOP.
5. **"Owner" is translated, not changed.** The terminology says when it means the client, the adviser or the operator. The skills keep their wording until an SOP shows that a change is needed.
6. **SOPs have their own status and version**, Draft, Approved or Retired, apart from skill versions. An SOP change is a documentation change: a line in the root changelog, no skill bump.
7. **People approve, agents do not.** No SOP makes an agent the accountable role or the only check on its own work.
8. **Nothing private goes in an SOP**: no client data, credentials or names.

## Consequences

- A client or an examiner can read one folder and see how the firm intends to operate, what the tools cover, and what they do not.
- A change to a skill's workflow now includes a check of the SOPs that name it. That relies on the author and the reviewer; no tool enforces it.
- SOPs cite files in other repositories by link to `main`. `skillkit validate` checks relative links only, so those links are checked by hand at each review.
- Until an SOP is approved, it is a draft and the firm must not present it as its practice.

## Alternatives considered

- **An SOP in each tool's repository.** Close to the code, but the processes cross repositories, and a client would have to read several. Rejected.
- **A separate, private SOP repository.** It would allow firm-specific detail, but it would sit apart from the skills the SOPs are meant to shape, and clients could not read it. Rejected. Firm-specific detail goes in the firm's private files.
- **Put the policy in the skills and generate the SOPs from them.** One source, but skills are written for agents, cover only the steps an agent performs, and would then set the firm's policy. Rejected.
- **Numbered SOP identifiers** (`OPC-FP-001`). Useful in a large library, but the owner set the file-name convention, and the name already identifies the SOP. Rejected.
