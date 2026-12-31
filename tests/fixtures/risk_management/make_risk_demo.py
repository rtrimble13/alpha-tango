"""Build the made-up household the portfolio risk report is tested and shown on.

Usage: make_risk_demo.py WORK. WORK is a folder that does not exist yet. It needs portable (pt, bmk)
on PATH, and writes household.port, options.port, history.bmk, curve.toml, a stand-in `duk` and their
input files there. Nobody and nothing in it is real: the securities, the prices, the factor model and
the people are invented, and two runs give the same figures.

* Two accounts from 2023-01-03: Brokerage (taxable) and Rollover IRA (tax-deferred).
* Seven securities in three asset classes, with daily closes from 2007-09-28 that fall in the windows
  risky's stored scenarios replay. PIKE is listed in 2016, so it has no 2008 to replay.
* One Treasury note held directly, which has no price history and needs a stand-in.
* A factor model of three styles that covers four of the five stocks, served by the `duk` written here.
* options.port is the same household with one written call, which five of risky's commands refuse.

risk-2025-12-31.tar.gz and risk-options-2025-12-31.tar.gz are collect runs on the two, with portable
0.51.0, made in WORK with PORTABLE_DUK_PATH=$PWD/duk:

    run() { python <repo>/skills/risk-management/market-risk/scripts/risk_report.py collect \\
        --as-of 2025-12-31 --history history.bmk --riskless-rate 0.0365 --curve curve.toml \\
        --riskless-source "3-month Treasury bill, made up" --stand-in UST-4-2033=ULMA --credit none \\
        --stock-class us_equity --stock-class intl_equity "$@"; }
    run --port household.port --ips <repo>/tests/fixtures/risk_management/ips.json --out run
    run --port options.port --dividend-yield NORA=0 --stress-stand-in PIKE=NORA --out options
    pack() { tar --sort=name --mtime="2026-01-01 00:00Z" --owner=0 --group=0 --numeric-owner \\
        -czf "$2" -C "$1" .; }
    pack run <repo>/tests/fixtures/risk_management/risk-2025-12-31.tar.gz
    pack options <repo>/tests/fixtures/risk_management/risk-options-2025-12-31.tar.gz
"""

from __future__ import annotations

import csv
import json
import math
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

BASE, OPEN, LAST = date(2007, 9, 28), date(2023, 1, 3), date(2025, 12, 31)
LISTED = {"PIKE": date(2016, 5, 2)}
NOTE = "UST-4-2033"

# symbol: name, type, sector, class, last close, market beta, yearly drift past the market's, own noise
SECURITIES = {
    "NORA": ("Nora Systems", "equity", "Technology", "us_equity", 210.0, 1.35, 0.04, 0.0120),
    "PINE": ("Pine Health", "equity", "Health Care", "us_equity", 140.0, 0.65, 0.01, 0.0075),
    "QUAY": ("Quay Bancorp", "equity", "Financials", "us_equity", 58.0, 1.25, -0.02, 0.0095),
    "RUSK": ("Rusk Energy", "equity", "Energy", "us_equity", 64.0, 0.90, -0.02, 0.0125),
    "PIKE": ("Pike Robotics", "equity", "Industrials", "us_equity", 96.0, 1.50, 0.03, 0.0160),
    "TERN": ("Tern International Fund", "etf", None, "intl_equity", 88.0, 0.95, -0.02, 0.0040),
    "ULMA": ("Ulma Core Bond Fund", "etf", None, "us_bonds", 97.0, -0.08, -0.04, 0.0024),
}
#: The made-up market: first day, last day and the whole move, in logarithms, of its falls and recoveries.
MOVES = (
    (date(2007, 10, 9), date(2009, 3, 9), -0.72),
    (date(2009, 3, 10), date(2011, 6, 30), 0.60),
    (date(2020, 2, 19), date(2020, 3, 23), -0.41),
    (date(2020, 3, 24), date(2020, 9, 30), 0.44),
    (date(2022, 1, 3), date(2022, 10, 24), -0.22),
)
TRADES = (
    ("NORA", 620, "Brokerage"),
    ("PINE", 700, "Brokerage"),
    ("QUAY", 1300, "Brokerage"),
    ("RUSK", 900, "Brokerage"),
    ("PIKE", 500, "Brokerage"),
    ("TERN", 900, "Brokerage"),
    ("TERN", 500, "Rollover IRA"),
    ("ULMA", 1500, "Rollover IRA"),
)
CURVE = {
    "0.25": "0.0365",
    "0.5": "0.0362",
    "1": "0.0355",
    "2": "0.0350",
    "3": "0.0352",
    "5": "0.0370",
    "7": "0.0389",
    "10": "0.0412",
    "20": "0.0468",
    "30": "0.0474",
}


