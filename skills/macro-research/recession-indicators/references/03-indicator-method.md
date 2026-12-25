# Recession indicators: Section I (method)

Part of the `recession-indicators` skill ([SKILL.md](../SKILL.md)).

## Contents

- [I.1 The Sahm rule](#i1-the-sahm-rule)
- [I.2 The cross-check against FRED](#i2-the-cross-check-against-fred)
- [I.3 Months with no unemployment rate](#i3-months-with-no-unemployment-rate)
- [I.4 Initial claims](#i4-initial-claims)
- [I.5 Term spreads and runs of inversion](#i5-term-spreads-and-runs-of-inversion)
- [I.6 Composites and the regime probability](#i6-composites-and-the-regime-probability)
- [I.7 Recession labels](#i7-recession-labels)
- [I.8 Measured leads and lags](#i8-measured-leads-and-lags)

### I.1 The Sahm rule

For the latest month m with an observation known at T:

```text
average(m)   = ( UNRATE(m) + UNRATE(m-1) + UNRATE(m-2) ) / 3
indicator(m) = average(m) - lowest of average(m-1), …, average(m-12)
signal       = indicator(m) >= 0.50 percentage point
```

- **Reference.** Sahm, C. (2019), "Direct Stimulus Payments to Individuals", in *Recession Ready*, The Hamilton Project and the Washington Center for Equitable Growth. The rule there is a three-month average at least 0.50 percentage points above its low in the previous 12 months. FRED's `SAHMREALTIME` uses the same definition.
- **Real time.** Every rate comes from the one read as of T, so all of them are the figures known then.
- **The low excludes the current month**, so the indicator can be slightly negative.
- **Exact arithmetic.** Rates are published to one decimal. The script compares exact fractions with 0.50, and says so if rounding to two places first would change the answer.
- **The threshold was calibrated on revised data.** The report says so every time.
- **`recent`** gives the last 12 months, all recomputed on this read's vintage set. They are not what was known in each of those months. For that, make one read for each date.

### I.2 The cross-check against FRED

FRED publishes the real-time rule as `SAHMREALTIME`. fafnir does not store it, so it cannot be read point in time. The report states the command (`duk -S fred macro obs SAHMREALTIME --latest --json`), and the skill runs it only when the user asks. Its value is then shown beside the indicator, labelled live vendor data, with the difference. It changes no figure.

A small difference can come from FRED's two-place rounding or from its handling of a month with no rate. For a past T, compare the same month, not the latest one.

### I.3 Months with no unemployment rate

The household survey was not published for October 2025, so `UNRATE` has no value for that month.

- **An average needs its three months.** If one is missing, that average is not known. It is never computed from two.
- **The indicator becomes a lower bound.** The lowest of the averages that are known can only be as low as the true one or higher. So the indicator is at least the figure shown, and `lower_bound` is true. A signal on a lower bound is a signal. No signal on one is reported as "none on the months known".
- **How low the missing rate had to be.** With one month missing, the script gives the highest rate that month could have had and still have made the rule signal. Report it: it shows whether the gap matters.
- **Not computed.** If the latest three-month average is itself unknown, there is no figure, and the report says why.

### I.4 Initial claims

The four-week average is the mean of the latest four weekly values of `ICSA`, all from one read, so from one vintage set. The weeks must be consecutive. The script also gives the average one week and 52 weeks earlier from the same read. It is not FRED's `IC4WSA`, whose values may come from other vintages.

### I.5 Term spreads and runs of inversion

| Spread | Legs |
|---|---|
| `T10Y3M` | 10-year less 3-month Treasury constant maturity |
| `T10Y2Y` | 10-year less 2-year Treasury constant maturity |
| `T10YFF` | 10-year Treasury less the effective federal funds rate |

fafnir derives each from its legs, and a value is known when the later leg is.

- **Inverted** means below zero. Zero is not inverted.
- **A run** is consecutive daily observations below zero. One day at or above zero ends it, so a long inversion can appear as several runs. Do not merge them.
- **A date with no value** neither ends nor extends a run. A run with a hole of more than seven calendar days is marked `*` in T-4.
- **T-4 lists runs of 21 observations or more**, about a month of trading, and counts the shorter ones. The JSON summary has every run.
- **Say it as a condition at T:** "`T10Y3M` was inverted, and had been since …". Never as a signal of what follows.
- **Histories differ in length.** T-3 shows where each starts. A run on the first date may have begun earlier.

### I.6 Composites and the regime probability

Both are read as stored, and the skill computes neither.

- **Composites:** fafnir's, in the Conference Board's style and never its indexes. The report gives the vintage, the method and its version.
- **Regime probability:** the last run known at T, with the model version, the run id and the reference month. It is a **filtered probability**: the model's reading of a month already observed, using data to that run's date only. It is not a forecast. Never call it the probability of a recession ahead, and never carry it past the reference month.
- **Not yet available** is the wording when a read fails or no run is loaded, with fafnir's message.

### I.7 Recession labels

`USREC` marks the months from the one after an NBER peak through the trough. The report shows each recession in the range as labelled at T, with `label_basis` and the `hindsight` flag as fafnir serves them.

- A recession that NBER had not announced by T shows as no recession. Always say so beside the latest label.
- Before `USREC`'s vintages begin in 2014, fafnir dates a label from its table of NBER announcements. Where that table is not loaded, the months are `hindsight`: gaps in a strict read, and flagged in a dated or latest one.

### I.8 Measured leads and lags

For each indicator, the registry holds the median lead or lag, in months, at NBER peaks and troughs, the number of turns, and the version of the method. The skill reads these records with `duk macro series` and never measures them again.

- They were **measured on revised data**, and the registry is as it is now, not as of T.
- They are **evidence for a classification, not a dating method.** Some rest on one to three turns.
- A negative figure is a lead. The spreads' figures at troughs are lags: they turn up after the trough.
