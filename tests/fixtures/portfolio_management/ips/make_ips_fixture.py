#!/usr/bin/env python3
"""Regenerate the investment-policy fixture's evidence: real po and risky answers on a policy .bmk.

Needs portable 0.34.0 or later (`bmk`, `po`, `risky` on PATH). Writes, beside this file:

  inputs/prices.csv, inputs/actions.csv, inputs/calendar.csv  fictional funds EQTF, BNDF and BILF,
      every weekday from 2020-12-31 to 2025-12-31, priced by a fixed formula (no randomness)
  policy.bmk         the policy benchmark ips-sample.toml describes, built by bmk from those files
  cma.csv            the fixture's capital-market assumptions (placeholders, not a forecast)
  evidence/frontier.json, evidence/vol.json, evidence/var.json   po frontier, risky vol and
      risky var on policy.bmk as of 2025-12-31

then records each evidence file's SHA-256 in ips-sample.toml. The funds and their prices are
fictional: no vendor's price is committed to this public repository.

  python tests/fixtures/portfolio_management/ips/make_ips_fixture.py
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import math
import os
import re
import subprocess
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
AS_OF = "2025-12-31"
BASE = dt.date(2020, 12, 31)
NAME = "Sample household policy benchmark: 60/35/5, total return"
# Each fund's drift a session and the amplitude of its wobble: a deterministic path whose monthly
# returns vary enough for a covariance.
FUNDS = {
    "EQTF": (100, "0.00030", "0.012"),
    "BNDF": (50, "0.00012", "0.003"),
    "BILF": (100, "0.00011", "0.0001"),
}


def sessions() -> list[dt.date]:
    day, out = BASE, []
    while day <= dt.date(2025, 12, 31):
        if day.weekday() < 5:
            out.append(day)
        day += dt.timedelta(days=1)
    return out


def close(symbol: str, i: int) -> Decimal:
    start, drift, amp = FUNDS[symbol]
    phase = {"EQTF": 0.0, "BNDF": 1.7, "BILF": 0.4}[symbol]
    level = start * math.exp(
        float(drift) * i + float(amp) * 6 * math.sin(i / 9.0 + phase) * math.cos(i / 41.0)
    )
    return Decimal(f"{level:.2f}")


def run(*cmd: str, out: Path | None = None) -> None:
    env = {
        **os.environ,
        "PORTABLE_SOURCE": "file",
        "PORTABLE_PRICE_FILE": str(HERE / "inputs" / "prices.csv"),
        "PORTABLE_ACTION_FILE": str(HERE / "inputs" / "actions.csv"),
        "PORTABLE_CALENDAR_FILE": str(HERE / "inputs" / "calendar.csv"),
    }
    done = subprocess.run(cmd, cwd=HERE, env=env, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise SystemExit(f"{' '.join(cmd)} failed:\n{done.stdout}\n{done.stderr}")
    if out is not None:
        out.write_text(done.stdout, encoding="utf-8")


def main() -> None:
    (HERE / "inputs").mkdir(exist_ok=True)
    (HERE / "evidence").mkdir(exist_ok=True)
    days = sessions()
    with open(HERE / "inputs" / "prices.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["symbol", "date", "price", "source"])
        for symbol in FUNDS:
            for i, day in enumerate(days):
                w.writerow([symbol, day.isoformat(), close(symbol, i), "fictional"])
    (HERE / "inputs" / "actions.csv").write_text(
        "symbol,action_type,ex_date,pay_date,cash_amount\n", encoding="utf-8"
    )
    with open(HERE / "inputs" / "calendar.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["exchange", "date"])
        for day in days:
            w.writerow(["XNYS", day.isoformat()])
    (HERE / "cma.csv").write_text(
        "symbol,expected_return\nEQTF,0.085\nBNDF,0.045\nBILF,0.035\n", encoding="utf-8"
    )

    bmk = HERE / "policy.bmk"
    bmk.unlink(missing_ok=True)
    b = ("bmk", "--bmk", str(bmk))
    run(
        "bmk",
        "init",
        str(bmk),
        "--name",
        NAME,
        "--description",
        "Fictional funds at the SAA weights",
        "--base-date",
        BASE.isoformat(),
    )
    for symbol in FUNDS:
        run(
            *b,
            "--as-of",
            BASE.isoformat(),
            "security",
            "add",
            symbol,
            "--type",
            "etf",
            "--name",
            f"Fictional fund {symbol}",
        )
    run(
        *b,
        "methodology",
        "set",
        "--weighting",
        "custom",
        "--rebalance",
        "monthly",
        "--effective-from",
        BASE.isoformat(),
    )
    run(*b, "reconstitute", "EQTF=0.60", "BNDF=0.35", "BILF=0.05", "--effective-date", BASE.isoformat())
    run(*b, "refresh", "--through", AS_OF)
    run(*b, "schedule", "propose")
    run(*b, "schedule", "accept")
    run(*b, "build")

    ev = HERE / "evidence"
    run(
        "po",
        "--bmk",
        str(bmk),
        "--as-of",
        AS_OF,
        "--format",
        "json",
        "frontier",
        "--expected",
        "supplied",
        "--expected-file",
        str(HERE / "cma.csv"),
        "--riskless-return",
        "0.035",
        "--points",
        "5",
        "--scenarios",
        "block_bootstrap",
        "--scenario-count",
        "2000",
        "--seed",
        "7",
        "--block-length",
        "3",
        "--confidence",
        "0.95",
        out=ev / "frontier.json",
    )
    run("risky", "--bmk", str(bmk), "--as-of", AS_OF, "--format", "json", "vol", out=ev / "vol.json")
    run(
        "risky",
        "--bmk",
        str(bmk),
        "--as-of",
        AS_OF,
        "--format",
        "json",
        "var",
        "--confidence",
        "0.95",
        "--confidence",
        "0.99",
        out=ev / "var.json",
    )

    ips = HERE / "ips-sample.toml"
    text = ips.read_text(encoding="utf-8")
    for name in ("frontier", "vol", "var"):
        digest = hashlib.sha256((ev / f"{name}.json").read_bytes()).hexdigest()
        text = re.sub(
            rf'(file = "evidence/{name}\.json", sha256 = ")[0-9a-f]{{64}}(")', rf"\g<1>{digest}\g<2>", text
        )
    digest = hashlib.sha256((HERE / "cma.csv").read_bytes()).hexdigest()
    text = re.sub(
        r'(file = "cma\.csv", source = "[^"]*", as_of = \S+, sha256 = ")[0-9a-f]{64}(")',
        rf"\g<1>{digest}\g<2>",
        text,
    )
    ips.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