def sessions() -> list[date]:
    """Every weekday: a made-up calendar."""
    days = (BASE + timedelta(days=n) for n in range((LAST - BASE).days + 1))
    return [day for day in days if day.weekday() < 5]


def closes() -> dict[tuple[str, date], str]:
    """Each close, to the cent: the market's move times a beta, a drift, and noise from a fixed seed."""
    days = sessions()
    draw = random.Random(20251231)
    rate = {}
    for first, last, whole in MOVES:
        inside = [d for d in days if first < d <= last]
        rate |= {d: whole / len(inside) for d in inside}
    market = [rate.get(d, 0.09 / 261) + draw.gauss(0, 0.0125 if rate.get(d, 0) < 0 else 0.0068) for d in days]
    found = {}
    for symbol, (*_, final, beta, drift, noise) in SECURITIES.items():
        own = random.Random(symbol)
        path = [0.0]
        for move in market[1:]:
            path.append(path[-1] + beta * move + drift / 261 + own.gauss(0, noise))
        for day, level in zip(days, path, strict=True):
            if day >= LISTED.get(symbol, BASE):
                found[symbol, day] = f"{final * math.exp(level - path[-1]):.2f}"
    return found


def write_inputs(work: Path, prices: dict[tuple[str, date], str]) -> None:
    def save(name: str, rows: list[list[str]]) -> None:
        with (work / name).open("w", newline="", encoding="utf-8") as out:
            csv.writer(out, lineterminator="\n").writerows(rows)

    rows = [[s, d.isoformat(), p] for (s, d), p in prices.items()]
    save("calendar.csv", [["exchange", "date"], *(["XEXA", d.isoformat()] for d in sessions())])
    save("prices.csv", [["symbol", "date", "price"], *rows])
    held = [r for r in rows if r[1] >= OPEN.isoformat()]
    # The note's price follows the bond fund's, about par.
    note = [[NOTE, r[1], f"{100.2 + (float(r[2]) - 97) / 2:.2f}"] for r in held if r[0] == "ULMA"]
    save("held.csv", [["symbol", "date", "price"], *held, *note])
    save(
        "actions.csv",
        [["symbol", "action_type", "ex_date", "split_numerator", "split_denominator", "cash_amount"]],
    )
    lines = [f"date = {LAST}", 'source = "made up"', 'kind = "par"', "", "[rates]"]
    (work / "curve.toml").write_text(
        "\n".join([*lines, *(f'"{t}" = {r}' for t, r in CURVE.items())]) + "\n", encoding="utf-8"
    )


# ── the factor model ──

MODEL = {
    "name": "made_up_model",
    "version": "1",
    "status": "production",
    "config_hash": "0000",
    "model_family": "barra_xs",
    "model_id": 1,
}
RUN, SESSION = "00000000-0000-0000-0000-000000000001", LAST.isoformat()
FACTORS = (
    ("market", "market"),
    ("ind_banks", "industry"),
    ("ind_energy", "industry"),
    ("ind_health", "industry"),
    ("ind_software", "industry"),
    ("momentum", "style"),
    ("size", "style"),
    ("value", "style"),
)
VOLATILITIES = (0.0105, 0.0060, 0.0085, 0.0050, 0.0070, 0.0030, 0.0025, 0.0020)  # daily
#: symbol: id, industry, its three styles, its own daily volatility. PIKE is not covered.
COVERED = {
    "NORA": (1, "ind_software", (0.9, 1.2, -1.1), 0.0120),
    "PINE": (2, "ind_health", (-0.4, 0.6, 0.2), 0.0075),
    "QUAY": (3, "ind_banks", (0.1, -0.3, 1.4), 0.0095),
    "RUSK": (4, "ind_energy", (-0.8, -0.6, 1.0), 0.0125),
}
STYLES = [code for code, role in FACTORS if role == "style"]


