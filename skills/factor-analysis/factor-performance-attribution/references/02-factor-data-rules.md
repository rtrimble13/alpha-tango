# Factor performance attribution: Section F (the factor data rules)

Part of the `factor-performance-attribution` skill ([SKILL.md](../SKILL.md)).

**This section is shared.** Every skill in the `factor-analysis` domain carries the same Section F, word for word, so that all of them read fafnir's factor data the same way and each stays self-contained for upload. Until shared reference files exist (roadmap R9), a change to one copy is made to all of them in the same pull request.

## Contents

- [F.1 Where the numbers come from](#f1-where-the-numbers-come-from)
- [F.2 The commands and their columns](#f2-the-commands-and-their-columns)
- [F.3 The provenance block](#f3-the-provenance-block-and-what-you-must-carry-forward)
- [F.4 Point in time](#f4-point-in-time)
- [F.5 What the model cannot tell you](#f5-what-the-model-cannot-tell-you-state-the-ones-that-touch-your-output)

<!-- shared-copy: begin factor-return-review/references/02-factor-data-rules.md section F -->
### F.1 Where the numbers come from

- **Only fafnir's factor read API.** Every factor number comes from `duk factor …` (fafnir 3.21.0 or later) or the MCP read tools that wrap the same reads (`factor_models`, `factor_exposures`, `factor_returns`, `factor_covariance`). Never SQL, never the Parquet files of the factor store, never a vendor's factor data, never a number from memory.
- **The model behind the data is `fu`**, a Barra-style cross-sectional model estimated every session: a market factor, industries, and 14 style factors (`size`, `nonlinear_size`, `beta`, `residual_volatility`, `momentum`, `short_term_reversal`, `value`, `earnings_yield`, `growth`, `leverage`, `liquidity`, `dividend_yield`, `profitability`, `investment`). The factor list of the version you read is in `duk factor models`; never assume it.
- **Factor math lives in `fu.analysis`.** Aggregation, attribution and risk decomposition are fu's tested functions. A skill's own scripts only shape inputs and outputs, compute transparent descriptive statistics, and check reconciliations.

### F.2 The commands and their columns

| Command | Columns (as fafnir 3.21.0 returns them) |
|---|---|
| `duk factor models [--model M] --json` | `model_name`, `model_version`, `model_status`, `model_family`, `config_hash`, `start_date`, `published_at`, `position`, `factor_code`, `factor_name`, `role`, `factor_family`, `factor_status`, `first_observed_date` |
| `duk factor returns -s D1 -e D2 [--factor F] [--cumulative] --json` | `trade_date`, `factor_code`, `position`, `role`, `factor_return`, `std_error`, `t_stat`, `run_id`; with `--cumulative` also `cumulative_return` |
| `duk factor indices -s D1 -e D2 [--factor F] --json` | `trade_date`, `factor_code`, `position`, `index_id`, `method`, `base_date`, `base_level`, `level`, `index_return`, `run_id` |
| `duk factor exposures SYMBOL… -s D1 -e D2 --json`, or `--date D` for a cross-section | `security_id`, `date`, `run_id`, `in_estu`, `covered`, `industry_code`, `industry_carried_back`, `market_cap` (contract version 2 runs only), `imputed`, then per style `<style>`, `<style>__transformed`, `<style>__imputed` |
| `duk factor specific`, `covariance`, `runs`, `diagnostics` | Used by other skills in this domain; see fafnir's `doc/duk.md` |

`<style>` is the final exposure the regression used. `<style>__transformed` is the exposure before orthogonalization and re-standardization; it is null for an imputed value. Returns are decimal and daily. Securities are named by ticker, by `TICKER@YYYY-MM-DD`, or as `sid:<security_id>`; prefer `sid:` once you know the id.

### F.3 The provenance block, and what you must carry forward

Every `--json` answer is `{"provenance": {...}, "rows": [...]}`. The provenance block names:

- `model`: `name`, `version`, `status`, `config_hash`, `model_family`; and `production` (true or false);
- the dates read (`start_date` and `end_date`, or `as_of` for a covariance);
- `run_ids`: the runs the rows came from;
- `notes`: what the read could not give you (a factor first fully observed after the start of the range; a model version that is not production; a covariance taken from an earlier day);
- `estimates`, `read_at`, `fafnir_version` and `args`.

Rules:

1. Record each read's provenance in the Source Ledger, with the command line.
2. Every report states the model name and version, the config hash, the as-of date or window, and the run ids, as the provenance gives them.
3. Every note in a provenance block is repeated in the report's limitations. A note is never dropped.
4. If two reads in one engagement name different model versions or config hashes, stop: they are different models.
5. A model version that is not production is reported as such, in the first line of the report.

### F.4 Point in time

- Exposures stamped on date `d` are known at the close of `d` and explain returns over the next session. A factor return dated `t` is the return over session `t`.
- Only each session's current run is served. A run later superseded by a backfill is never read; do not try to reach it.
- Holdings, benchmarks and windows are the user's; the data is as fafnir holds it today for each date, under the model's point-in-time rules. A report on a past window says that the model has since been backfilled if `duk factor runs` shows the window's run ids were loaded after its end.

### F.5 What the model cannot tell you (state the ones that touch your output)

- **History starts in 1999.** Nothing exists before the model's `start_date`; a window reaching earlier is cut and the cut is stated.
- **Late factors.** A factor's `first_observed_date` may be after the window's start; before it, its exposures are partly imputed. The provenance notes say so.
- **Imputed values.** `imputed` (a bit mask, bit i the i-th style in position order) and `<style>__imputed` mark imputed exposures. Report their share; never treat them as observed.
- **Coverage.** U.S. common stocks with Sharadar statements, primary share class. Funds, ETFs, ADRs and secondary share classes have no exposures. A holding with no row is uncovered, not zero.
- **Delisting returns** are imputed from the recorded reason (a distressed exit −30% on NYSE or AMEX and −55% on NASDAQ, a merger 0, an unknown reason −30%), not observed.
- **Market cap** steps at filing dates (shares from the latest statement), so cap-based weights and Size move at filings.
- **Industries** come from SEC-assigned SIC codes by filing date; `industry_carried_back` marks a code carried back before a company's first filing.
- **Universe attributes.** The estimation universe's domestic test is point in time (SEC filer status), but exchange, ETF and fund flags and trading currency are as fafnir holds them today (fafnir ADR 0030).
- **Estimates.** Every number is a floating-point estimate of a statistical model; report it to sensible precision and never as exact.
<!-- shared-copy: end -->
