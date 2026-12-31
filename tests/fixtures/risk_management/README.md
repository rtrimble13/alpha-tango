# risk_management fixtures

Real output of portable 0.51.0 on an invented household, for `tests/test_market_risk.py`. Every security, price, model and curve here is made up. No vendor's data is in this folder.

| File | What it is |
|---|---|
| `risk-2025-12-31.tar.gz` | A `risk_report.py collect` run, as of 2025-12-31: five stocks, two funds and a Treasury note in two accounts. The note takes a bond fund's returns. One stock was listed after the 2008 window, so that scenario is refused by itself. Kept whole, charts included |
| `risk-options-2025-12-31.tar.gz` | The same household with a call sold on one of its stocks: volatility, value at risk, the backtest, drawdown and tail dependence are refused, and the Greeks answer. Kept whole |
| `ips.json` | An IPS as `investment-policy`'s `ips_tool.py validate --json-out` writes it, reduced to its document and risk limits: three that `risky` measures, one that `po` does and one on realized drawdown |
| `make_risk_demo.py` | Builds the household, its price history and a `duk` that answers for an invented factor model, and says how each archive was made |
