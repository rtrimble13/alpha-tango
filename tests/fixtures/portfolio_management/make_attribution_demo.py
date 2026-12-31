"""Build the made-up household the attribution report is tested and shown on.

Usage: make_attribution_demo.py WORK. WORK is a folder that does not exist yet. It needs portable
(pt, bmk) on PATH, and writes household.port, balanced.bmk and their input files there. Nobody and
nothing in it is real: the securities, the prices and the people are invented, and two runs give
the same figures.

* Two accounts from 2024-01-02: Brokerage (taxable) and Rollover IRA (tax-deferred).
* Eight securities in three asset classes. Five are stocks with a sector, two are funds without
  one, and SOLE is held though no benchmark holds it. VALE is in the benchmark and never held.
* The benchmark is "Example balanced blend", 65% stocks and 35% bonds, moved to 60/40 at the close
  of 2024-12-31, so attribution must use the weights in force each day.
* Dividends, a quarterly advisory fee, a purchase and two sales, so every line of a contribution
  has something in it.
* A stand-in for fafnir's `duk`, serving an invented factor model of 2025: four of the stocks, an
  industry each and three styles. It does not cover SOLE. What pert makes of it is pert's own.

attribution-2025-12-31.tar.gz is a collect run on it, with portable 0.58.0, made in WORK:

    export PORTABLE_DUK_PATH=$PWD/duk
    python <repo>/skills/portfolio-management/portfolio-analytics/scripts/attribution_report.py \
        collect --port household.port --as-of 2025-12-31 --index balanced.bmk --out run
    tar --sort=name --mtime="2026-01-01 00:00Z" --owner=0 --group=0 --numeric-owner \
        -czf <repo>/tests/fixtures/portfolio_management/attribution-2025-12-31.tar.gz -C run .
"""

from __future__ import annotations

import csv
import json
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

BASE, OPEN, LAST = date(2023, 12, 29), date(2024, 1, 2), date(2025, 12, 31)
CHANGE = date(2024, 12, 31)
BLEND = "Example balanced blend"

# symbol: name, type, sector, class, first close, yearly drift by year, swing, phase
SECURITIES = {
    "NORA": ("Nora Systems", "equity", "Technology", "us_equity", 80.0, (0.28, 0.17), 0.060, 0.0),
    "PINE": ("Pine Health", "equity", "Health Care", "us_equity", 120.0, (0.06, 0.09), 0.030, 1.1),
    "QUAY": ("Quay Bancorp", "equity", "Financials", "us_equity", 45.0, (0.16, 0.12), 0.040, 2.0),
    "RUSK": ("Rusk Energy", "equity", "Energy", "us_equity", 60.0, (-0.05, 0.04), 0.050, 3.2),
    "VALE": ("Vale Industrial", "equity", "Industrials", "us_equity", 95.0, (0.10, 0.14), 0.035, 4.0),
    "SOLE": ("Sole Foods", "equity", "Consumer Staples", "us_equity", 50.0, (0.03, -0.11), 0.025, 5.0),
    "TERN": ("Tern International Fund", "etf", None, "intl_equity", 70.0, (0.05, 0.22), 0.035, 0.7),
    "ULMA": ("Ulma Core Bond Fund", "etf", None, "us_bonds", 100.0, (-0.02, 0.03), 0.012, 2.6),
}  # fmt: skip
#: symbol: the amount paid each quarter, on the tenth weekday of its last month.
DIVIDENDS = {"PINE": "0.60", "QUAY": "0.35", "RUSK": "0.55", "ULMA": "0.90"}
WEIGHTS = {
    BASE: {"NORA": 15, "PINE": 10, "QUAY": 10, "RUSK": 5, "VALE": 10, "TERN": 15, "ULMA": 35},
    CHANGE: {"NORA": 15, "PINE": 8, "QUAY": 10, "RUSK": 4, "VALE": 8, "TERN": 15, "ULMA": 40},
}
TRADES = (
    ("buy", "NORA", 1500, OPEN, "Brokerage"),
    ("buy", "QUAY", 1200, OPEN, "Brokerage"),
    ("buy", "SOLE", 1100, OPEN, "Brokerage"),
    ("buy", "PINE", 300, OPEN, "Brokerage"),
    ("buy", "TERN", 700, OPEN, "Brokerage"),
    ("buy", "ULMA", 1300, OPEN, "Rollover IRA"),
    ("buy", "TERN", 500, OPEN, "Rollover IRA"),
    ("buy", "RUSK", 400, date(2024, 6, 3), "Brokerage"),
    ("sell", "NORA", 300, date(2025, 3, 3), "Brokerage"),
    ("buy", "TERN", 250, date(2025, 3, 4), "Brokerage"),
    ("sell", "SOLE", 400, date(2025, 8, 1), "Brokerage"),
)


