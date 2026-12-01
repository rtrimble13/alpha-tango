# Equity screening: Section S (the screen method)

Part of the `equity-screening` skill ([SKILL.md](../SKILL.md)). Section numbers (S.1 to S.7) are stable, so reports and changelogs can cite them. Factor definitions are fafnir's, in Section 2.3.3.

## Contents

- [S.1 The universe and the filters](#s1-the-universe-and-the-filters)
- [S.2 Currency mismatch (ADRs)](#s2-currency-mismatch-adrs)
- [S.3 Factor families and directions](#s3-factor-families-and-directions)
- [S.4 Winsorizing and z-scores within the group](#s4-winsorizing-and-z-scores-within-the-group)
- [S.5 The composite and deciles](#s5-the-composite-and-deciles)
- [S.6 The shortlist](#s6-the-shortlist)
- [S.7 The specification file](#s7-the-specification-file)

## S. The screen method

### S.1 The universe and the filters

**The universe is fafnir's.** At the as-of date, it is every security with Sharadar SF1 statements that traded in the week to the date (a raw close above 0) and had a basis period ending within two years. What follows from that:

- **Not in the universe:** funds, ETFs and secondary share classes, which have no statements of their own (2.3.1).
- **Dead issuers are in** for as long as they traded, so a historical screen is free of survivorship bias without any filter. Never add one: a filter on today's listing status reads the future, and fafnir refuses it on a past date.
- **A security whose feed froze** has no rows after its last session.
- **Coverage** is U.S.-listed securities with SF1 statements. Non-U.S. listings are out of scope (fafnir's ADR 0015).

**The order fafnir applies** fixes what a rank means:

1. **Universe filters:** sector, industry, exchange, trading currency, market-cap band (in the trading currency, inclusive), and the exclusions (currency mismatch, `estimated` knowledge dates, open DQ flags).
2. **Ranks** (`pct`), within the group, over the universe from step 1.
3. **Factor filters** (`where`), ANDed. A NULL never passes.
4. **Sort and limit.** NULLs sort last, and `security_id` breaks ties.

**Choosing filters.**

- **State a rationale for every threshold.** A threshold is a Parameter Register entry (R.4), not a fact. "ROIC above 12%" is an assumption about what good means, anchored if possible in the universe's own distribution (its percentiles from `pct`).
- **Prefer a rank to an absolute threshold** when the factor's level differs by industry: margins, asset turnover, leverage. `pct` within the sector, or a z-score (S.4), compares like with like.
- **A range is two filters on one column.** There is no OR: run two screens and say so.
- **Point in time.** On a past date, use `exclude_estimated` (the strict historical rule), and never filter or sort on `dq_open_flags`, `feed_frozen_on` or `delisted_date`. fafnir refuses that look-ahead.
- **Financials.** For banks and insurers, EV, the EV multiples, the current and quick ratios, gross margin, accruals and the Altman Z (built for manufacturers, 1968) are NULL or not comparable. Screen Financial Services on its own factors (book-to-price, ROE, earnings yield, payout), or exclude it and say so. Never let a NULL-heavy factor rank it against industrials.

### S.2 Currency mismatch (ADRs)

When a security's statements are in another currency than its trading currency (`currency_mismatch` true: most ADRs and some foreign filers), fafnir leaves every ratio of a statement figure to the price NULL. Checked against fafnir's panel definition, those are:

- `earnings_yield`, `book_to_price`, `sales_to_price`, `cash_flow_to_price`, `fcf_yield`;
- `enterprise_value`, `ev_to_ebitda`, `ev_to_sales`, `ev_to_ebit`, `ev_to_fcf`;
- `buyback_yield_ttm`, `shareholder_yield`, `altman_z`.

Ratios of statement figures to each other (ROIC, margins, growth, leverage) are currency-free, and are present. `market_cap` and `dividend_yield_ttm` are in the trading currency and are present.

**The policy (default):**

| The screen uses (to filter or to rank) | Mismatch rows | Disclosure |
|---|---|---|
| Any factor in the list above | **Excluded** with `exclude_currency_mismatch`. They would otherwise be NULL, and so unscored, on exactly the factors the screen is about. | The funnel's "currency mismatch excluded" count, and the sentence: "N securities reporting in another currency than they trade in (mostly ADRs) are excluded; their price-based ratios are not formed." |
| Only currency-free factors | **Kept** | The count of mismatch rows in the shortlist |

**Conversion, only on request.** A user may ask to keep the ADRs on price-based factors. Then, for each mismatch row:

- convert the statement figures to the trading currency at a cited rate (FRED `DEX…` through dismal, as `equity-valuation` 2.3.1 does: period-average for flows, period-end for stocks, at the dates of the basis period);
- recompute only the affected ratios in code, with fafnir's formulas (2.3.3), tagged `[C]` with the `[D]` rate;
- re-run S.4 with them, marked converted in T-3.

A conversion the skill cannot cite is not done: the row stays excluded and is listed in the data gaps.

### S.3 Factor families and directions

A ranked factor needs a direction: which end the screen prefers. The defaults below follow the literature cited. A user may reverse any of them, and the report states the direction used for every factor.

| Family | Column | Direction | Note |
|---|---|---|---|
| Value | `earnings_yield`, `book_to_price`, `sales_to_price`, `cash_flow_to_price`, `fcf_yield` | higher | Yields, so a loss ranks low rather than vanishing (Basu 1977; Fama and French 1992) |
| Value | `ev_to_ebitda`, `ev_to_sales`, `ev_to_ebit`, `ev_to_fcf` | lower | NULL for a non-positive denominator: a loss-maker is unscored, not cheap. Prefer a yield when both are available. |
| Quality | `roe`, `roa`, `roic`, `gross_profitability`, `gross_margin`, `operating_margin`, `net_margin`, `asset_turnover` | higher | Gross profitability: Novy-Marx (2013) |
| Quality | `accruals` | lower | Sloan (1996) |
| Quality | `net_operating_assets` | lower | Hirshleifer, Hou, Teoh and Zhang (2004) |
| Safety | `debt_to_equity`, `net_debt_to_ebitda` | lower | |
| Safety | `interest_coverage`, `current_ratio`, `quick_ratio`, `altman_z`, `piotroski_f` | higher | Altman (1968); Piotroski (2000). `piotroski_f` is a 0 to 9 count, often better as a filter (`>= 7`). |
| Growth | `revenue_growth_yoy`, `eps_growth_yoy`, `net_income_growth_yoy`, `revenue_cagr_3y` | higher | Versions in force at the date (2.3.2). Growth from a negative base is NULL. |
| Investment and issuance | `asset_growth_1y` | lower | Cooper, Gulen and Schill (2008) |
| Investment and issuance | `net_share_issuance_1y` | lower | Pontiff and Woodgate (2008) |
| Investment and issuance | `capex_to_sales` | none by default | Depends on the business. Rank it only with a direction the user gives. |
| Payout | `dividend_yield_ttm`, `buyback_yield_ttm`, `shareholder_yield` | higher | |
| Market state | `market_cap`, `enterprise_value`, `close_raw`, `days_since_filing` | none | Filters, not factors. Rank size only when the user asks for a size tilt. |

The panel defines each factor once, from point-in-time statements and prices. Never redefine one; cite the column (2.3.3).

### S.4 Winsorizing and z-scores within the group

`scripts/screen_calc.py` does this. The definitions are here so that the report can state them.

1. **Winsorize** each factor across the whole universe at the 1st and 99th percentiles (default): a value beyond a bound is set to it. Quantiles interpolate linearly between order statistics (Hyndman and Fan type 7). This bounds an outlier's pull on a group's mean and standard deviation. It is a choice, made on the raw panel, because fafnir winsorizes nothing (2.3.3). The report states the bounds used. `"winsorize": null` turns it off.
2. **Group.** The default is the sector (`sector_name`). The alternatives are `industry` (sector and industry together, as fafnir groups them) or `universe`. A row with no sector has no group, and is unscored.
3. **z-score** within the group: z = (x − mean) / s, where s is the sample standard deviation (n − 1) of the group's non-NULL, winsorized values. A z-score within the sector neutralizes the sector's level, so that a bank's ROE is compared with banks'.
4. **Small groups.** A group with fewer than 3 values is not scored (`min_group`), as fafnir's own sector quartiles are suppressed: two companies are not a norm. A group whose values are all equal scores 0.
5. **Direction.** A lower-is-better factor's z-score is negated, so a higher z is always preferred.

fafnir's `pct` (`percent_rank` within the group) is the alternative when the cross-section cannot be exported whole: fafnir computes it over the full universe, so it survives a row limit. Use it for a filter-only screen. Use z-scores for a composite: they keep distances, not just order.

### S.5 The composite and deciles

1. **Composite** = the weighted mean of a row's z-scores, over the factors it has: Σ wᵢ zᵢ / Σ wᵢ, summed over the factors present. Equal weights are the default. Any other weights are user parameters and are registered.
2. **Coverage.** A row whose present factors carry less than half the total weight (`min_weight_share`, default 0.5) is unscored, not ranked on a fraction of the criteria. The report gives the count.
3. **Deciles** of the composite across the scored universe: decile = ⌈10 r / n⌉. Here r is the row's ascending rank, 1 to n, with ties broken by `security_id`, so 10 holds the highest composites. With fewer than 10 scored rows, some deciles are empty.
4. **Rank** is by composite, highest first, with ties broken by `security_id`. The order is deterministic, so a re-run gives the same list.

### S.6 The shortlist

- The top `shortlist` rows by composite (default 25), at most `max_per_group` from one group when set. A filter-only screen's shortlist is its sorted result.
- **Excluded after scoring** (Phase 4), each with its reason: `feed_frozen_on` set (today's screen); a material open DQ flag on a value used that the check could not clear; a value disproved by the filing. Excluding a name does not re-score the universe. The next name moves up only through a re-run of the script, which the report records.
- **Hand-off.** Every shortlisted name is offered to `equity-valuation` (R.5). The shortlist itself makes no claim about value.

### S.7 The specification file

`scripts/screen_calc.py --spec spec.json` reads:

```json
{
  "group": "sector",
  "winsorize": [0.01, 0.99],
  "min_group": 3,
  "min_weight_share": 0.5,
  "factors": [
    {"column": "earnings_yield", "direction": "higher", "weight": 1},
    {"column": "roic", "direction": "higher", "weight": 1},
    {"column": "net_debt_to_ebitda", "direction": "lower", "weight": 1}
  ],
  "shortlist": 25,
  "max_per_group": null
}
```

Only `factors` is required; the other keys default to the values shown. Each factor column must be in the screen result, so ask for it with `columns` (`--columns`) when it is not filtered or sorted on. The script refuses a result marked `truncated`, an unknown direction, a non-positive weight and a factor missing from the rows. It exits 2 with the reason.