def factor_answers() -> dict:
    """What `duk factor`, `duk th` and `duk tc` print of the model above."""

    def answer(read: str, rows: list[dict], **more) -> dict:
        return {"provenance": {"read": read, "model": MODEL, **more}, "rows": rows}

    codes = [code for code, _ in FACTORS]
    returns = [
        {
            "trade_date": SESSION,
            "factor_code": code,
            "position": n,
            "role": role,
            "factor_return": 0.001,
            "std_error": 0.0003,
            "t_stat": 3.0,
            "run_id": RUN,
        }
        for n, (code, role) in enumerate(FACTORS)
    ]
    exposures = []
    for sid, industry, styles, _ in COVERED.values():
        row = {
            "security_id": sid,
            "date": SESSION,
            "run_id": RUN,
            "in_estu": True,
            "covered": True,
            "industry_code": industry,
            "industry_carried_back": False,
            "market_cap": 5e9,
            "imputed": 0,
        }
        for code, value in zip(STYLES, styles, strict=True):
            row |= {code: value, f"{code}__transformed": value, f"{code}__imputed": False}
        exposures.append(row)
    covariance = [
        {
            "factor": a,
            **{b: VOLATILITIES[i] * VOLATILITIES[j] * (1 if i == j else 0.1) for j, b in enumerate(codes)},
        }
        for i, a in enumerate(codes)
    ]
    specific = [
        {
            "symbol": s,
            "security_id": sid,
            "date": SESSION,
            "run_id": RUN,
            "covered": True,
            "in_estu": True,
            "total_return": 0.0,
            "return_imputed": False,
            "specific_return": 0.0,
            "specific_risk": own,
            "specific_risk_structural": False,
            "regression_weight": 0.25,
        }
        for s, (sid, _, _, own) in COVERED.items()
    ]
    named = {s: 10 + n for n, s in enumerate(SECURITIES)} | {s: row[0] for s, row in COVERED.items()}
    tickers = {
        s: [
            {
                "symbol": s,
                "security_id": sid,
                "valid_from": "1900-01-01",
                "valid_to": None,
                "is_primary": True,
                "primary_symbol": s,
                "company_name": SECURITIES[s][0],
                "asset_type": SECURITIES[s][1],
                "exchange_code": "XEXA",
                "currency": "USD",
                "country": "US",
                "cik": None,
                "isin": None,
                "cusip": None,
                "is_actively_trading": True,
            }
        ]
        for s, sid in named.items()
    }
    return {
        "returns": answer("factor_returns", returns),
        "exposures": answer("factor_exposures", exposures),
        "covariance": answer(
            "factor_covariance",
            covariance,
            as_of=SESSION,
            half_life_sessions=126,
            matrix="covariance",
            run_ids=[RUN],
        ),
        "specific": answer("factor_specific", specific, run_ids=[RUN]),
        "tc": [{"exchange_code": "XEXA", "first_date": "1990-01-02", "last_date": "2028-12-29"}],
        "th": tickers,
    }


