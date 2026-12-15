#!/usr/bin/env python3
"""Regenerate the fixture for `ips_tool.py check`: portable's answers on a household .port.

Needs portable 0.34.0 or later (`pt`, `pert`, `po`, `risky` on PATH), and make_ips_fixture.py
run first, for inputs/ and policy.bmk. Writes, beside this file:

  ips-check.toml  ips-sample.toml, approved and in force from 2025-12-01, so that the book is
      checked against a policy that governs it
  check/          what `ips_tool.py collect` gathers as of 2025-12-31: one JSON answer for each
      read-only command, and manifest.json

The .port is built in check-build/ (ignored by git) from fictional deposits and trades in the
fictional funds: three accounts, the policy put in by derive's apply.sh, each fund classified,
and the policy benchmark assigned. Nothing in it is anyone's portfolio.

  python tests/fixtures/portfolio_management/ips/make_check_fixture.py
"""

from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOL = ROOT / "skills" / "portfolio-management" / "investment-policy" / "scripts" / "ips_tool.py"
AS_OF = "2025-12-31"
INCEPTION = "2021-01-04"
EFFECTIVE = "2025-12-01"
BUILD = HERE / "check-build"
PORT = BUILD / "household.port"
# (account, type, deposit, buys): roughly 60/35/5 at inception, drifting with the funds.
ACCOUNTS = [
    ("Brokerage", "taxable", "400000", [("EQTF", "3200"), ("BILF", "500")]),
    ("IRA", "tax-deferred", "300000", [("BNDF", "5600")]),
    ("Roth IRA", "tax-exempt", "300000", [("EQTF", "2900")]),
]
CLASSES = {"EQTF": "us_equity", "BNDF": "us_bonds", "BILF": "cash"}


def env() -> dict[str, str]:
    return {
        **os.environ,
        "PORTABLE_SOURCE": "file",
        "PORTABLE_PRICE_FILE": str(HERE / "inputs" / "prices.csv"),
        "PORTABLE_ACTION_FILE": str(HERE / "inputs" / "actions.csv"),
        "PORTABLE_CALENDAR_FILE": str(HERE / "inputs" / "calendar.csv"),
        "PORTABLE_PORT": str(PORT),
    }


def run(*cmd: str) -> str:
    done = subprocess.run(cmd, cwd=HERE, env=env(), capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise SystemExit(f"{' '.join(cmd)} failed:\n{done.stdout}\n{done.stderr}")
    return done.stdout


def pt(*args: str, as_of: str = INCEPTION) -> None:
    run("pt", "--port", str(PORT), "--as-of", as_of, "--yes", *args)


def price_on(symbol: str, day: str) -> str:
    with open(HERE / "inputs" / "prices.csv", newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["symbol"] == symbol and row["date"] == day:
                return row["price"]
    raise SystemExit(f"no price for {symbol} on {day}")


def ips_check() -> Path:
    text = (HERE / "ips-sample.toml").read_text(encoding="utf-8")
    text = text.replace(
        'status = "draft"\neffective_from = 2026-01-01',
        f'status = "final"\neffective_from = {EFFECTIVE}\napproved_on = 2025-11-28',
    )
    text = text.replace("prepared_on = 2025-12-31", "prepared_on = 2025-11-28")
    text = text.replace(
        'decided_by = "proposed"\non = 2025-12-31\nnote = "Proposed by the analyst; awaiting the owners"',
        'decided_by = "owner"\non = 2025-11-28',
    )
    text = re.sub(r"\bon = 2025-12-31", "on = 2025-11-28", text)
    text = re.sub(
        r"^# A synthetic IPS for tests\.", "# ips-sample.toml, approved: a synthetic IPS for tests.", text
    )
    out = HERE / "ips-check.toml"
    out.write_text(text, encoding="utf-8")
    run(sys.executable, str(TOOL), "validate", str(out), "--json-out", str(BUILD / "ips.json"))
    return out


def main() -> None:
    if not (HERE / "policy.bmk").exists() or not (HERE / "inputs" / "prices.csv").exists():
        raise SystemExit("run make_ips_fixture.py first: it writes inputs/ and policy.bmk")
    shutil.rmtree(BUILD, ignore_errors=True)
    BUILD.mkdir()
    ips = ips_check()

    run("pt", "init", str(PORT), "--name", "Sample household", "--inception", INCEPTION,
        "--description", "Synthetic: fictional funds and amounts, for tests")  # fmt: skip
    # A large-flow policy before any snapshot, or pert risk has no return policy to read.
    pt("policy", "set", "--effective-from", INCEPTION, "--large-flow-pct", "0.10")
    for symbol in CLASSES:
        pt("instrument", "add", symbol, "--type", "etf", "--name", f"Fictional fund {symbol}")
    for name, kind, deposit, buys in ACCOUNTS:
        pt("account", "add", "--name", name, "--type", kind, "--opened", INCEPTION)
        pt("cash", "deposit", "-a", name, "--amount", deposit, "-d", INCEPTION)
        for symbol, qty in buys:
            pt(
                "buy",
                symbol,
                "-a",
                name,
                "--qty",
                qty,
                "--price",
                price_on(symbol, INCEPTION),
                "-d",
                INCEPTION,
            )

    # The policy, as the owner would put it in: derive's apply.sh, then each fund classified.
    run(sys.executable, str(TOOL), "derive", str(ips), "--out", str(BUILD / "derive"), "--through", AS_OF)
    run("bash", str(BUILD / "derive" / "apply.sh"), "policy", "--yes")
    for symbol, cls in CLASSES.items():
        pt("allocation", "classify", symbol, cls, "--effective-from", INCEPTION, as_of=AS_OF)
    pt("price", "load", "--file", str(HERE / "inputs" / "prices.csv"), as_of=AS_OF)
    pt("value", "--from", INCEPTION, "--to", AS_OF, as_of=AS_OF)
    pt("benchmark", "import", str(HERE / "policy.bmk"), as_of=AS_OF)
    bench = ips.read_text(encoding="utf-8").split("[benchmark]", 1)[1]
    name = re.search(r'^name = "(.*)"$', bench, re.M)
    assert name is not None
    pt("benchmark", "assign", name.group(1), "--effective-from", EFFECTIVE, "--change-type", "prospective",
       "--reason", "IPS 1.0.0: the policy benchmark", as_of=AS_OF)  # fmt: skip

    shutil.rmtree(HERE / "check", ignore_errors=True)
    run(sys.executable, str(TOOL), "collect", ips.name, "--port", str(PORT.relative_to(HERE)),
        "--as-of", AS_OF, "--out", "check", "--history", "policy.bmk", "--riskless-rate", "0.035",
        "--po-scenarios")  # fmt: skip
    print(f"wrote {ips.name} and check/")


if __name__ == "__main__":
    main()
