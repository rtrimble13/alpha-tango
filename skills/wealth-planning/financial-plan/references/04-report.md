# Financial plan: Section R (the plan document)

Part of the `financial-plan` skill ([SKILL.md](../SKILL.md)). `render` writes the documents from `plan.toml`. Never edit them by hand: change the file and render again.

## R.1 The files

| File | For |
|---|---|
| `plan-DATE.md` | The client: the plan, in the order below |
| `plan-DATE-goals.md` | The client's confirmation, and the record of results |
| `plan-DATE-actions.md` | Whoever follows up: each accepted recommendation, its person and date |
| `plan-DATE-worksheet.csv` | The reviewer: balances at each year-end, by level and scenario |
| `plan.toml` | The record. Its SHA-256 is printed in the plan |

## R.2 The plan's sections

1. The answer: any need that is not Secure, each goal's result, and the first actions.
2. Your goals, in the client's words.
3. What could change the answer: every level under every scenario, the closest call, cover and reserve.
4. Findings by subject.
5. Recommendations, with alternatives, drawbacks and conflicts.
6. Assumptions, with sources and dates, and what the balance sheet does not count.
7. What changed since the last plan.
8. About this plan: the balance sheet it rests on, versions, how it was reviewed, and that it is an estimate.

## R.3 Language

- Write `summary` last, in two or three sentences: what they can do, what it depends on, and what to do first. A client who reads only that should decide well.
- Say "short from June 2036", not "at risk". Say "if your pay is 20% lower", not "in the adverse case".
- Never "guaranteed", "on track" or "safe". Never a probability of success, a score or a grade.
- When a scenario was not run, say so in the summary, and what it means for the results.
- State a loss as plainly as a gain, and a need that is not Secure first.
- Say "your balance sheet", not "the EBS".
- Round in prose; the tables carry the exact figures.

## R.4 Quality checklist

Complete before delivering:

- [ ] `validate` passes and `reconcile` agrees, on the file delivered.
- [ ] The as-of date, discount rate and horizon are the balance sheet's, and the client confirmed it.
- [ ] Every goal, its amount, date, priority and order came from the client.
- [ ] The planning return is from fafnir's approved model, or the plan says there is none. Its range is beside it.
- [ ] `poor_start_fall` came from `fall`, and its basis names the funds and the dates.
- [ ] Any need that is not Secure is on page 1, with two ways to close the gap.
- [ ] Every scenario was run, or named as not run or not applicable, with the reason.
- [ ] Each cost that the balance sheet leaves out is counted, or listed with the reason.
- [ ] Existing cover came from a policy, or is shown as not received.
- [ ] Each recommendation was tested against the present course, and each conflict is stated.
- [ ] The eight subjects are covered, and each referral names who to see.
- [ ] No real name, amount or account was written into a repository.