DUK = """#!{python}
import json, sys
known = json.load(open({answers!r}, encoding="utf-8"))
args = sys.argv[1:]
asked = next((a for a in args if a in ("th", "tc", "factor")), None)
if asked == "th":
    names = [a[7:] for a in args if a.startswith("ticker:")]
    print(json.dumps([row for name in names for row in known["th"].get(name, [])]))
elif asked == "tc":
    print(json.dumps(known["tc"]))
elif asked == "factor":
    print(json.dumps(known[args[args.index("factor") + 1]]))
else:
    sys.exit(2)
"""


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    work = Path(sys.argv[1]).resolve()
    work.mkdir(parents=True, exist_ok=False)
    prices = closes()
    write_inputs(work, prices)
    (work / "duk.json").write_text(json.dumps(factor_answers(), indent=1), encoding="utf-8")
    shim = work / "duk"
    shim.write_text(DUK.format(python=sys.executable, answers=str(work / "duk.json")), encoding="utf-8")
    shim.chmod(0o755)
    env = dict(os.environ, PORTABLE_SOURCE="file")
    for name, file in (("calendar", "calendar.csv"), ("price", "prices.csv"), ("action", "actions.csv")):
        env[f"PORTABLE_{name.upper()}_FILE"] = str(work / file)

    def run(*argv: str) -> None:
        done = subprocess.run(list(argv), cwd=work, env=env, capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f"{' '.join(argv)}\n{done.stdout}{done.stderr}")

    def build_history() -> None:
        first = BASE.isoformat()
        run(
            "bmk",
            "init",
            "history.bmk",
            "--name",
            "Risk report history",
            "--base-date",
            first,
            "--calendar",
            "XEXA",
            "--description",
            "Made-up closes",
        )

        def bmk(*args: str) -> None:
            run("bmk", "--bmk", "history.bmk", "--yes", *args)

        for symbol, (name, kind, *_) in SECURITIES.items():
            bmk("security", "add", symbol, "--type", kind, "--name", name)
        bmk("--as-of", first, "methodology", "set", "--weighting", "equal", "--rebalance", "never")
        bmk("reconstitute", *SECURITIES, "--effective-date", first)
        bmk("refresh", "--through", LAST.isoformat())

    def build_book() -> None:
        opened = OPEN.isoformat()

        def pt(*args: str) -> None:
            run("pt", "--port", "household.port", "--yes", *args)

        run(
            "pt",
            "init",
            "household.port",
            "--name",
            "Demonstration household",
            "--inception",
            opened,
            "--description",
            "Made up, to test and show the risk report.",
        )
        for name in ("us_equity", "intl_equity", "us_bonds"):
            pt("allocation", "class", "add", name, "--description", name.replace("_", " "))
        for symbol, (name, kind, sector, held, *_) in SECURITIES.items():
            pt(
                "instrument",
                "add",
                symbol,
                "--type",
                kind,
                "--name",
                name,
                *(["--sector", sector] if sector else []),
            )
            pt("allocation", "classify", symbol, held, "--effective-from", opened)
        pt(
            "instrument",
            "add",
            NOTE,
            "--type",
            "bond",
            "--name",
            "Treasury note, made up",
            "--issuer",
            "US Treasury",
            "--coupon",
            "0.04",
            "--maturity",
            "2033-02-15",
            "--day-count",
            "ACT/ACT",
        )
        pt("allocation", "classify", NOTE, "us_bonds", "--effective-from", opened)
        for name, kind, cash in (
            ("Brokerage", "taxable", "500000"),
            ("Rollover IRA", "tax-deferred", "300000"),
        ):
            pt("account", "add", "--name", name, "--type", kind, "--opened", opened)
            pt("cash", "deposit", "-a", name, "--amount", cash, "--date", opened)
        for symbol, count, account in TRADES:
            pt(
                "buy",
                symbol,
                "--qty",
                str(count),
                "--price",
                prices[symbol, OPEN],
                "--date",
                opened,
                "-a",
                account,
            )
        pt(
            "buy",
            NOTE,
            "--qty",
            "60000",
            "--price",
            "99.80",
            "--accrued-interest",
            "913.04",
            "--date",
            opened,
            "-a",
            "Rollover IRA",
        )
        for year in (2023, 2024, 2025):
            for paid in (f"{year}-02-15", f"{year}-08-15"):
                pt(
                    "income",
                    "coupon",
                    NOTE,
                    "--amount",
                    "1200",
                    "--coupon-date",
                    paid,
                    "--pay-date",
                    paid,
                    "-a",
                    "Rollover IRA",
                )
        pt("price", "load", "--file", "held.csv", "--from", opened, "--to", LAST.isoformat())

    with ThreadPoolExecutor() as pool:
        for job in [pool.submit(build_history), pool.submit(build_book)]:
            job.result()
    # The same household, having written two calls on NORA.
    shutil.copyfile(work / "household.port", work / "options.port")
    call, sold = "NORA  260619C00240000", "2025-12-15"

    def pt(*args: str) -> None:
        run("pt", "--port", "options.port", "--yes", *args)

    pt(
        "instrument",
        "add",
        call,
        "--type",
        "option",
        "--underlier",
        "NORA",
        "--right",
        "call",
        "--strike",
        "240",
        "--expiry",
        "2026-06-19",
        "--multiplier",
        "100",
    )
    pt("allocation", "classify", call, "us_equity", "--effective-from", sold)
    pt("short", call, "--qty", "2", "--price", "9.10", "--date", sold, "-a", "Brokerage")
    pt("price", "set", call, "--price", "8.40", "--date", LAST.isoformat())


if __name__ == "__main__":
    main()
