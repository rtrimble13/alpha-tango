# Factor exposure report: Section E (the exposure method)

Part of the `factor-exposure-report` skill ([SKILL.md](../SKILL.md)).

## Contents

- [E.1 Holdings](#e1-holdings)
- [E.2 Which exposure is reported](#e2-which-exposure-is-reported)
- [E.3 Aggregation is fu's](#e3-aggregation-is-fus)
- [E.4 Coverage, weights and imputation](#e4-coverage-weights-and-imputation)
- [E.5 Change over time](#e5-change-over-time)

### E.1 Holdings

- A holdings file has one row per date and security: `date`, `security_id`, `weight`. Weights are decimals held at the close of `date` (0.05 is 5%). A benchmark file has the same shape.
- Holdings are the user's. Never infer them, and never fill a benchmark's constituents from memory; a benchmark is used only when the user supplies its weights.
- Exposures stamped on date `d` describe the holdings of `d` (F.4). The report uses the exposure row of each holdings date, not the latest one.

### E.2 Which exposure is reported

- **`<style>`, the final exposure**, is the one the model's regression used: winsorized, standardized to a cap-weighted mean of 0 and an equal-weighted standard deviation of 1 over the estimation universe, orthogonalized where the model says (residual volatility on beta and size; nonlinear size on size), and imputed where missing. It is in standard-deviation units of the universe. This is the default.
- **`<style>__transformed`** is the exposure before orthogonalization and the last re-standardization. Report it only when asked, and say which one each table shows.
- **Industry** is a 0/1 membership: `industry_code` on each date, from SEC SIC codes. A portfolio's industry exposure is the weight it holds in each industry.
- **The market factor** has exposure 1 for every covered security, so a fully covered portfolio's market exposure is its covered weight.

### E.3 Aggregation is fu's

The portfolio mode calls `fu.analysis.portfolio_exposures(holdings, exposures, benchmark=…)`, fu 0.6.0 or later. It returns, per date:

- the portfolio's exposure to each style and industry;
- the benchmark's, when one is given;
- the active exposure (portfolio minus benchmark);
- coverage (the weight with an exposure row) and the weight held in imputed exposures;
- a list of what it could not do.

alpha-tango ADR 0002 decision 3 is the reason: a skill, a portable report and a manual analysis must give the same number, and the aggregation is tested in fu. `scripts/exposure_report.py` checks the inputs and records the result; it does not weight, sum or rescale exposures itself. Report fu's figures as returned, with the fu version.

### E.4 Coverage, weights and imputation

The script checks, before fu runs:

- **Weight sums** per date, for the portfolio and the benchmark. A sum other than 1 (beyond 1e-6) is reported as given and never rescaled: cash, leverage or a partial list are the user's facts to explain.
- **Uncovered holdings**: securities with no exposure row on a holdings date, with their weight. They are funds, ETFs, ADRs, secondary share classes, names without statements, or dates outside the model's history (F.5). Their exposure is unknown, not zero, so the portfolio's exposure describes only its covered part. Report the covered weight beside every portfolio figure.
- **Imputed exposures**: the weight in imputed values, per style, from fu's result. A style whose imputed weight is large rests partly on the model's imputation rule (size and industry), not on the security's own data.

### E.5 Change over time

- **Security mode:** each style's first and last observed value in the window and their difference, from the rows as served. A change in industry within the window is reported.
- **Portfolio mode:** the per-date exposures from fu, shown for the first and last holdings dates and any date the user names. A change can come from trades, from the securities' exposures moving, or from the model's re-standardization each day; the report does not separate them (that is attribution, not this skill).
