# Financial plan: Section I (the interview)

Part of the `financial-plan` skill ([SKILL.md](../SKILL.md)). What to ask the client, in what order, and where each answer goes in `plan.toml`. Keep the client's own words.

## I.1 What not to ask

The economic balance sheet already holds pay, benefits, spending, balances, debts and dates, and the client has confirmed them. Read them back in a sentence or two and ask only whether anything has changed. If something has, update the balance sheet first.

## I.2 Goals

Go from what must happen to what would be nice. Do not suggest a goal, and do not react to one.

| Ask | Priority |
|---|---|
| What must your money do, whatever happens? | `need` |
| Which of your present costs could you reduce, and by how much, if you had to? | Splits living costs between `need` and `want` |
| What would you be sorry to give up? | `want` |
| What would you do if there were money left? | `wish` |
| For each: how much in today's dollars, when, and for how long? | `amount` and `date`; or `monthly`, `start` and `end`; or `moves` for a date that changes, such as stopping work sooner |

- `in_ebs` is true for a goal already in the balance sheet's base case. Together the needs and those wants must contain the whole base case, once.
- Tax due on retirement accounts is a need.
- Go through the notes of the balance sheet for what it does not count. Ask for an amount, or estimate one with the client, and count it with `in_ebs = false` (M.4).
- Ask for each child's birth date. College dates and the tax estimate depend on it.
- If the client cannot say how much or when, leave both out. The plan lists the goal as "Not yet priced".
- Write what the client said in `words`, not a summary of it.

## I.3 The order

Take the goals that are not in the base case, two at a time: "If you could not have both, which one goes?" Record the answer in `order`, 1 for the last to go. When two people disagree, record both answers and let them settle it. The plan can show the cost of each order. It cannot choose one.

## I.4 The eight subjects

Each ends as `no_issue`, `issue` or `out_of_scope`, with a sentence on why.

| Subject | Ask or check | Refer to |
|---|---|---|
| `cash_flow_and_debt` | What is saved each year; the reserve against M.8; any debt that costs more than the discount rate after tax and inflation | |
| `protection` | Life and disability cover and who owns it; whether it ends with the job; health and long-term care; home, auto and umbrella limits | Licensed insurance professional |
| `tax` | The marginal rate now and after work stops; unused tax-advantaged room; tax waiting in retirement accounts and gains | Tax preparer |
| `retirement` | When each person stops; when benefits start; what pays for the years before retirement accounts open | |
| `education` | Amount, date, and who owns the account | |
| `workplace_benefits` | Employer contributions not taken; stock awards, and how much depends on one employer | |
| `estate` | Will, powers of attorney, guardians; whether beneficiary designations match what the client wants | Attorney |
| `special_situations` | A business; a dependent with special needs; citizenship; a pending divorce or inheritance | As each requires |

## I.5 If an income stopped

For each earner, ask what would change: which costs would end, whether the other person would work more or less, and what they would want to keep. Record `spending_share` (the survivors' share of today's spending) and `survivor_benefits`, from the Social Security statement or the plan's booklet. Take `life_cover` and `disability_cover` from the policies. Leave out what was not received. Ask also whose job the family's health insurance comes from, what replacing it would cost a month (`health_cover`), and whether they would spend less during a long disability (`disability_spending_share`).

## I.6 Conducting it

- Ask the client before showing any result. A result changes the answers.
- Put in dollars and dates what the client puts in adjectives: "comfortable" is a monthly amount.
- Read the list back in order, and have the client confirm it in writing.