def sessions() -> list[date]:
    """Every weekday: a made-up calendar."""
    days = (BASE + timedelta(days=n) for n in range((LAST - BASE).days + 1))
    return [day for day in days if day.weekday() < 5]


def closes() -> dict[tuple[str, date], str]:
    """Each close: a yearly drift with a slow swing and a quicker, smaller one, to the cent."""
    found = {}
    for symbol, (*_, first, drifts, swing, phase) in SECURITIES.items():
        trend, opening = 0.0, None
        for n, day in enumerate(sessions()):
            trend += math.log1p(drifts[1 if day.year == 2025 else 0]) / 261 if n else 0.0
            wave = swing * math.sin(n / 38 + phase) + swing / 4 * math.sin(n / 5.3 + 3 * phase)
            opening = wave if opening is None else opening
            found[symbol, day] = f"{first * math.exp(trend + wave - opening):.2f}"
    return found


def paid_on() -> list[date]:
    days = sessions()
    return [
        [d for d in days if (d.year, d.month) == (year, month)][9]
        for year in (2023, 2024, 2025)
        for month in (3, 6, 9, 12)
        if date(year, month, 1) > OPEN
    ]


def write_inputs(work: Path, prices: dict[tuple[str, date], str]) -> None:
    def save(name: str, rows: list[list[str]]) -> None:
        with (work / name).open("w", newline="", encoding="utf-8") as out:
            csv.writer(out, lineterminator="\n").writerows(rows)

    save("calendar.csv", [["exchange", "date"], *(["XEXA", d.isoformat()] for d in sessions())])
    save(
        "prices.csv",
        [["symbol", "date", "price"], *([s, d.isoformat(), p] for (s, d), p in prices.items())],
    )
    kinds = ["symbol", "action_type", "ex_date", "split_numerator", "split_denominator", "cash_amount"]
    # One payment a quarter before the base date, so that each schedule is known from the start.
    before = [date(2023, m, 14) for m in (3, 6, 9, 12)]
    save(
        "actions.csv",
        [kinds, *([s, "cash_dividend", d.isoformat(), "", "", amount]
                  for s, amount in DIVIDENDS.items() for d in [*before, *paid_on()])],
    )  # fmt: skip


MODEL = {
    "name": "demo_equity",
    "version": "1",
    "status": "production",
    "config_hash": "demo",
    "model_family": "barra_xs",
    "model_id": 1,
}
STYLES = ("size", "value", "momentum")
#: Each covered stock's id, industry and exposures to the styles.
COVERED = {
    "NORA": (1, "ind_software", (1.2, -0.8, 0.9)),
    "PINE": (2, "ind_pharmaceuticals", (0.4, 0.3, -0.2)),
    "QUAY": (3, "ind_banks", (-0.3, 1.1, 0.1)),
    "RUSK": (4, "ind_oil_gas", (-0.6, 0.9, -1.0)),
}
FACTORS = (("market", "market"), *((i, "industry") for _, i, _ in COVERED.values()),
           *((s, "style") for s in STYLES))  # fmt: skip
DUK = """#!{python}
# Answers `duk` for the made-up household: only what pert factor-attribution asks.
import json, sys
from pathlib import Path
known = json.loads((Path(__file__).resolve().parent / "factor.json").read_text())
args = sys.argv[1:]
args = args[min(args.index(verb) for verb in ("th", "tc", "factor") if verb in args):]
if args[0] == "th":
    asked = [a.removeprefix("ticker:") for a in args]
    print(json.dumps([row for row in known["th"] if row["symbol"] in asked]))
elif args[0] == "tc":
    print(json.dumps(known["venues"] if args[1].startswith("-") else known["sessions"]))
else:
    low, high = args[args.index("-s") + 1], args[args.index("-e") + 1]
    ids = [int(a[4:]) for a in args if a.startswith("sid:")]
    found = known[args[1]]
    found["rows"] = [r for r in found["rows"] if low <= r.get("trade_date", r.get("date")) <= high
                     and (not ids or r["security_id"] in ids)]
    print(json.dumps(found))
"""


