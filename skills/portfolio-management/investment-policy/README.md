# investment-policy

Develops the investment policy statement (IPS) for a portfolio kept in [portable](https://github.com/rtrimble13/portable), to the standard the CFA Program teaches, and keeps it as one structured file that portable and the other portfolio skills can read. Every figure about the portfolio comes from portable.

| | |
|---|---|
| **Domain / plugin** | `portfolio-management` ([ADR 0005](../../../docs/adr/0005-portfolio-management-domain.md), [ADR 0007](../../../docs/adr/0007-investment-policy-skill.md)) |
| **Current version** | see `metadata.version` in [SKILL.md](SKILL.md) and the [changelog](CHANGELOG.md) |
| **IPS schema** | `ips/1.3` ([assets/ips-1.3.schema.json](assets/ips-1.3.schema.json)). A 1.0, 1.1 or 1.2 file still reads |
| **Runs best in** | Claude Code, or another agent runtime with a shell, Python 3.11 or later, and portable 0.34.0 or later |
| **License** | MIT |

This page is the user guide. The instructions Claude follows are in [SKILL.md](SKILL.md) and its [`references/`](references/) files.

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Using the skill](#using-the-skill)
- [What you get](#what-you-get)
- [How an IPS is made](#how-an-ips-is-made)
- [One list of asset classes for every IPS](#one-list-of-asset-classes-for-every-ips)
- [Checking the book against the IPS](#checking-the-book-against-the-ips)
- [When the skill stops](#when-the-skill-stops)
- [Limitations](#limitations)
- [Files in this skill](#files-in-this-skill)
- [Versions](#versions)

## What it does

The skill acts as an adviser who holds the CFA charter. It interviews you, proposes each element with its trade-offs, and records what you decide:

| Task | What you get |
|---|---|
| **1. Draft an IPS** | The full IPS: your circumstances and goals; the return objective, with the required return computed from your goals and flows; the risk objective, ability against willingness, and limits each stated in the convention of the portable tool that measures it; the five constraints; investment guidelines; the strategic asset allocation with tactical ranges and rebalancing corridors; the policy benchmark; rebalancing; and monitoring |
| **2. Review or revise an IPS** | A new version, with every change from the last one listed |
| **3. Check the book against the IPS** | Whether the `.port` holds the IPS's policy, benchmark and accounts, whether the book is inside each tactical range and corridor and the guidelines, and each risk limit measured on the book as it stands, with every item that needs you and the action the IPS names for it |

**The IPS is one file, `ips.toml`.** The Markdown, HTML and PDF are rendered from it, never edited by hand. `ips.json` is the same content for other skills to read.

**The SAA is measured, not asserted.** The skill builds the policy benchmark as a custom `.bmk` at the SAA's weights and has `po frontier`, `risky vol` and `risky var` measure it. The IPS then sets the SAA's expected return and risk beside its return objective and each risk limit (T-12): **Meets** or **Falls short**, **Within** or **Breaches**. A shortfall is put to you as a decision.

**You are not asked how large a loss you could live with.** The loss limit is calculated from your financial plan, and from how many more years you would work if you had to. A mix that once fell further is refused, unless you give your reason in writing and the firm's chief compliance officer approves it.

**It computes one figure itself:** the required return (D1), in `Decimal`, from your spending or your dated goals and flows, on the basis you state (before or after tax, real or nominal, net or gross of fees).

**It never writes your `.port`.** It writes `apply.sh`, which sets the allocation policy (targets and corridors) and builds, imports and assigns the policy benchmark. You run it, after rehearsing on a copy. It also writes the constraints and limits files `po` and `portfolio-optimization` read.

## Requirements

| Component | Role |
|---|---|
| **Python 3.11 or later** | Runs `scripts/ips_tool.py`, which uses only the standard library |
| **portable 0.34.0 or later** (`pt`, `bmk`, `po`, `risky`) | Reads what the `.port` already knows, builds the policy benchmark and measures the SAA. Without it the skill drafts and renders an IPS with the SAA unmeasured |
| **Price history for each class's proxy** | Through `PORTABLE_SOURCE`: fafnir through `duk`, or files |
| **Capital-market assumptions**, if you want an expected return | A CSV you supply, cited by file and hash |
| **WeasyPrint, Chromium or Chrome** | For the PDF |

## Using the skill

Ask in plain language, for example:

```text
Help me write an IPS for household.port. We retire in 2034 and spend about $90,000 a year.
Review our IPS (ips-1.0.0.toml) after the house sale; the reserve can come down.
Is a 60/35/5 policy enough for a 5% real return after tax? Measure it.
Set rebalancing bands for our allocation, and the benchmark to go with it.
Is household.port within our IPS today? Check every limit.
```

## What you get

| File | What it is |
|---|---|
| `ips.toml` | The record: every element you decided, with its provenance |
| `ips.json` | The same, canonical, for `portfolio-optimization` and `portfolio-analytics` |
| `ips.md`, `ips.html`, `ips.pdf` | The document: ten sections and four appendices, tables T-0 to T-24 |
| `ips-plain.md`, `.html`, `.pdf` | The same policy in plain words, two or three pages, with lines to sign |
| `frontier.json`, `vol.json`, `var.json` | portable's answers for the policy benchmark, cited in the IPS |
| `apply.sh` | The commands that set the policy and benchmark in your `.port`, in three stages; it prints them unless you pass `--yes` |
| `constraints-book.toml`, `constraints-saa.toml`, `optimization-ips.json`, `rebalance-vehicles.txt` | What `po` and `portfolio-optimization` read |
| `check.md`, `check.json` | Task 3: the `.port` and the book against the IPS, tables K-1 to K-9, from the answers `collect` gathered |

An excerpt of T-12, from the synthetic household in the tests:

| Check | IPS | SAA | Source | Result |
|---|---|---|---|---|
| Expected return against the required return | 6.12% required (geometric) | 6.85% arithmetic; about 5.89% geometric (D3) | evidence/frontier.json | Falls short |
| Limit 1: volatility (ex ante, po) | at most 12.00% | 13.85% | evidence/frontier.json | Breaches |
| Limit 3: var (ex ante, risky) | at most 3.00% | 0.43% | evidence/var.json | Within |
| Limit 4: max drawdown (ex post, pert) | at most 25.00% | ex post: measured on the portfolio's own record |  | Monitored |

## How an IPS is made

| Phase | What happens |
|---|---|
| 0. Intake | The `.port`, the date, an existing IPS, the effective date |
| 1. Discovery | What the `.port` already knows; then your circumstances, goals, flows and taxes |
| 2. Objectives | The required return (D1), ability and willingness, and the limits |
| 3. Constraints | Horizon, liquidity, taxes, legal, unique circumstances; guidelines |
| 4. Allocation | The SAA, owner-stated or chosen by `portfolio-optimization`; ranges, corridors, proxies; the policy benchmark measured |
| 5. Benchmark and rebalancing | SAMURAI; the rebalancing method; monitoring |
| 6. Validate, render, derive | The rules checked; the document; `apply.sh` and the constraints files |
| 7. QA and deliver | A checklist; what is still proposed; what fails in T-12; what to run |

## One list of asset classes for every IPS

A firm with more than one client can keep its asset classes in one dated file, `building-blocks.toml`: the fund that measures each class, the firm's own reference mix and limits, how the optimizer is set, the classes held only for a purpose, and which class's expected return stands in when fafnir gives one none. From it:

| Command | What it does |
|---|---|
| `blocks` | Checks the file and prints it |
| `assumptions` | Fills fafnir's assumptions with the borrowed returns, each marked in the IPS |
| `optimize` | Checks that all the stock forecasts are made the same way, and writes fafnir's return forecasts, its volatility forecasts (portable 0.37.0 or later), the limits and a script that has `po` divide each mix: Black-Litterman returns that start from the reference mix, and a robust objective |
| `mixes` | Reads the answers and writes candidate mixes, for example 40%, 45% and 50% in stocks, and a script that measures each one's volatility and worst past fall |

Start from [assets/building-blocks-template.toml](assets/building-blocks-template.toml). The rules are in [Section M.11](references/03-ips-method.md#m11-the-firms-building-blocks), and the method in [Section M.12](references/03-ips-method.md#m12-dividing-a-mix-with-the-optimizer).

## Checking the book against the IPS

`collect` runs only read-only commands on your `.port` as of one date (`pt info`, `account list`, `allocation target show`, `allocation drift`, `holdings`, `benchmark show`, `risk-free show`, `pert risk`, and with a `.bmk` of the book's securities, `po frontier` and `risky var` or `vol`) and records the `.port`'s SHA-256 before and after. `check` sets the answers beside the IPS. An excerpt, from the synthetic household in the tests:

| Class | SAA | Range | Corridor ± | Weight | pt's band | Result |
|---|---|---|---|---|---|---|
| us_equity | 60.00% | 50.00% to 70.00% | 5.00% | 68.00% | above its band | Inside the range; outside the corridor: rebalancing is due |
| us_bonds | 35.00% | 25.00% to 45.00% | 5.00% | 24.44% | below its band | Outside the range |
| cash | 5.00% | 0.00% to 10.00% | 3.00% | 7.56% | inside its band | Inside |

| Limit | IPS | Book | From | Result |
|---|---|---|---|---|
| 1. Volatility, ex-ante, po | 12.00% | 15.70% | po_frontier_0.95 | Breaches |
| 3. VaR, ex-ante, risky, 99%, 1D | 3.00% | 0.49% | risky_var_daily_500 | Within |
| 4. Max drawdown, ex-post, pert | 25.00% | 7.09% | pert_risk, since inception | Within |

An approved vehicle, a diversified fund the IPS names for a class, is exempt from the single-security cap; any other security is weighed across every account that holds it. The check decides nothing: each item is yours, by the action the IPS names.

## When the skill stops

| Stop | What to do |
|---|---|
| A rule refuses (V1 to V25) | The message names the rule and the element; decide it |
| No rate funds your goals, or more than one does | Change the goals, the flows or the horizon |
| A limit with no measurement | Say which measure, horizon, confidence and tool you mean |
| An evidence file changed after it was cited | Rerun the measurement, or restore the file |
| A check without a `.bmk` of the book's securities, or a command portable refuses | Those limits are "Not measured", with the reason; supply the history, or value the missing days |

## Limitations

- **Portfolio-level SAA only**; asset location is guidance for `po rebalance`, not a per-account allocation.
- **Tactical ranges are not in the `.port`**: `pt` holds the target and the corridor; the ranges are `po` constraints, and Task 3 checks the book against them.
- **Expected returns are yours**, arithmetic, and the comparison with a geometric requirement is an approximation (D3).
- **The PDF carries its printer's timestamp**; the record is `ips.toml` and its hash.
- **Not advice:** the IPS records your decisions. It is not investment, tax or legal advice.

## Files in this skill

```text
investment-policy/
├── SKILL.md                         Role, tasks, rules, tools, workflow, when to stop
├── references/
│   ├── 02-interview.md              Section I: the discovery interview and the ability rubric
│   ├── 03-ips-method.md             Section M: each element, D1, limit conventions, SAA, corridors, V1 to V25, building blocks
│   ├── 04-portable-mapping.md       Section P: where each element lands in portable, evidence, apply.sh, collect
│   └── 05-reporting-standard.md     Section R: the document, tables, language, QA; the check report
├── scripts/
│   └── ips_tool.py                  The script; `--help` lists its subcommands
├── assets/
│   ├── ips-template.toml            The blank IPS
│   ├── building-blocks-template.toml  The blank list of a firm's asset classes
│   ├── ips-1.3.schema.json          Its JSON Schema
│   ├── risk-questionnaire-1.0.json  The firm's risk questions, points, bands and flags
│   └── ips.css                      The print stylesheet
├── README.md                        This guide (not shipped in release packages)
└── CHANGELOG.md                     Version history (not shipped in release packages)
```

The tests run on a synthetic household IPS and real `po` and `risky` output for its policy benchmark: `tests/test_investment_policy.py` and `tests/fixtures/portfolio_management/ips/`, made by `make_ips_fixture.py`. Task 3's tests run on real `pt`, `pert`, `po` and `risky` answers on a household `.port` of fictional funds, made by `make_check_fixture.py`.

## Versions

The skill version is in `metadata.version` in SKILL.md. The IPS file's schema is versioned separately, `ips/1.3`; a new major is a change for every skill that reads it. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

---

*This skill produces analysis for informational purposes. It is not investment, tax or legal advice, or a recommendation to buy or sell any security.*
