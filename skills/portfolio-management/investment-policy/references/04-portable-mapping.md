# Investment policy: Section P (portable)

Part of the `investment-policy` skill ([SKILL.md](../SKILL.md)). Where each IPS element lands in portable, how the SAA is measured, and what `ips_tool.py derive` writes. portable stores what changes a number; the IPS file stores the rest. Nothing is stored twice (ADR 0007).

## Contents

- [P.1 Where each element lands](#p1-where-each-element-lands)
- [P.2 The allocation policy and tactical tilts](#p2-the-allocation-policy-and-tactical-tilts)
- [P.3 The policy benchmark](#p3-the-policy-benchmark)
- [P.4 The evidence runs](#p4-the-evidence-runs)
- [P.5 What derive writes, and apply.sh](#p5-what-derive-writes-and-applysh)
- [P.6 Who reads the IPS](#p6-who-reads-the-ips)

### P.1 Where each element lands

| IPS element | portable | How |
|---|---|---|
| `[[saa]]` class, target, corridor | The `.port`'s allocation policy (portable ADR 0048) | `pt allocation class add`, `pt allocation target set CLASS=TARGET:BAND`, through `apply.sh policy` |
| `[[saa]]` range (TAA) | Not stored in the `.port` | `po` `[[group]] asset_class` min and max in `constraints-book.toml` |
| `[benchmark]` | A custom `.bmk`, imported and assigned (ADR 0050, 0056) | `apply.sh benchmark-build`, `benchmark-assign` |
| `[benchmark.risk_free]` | A T-bill `.bmk`, assigned (ADR 0051) | `pt benchmark import`, `pt risk-free assign`, in `benchmark-assign` |
| `guidelines.max_single_security`, `sector_caps`; `constraints.unique.exclusions` | `po` constraints | `[box] max`, `[[group]] sector`, `max_by_asset = 0` |
| `rebalancing.max_turnover` | `po` constraints | `[turnover] max` |
| `risk.limits` by `po` | `po` constraints and the optimization skill's limits | `[tracking_error]`, `[cvar]`; `max_volatility`, `max_cvar` |
| `risk.limits` by `risky`, `pert` | Nothing stored | Compared with `risky` and `pert` figures (T-12 now, Task 3 later) |
| `constraints.unique.hold` | `po` | `--hold` in the optimization skill's runs |
| `[implementation]` | The optimization skill's plan | `--risk-aversion`, `--tax-per-dollar-moved`, `--long-term-window`, `--min-trade`, the expected-returns file |
| Account tax status, rates | Already in the `.port` | Not written by `apply.sh`; differences are reported to the owner |

### P.2 The allocation policy and tactical tilts

`pt allocation target set` holds **the current target**: the SAA, written by `apply.sh policy` from the IPS's effective date with a note citing the IPS version and its hash. A tactical tilt the owner approves is another effective-dated `pt allocation target set`, inside every class's range, with a note saying it is tactical and citing the IPS. The policy benchmark stays at the SAA's weights, so a tilt shows in `pert` as active return. A change of policy never restates past drift (ADR 0048). Every class the portfolio holds should be in the policy: a class held and not in it marks `pt allocation drift` incomplete.

### P.3 The policy benchmark

A custom-weighted `.bmk` holding each class's proxy at its SAA target, rebalanced by `benchmark.rebalance`, its total return reinvesting every distribution. `bmk refresh` reads prices from `PORTABLE_SOURCE` (fafnir through `duk`, or files). Its base date must reach back far enough for `po`'s estimation window (60 months by default) and `risky var`'s (500 sessions). Between `benchmark-build` and `benchmark-assign` the owner reviews the dividend schedule `bmk schedule propose` lists; accepting it is their decision.

The same `.bmk` is the book on which the SAA is measured (P.4), and, assigned, the benchmark `pert` sets beside every return. A proxy is a security, not an index: a fund's return is net of its expenses, which the IPS's benchmark narrative states.

### P.4 The evidence runs

Run each as of the IPS's valuation date on the policy `.bmk`, save the JSON answer beside the IPS, and record it in `[allocation].evidence` with its SHA-256 (`sha256sum`):

| Kind | Command | Read for |
|---|---|---|
| `po_frontier` | `po --bmk policy.bmk --as-of D --format json frontier --expected supplied --expected-file cma.csv --riskless-return R [--scenarios ... --confidence C]` | The SAA's (`current`) arithmetic expected return and volatility; with scenarios, its monthly CVaR at C; where it sits against the frontier |
| `risky_vol` | `risky --bmk policy.bmk --as-of D --format json vol` | Annualized ex-ante volatility |
| `risky_var` | `risky --bmk policy.bmk --as-of D --format json var --confidence C ...` | Historical VaR and CVaR, one session over 500 by default |

`render` reads each answer, refuses one whose schema major it does not know (`po-frontier-1`, `risky-vol-1`, `risky-var-1`) or that was run on another book than the policy benchmark, and fills T-12. The riskless return, the scenarios, their count and seed, and the confidence are the owner's or proposed and recorded; `po` takes no default for them.

### P.5 What derive writes, and apply.sh

`ips_tool.py derive ips.toml --out DIR --through D [--existing-classes a,b] [--security-type etf]`:

| File | For |
|---|---|
| `apply.sh` | The owner: three stages, `policy`, `benchmark-build`, `benchmark-assign`. Without `--yes` it prints the commands; with it, it runs them |
| `constraints-book.toml` | `po` on the `.port`: security cap, exclusions, a group per class at its TAA range, sector caps, turnover, tracking error and CVaR caps |
| `constraints-saa.toml` | `po` on a class-level proxy `.bmk`, when the SAA is chosen by optimization: each proxy within its range |
| `optimization-ips.json` | `portfolio-optimization`'s plan `ips_file` (`optimization-ips/1.0`, its S.11): the IPS's version, status and effective date, each element in a sentence or two, `limits` (S.7 keys) and their sources, parameters, holds, exclusions, vehicles, the expected-return source, and the required return with its basis, which is **not** a limit because `po`'s expected return is arithmetic |

Tell the owner to rehearse each stage on a copy: `cp household.port /tmp/rehearsal.port && PORTABLE_PORT=/tmp/rehearsal.port ./apply.sh policy --yes`, then read `pt allocation target show` and `pt benchmark show` on the copy before running on the real file. `--existing-classes` leaves out a `class add` for a class `pt allocation class list` already shows; `--security-type` adds proxies by hand where the source has no security master (a file source).

To choose the SAA by optimization, hand `portfolio-optimization` a plan whose book is a `.bmk` of the class proxies, with `optimization-ips.json` as its `ips_file`, `"ips_scope": "saa"` and `constraints-saa.toml` as each run's `--constraints`. On proxies each class is one holding and cash is a fund, so only the IPS's portfolio-wide risk limits (`saa_limits`) apply; the single-security cap, turnover and the cash range are the book's, and apply once the SAA is implemented.

### P.6 Who reads the IPS

| Reader | Reads | Pins |
|---|---|---|
| `portfolio-optimization` | `optimization-ips.json` as its plan's `ips_file`, from its 0.2.0, and `constraints-book.toml` as its runs' `--constraints` | `optimization-ips/1.x` from `ips/1.x`, and the file's SHA-256 |
| `portfolio-analytics` | `ips.json` through `build --ips`, from its 0.4.0: the benchmark, the SAA's ranges and corridors, the ex-post limits and the required return, set against `pert`'s figures in its §12 | `ips/1.x`, and the file's SHA-256 |
| A future `market-risk` skill | `ips.json` limits whose tool is `risky` | The same |

A new major of `ips/` is a change for every reader.
