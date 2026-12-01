# Equity screening: Section 2.3 (fafnir's data rules)

Part of the `equity-screening` skill ([SKILL.md](../SKILL.md)).

**This section is a copy.** It is Section 2.3 of `equity-valuation` (`references/02-data-sources.md`, as of equity-valuation 2.2.0), copied word for word so that both skills read fafnir's data the same way and each stays self-contained for upload. Cross-references in it (2.6, A.9) are to `equity-valuation`'s sections. Until shared reference files exist (roadmap R9), a change to either copy is made to both in the same pull request. Everything specific to screening is in Section S.

## Contents

- [2.3 fafnir data semantics you must respect](#23-fafnir-data-semantics-you-must-respect)
  - [2.3.1 General](#231-general)
  - [2.3.2 Point-in-time reading and TTM](#232-point-in-time-reading-and-ttm)
  - [2.3.3 The factor panel: definitions to use, not re-invent](#233-the-factor-panel-definitions-to-use-not-re-invent)

<!-- shared-copy: begin equity-valuation/references/02-data-sources.md section 2.3 -->
### 2.3 fafnir data semantics you must respect

#### 2.3.1 General

- **Coverage.** Statements are Sharadar SF1 for linked U.S.-listed securities, back to the early 1990s. The factor panel and survivorship-free cross-sections start on **1998-01-01**. Dead issuers are kept: never filter them out of historical cross-sections.
- **The primary share class only.** SF1 files an issuer under one class (GOOGL, BRK.B). A secondary class has no statements or market cap; tools answer with the primary class and say so in `statements_of`. Value the issuer once, then convert to the requested class with the share factor or the filing's conversion terms, cited.
- **Currency.** Statement amounts are in `reported_currency`. If it differs from the trading currency, fafnir's price-based ratios are NULL (`currency_mismatch`). Convert with a cited FX rate (FRED `DEX…` series via dismal) at the right dates: period-average for flows, period-end for stocks.
- **Absent vs. zero.** SF1 writes **0** for an item the filing does not carry and **NULL** for one that does not apply (for example, a bank's current assets). NULL is never 0. Before treating a 0 as real (for example, R&D = 0), check neighbouring periods and the filing.
- **Signs are SF1's.** `capital_expenditure`, `dividends_paid` and buybacks (`net_equity_issuance` < 0) are **negative** cash flows. Negate them where a formula expects a positive outlay.
- **Share terms.** Statement share counts are stored in the share terms of each version's `known_from`. Before comparing counts across a split, put them in the as-of date's terms: multiply by the product of split ratios with ex-date in `(known_from, as_of]`, from `corporate_actions`. The panel's `shares_outstanding_as_of` has already done this. Never divide a raw price by a per-share figure in different share terms.
- **Classification is today's.** `sector_name` and `industry_name` are current, not historical. For historical peer sets, say so and check each peer's business at the time from its filings.
- **Not in SF1 (balance sheet):** minority (noncontrolling) interest and preferred stock balances. fafnir's `enterprise_value` therefore **omits both**. See A.9.
- **EBIT in SF1** is net income + tax + interest expense, so it includes non-operating items. `operating_income` is the operating line. Use `operating_income` for NOPAT, and reconcile the difference (non-operating income) to the filing when it is material.
- **No interest income line.** Net interest = `interest_expense` only. Interest income, if needed, comes from the filing.

#### 2.3.2 Point-in-time reading and TTM

- A statement version is **in force** at D when `superseded_at IS NULL AND known_from <= D AND (known_to IS NULL OR D < known_to)`. The tools apply this rule when given `as_of`.
- `knowledge_source`: `filed` (first report, known from the SEC filing date), `observed` (a restatement, known from the day fafnir loaded it), `estimated` (inferred from the next filing). For strict historical work, flag or exclude `estimated` rows.
- **Join statements on `fiscal_date`**, never on knowledge dates.
- **TTM (read profile):** sum 4 quarterly flows only when the quarters are **contiguous**: consecutive fiscal labels, each period end 8–18 weeks after the previous one, every flow non-NULL. Otherwise TTM is NULL; never use a partial sum. Stocks (balance-sheet items) take the latest quarter and are never summed.
- **Average balances** = mean of the current and year-ago period-end balances. NULL without the year-ago balance.

#### 2.3.3 The factor panel: definitions to use, not re-invent

When a metric exists in `factor_row`, use fafnir's definition for consistency, and cite the column. Key definitions (fafnir `doc/fundamentals.md`):

| Column | Definition |
|---|---|
| `market_cap` | raw close × `shares_outstanding_as_of` × `share_factor` |
| `enterprise_value` | market cap + total debt − cash (no NCI, no preferred) |
| `earnings_yield` | net income to common / mcap (P/E = 1/EY, only when EY > 0) |
| `book_to_price` | parent equity / mcap; NULL when equity ≤ 0 |
| `sales_to_price`, `cash_flow_to_price`, `fcf_yield` | revenue, CFO, (CFO + capex) over mcap |
| `ev_to_ebitda`, `ev_to_sales`, `ev_to_ebit`, `ev_to_fcf` | EV over EBIT + D&A, revenue, EBIT, FCF |
| `roe` | NI to common / avg parent equity |
| `roa` | NI / avg total assets |
| `roic` | (EBIT − income tax) / (total debt + parent equity − cash) |
| `gross_profitability` | gross profit / total assets |
| margins, `asset_turnover` | on revenue; turnover on avg total assets |
| `accruals` | (NI − CFO) / avg total assets |
| `debt_to_equity`, `net_debt_to_ebitda`, `interest_coverage` (EBIT / interest), `current_ratio`, `quick_ratio` | |
| `altman_z` (1968 original), `piotroski_f` (0–9) | |
| growth: `revenue_growth_yoy`, `eps_growth_yoy`, `net_income_growth_yoy`, `revenue_cagr_3y`, `asset_growth_1y` | |
| payout: `dividend_yield_ttm`, `buyback_yield_ttm`, `shareholder_yield` | |
| context: `basis` (ttm/annual), `fiscal_date`, `known_from`, `knowledge_source`, `days_since_filing`, `price_date`, `close_raw`, `close_adjusted`, `currency_mismatch` | |

**Denominator rule.** fafnir returns NULL for a ratio whose denominator is NULL, zero or negative, and nothing is winsorized. Report NULLs as "n.m." (not meaningful) with the reason. Never fill them.

<!-- shared-copy: end -->
