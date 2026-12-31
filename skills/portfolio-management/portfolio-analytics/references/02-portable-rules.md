# Portfolio analytics: Section P (portable)

Part of the `portfolio-analytics` skill ([SKILL.md](../SKILL.md)). What portable computes, how to ask for it, what comes back, and the rules it applies. Checked against portable 0.30.0 (`rtrimble13/portable` pull request 114, ADR 0066), and against 0.50.0 for `pert attribution` and `pert contribution` (ADR 0071, 0072 and 0074).

## Contents

- [P.1 The division of labour](#p1-the-division-of-labour)
- [P.2 Commands](#p2-commands)
- [P.3 Levels and flows](#p3-levels-and-flows)
- [P.4 The JSON contract](#p4-the-json-contract)
- [P.5 Return objects](#p5-return-objects)
- [P.6 Refusals and exit codes](#p6-refusals-and-exit-codes)
- [P.7 The standard portable is modelled on](#p7-the-standard-portable-is-modelled-on)
- [P.8 What pert does not do](#p8-what-pert-does-not-do)

### P.1 The division of labour

portable is a family of command-line tools around one portfolio accounting core. `pt` keeps the book of record (accounts, transactions, lots, prices, valuation snapshots), and `pert` measures performance from the snapshots `pt value` stores. `pert` reads a portfolio and never writes one. Its governing rule is that a silently wrong number is the worst failure: when it cannot tell whether an answer is right, it refuses and explains.

portable decided that what a report presents to another reader is not its job: portable's ADR 0064 keeps only the requirements that change a number or prevent a false claim, and its 2026-11-12 review closed report disclosures as not planned. This skill is that presentation layer. It chooses figures, lays them out and explains them, and it changes no number.

### P.2 Commands

Every command takes the global options **before** the subcommand: `--port FILE`, `--as-of YYYY-MM-DD` (pert's default is today, explicitly; the skill always passes the report date) and `--format json`.

| Command | Level | What it gives | Schema pinned |
|---|---|---|---|
| `pt info` | portfolio | Name, description, base currency, inception, fiscal year end, **last valuation**, counts | — |
| `pt account list` | portfolio | Each account: id, name, type (`taxable`, `tax_deferred`, `tax_exempt`), custodian, status, cash, relief method | — |
| `pert periods [--account NAME]` | either | The time-weighted return over month, quarter and year to date; 1, 3, 5 and 10 years; since inception; and every fiscal year. At every basis, with the benchmark and active return beside each (portfolio only), the ending value and the accounts holding value | `periods-2.0.json` |
| `pert mwr [--account NAME] [--from D] --to D` | either | The money-weighted return beside the time-weighted over the same days, with the beginning value, ending value and net paid in | `mwr-1.0.json` |
| `pert risk [--account NAME]` | either | At each fiscal year end: the three-year standard deviation and downside deviation, the Sharpe, Sortino and Calmar ratios, and maximum drawdown; for the portfolio, the benchmark's, and the tracking error, information ratio, capture, beta, Jensen's alpha, Treynor ratio and M². Gross of fees by default (`--basis`), drawdown monthly by default (`--drawdown`) | `risk-1.2.json` |
| `pert summary` | portfolio only | One page: returns, risk, **allocation against policy**, **level-5 valuation share**, the money-weighted return and the supplemental net-of-all-costs returns. `--account` is refused | `summary-1.3.json` |
| `pert after-tax [--account NAME]` | either | The after-tax pre-liquidation return (USIPC) and the mark-to-liquidation return over every period, with taxes realized by kind; supplemental | `after-tax-1.2.json` |
| `pert chart --out-dir DIR [--account NAME] [--chart KIND ...]` | either | The report's figures drawn as SVG, one file per chart in DIR: growth of 100 and drawdown at month ends, trailing and fiscal-year returns beside the benchmark, monthly returns by fiscal year, allocation against policy (portfolio only). The JSON lists each file with its SHA-256 and the values it plots, or its refusal. Takes no `--estimate` | `chart-1.0.json` |
| `pert attribution --from D --to D --by asset-class\|sector --index FILE ... [--charts-dir DIR]` | portfolio only | The active return over one period split into allocation, selection, interaction and fees by segment, the same through each month end, and its charts. Takes no `--estimate` | `attribution-1.1.json` |
| `pert contribution --from D --to D [--account NAME] [--top N] [--charts-dir DIR]` | either | What each holding added to the return, the gain in money, turnover, win rate and days held, and its charts. Takes no `--estimate` | `contribution-1.1.json` |
| `pert -S fafnir factor-attribution --from D --to D [--account NAME] [--top N] [--charts-dir DIR]` | either; the report asks at portfolio level | What US stocks held directly added to the return, split by fafnir's factor model into the US market, industries, styles, company-specific, and trading and timing, with standard errors; what the model does not measure, by name; and its charts. portable 0.58.0. Takes no `--estimate` | `factor-attribution-1.0.json` |
| `--estimate MAX_SHARE` | any pert command but `chart`, `attribution`, `contribution` and `factor-attribution` | Values a day that cannot be priced at the last known price, carrying at most MAX_SHARE of the day's value. The result is marked ESTIMATED and is not part of the track record. Missing snapshots are refused even so | — |

`pert twr` (one period, optionally daily) exists too; the report reads `periods` instead.

### P.3 Levels and flows

A return is computed at a **level**: the total portfolio, or one account. What counts as an external cash flow depends on the level (portable's PORT-GIPS-B02):

| Event | Account level | Portfolio level |
|---|---|---|
| Deposit from, or withdrawal to, outside | flow | flow |
| Transfer between two accounts of the portfolio | flow, for both accounts | **no flow**: it nets to zero |
| Dividend, coupon, reinvested dividend, return of capital | not a flow | not a flow |
| Fee or margin interest | a cost, not a flow | a cost, not a flow |
| Securities transferred in or out | flow, at value on the day | flow if it crosses the portfolio's boundary |

So the account returns do not combine into the portfolio's, and the report never combines them. Each level is measured by pert at that level.

**Benchmarks belong to the portfolio.** `pt benchmark assign` assigns one to the portfolio. pert sets it beside the portfolio's returns, and says of an account that its return is "set beside no benchmark: a benchmark is assigned to the portfolio, not to an account". Before the first assignment, pert sets the days beside **Cash (0%)**, a return of exactly zero, and says so (portable ADR 0030).

### P.4 The JSON contract

Every answer is an envelope:

| Field | Meaning |
|---|---|
| `$schema` | The data contract, for example `periods-2.0.json`. **This is what the skill pins**: same major required; a newer minor is read with a warning; an older minor, a different major or a missing schema is refused |
| `schema_version` | The envelope's own version (`1.0`), not the data's |
| `command`, `as_of`, `portfolio`, `portable_version`, `generated_at` | Provenance. `as_of` must equal the report date |
| `data` | The result |
| `warnings` | What the command wants a reader to know, such as periods outside the record |
| `disclaimer` | pert's compliance footer (portable `docs/gips-standard.md` §9.3). Required on every pert result; a result without it is refused by `build` |

Rules the skill relies on:

- **Decimals are strings**, never floats, and carry full precision. The script reads them as `Decimal`.
- **Null is explicit and is never zero.** A refused or unavailable figure is `null` beside its refusal.
- **An error is JSON too**: `{"data": null, "error": {"code", "message", "remedy", "exit_code", "context"}, "warnings": []}`, with no `$schema` and no disclaimer. `build` records it as a refusal, not as a broken contract.
- **Determinism**: the same inputs give the same bytes.

### P.5 Return objects

Every return is an object, never a bare number:

```json
{ "value": "0.111176005115939459472254064278816", "method": "twr", "basis": "net_of_fees",
  "period_start": "2022-12-31", "period_end": "2025-12-31", "period_days": 1096,
  "is_annualized": true, "is_estimated": false, "is_supplemental": false }
```

- `method` is `twr`, `mwr`, `active` or, for a benchmark, `index`.
- `basis` is one of `gross_of_fees`, `net_of_external_costs_only`, `net_of_fees`, `net_of_all_costs` (supplemental), or, in `after-tax`, `after_tax_pre_liquidation` and `after_tax_mark_to_liquidation`. A benchmark's is `total_return`.
- `period_start` is the **close the return is measured from**: the day before the row's first day. A row labelled from 2023-01-01 has `period_start` 2022-12-31. The report shows the row's own from and to dates, as pert's tables do.
- A periods row carries, per basis, `cumulative`, `annualized` (null under a year), `active_cumulative` and `active_annualized`; beside them the row's `benchmark` (its label, its segments, `return` and `annualized`), `ending_value`, `accounts_holding_value`, `partial`, `disclosures` and, when refused, `refusal`.

### P.6 Refusals and exit codes

| Exit | Meaning |
|---|---|
| 0 | success (a result may still hold refused rows) |
| 2 | usage error |
| 3 | portfolio or file error: missing, locked, wrong schema version |
| 4 | validation failure: an invariant broken, a missing return policy |
| 5 | data unavailable: no snapshot, a stale price beyond tolerance |
| 6 | reconciliation break |

Refusal codes seen in portable 0.30.0. The list is not exhaustive; report any code as pert gives it, with its message and remedy.

| Code | Meaning |
|---|---|
| `PT-E-PERIOD-OUTSIDE-RECORD` | The period starts before the track record began. It is shown empty, never as a shorter period |
| `PT-E-SNAPSHOT-MISSING` | Days in the period have no stored valuation snapshot. Remedy: `pt value` over them (the user's step, rule 8) |
| `PT-E-RETURN-BREAK` | The period spans a track-record break: the level held nothing, then restarted. Returns are not linked across it (PORT-GIPS-H06) |
| `PT-E-RETURN-NOTHING-HELD` | The period lies inside days when nothing was held. Never shown as 0% |
| `PT-E-RISK-TOO-FEW-MONTHS` | Fewer than 36 whole, measured months to that year end: no standard deviation or Sharpe ratio (PORT-GIPS-F02) |
| `PT-E-RISK-BENCHMARK-DEFAULT` | Some of the 36 months are set beside Cash (0%), not a benchmark: no tracking error, information ratio or capture. Its context counts those months, which the report gives (M.4) |
| `PT-E-RISK-NO-DOWN-MONTHS` | The benchmark fell in none of the 36 months, so down capture has nothing to measure |
| `PT-E-RISK-SORTINO-UNDEFINED` | No month of the 36 fell below the risk-free return, so the downside deviation is zero and no Sortino ratio is defined |
| `PT-E-RISK-CALMAR-UNDEFINED` | The cumulative return never fell from a peak over the row's months, so no Calmar ratio is defined |
| `PT-E-RISK-BETA-UNDEFINED` | The benchmark's excess return is the same every month, so no beta, Jensen's alpha or Treynor ratio is defined |
| `PT-E-RISK-TREYNOR-UNDEFINED` | Beta is zero or below, and a Treynor ratio over it would rank backwards |
| `PT-E-RISK-NO-RISK-FREE` | No risk-free rate is assigned over the months: no Sharpe, Sortino, beta, alpha, Treynor or M², never computed over 0% |
| `PT-E-BENCHMARK-PORTFOLIO-ONLY` | An account's benchmark figures: refused by design, since a benchmark is the portfolio's. The report leaves them out and does not list them as refusals |
| `PT-E-RISK-SHARPE-UNDEFINED` | The excess returns are the same every month, as for a T-bill benchmark over a T-bill rate, so no Sharpe ratio is defined |
| `PT-E-ATTRIBUTION-INDEX` | A benchmark in effect has no `.bmk` file given, or the file does not hold the levels that were imported. Remedy: the right file with `--index` |
| `PT-E-ATTRIBUTION-UNMATCHED` | A constituent of the benchmark is not in the portfolio's security master, so it has no class or sector. Remedy: `pt instrument add` (the user's step) |
| `PT-E-FACTOR-NOT-COVERED` | No stock the factor model covers was held in the period. The attribution report has no §7, and says why |
| `PT-E-FACTOR-WINDOW` | A session of the period is missing from the model, as one after its last run is. §7 says so |
| `PT-E-PROVIDER-UNAVAILABLE` | fafnir could not be reached, or `duk` is too old to serve the model. §7 says so. Remedy: the one pert gives |
| `PT-E-GIPS-ANNUALIZE-SUB-YEAR` | A formatter refused to annualize a period under a year. The script never asks it to |
| `PT-E-GIPS-VALUATION-GAP` | A month inside the record has no measured return, so `pert chart` will not draw the growth, drawdown or monthly chart across it. The chart keeps its place with the refusal; it is never drawn with the month left out or set at zero |

### P.7 The standard portable is modelled on

portable's `docs/gips-standard.md` specifies its methodology requirement by requirement, as **modelled on** the 2020 GIPS standards. It makes no compliance claim and none could be made: compliance is an entity-wide assertion. Requirements this skill relies on:

| ID | Requirement |
|---|---|
| A03, A09 | Returns from stored valuations only; estimated values marked and disclosed |
| B01, B07 | The time-weighted return leads; a period under a year is never annualized |
| B02 | External flows depend on the level (P.3) |
| C01 | The money-weighted return only beside the time-weighted, never alone |
| D01 | The three return bases, net of fees the required presentation for a total fund |
| F01 to F05 | The three-year standard deviation, its absence disclosed, matched periodicity, gross of fees by default, the risk-free rate named |
| G01 to G05 | Total-return benchmarks, a disclosed absence, changes and withholding disclosed |
| H02, H04, H06, H08 | Partial first years, everything labelled, breaks never linked, supplemental information labelled |
| J05, §9.2, §9.3 | Prohibited compliance language; the standard footer |

### P.8 What pert does not do

- **Attribution for an account**: an account has no benchmark (P.3). It has contributions.
- **Attribution by factor**: portable roadmap, v1.0. Factor work belongs to `factor-analysis`.
- **Account benchmarks**: benchmarks are the portfolio's (P.3).
- **Volatility over other windows**: 12-month, 60-month or since-inception deviations. portable ADR 0065 deferred them so that the three-year figure (F01) stays the one presented. The report leaves them out (M.10).
- **A one-page summary for an account**: `pert summary` is the portfolio's.
- **Multi-currency**: portable reports in one currency.
- **Composites and report disclosures**: closed as not planned. This skill generates the presentation, from pert's own notes and fields.
