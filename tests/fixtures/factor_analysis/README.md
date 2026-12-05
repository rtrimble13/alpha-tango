# Fixtures for the factor-analysis skills

Synthetic `duk factor --json` answers in the shapes fafnir 3.21.0 returns (`{"provenance", "rows"}`; the columns of `src/duk/datasource/factors.py`), for the light checks in `tests/test_factor_*.py`. Four sessions, four factors (market, one industry, size, momentum), three covered securities and one uncovered. Every number is made up; none comes from the warehouse.

- `models.json`, `returns.json`, `indices.json`, `exposures.json`: one read each. `ind_10` has a session with no return and no index; momentum's first fully observed date is after the window's start, as its provenance note says; security 3's momentum is imputed.
- `holdings.csv`, `benchmark.csv`: decimal weights per date. Security 4 is held but has no exposure row; the 2020-06-04 holdings sum to 0.9.
- `exposures_daily.json`, `specific.json`, `returns_daily.json`: every session of the same window, for attribution and risk. Each specific return is the total return less the factors' part (previous session's exposures times the session's factor returns), so an attribution reconciles exactly; security 2's 2020-06-04 return is an imputed delisting return; `returns_daily.json` fills `ind_10`'s missing session.
- `covariance.json`: a daily covariance of the four factors as of 2020-06-03, served for 2020-06-04 with duk's note. `diagnostics.json`: one date's and one run's diagnostics, two breached and one undefined. `runs.json`: the promoted backfill run and the daily run it superseded.
