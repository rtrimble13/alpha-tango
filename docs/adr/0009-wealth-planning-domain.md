# ADR 0009: A `wealth-planning` domain, and a `financial-plan` skill that computes its own projection until beans can

- Status: Accepted (the owner, 2026-12-23)
- Date: 2026-12-23
- Related: [ADR 0008](0008-standard-operating-procedures.md) (SOPs set policy, skills implement it, tools define figures); [ADR 0007](0007-investment-policy-skill.md) (the IPS skill, which takes the hand-over); [ADR 0004](0004-risk-and-forecasting-domain.md) (capital market assumptions); the [financial plan SOP](../sop/financial-plan-sop.md); [alpha-tango#33](https://github.com/rtrimble13/alpha-tango/issues/33); [beans#56](https://github.com/rtrimble13/beans/issues/56)

## Context

The financial plan SOP tests a household's goals, in the client's order, against its economic balance sheet. No tool does this. `beans economic npv` gives one lifetime total for one set of goals. It has no priorities, no yearly figures, and does not know that money in a retirement account cannot be used yet. A total can be positive while one year is short.

ADR 0008 says a tool defines a figure and a skill presents it. The rule fits this case badly: the figures are needed now, and beans's yearly schedule (beans#56) is not built. The alternative in use is a spreadsheet for each client, which is easy to get wrong and hard to review.

## Decision

1. **A new domain, `wealth-planning`,** for a household's goals and lifetime cash flow. It starts from beans's economic balance sheet and ends at the investment policy. It does not choose investments, forecast markets or prepare a return.

2. **One skill, `financial-plan`,** covering the whole plan. The roadmap's two candidates, `retirement-projection` and `tax-aware-withdrawals`, are not separate skills. The first is this skill's projection. The second is a later task of it.

3. **The skill computes its own projection, as an exception to ADR 0008.** `plan_tool.py` does it in `Decimal`, with the standard library, on the timing `beans economic` uses. The exception has two guards and an end:
   - `reconcile` must agree with `beans economic npv` within 1% of economic liabilities before a plan is reported;
   - `investment-policy`'s `required-return`, written separately, must agree with the hand-over within 0.1 point;
   - when beans#56 ships a yearly schedule by priority, the skill reads it and this projection is retired or kept only as a check. That change gets its own ADR.

4. **One file, `plan.toml`, schema `plan/1.0`, is the record.** The documents are renderings of it, as with `ips.toml`.

5. **Results are Secure, Conditional or Not funded.** The script refuses a probability of success anywhere in the plan's text.

6. **Market figures come from fafnir only.** The planning return is built from its approved capital market assumptions, and the size of the market fall from its price history. The discount rate stays the balance sheet's. With no approved assumptions, the plan has no planning return and no goal is called Secure. No other source is substituted.

7. **The SOP is policy.** Scenario sizes, the 30% floor, the 90 days and the reserve months are the SOP's. A change starts there.

## Amendment, 2026-12-29

*Accepted by the owner on 2026-12-29.* The domain also takes on the household as a client: `client-onboarding` keeps the record from the first conversation to the check before the first trade, under the [client onboarding SOP](../sop/client-onboarding-sop.md). It computes nothing about the household's finances. It sits here because its work ends where the balance sheet and the plan begin. A domain of its own can follow if reviews, billing or privacy bring more such skills.

## Consequences

- A plan can be reproduced from one file, and a reviewer can check it against two other tools.
- Until fafnir's assumptions are approved ([fafnir#371](https://github.com/rtrimble13/fafnir/issues/371)), plans are complete except for one scenario, and their best result is Conditional.
- The projection's timing copies beans's. If beans changes its timing, `reconcile` and its test show it.
- The skill adds a second place where household arithmetic lives, for as long as decision 3 lasts.

## Alternatives considered

- **Wait for beans#56.** It keeps every figure in a tool, but no plan could be written until then. Rejected.
- **Build one beans document for each goal level and scenario.** It uses beans's own totals, but it cannot find a short year, and needs about 28 documents for each plan. Rejected as the method, kept as the check.
- **A simulation of returns.** It gives a probability that depends on an assumed pattern of returns nobody can verify. The owner decided against it on 2026-12-23. Rejected.
- **Put the skill in `portfolio-management`.** That domain starts from a portfolio kept in portable. A plan starts from a household. Rejected.
- **Use published market estimates until fafnir is ready.** Considered in the SOP's first drafts. The owner chose fafnir only. Rejected.
