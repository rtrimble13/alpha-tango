# Section M: how a set is saved, checked, explained, released and watched

The rules come from the firm's capital market assumptions procedure. The figures come from norn's methodology, section 8, through fafnir. This page says what the script does with them.

## Contents

- [M.1 The method file](#m1-the-method-file)
- [M.2 The files of a set](#m2-the-files-of-a-set)
- [M.3 The eight checks](#m3-the-eight-checks)
- [M.4 How a change is split](#m4-how-a-change-is-split)
- [M.5 Release](#m5-release)
- [M.6 The monthly check](#m6-the-monthly-check)
- [M.7 What the figures are for](#m7-what-the-figures-are-for)
- [M.8 Known limits](#m8-known-limits)

## M.1 The method file

`method.toml` records what the COO approved: the model, version and configuration hash; the one calculation that gives each class its return; and every assumption the firm states, with its source, reason and review date.

| Kind of class | Calculation | Its return is built from |
|---|---|---|
| US stocks | `building_block` | Dividends, share buybacks, growth above inflation, inflation, and an allowance for price |
| US stocks, for the optimizer | `building_block_exval` | The same without the allowance, so that all stocks are compared the same way |
| Foreign stocks | `payout_growth` | Payouts, growth per share above inflation, inflation |
| Treasuries | `yield_rolldown` | Today's yield, and the gain as the bond gets closer to being repaid |
| Core bonds | `credit_spread` | The Treasury yield plus a stated share of the company-bond spread |
| Inflation-protected bonds | `real_yield` | Today's yield above inflation, plus inflation |
| Municipal bonds | `yield_ratio` | A stated share of the Treasury yield, before any tax |
| Cash | `cash_path` | Today's bill rate, moving toward a stated long-run rate |
| Commodities | `cash_excess` | Cash's arithmetic return, plus a stated excess |

`trailing` is a past average. The file may not name it.

## M.2 The files of a set

| File | Holds | Written by |
|---|---|---|
| `served/<class>.<calculation>.json` | One answer of `duk forecast cma`, byte for byte | `save` |
| `correlation.json`, `covariance.json` | The same run's correlations, and its annual covariance | `save` |
| `cma.csv` | Every class's own calculation at 3, 5 and 10 years: for `financial-plan`, and for `investment-policy`'s `expected`, `assumptions` and `optimize` | `save` |
| `cma-optimizer.csv` | The calculations that only the optimizer uses. Give it to `optimize` beside `cma.csv` | `save` |
| `set.json` | Each command, what was missing, and every file's SHA-256 | `save` |
| `check.json`, `check.md` | What each check found, and the report | `check`, `release` |
| `release.json`, `release.md` | The release | `release` |

The two CSV files hold the served rows, with each number spelled as it was served. Every later command compares the files with `set.json`, and stops if one has changed. A folder is never written over.

## M.3 The eight checks

All use the 10-year figures unless they say otherwise. The limits are the firm's judgement, set so that a sound figure rarely fails and a wrong unit, a stale yield or a missing input usually does.

| Check | It passes when |
|---|---|
| One source | Every file has the method's model, version, configuration and calculation, the set's month-end, and one run. Each stated assumption beside a figure is in the method file with the same value |
| Complete | Every class has a compound return, an arithmetic return and a volatility at 3, 5 and 10 years. The correlations hold every class but cash. The matrices are symmetric and positive definite |
| Returns agree | At each horizon, the stored parts add up to the compound return, and the arithmetic return is (1 + compound) × e^(volatility² ÷ 2) − 1, each within 0.01 points. The difference is about half the volatility squared |
| Risk is paid for | The arithmetic return is no lower than cash's. Each stock class's is above intermediate Treasuries' |
| Pay is not too good | The arithmetic return above cash's, divided by the volatility, is no more than 0.6 |
| Bonds match their yields | The compound return is within one point of the yield it was built from. For inflation-protected bonds, that is the yield above inflation plus inflation |
| Two volatilities agree | The volatility is within a quarter of the one in the same run's covariance |
| Change is explained | No class has moved by more than half a point since the set in use, unless the release note gives a reason |

How far a class has moved is the larger of the changes in its compound and its arithmetic 10-year return.

**Municipal bonds can fail "Risk is paid for" and be sound.** Their yield is lower because the interest is free of federal income tax. When short-term rates are high, it can fall below cash's. The reviewer may accept it with that reason.

## M.4 How a change is split

norn stores each return as parts that add up in logarithms: the log return m is the sum of the parts, and the compound return is e^m − 1. For each part, the change in points is

(new part − old part) × (e^m₂ − e^m₁) ÷ (m₂ − m₁)

where m₁ and m₂ are the old and new log returns. The one factor turns the log change into the change in the return, so the parts add up to it exactly. When m has not changed, the factor is e^m.

Cash is stored as two rates and a weight. Its parts are the weight times today's rate, and the rest times the long-run rate.

This explains a stored figure. It makes no new one.

## M.5 Release

`release` runs the checks again from the files, then refuses unless all of these hold. It lists every reason it finds.

- The method is approved, on or before the release and within the 12 months before it.
- The note names the preparer, the reviewer and the person releasing, with dates in order. The same person may prepare and review, on different days.
- The files were saved on or before the day the set was prepared.
- The reviewer names the two figures compared with their source.
- Every check that did not pass is accepted by the reviewer with a reason. *One source* and *Returns agree* are never accepted: a failure of either is an error.
- Each class that moved by more than half a point has a reason.
- If a class moved by more than one point, the COO approved the set between its preparation and its release.
- The release is not after the last day of the fourth month after the set's month.

A release more than 10 weekdays after the month-end is marked late. Holidays are not taken out of the count, so check the calendar before logging an exception.

A set stays in use until the next release, and never past `usable_until`.

## M.6 The monthly check

`watch` reads the 10-year figures of a later month-end from the same method, compares them with the set in use, and adds one line to `checks.csv`: the date of the check, both month-ends, the run, the class that moved most, by how much, and what to do. Above one point, a new set is released from that month-end.

It adds one line for each month-end, and refuses a second. A month with no run adds no line.

## M.7 What the figures are for

- **Plans** use the compound return. **The optimizer** uses the arithmetic return, the volatility and the correlations.
- **Low** and **High** in the report are fafnir's 5th and 95th percentiles of the yearly compound result over 10 years, if the estimate were exactly right.
- **The 3- and 5-year figures** decide nothing for a client. They equal the 10-year compound return for every class except cash and commodities.

## M.8 Known limits

The report states these with every set:

- The range shows chance alone. The estimate may be wrong too.
- The stated assumptions were chosen, not measured or forecast.
- Long horizons leave few separate periods to test against, so the report claims nothing about accuracy.
- A backfilled figure was worked out later than its date. The report says which kind it holds.
- Costs and tax are not taken off. Municipal bonds are before any tax.
- A class for which fafnir has no figure is named and left out.
