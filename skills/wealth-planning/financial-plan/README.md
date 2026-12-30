# financial-plan

Builds a household's financial plan from its economic balance sheet. It tests each goal month by month, says what the result depends on, and writes the plan and its actions.

| | |
|---|---|
| **Domain / plugin** | `wealth-planning` ([ADR 0009](../../../docs/adr/0009-wealth-planning-domain.md)) |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **Procedure it follows** | [Financial plan SOP](../../../docs/sop/financial-plan-sop.md) |
| **Runs best in** | Claude Code, or another agent runtime with a shell and Python 3.11 or later |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) files.

## What it does

| Task | Example request |
|---|---|
| **1. Write a plan** | "Write a financial plan for this household from its November balance sheet." |
| **2. Update a plan** | "It has been a year. Update the plan and tell me what moved." |
| **3. Answer one question** | "Can they stop work at 60 and still pay for college?" |

It gives each goal one of three results, and never a probability of success:

| Result | Meaning |
|---|---|
| **Secure** | Paid for if investments earn only what inflation-protected Treasury bonds pay, less the firm's fee and fund costs, in the base case and every scenario, and after a market fall just as work stops |
| **Conditional** | Paid for in the base case, but not Secure. The plan names what it depends on |
| **Not funded** | Not paid for, even at the return the firm expects |

## Requirements

| Component | Role |
|---|---|
| **Python 3.11 or later** | Runs `scripts/plan_tool.py`, which uses only the standard library |
| **A confirmed economic balance sheet**, from [beans](https://github.com/rtrimble13/beans) 1.4.0 or later | The starting facts, and the check on the projection. Required |
| **[fafnir](https://github.com/rtrimble13/fafnir), through `duk`** | Capital market assumptions for the planning return, and price history for the size of the fall |
| **[ouch](https://github.com/rtrimble13/ouch)** | This year's tax estimate |
| **The `investment-policy` skill** | Takes the hand-over |

**Until fafnir holds approved capital market assumptions,** the skill still tests every goal at the cautious return, which is that bond yield less the costs. It reports the market-fall test as not run, and calls no goal Secure.

## Using the skill

It asks for the balance sheet, the client's mix of investments, and where to put the files. It then interviews: goals first, in the client's words, then their order, then eight planning subjects. Everything goes into one file, `plan.toml`.

You can also run the script yourself:

```bash
cp assets/plan-template.toml plan.toml          # fill it in
python scripts/plan_tool.py validate plan.toml
python scripts/plan_tool.py project plan.toml
python scripts/plan_tool.py capacity plan.toml
python scripts/plan_tool.py render plan.toml --out plan/
```

`handover` and `capacity` warn when `plan.toml` holds a `[[left_out]]` row with an amount. That cost is not in the required return or the loss capacity.

## What you get

| File | What it is |
|---|---|
| `plan.toml` | The record: every goal, fact, assumption and decision |
| `plan-DATE.md` | The plan, for the client |
| `plan-DATE-goals.md`, `plan-DATE-actions.md` | The goals with their results, and the actions with a person and a date |
| `plan-DATE-worksheet.csv` | Year-end balances by goal level and scenario, for the reviewer |
| `ips-goals.toml` | The goals and flows for the investment policy |

An excerpt, from the invented household in the tests, with a placeholder planning return:

| The plan includes | Base case | Lower income | Early stop | Poor start | Return needed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Needs and wants in the EBS | $837,158 | $318,272 | $297,343 | $502,427 | −0.70% |
| And: Stop work five years sooner | $297,343 | Short from 2069-06 | Short from 2040-04 | $96,634 | 1.35% |
| And: A cabin | $99,617 | Short from 2036-05 | Short from 2037-11 | Short from 2074-12 | 2.10% |

## When the skill stops

| Stop | What to do |
|---|---|
| No confirmed balance sheet | Build one under the [economic balance sheet SOP](../../../docs/sop/economic-balance-sheet-sop.md) |
| A rule refuses (V1 to V14) | The message names the rule and the field. Decide it, or supply it |
| `reconcile` does not agree | Look for a row counted twice, a date that differs, or debt payments left in spending |
| The client will not rank two goals | Show the cost of each order, and wait |
| `fall` refuses a price history | Use a fund of the same class whose history reaches October 2007 |

## Limitations

- **One return for all money.** The order of returns is tested by one market fall, not by simulation.
- **Tax in later years** is the single amount in the balance sheet. ouch covers 2025 and 2026.
- **fafnir's estimate covers 10 years**, and a plan runs longer.
- **It does not choose investments**, prepare a return, or draft a legal or insurance document.
- **It is a draft** until someone reviews it, as the SOP requires.

## Files in this skill

```text
financial-plan/
├── SKILL.md                    Role, tasks, rules, tools, workflow, when to stop
├── references/
│   ├── 02-interview.md         Section I: goals, their order, the eight subjects
│   ├── 03-method.md            Section M: the projection, results, protection, hand-over, V1 to V14, capacity for loss
│   └── 04-report.md            Section R: the plan, language, quality checklist
├── scripts/
│   └── plan_tool.py            validate, fall, project, capacity, reconcile, handover, render
├── assets/
│   └── plan-template.toml      The blank plan file
├── README.md                   This guide (not shipped in release packages)
└── CHANGELOG.md                Version history (not shipped in release packages)
```

The tests run on an invented household and beans's own answer for it: `tests/test_financial_plan.py` and `tests/fixtures/wealth_planning/plan/`.

## Versions

The skill version is in `metadata.version` in SKILL.md. The plan file's schema is versioned separately, `plan/1.0`. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

---

*This skill produces analysis for informational purposes. It is not investment, tax, legal or insurance advice.*
