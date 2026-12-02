# ADR 0001: Record architecture decisions

- Status: Accepted
- Date: 2026-12-02
- Related: [architecture.md](../architecture.md#design-decisions) (the decisions made before this log existed), [roadmap.md](../roadmap.md), the factor platform's master roadmap in fafnir ([operation-fafnir-master-roadmap.md](https://github.com/rtrimble13/fafnir/blob/main/doc/plans/operation-fafnir-master-roadmap.md))
- R-IDs: R10, R13

## Context

Until now this repository recorded its decisions in two places: the "Design decisions" section of [architecture.md](../architecture.md#design-decisions), which explains the repository's structure, and the proposals in [roadmap.md](../roadmap.md), which argue for a domain or a tool before it is built. Neither has a number to cite, a status, or a record of the alternatives that were rejected, and a roadmap proposal is rewritten as the work proceeds, so the reasoning behind a finished decision is lost.

The factor platform (fafnir's factor database, the `fu` modeling tool, and the analysis skills that read them) spans four repositories. Its requirements ask every affected repository to keep an ADR log and a roadmap (R13), and every decision to cite the requirement it serves. fafnir and portable already keep ADR logs; this repository had none.

## Decision

1. **This repository keeps an ADR log in `docs/adr/`.** One Markdown file per decision, named `NNNN-short-slug.md`, numbered from 0001 in the order accepted, never renumbered. [README.md](README.md) in that folder is the index and is updated in the same pull request.
2. **The format is fafnir's.** A title `# ADR NNNN: <decision>`; a header list with Status, Date, Related, and, where the decision serves a numbered requirement of a wider project, an `R-IDs:` line; then `## Context`, `## Decision`, `## Consequences` and `## Alternatives considered`. Status is Proposed, Accepted, or Superseded by ADR NNNN.
3. **What gets a record.** A decision that is hard to reverse or that a later contributor would otherwise have to rediscover: a new domain and its boundaries, where a kind of logic lives, how skills reach data, a change to versioning or release rules. A change to one skill's methodology is recorded in that skill's changelog, not here.
4. **The existing "Design decisions" section stays where it is.** It is the record of the founding decisions and is not back-filled into numbered ADRs. A future change to one of them is made by a new ADR that names the paragraph it replaces.
5. **Roadmap and ADR have different jobs.** The roadmap says what is planned and in what order; an ADR says what was decided and why. A roadmap proposal that is accepted links its ADR rather than repeating its reasoning.
6. **An accepted record is not edited to change its decision.** Corrections of fact and added links are fine. A reversal is a new ADR.
7. **A new or changed ADR is a documentation change**, so it takes a line in the root `CHANGELOG.md` and no skill version bump.

## Consequences

- Decisions can be cited by number from skills' references, the roadmap, pull requests and the other repositories' documents.
- There are now two places to look for reasoning: architecture.md for the founding structure, this log for everything after. The index says so.
- Each cross-repository project can list the requirement IDs a decision serves, which is what its traceability matrix reads.
- One more file per decision, and one more thing a reviewer checks.

## Alternatives considered

- **Keep using architecture.md and the roadmap.** No new convention, but no status, no stable reference, and the roadmap's reasoning is overwritten as items are applied. Rejected: the factor platform needs citable, dated decisions in every repository.
- **Back-fill the founding decisions as ADRs 0001 to 0006.** Uniform, but it would restate text that is already clear where it is, with invented dates. Rejected.
- **A different template (MADR, Nygard's original).** Either would do. fafnir's format is the one the neighbouring repositories' readers and agents already know, and the factor platform's rule is to follow an existing convention where a repository has none of its own.