def write_model(work: Path, prices: dict[tuple[str, date], str]) -> None:
    """The invented model of 2025: factor returns drawn as waves, and each stock's own part what
    they leave of its real return, dividend included, so that the model's identity holds."""
    days = [day for day in sessions() if day >= date(2024, 12, 20)]
    returns, exposures, specific = [], [], []
    for n, day in enumerate(days):
        waves = {
            code: (0.0045 if code == "market" else 0.002) * math.sin(n / (1.7 + 0.9 * k) + k)
            + (0.00055 if code == "market" else 0.00012 * (-1) ** k)
            for k, (code, _) in enumerate(FACTORS)
        }
        on = {"date": day.isoformat(), "run_id": "demo-run"}
        returns += [
            {"trade_date": day.isoformat(), "factor_code": code, "position": k, "role": role,
             "factor_return": waves[code], "std_error": 0.0004 if code == "market" else 0.0006,
             "t_stat": 1.0, "run_id": "demo-run"}
            for k, (code, role) in enumerate(FACTORS)
        ]  # fmt: skip
        for symbol, (sid, industry, styles) in COVERED.items():
            loads = dict(zip(STYLES, styles, strict=True))
            exposures.append(
                {"security_id": sid, **on, "in_estu": True, "covered": True, "industry_code": industry,
                 "industry_carried_back": False, "market_cap": 5e9, "imputed": 0, **loads,
                 **{f"{s}__transformed": x for s, x in loads.items()},
                 **{f"{s}__imputed": False for s in STYLES}}
            )  # fmt: skip
            before = days[n - 1] if n else day
            paid = float(DIVIDENDS.get(symbol, 0)) if day in paid_on() else 0.0
            total = (float(prices[symbol, day]) + paid) / float(prices[symbol, before]) - 1
            named = waves["market"] + waves[industry] + sum(x * waves[s] for s, x in loads.items())
            specific.append(
                {"symbol": symbol, "security_id": sid, **on, "covered": True, "in_estu": True,
                 "total_return": total, "return_imputed": False, "specific_return": total - named,
                 "specific_risk": 0.0125, "specific_risk_structural": False, "regression_weight": 0.1}
            )  # fmt: skip

    def answer(read: str, rows: list[dict]) -> dict:
        return {"provenance": {"read": f"factor_{read}", "model": MODEL}, "rows": rows}

    names = {"SOLE": 5, **{symbol: sid for symbol, (sid, *_) in COVERED.items()}}
    known = {
        "th": [
            {"symbol": symbol, "security_id": sid, "valid_from": "1900-01-01", "valid_to": None,
             "is_primary": True, "primary_symbol": symbol, "company_name": SECURITIES[symbol][0],
             "asset_type": "equity", "exchange_code": "NYSE", "currency": "USD", "country": "US",
             "cik": None, "isin": None, "cusip": None, "is_actively_trading": True}
            for symbol, sid in names.items()
        ],
        "venues": [{"exchange_code": "NYSE", "first_date": BASE.isoformat(), "last_date": LAST.isoformat()}],
        "sessions": [{"date": day.isoformat(), "is_open": True} for day in days],
        "returns": answer("returns", returns),
        "exposures": answer("exposures", exposures),
        "specific": answer("specific", specific),
    }  # fmt: skip
    (work / "factor.json").write_text(json.dumps(known), encoding="utf-8")
    (work / "duk").write_text(DUK.replace("{python}", sys.executable), encoding="utf-8")
    (work / "duk").chmod(0o755)


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=False)
    prices = closes()
    write_inputs(work, prices)
    write_model(work, prices)
    env = dict(os.environ, PORTABLE_SOURCE="file")
    for name in ("calendar", "price", "action"):
        file = {"calendar": "calendar.csv", "price": "prices.csv", "action": "actions.csv"}[name]
        env[f"PORTABLE_{name.upper()}_FILE"] = str((work / file).resolve())

    def run(*argv: str) -> None:
        done = subprocess.run(list(argv), cwd=work, env=env, capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f"{' '.join(argv)}\n{done.stdout}{done.stderr}")

    def bmk(*args: str) -> None:
        run("bmk", "--bmk", "balanced.bmk", "--yes", *args)

    def pt(*args: str) -> None:
        run("pt", "--port", "household.port", "--yes", *args)

    def build_index() -> None:
        run(
            "bmk",
            "init",
            "balanced.bmk",
            "--name",
            BLEND,
            "--base-date",
            BASE.isoformat(),
            "--calendar",
            "XEXA",
            "--description",
            "Made-up stocks and funds, rebalanced quarterly",
        )
        for symbol, (name, kind, *_) in SECURITIES.items():
            if symbol in WEIGHTS[BASE]:
                bmk("security", "add", symbol, "--type", kind, "--name", name)
        bmk("methodology", "set", "--weighting", "custom", "--rebalance", "quarterly",
            "--effective-from", BASE.isoformat())  # fmt: skip
        for on, mix in WEIGHTS.items():
            weights = [f"{symbol}={share / 100:.2f}" for symbol, share in mix.items()]
            bmk("reconstitute", *weights, "--effective-date", on.isoformat())
        bmk("refresh", "--through", LAST.isoformat())
        bmk("schedule", "propose")
        bmk("schedule", "accept")
        bmk("build")

    def build_book() -> None:
        run(
            "pt",
            "init",
            "household.port",
            "--name",
            "Demonstration household",
            "--inception",
            OPEN.isoformat(),
            "--description",
            "Made up, to test and show the attribution report.",
        )
        pt("policy", "set", "--effective-from", OPEN.isoformat(), "--large-flow-pct", "0.10")
        for name in ("us_equity", "intl_equity", "us_bonds"):
            pt("allocation", "class", "add", name, "--description", name.replace("_", " "))
        for symbol, (name, kind, sector, held, *_) in SECURITIES.items():
            tag = ["--sector", sector] if sector else []
            pt("instrument", "add", symbol, "--type", kind, "--name", name, *tag)
            pt("allocation", "classify", symbol, held, "--effective-from", OPEN.isoformat())
        for name, kind, cash in (
            ("Brokerage", "taxable", "400000"),
            ("Rollover IRA", "tax-deferred", "180000"),
        ):
            pt("account", "add", "--name", name, "--type", kind, "--opened", OPEN.isoformat(),
               "--relief-method", "fifo")  # fmt: skip
            pt("cash", "deposit", "-a", name, "--amount", cash, "--date", OPEN.isoformat())
        pt("account", "tax-rates", "set", "-a", "Brokerage", "--short", "0.32", "--long", "0.15",
           "--state", "0.05", "--effective-from", OPEN.isoformat())  # fmt: skip
        events = [(day, 1, trade) for trade in TRADES for day in (trade[3],)]
        events += [(day, 0, symbol) for day in paid_on() for symbol in DIVIDENDS]
        events += [(day, 2, None) for day in paid_on()]
        held: dict[tuple[str, str], int] = {}
        for day, _, what in sorted(events, key=lambda e: (e[0], e[1], str(e[2]))):
            if isinstance(what, tuple):
                side, symbol, count, _, account = what
                pt(side, symbol, "--qty", str(count), "--price", prices[symbol, day], "--date",
                   day.isoformat(), "-a", account)  # fmt: skip
                held[symbol, account] = held.get((symbol, account), 0) + (count if side == "buy" else -count)
            elif what is None:
                pt("cash", "fee", "-a", "Brokerage", "--amount", "350", "--fee-class",
                   "internal_mgmt_cost", "--date", day.isoformat())  # fmt: skip
            else:
                for account in ("Brokerage", "Rollover IRA"):
                    if units := held.get((what, account)):
                        amount = str(units * Decimal(DIVIDENDS[what]))
                        pt("income", "dividend", what, "--amount", amount, "--qualified", "--ex-date",
                           day.isoformat(), "--pay-date", day.isoformat(), "-a", account)  # fmt: skip
        pt("price", "load", "--file", "prices.csv", "--from", OPEN.isoformat(), "--to", LAST.isoformat())
        pt("value", "--from", OPEN.isoformat(), "--to", LAST.isoformat())

    with ThreadPoolExecutor() as pool:
        for job in [pool.submit(build_index), pool.submit(build_book)]:
            job.result()
    pt("benchmark", "import", "balanced.bmk")
    pt("benchmark", "assign", BLEND, "--effective-from", OPEN.isoformat(), "--change-type",
       "prospective", "--reason", "The blend the made-up plan names.")  # fmt: skip


if __name__ == "__main__":
    main()
