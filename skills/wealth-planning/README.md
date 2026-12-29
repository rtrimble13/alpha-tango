# Wealth planning

Skills for planning a household's finances: what its people want their money to do, whether it can, and what to do where it cannot.

This domain is published as the `wealth-planning` plugin in the alpha-tango marketplace. Installing the plugin installs every skill listed below. The domain's boundaries are recorded in [ADR 0009](../../docs/adr/0009-wealth-planning-domain.md).

| Skill | Use it for |
|---|---|
| [`client-onboarding`](client-onboarding/README.md) | The record of taking on a client: the folder, the disclosures and when the agreement may be signed, one document request, the promised dates, and the check before the first trade |
| [`financial-plan`](financial-plan/README.md) | A comprehensive plan: goals in the client's order, tested month by month against the economic balance sheet and the standard scenarios; cover, reserve and the other planning subjects; recommendations and actions; and the hand-over to the investment policy |

## Scope

In scope: taking on a household as a client; a household's goals, its cash flow over a lifetime, protection, and the coordination of tax, retirement, education, benefits and estate matters, starting from an economic balance sheet kept in [beans](https://github.com/rtrimble13/beans).

Out of scope:

- building the economic balance sheet, which belongs to beans and its `beans-economic` skill;
- the investment policy, the allocation and trades, which belong to `portfolio-management`;
- capital market assumptions, which belong to `risk-and-forecasting` and fafnir;
- the wording of an advisory agreement or a disclosure, which belongs to the firm and its lawyer;
- preparing a tax return, drafting a legal document or selling insurance, which belong to licensed professionals.
