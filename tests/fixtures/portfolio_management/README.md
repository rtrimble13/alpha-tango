# portfolio_management fixtures

Real output of portable, for `tests/test_portfolio_analytics.py` (0.30.0, reduced for size), `tests/test_attribution_report.py` (0.58.0, whole) and `tests/test_portfolio_optimization.py` (0.30.1, whole).

| File | What it is |
|---|---|
| `sample-2025-12-31.tar.gz` | A `performance_report.py collect` run on portable's generated demonstration portfolio (`examples/sample.port` in rtrimble13/portable), as of 2025-12-31, for the total portfolio and the Roth IRA. Unpacked, it is the folder `build` reads: `manifest.json`, `info.json`, `accounts.json`, the `pert` answers and the `charts/` folder of SVG files `pert chart` drew, kept whole. |
| `sample-bm-inception-2025-12-31.tar.gz` | The same, on a copy of the sample with its T-bill index assigned as the benchmark from inception (retroactively), ahead of the equity index from 2025-01-03, collected with `--no-after-tax`. A benchmark stands beside every month, so pert gives tracking error, information ratio, up capture and M², and in 2025 beta and Jensen's alpha. It refuses down capture (`PT-E-RISK-NO-DOWN-MONTHS`), the 2025 Treynor ratio at a negative beta (`PT-E-RISK-TREYNOR-UNDEFINED`), and in 2024, with T-bills beside all 36 months, beta (`PT-E-RISK-BETA-UNDEFINED`) and the benchmark's Sharpe and Sortino ratios. It is a test case, not a sensible benchmark. |
| `mwr-refused.json` | `pert mwr`'s error document when days have no valuation snapshot (`PT-E-SNAPSHOT-MISSING`, exit 5): the sample as of 2026-01-31 |
| `make_fixture.py` | How each archive was reduced from a full run, with the commands that regenerate it |
| `attribution-2025-12-31.tar.gz` | An `attribution_report.py collect` run for the year to date, as of 2025-12-31, on the invented household that `make_attribution_demo.py` builds: two accounts, eight made-up securities, an invented factor model, and a benchmark blend whose weights change once. Kept whole, charts included |
| `make_attribution_demo.py` | Builds that household, and says how the archive was made |
| `demo-2025-12-31.tar.gz` | An `optimization_run.py collect` run, as of 2025-12-31, on a two-account demo book (a taxable brokerage account and a rollover IRA, four made-up stocks) that `make_optimization_fixture.py` builds with `pt` from portable's `examples/sample_model.bmk`. Its plan runs a frontier, a mean-variance target written into a copy of the model, a robust target, a tax-aware `po propose` to that target, and a `po rebalance` to the allocation policy. The propose answer is one HiGHS's presolve gets wrong, worse than not trading, so the build withholds it (D3); the rebalance answer passes. Paths in the manifest are cut to file names; the written copy in `targets/` is removed. |
| `make_optimization_fixture.py` | How `demo-2025-12-31.tar.gz` is built: `python tests/fixtures/portfolio_management/make_optimization_fixture.py <portable>/examples <scratch folder>`, with portable 0.30.1 on the path |

**What the reduction removed.** `make_fixture.py` keeps every figure the tests read, exactly as pert wrote it. It removes:

- what `build` never reads: pert's rendered table blocks (`rows`, `columns` and `title` where they are tables), risk's month-by-month array, `mwr`'s sub-period series and disclosures, and the summary's sections that duplicate `periods`, `risk`, `mwr` and `after-tax`;
- rows the tests do not need: the periods kept are quarter to date, year to date, 3 years, 5 years (refused) and since inception; the fiscal years 2021 (partial) and 2025; the risk years 2023 (refused) and 2025, and 2024 too in the benchmark archive (`--risk-years`); and the change-in-value windows quarter to date, 3 years, 5 years and since inception;
- length: every list of dates (`*_days`) is cut to three entries, so day counts in the fixture are not the sample's.

The chart answers and SVG files are kept as pert wrote them. A chart's bars and months that fall in a removed row are not compared with a table, since there is none to compare them with.

A full run built before and after the first group of removals gives byte-identical reports.
