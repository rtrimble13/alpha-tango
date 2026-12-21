# ADR 0005: A portfolio-management domain, whose skills present portable's figures and compute none of them

- Status: Accepted (the owner, 2026-12-21, after `portfolio-analytics` shipped on it, 0.1.0 to 0.4.0)
- Date: 2026-12-12
- Related: [ADR 0001](0001-record-architecture-decisions.md); [ADR 0002](0002-factor-analysis-domain.md) and [ADR 0004](0004-risk-and-forecasting-domain.md) (the same pattern: a domain that reads another tool's figures and recomputes none); [roadmap.md](../roadmap.md#proposal-portfolio-management); [authoring-skills.md](../authoring-skills.md#financial-skill-conventions) (the house conventions); in rtrimble13/portable: `docs/gips-standard.md` (the performance standard pert implements), ADR 0052 (the one-page summary), ADR 0064 (the standard binds what changes a number)

## Context

The roadmap planned a `portfolio-management` domain with three candidate skills: `portfolio-analytics`, `performance-attribution` and `rebalancing`. It had no design.

[portable](https://github.com/rtrimble13/portable) is the owner's portfolio-accounting tool. Its two relevant parts:

- **`pt`** keeps the book of record: accounts, an append-only ledger, lots, prices and valuation snapshots.
- **`pert`** measures performance from those snapshots, with methodology specified requirement by requirement in `docs/gips-standard.md`:
  - time-weighted returns over every standard period at four fee bases (`periods`);
  - the money-weighted return beside it (`mwr`);
  - risk, with relative figures against the portfolio's benchmark (`risk`);
  - a one-page summary (`summary`);
  - after-tax returns as supplemental information (`after-tax`).

Every `pert` command speaks versioned JSON, and refuses a figure it cannot stand behind, with a code and a remedy. Its governing rule is that a silently wrong number is the worst failure.

portable deliberately stops short of presentation. Its ADR 0064 and its 2026-11-12 review closed report disclosures and composite reporting as not planned: one portfolio, one reader, a tool for planning, not filing. So nothing turns `pert`'s figures into a report another person can read. The owner asked for a standardized performance report, comprehensive, with absolute and relative performance at the total-portfolio and account levels.

Two facts about `pert` shape the answer:

- **Benchmarks are assigned to the portfolio, not to an account.** An account has no benchmark, active return, tracking error or capture.
- **`pert summary` refuses `--account`.** For an account, the report assembles `periods`, `mwr`, `risk` and `after-tax` itself.

The owner accepted absolute-only reporting for accounts (2026-12-12).

## Decision

1. **A `portfolio-management` domain**, published as the `portfolio-management` plugin, holds skills that analyze a portfolio kept in portable.

2. **Its first skill is `portfolio-analytics`**, the roadmap's name, built as an analyst skill with tasks, as `equity-valuation` is:

   | Task | Status |
   |---|---|
   | 1. A standardized performance report: absolute and relative for the total portfolio, absolute for each account | 0.1.0 |
   | 2. Holdings and concentration, from `pt holdings` | Planned |
   | 3. Attribution | Planned, once `pert` has it (portable roadmap, v1.0, P2) |

   The roadmap's `performance-attribution` candidate becomes Task 3: one analyst skill keeps one report standard, and Brinson attribution's inputs are the same `pert` reads. `rebalancing` stays a separate candidate, as it would read portable's `po`.

3. **portable computes every figure; the skills present them.** Returns, values, risk figures, weights and taxes come from `pt` and `pert` through a skill's script, which runs the commands, keeps every answer, and checks each against the schema it pins. The only arithmetic outside portable is a short, named list of presentation derivations, listed in each skill's method reference: for the report, D1 to D4, such as ending value less beginning value less net contributions. A skill never combines account returns into the portfolio's, never splits the portfolio's across accounts, and never fills a refused figure.

4. **The skills follow portable's standard where it binds a number or a claim.** That means:
   - a period under a year is never annualized;
   - the money-weighted return is never shown alone;
   - every return is labelled with its method, basis and period;
   - refusals are shown with their reasons;
   - supplemental information is labelled;
   - no compliance claim is made, in pert's own words, with its disclaimer reproduced verbatim.

5. **Accounts are reported in absolute terms.** The portfolio's benchmark is never set beside an account. If portable later assigns benchmarks to accounts, a skill may add account-level relative figures from `pert`, in a new MINOR version.

6. **Read only.** No skill in this domain runs a command that writes to a `.port` file. When a refusal's remedy is a write, such as `pt value`, it goes to the user.

7. **Boundaries:**
   - factor attribution and exposures stay in `factor-analysis`;
   - forecasts and capital-market assumptions stay in `risk-and-forecasting`;
   - security valuation and screening stay in `equity-research`;
   - optimization stays with portable's `po`.

   Each skill's description names what it is not for.

## Consequences

- A report's numbers are exactly `pert`'s. A test on real pert output holds every period row equal to what `pert summary` prints, and the build refuses an answer whose schema major it does not know. A change in portable's output contracts therefore stops the skill instead of silently changing a report. The cost is a skill update for each new major.
- What the report can say is bounded by what `pert` measures. Without attribution in portable, the commentary describes results and does not explain them.
- The skill depends on portable 0.27.0 or later and on a portfolio valued through the report date. In claude.ai or the API, without portable, it can only explain what is missing.
- The report is assembled from about a dozen commands per level, and its collect run is the evidence behind it. A full report on a three-account portfolio runs 39 commands, about 40 seconds on portable's demonstration portfolio.

## Alternatives considered

- **Compute returns in the skill from `pt`'s ledger and prices.** Rejected: it would duplicate portable's accounting and its standard, and two implementations would disagree. portable's whole design is that the book of record is right and everything downstream is arithmetic on it, done once.
- **Embed `pert`'s own Markdown output.** Simple, and faithful, but it repeats each command's notes and footnotes in every block, and leaves the account level without a single view. Rejected for the report. pert's notes are carried once, in the methodology section.
- **Set the portfolio's benchmark beside each account.** Rejected: an account's mandate is not the portfolio's, and the comparison would invite a false conclusion. The owner chose absolute-only reporting for accounts.
- **Ask portable to add account benchmarks and a report engine first.** Not needed for Task 1, and portable closed report disclosures as not planned. Account benchmarks remain a possible request to portable, recorded on the roadmap.
- **One skill per report type** (`performance-report`, `attribution-report`, …). Rejected: the roadmap's analyst skill keeps one standard across tasks, as `equity-valuation` does with its modules.
