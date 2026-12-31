# Portfolio analytics: Section M (report method)

Part of the `portfolio-analytics` skill ([SKILL.md](../SKILL.md)). Which of pert's figures each part of the performance report shows, and why. `scripts/performance_report.py` implements every rule here. Section P describes the commands and the JSON.

## Contents

- [M.1 The report date and the periods](#m1-the-report-date-and-the-periods)
- [M.2 The figure shown for a period](#m2-the-figure-shown-for-a-period)
- [M.3 Fee bases](#m3-fee-bases)
- [M.4 Relative performance, the total portfolio's](#m4-relative-performance-the-total-portfolios)
- [M.5 Change in value](#m5-change-in-value)
- [M.6 The permitted derivations, D1 to D5](#m6-the-permitted-derivations-d1-to-d5)
- [M.7 Accounts](#m7-accounts)
- [M.8 Risk](#m8-risk)
- [M.9 Supplemental information](#m9-supplemental-information)
- [M.10 What the report does not contain](#m10-what-the-report-does-not-contain)
- [M.11 Against the IPS](#m11-against-the-ips)

### M.1 The report date and the periods

- **One report date** for every command (`--as-of`). It is never later than the portfolio's last valuation (`pt info`). Days without a snapshot are refused, never filled.
- **The periods are pert's** (`pert periods`, portable ADR 0045):
  - month, quarter and year to date;
  - 1, 3, 5 and 10 years;
  - since inception;
  - every fiscal year from the portfolio's fiscal year end.

  Years are counted by anniversary.
- **Track records.** A level that held nothing and later restarted has two track records, and they are never linked (PORT-GIPS-H06). The periods to date and since inception are the current record's. A period that spans a break is refused.
- **Partial years.** The first fiscal year runs from inception, and is labelled partial and never annualized (H02).

### M.2 The figure shown for a period

Each row shows one return, as `pert summary` does (portable ADR 0052):

| Period length | Figure shown |
|---|---|
| Under a year | Cumulative; never annualized (PORT-GIPS-B07) |
| Exactly a year | Cumulative: over one year the annualized rate equals the cumulative return, so it is shown as the year's return |
| Longer than a year | Annualized, marked "ann." |

"Longer than a year" is portable's own test: the last day is later than the measurement start shifted one year, month end to month end (`shift_years`), so 2024-02-29 shifts to 2025-02-28. The benchmark and active figures in a row follow the return's choice. The JSON summary carries both the cumulative and the annualized figure.

A figure pert marks `is_estimated` is shown with ESTIMATED.

### M.3 Fee bases

pert measures every return at four bases (portable's PORT-GIPS-D01):

| Basis | Deducts |
|---|---|
| Gross of fees | Transaction costs and the expenses inside a fund's NAV |
| Net of external costs only | The above, and an external manager's fee |
| Net of fees | The above, and the owner's internal management costs, such as custody and data |
| Net of all costs | The above, and other administrative costs. **Supplemental** |

- **Returns lead at net of fees.** That is the required presentation for a total fund.
- **T-4 shows every basis.** Where gross of fees equals net of external costs only in every row, as it does for a self-managed portfolio, they share one column (D4).
- **Fund expenses are never deducted again.** A fund's NAV is already net of them (portable `docs/output-formats.md`).

### M.4 Relative performance, the total portfolio's

- **The benchmark** is the portfolio's, as pert sets it beside each period, labelled with its name. It may be a chain of segments: "Cash (0%) then Example index" when one was assigned partway through. pert's benchmark disclosures describe each segment and each change (PORT-GIPS-G02, G04). The report carries them in §14.
- **Active return** is pert's: the portfolio's return less the benchmark's, arithmetic, at the same basis. Annualized, it is the difference of the two annualized returns. The report never computes it.
- **Relative risk** (T-7: tracking error, information ratio, up and down capture, beta, Jensen's alpha, the Treynor ratio and M²) is pert's (portable ADR 0054, 0065). It is given only when a benchmark, not Cash (0%), stands beside every one of the 36 months; otherwise the cell is empty with `PT-E-RISK-BENCHMARK-DEFAULT`. pert refuses a figure for its own reasons too: no down capture when the benchmark fell in none of the months (`PT-E-RISK-NO-DOWN-MONTHS`), no beta when the benchmark's excess return never varies (`PT-E-RISK-BETA-UNDEFINED`), no Treynor ratio at a beta of zero or below (`PT-E-RISK-TREYNOR-UNDEFINED`). The JSON summary keeps the benchmark's up, down and flat months beside the capture ratios.
- **Figures over Cash (0%) are marked.** A benchmark figure, and the active return beside it, is marked `†` where pert set some or all of its days beside Cash (0%), with a legend under the table (R.2). The mark is read from pert, never inferred from dates:
  - returns (T-1 to T-3): pert's benchmark label for the period is `Cash (0%)` (the whole period) or a chain that includes it (part of it); the note repeats the label;
  - risk (T-6 and T-7): pert refuses the relative figures with `PT-E-RISK-BENCHMARK-DEFAULT`, and its context counts the months; the note gives the count, such as "25 of 36 months", and every benchmark figure in that period's T-6 row is marked;
  - the since-inception drawdown (T-8): the since-inception period's benchmark label.

  A benchmark figure so marked is partly or wholly a return of zero, so the commentary never calls it the market's.

### M.5 Change in value

- **The windows** are the portfolio's quarter to date, year to date, 1, 3 and 5 years and since inception, with the dates pert's periods use. Every level uses the same windows.
- **The figures** come from one `pert mwr --from --to` per window and level:
  - the beginning value, the ending value and net contributions (pert's `net_paid_in`: deposits less withdrawals at that level, so transfers count for an account and net out for the portfolio, P.3);
  - the money-weighted return beside the time-weighted return over the same days.
- **The investment result** is D1.
- **A window that starts before the track record is refused**, as `pert periods` refuses the same period. `pert mwr` would start such a window at the record's first day instead. The report never shows that shorter period under the longer label.

**Why the two returns differ.** The money-weighted return weights each day by the money invested then, so it reflects when deposits and withdrawals were made: it is the owner's own result. The time-weighted return removes that timing and measures the investments. Neither replaces the other.

### M.6 The permitted derivations, D1 to D5

The script's only arithmetic on pert's figures. Each is exact (`Decimal`, 34 digits, half-even, as portable computes), and no other derivation is allowed.

| ID | Derivation | Used in |
|---|---|---|
| D1 | Investment result = ending value − beginning value − net contributions, from one `pert mwr` answer | T-5, T-13 |
| D2 | An account's share of the total = the account's ending value ÷ the portfolio's, on the report date | T-10 |
| D3 | The accounts' ending values summed against the portfolio's. A **check** (T-20), never a reported figure; only when every account is in the report | T-20 |
| D4 | Gross of fees compared with net of external costs only, to share one column when they are equal in every row. A presentation choice, not a figure | T-4 |
| D5 | A figure of pert's, or the `.port`'s stored target and band, compared with the IPS's bound, range, target, corridor, benchmark name or required return: Within or Breaches, Inside or Outside, Same or Differs, Above or Below. A comparison, never a difference or a new figure | T-22 to T-25 |

Formatting is not a derivation. Returns render as pert renders them: a percentage to two places, or basis points to one place under 1%. Money renders to two places, ratios to two places. Rounding is half-even, at presentation only.

### M.7 Accounts

- **Absolute figures only** (rule 5): time-weighted returns by period and year, change in value, and risk at gross of fees.
- **No benchmark for an account.** pert assigns benchmarks to the portfolio, so an account's relative figures are not measured. Setting the portfolio's benchmark beside an account would compare it with a mandate it may not have.
- **Flows at the account level.** A transfer in from another account is an inflow to this one.
- **The share of total** (D2) is on the report date.
- **Closed accounts** stay in the report with their history. A track record ends where nothing is held (M.1), and the report shows what pert gives for the periods after it, refusals included.

### M.8 Risk

pert's definitions, repeated in its notes, which the report carries in §14:

- **Standard deviation:** the sample deviation of 36 consecutive calendar-month time-weighted returns, annualized by √12. A month counts only if it is whole and measured. The first month of a record is partial and never counts.
- **Sharpe ratio:** √12 × the mean monthly return in excess of the named risk-free rate, over the sample deviation of those excess returns, from the same 36 months. The risk-free rate is named, with its source (PORT-GIPS-F05).
- **Downside deviation and Sortino ratio** (portable ADR 0065): the downside deviation is √12 × the root mean square of each month's shortfall below the risk-free return, over all 36 months, a month at or above it counting as none. The Sortino ratio is the Sharpe ratio's numerator, 12 × the mean monthly excess return, over the downside deviation. The minimum acceptable return is the risk-free rate, month by month, so Sharpe and Sortino differ only in what counts as risk.
- **Calmar ratio:** the row's 36-month return, linked and annualized, over the size of the row's own maximum drawdown at the drawdown's periodicity. The JSON summary keeps that annualized return (`annualized_return`) beside it; the tables do not show it, because it is at the risk basis and to a year end, unlike T-2's returns.
- **Beta and Jensen's alpha:** the least-squares regression of the portfolio's monthly excess returns on the benchmark's, over the same 36 months and risk-free rate. Alpha is the intercept × 12.
- **Treynor ratio:** 12 × the mean monthly excess return over beta; refused at a beta of zero or below.
- **M²:** 12 × the mean risk-free return plus the Sharpe ratio × the benchmark's risk, the deviation of its excess returns × √12. The benchmark's own M² is shown beside it, and the gap between the two is the Sharpe gap × that risk.
- **Arithmetic, not compounded.** Jensen's alpha, Treynor and M² are arithmetic annualized figures. T-7 says so beneath the table, and the commentary never sets them beside a time-weighted return.
- **Which level:** the portfolio and its benchmark get every figure; an account gets the standard and downside deviations, Sharpe, Sortino, drawdown and Calmar. pert refuses an account's beta, alpha, Treynor and M² by design (`PT-E-BENCHMARK-PORTFOLIO-ONLY`); the report leaves them out rather than listing them as refusals (rule 5).
- **Maximum drawdown:** from month-end closes, the largest fall of the cumulative return from a peak to a later trough, over the 36 months and since inception. pert gives the peak, the trough and the recovery; T-8 and T-15 show them, in pert's words where there is no fall ("no fall from a peak") or no recovery by the end of the window ("not recovered"). The peak can be the close before the window's first day.
- **Basis:** gross of fees unless the user asks otherwise (F04). The table heading names it.

### M.9 Supplemental information

- **Net of all costs:** the summary's supplemental rows (T-16).
- **After-tax returns** (T-17), outside the GIPS standards, following the USIPC After-Tax Performance Standards as portable implements them (portable ADR 0053):
  - the pre-liquidation after-tax return (taxes as realized);
  - the mark-to-liquidation return (as if every open lot were sold on each month end);
  - beside each, the same row's net-of-fees return from `pert periods`.
- **Sheltered accounts** (tax-deferred and tax-exempt) pay no tax inside them, so their after-tax and pre-tax returns are equal. The report names them.
- **The tax disclaimer** is pert's (R.6).

### M.10 What the report does not contain

- **No cause of the result.** The attribution report (Section A) says why. Commentary here says what happened.
- **No risk statistic pert does not compute:** no volatility over a window other than pert's 36 months (12 or 60 months, or since inception), which portable ADR 0065 deferred, and no other ratio (Omega, Sterling, Ulcer index). The skill never computes one itself (rule 1).
- **No holdings tables.** Holdings and concentration are Task 2, planned.
- **No forecast, target or recommendation.**

### M.11 Against the IPS

With `build --ips`, §12 sets the total portfolio against the IPS the owner keeps with `investment-policy` (its `ips.json`, any `ips/1.x`; another major is refused). Accounts are not set against it: the IPS is portfolio-level.

- **T-22, the benchmark.** The IPS's benchmark name against the one pert set beside the latest days. Cash (0%) is "Differs: no benchmark is assigned".
- **T-23, allocation.** For each SAA class: the IPS's target, tactical range and corridor; the `.port`'s stored target and band and the class's weight, from `pert summary`. The weight is inside or outside the range; the stored target is the SAA, a tilt inside the range, or outside it; the stored band is the corridor or not. A class the IPS names that the `.port` does not hold is "Not measured"; a class held that the IPS does not name is listed.
- **T-24, risk limits.** Ex-post limits measured by `pert`: the three-year volatility and tracking error from the latest 36-month row ending on the report date, and the since-inception maximum drawdown by its depth, when the IPS's frequency matches pert's. Within or Breaches, with pert's refusal as the note where it measured nothing. Ex-ante limits are named and left to `po` and `risky`.
- **T-25, returns earned.** Each annualized time-weighted return, net of fees (gross where the IPS's requirement is gross), set beside the IPS's required return, Above or Below. Only when the requirement is nominal and before tax, as pert's returns are; otherwise "Not compared". No period under a year appears. The requirement looks forward and the return looks back: the two are never linked, and the report says the comparison is not a test of the IPS.

A draft IPS, or one not yet in force on the report date, is warned in T-20.
