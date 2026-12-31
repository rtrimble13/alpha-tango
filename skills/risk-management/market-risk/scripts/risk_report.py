#!/usr/bin/env python3
"""Collect portable's risk figures for a portfolio and build the portfolio risk report.

Part of the market-risk skill. Four subcommands:

  prepare  read what the portfolio holds as of one date, build or extend a separate price-history
           index for it from fafnir, save the day's Treasury curve, and list what the owner must state
  collect  run pt and every risky command as of that date, saving each JSON answer and risky's charts
  build    check those answers against the pinned schemas and against each other, and write the JSON
           summary (portfolio-risk-report/1.1) and the Markdown report, with each chart by its table
  render   turn the finished report.md into one HTML file, and a PDF (report_kit.py)

Every risk figure is risky's. This script selects, compares and formats, sums risky's shares of risk
by asset class (D1), and compares a figure with an IPS limit (D2). Nothing is ever written to the
.port file. Standard library only.

  python scripts/risk_report.py prepare --port my.port --as-of 2026-11-30 --history history.bmk --out inputs/
  python scripts/risk_report.py collect --port my.port --as-of 2026-11-30 --history history.bmk \\
      --riskless-rate 0.0432 --stock-class us_equity --curve inputs/curve.toml --out run/
  python scripts/risk_report.py build --in run/ --json report.json --markdown report.md
  python scripts/risk_report.py render --in report.md --html report.html --pdf report.pdf
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from report_kit import (  # noqa: E402 - the kit is beside this script, wherever it is run from
    CTX,
    ENVELOPE_MAJOR,
    NULL,
    Checks,
    Figures,
    add_render,
    dec,
    fmt_money,
    fmt_percent,
    fmt_ratio,
    is_the_file_written,
    load_run,
    pin,
    refusal_view,
    register_rows,
    run_command,
    skill_version,
    table,
    version_of,
    version_tuple,
)

REPORT_SCHEMA = "portfolio-risk-report/1.1"
INPUTS_SCHEMA = "portfolio-risk-inputs/1.0"
COMMENTARY_MARKER = "<!-- COMMENTARY: replace this comment with the analyst's commentary (Section R.3). -->"
MIN_PORTABLE = (0, 51, 0)  # the first whose risky draws its charts and takes stand-ins
PINNED = {
    "exposure": ("risky-exposure", 1, 2),
    "vol": ("risky-vol", 1, 1),
    "var": ("risky-var", 1, 2),
    "backtest": ("risky-backtest", 1, 2),
    "drawdown": ("risky-drawdown", 1, 1),
    "tail": ("risky-tail", 1, 1),
    "stress": ("risky-stress", 1, 2),
    "factors": ("risky-factors", 1, 1),
    "factor-risk": ("risky-factor-risk", 1, 1),
    "duration": ("risky-duration", 1, 1),
    "greeks": ("risky-greeks", 1, 1),
}
REQUIRED = ("info", "holdings", "instruments")
QUICK = ("exposure", "vol", "var", "backtest", "stress")
SCENARIOS = ("financial-crisis-2008", "covid-2020", "rate-shock-2022")
SCENARIO_NAME = re.compile(r"""^\s*name\s*=\s*(?:"([^"]+)"|'([^']+)')""", re.M)
STOCKS_DOWN = Decimal("0.20")
CONFIDENCES = ("0.95", "0.99")
BACKTEST_PERIODS = (250, 100)  # a portfolio younger than the first is tested over the second
HISTORY_NAME = "Risk report history"  # an index with any other name is not this skill's to change
HISTORY_FROM = "2007-09-28"  # before the first day of the oldest stored scenario
SELF_VALUED = ("bond", "option")  # revalued by risky from their own terms, never from past prices
TOLERANCE = Decimal("1e-20")
SHOWN_PAIRS = 10
SHOWN_HOLDINGS = 15
FAFNIR_ROUTES = {"api": "HTTP API", "database": "database connection"}
IPS_SCHEMA_MAJOR = "ips/1."
IPS_VOL = "ips-volatility/vol"
HORIZON_FREQUENCY = {"1D": "daily", "1M": "monthly"}
UNIT = {"daily": "session", "monthly": "month"}
TENORS = {
    "month3": "0.25",
    "month6": "0.5",
    "year1": "1",
    "year2": "2",
    "year3": "3",
    "year5": "5",
    "year7": "7",
    "year10": "10",
    "year20": "20",
    "year30": "30",
}


class Stop(Exception):
    """What ends a run, in the words the user should read."""


def _json(proc: subprocess.CompletedProcess) -> dict:
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {}


def _ask(argv: list[str], timeout: int) -> dict:
    """One command's data, or a stop with portable's own words."""
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    doc = _json(proc)
    if proc.returncode or doc.get("data") is None:
        err = doc.get("error") or {}
        said = err.get("message") or proc.stderr.strip()[-400:] or proc.stdout.strip()[-400:]
        remedy = f"\nremedy: {err['remedy']}" if err.get("remedy") else ""
        raise Stop(f"{' '.join(Path(argv[0]).name.split() + argv[1:])}\n{said}{remedy}")
    return doc["data"]


def _check_versions(tools: dict[str, str]) -> dict[str, str]:
    versions = {name: version_of(exe) for name, exe in tools.items()}
    for name, text in versions.items():
        if version_tuple(text) < MIN_PORTABLE:
            raise Stop(f"{name} {text or '?'} is older than portable {'.'.join(map(str, MIN_PORTABLE))}")
    return versions


def _pairs(values: list[str] | None, flag: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for text in values or []:
        name, sep, value = text.rpartition("=")
        if not sep or not name or not value:
            raise Stop(f"{flag} is NAME=VALUE, not {text!r}")
        out[name] = value
    return out


# --------------------------------------------------------------------------- #
# prepare
# --------------------------------------------------------------------------- #


def held_types(holdings: dict, instruments: dict) -> dict[str, str]:
    """Each symbol held and what it is, cash left out."""
    types = {r["symbol"]: r["instrument_type"] for r in instruments["rows"]}
    return {
        r["symbol"]: types.get(r["symbol"], "unknown") for r in holdings["rows"] if r.get("role") != "cash"
    }


def _update_history(args: argparse.Namespace, needed: list[str]) -> tuple[list[str], dict[str, str]]:
    """Every security in *needed* in the history index, its prices read through the report date.

    Gives what was added, and what the source does not know with its reason. The index is a list
    of securities and their prices: its equal weights are never used.
    """
    path = Path(args.history)
    bmk = [args.bmk, "--bmk", str(path), "--yes", "--source", args.source, "--format", "json"]
    if not path.exists():
        _ask(
            [
                args.bmk,
                "--yes",
                "--format",
                "json",
                "init",
                str(path),
                "--name",
                HISTORY_NAME,
                "--description",
                "Closes, splits and dividends read for portfolio risk reports",
                "--base-date",
                args.history_from,
            ],
            args.timeout,
        )
        members: list[str] = []
        base = args.history_from
    else:
        shown = _ask([args.bmk, "--bmk", str(path), "--format", "json", "show"], args.timeout)
        if shown.get("index_name") != HISTORY_NAME:
            raise Stop(
                f"{path} is {shown.get('index_name')!r}, an index of yours: this skill changes only one it "
                f"made, named {HISTORY_NAME!r}. Give another path, or pass yours to collect as it is"
            )
        members = [m["symbol"] for m in shown.get("members") or []]
        base = shown["base_date"]
    listed = {
        r["symbol"]
        for r in _ask([args.bmk, "--bmk", str(path), "--format", "json", "security", "list"], args.timeout)[
            "rows"
        ]
    }
    unknown: dict[str, str] = {}
    for symbol in needed:
        if symbol in listed:
            continue
        try:
            _ask([*bmk, "--as-of", args.as_of, "security", "add", symbol], args.timeout)
        except Stop as exc:
            unknown[symbol] = str(exc).split("\n")[1]
    added = [s for s in needed if s not in members and s not in unknown]
    if added:
        if not members:
            _ask(
                [*bmk, "--as-of", base, "methodology", "set", "--weighting", "equal", "--rebalance", "never"],
                args.timeout,
            )
        again = ["--corrects"] if members else []
        _ask([*bmk, "reconstitute", *members, *added, "--effective-date", base, *again], args.timeout)
    if added or members:
        _ask([*bmk, "--as-of", args.as_of, "refresh"], args.timeout)
    return added, unknown


def _read_curve(args: argparse.Namespace, out: Path) -> dict | None:
    """The Treasury par curve of the report date, or of the last day before it that has one."""
    day = date.fromisoformat(args.as_of)
    for back in range(8):
        on = (day - timedelta(days=back)).isoformat()
        try:
            proc = subprocess.run(
                [args.duk, "yc", "-s", on, "-e", on, "-n", "1", "--json"],
                capture_output=True,
                text=True,
                timeout=args.timeout,
            )
        except OSError:
            return None
        try:
            rows = json.loads(proc.stdout, parse_float=Decimal)
        except json.JSONDecodeError:
            continue
        rates = {
            TENORS[r["tenor"]]: Decimal(r["par_rate"]) / 100
            for r in rows
            if r.get("tenor") in TENORS and r.get("par_rate") is not None
        }
        if not rates:
            continue
        text = [f"date = {on}", 'source = "duk yc, constant-maturity Treasury par yields"', 'kind = "par"']
        text += ["", "[rates]", *(f'"{years}" = {rate}' for years, rate in rates.items())]
        path = out / "curve.toml"
        path.write_text("\n".join(text) + "\n", encoding="utf-8")
        three = rates.get("0.25")
        return {"file": str(path), "date": on, "three_month": None if three is None else str(three)}
    return None


def prepare(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    versions = _check_versions({"pt": args.pt, "bmk": args.bmk, "risky": args.risky})
    pt = [args.pt, "--port", args.port, "--as-of", args.as_of, "--format", "json"]
    info = _ask([*pt, "info"], args.timeout)
    holdings = _ask([*pt, "holdings"], args.timeout)
    instruments = _ask([*pt, "instrument", "list"], args.timeout)
    if holdings.get("unvalued"):
        raise Stop(
            f"holdings with no price on {args.as_of}: {json.dumps(holdings['unvalued'])}. A risk figure "
            "needs every holding valued: price them (`pt price load`), or report as of a date they have"
        )
    types = held_types(holdings, instruments)
    with ThreadPoolExecutor(max_workers=4) as pool:
        asked = {s: pool.submit(_ask, [*pt, "instrument", "show", s], args.timeout) for s in sorted(types)}
        shown = {s: found.result() for s, found in asked.items()}
    options = {s: shown[s].get("underlier") for s, kind in types.items() if kind == "option"}
    stand_ins = _pairs(args.stand_in, "--stand-in")
    bonds = sorted(s for s, kind in types.items() if kind == "bond")
    needed = sorted(
        {s for s, kind in types.items() if kind not in SELF_VALUED}
        | set(stand_ins.values())
        | {u for u in options.values() if u}
    )
    added, unknown = _update_history(args, needed)
    curve = _read_curve(args, out)
    classes = sorted(
        {s["asset_class"] for d in shown.values() for s in (d.get("classification") or {}).get("shares", [])}
    )
    unclassified = sorted(s for s, d in shown.items() if not (d.get("classification") or {}).get("shares"))
    asks = [
        f"--stand-in {s}=FUND: a similar fund whose returns {s}, a bond, takes"
        for s in bonds
        if s not in stand_ins
    ]
    if bonds:
        asks += [
            "--credit NAME, once for each bond or asset class that pays a credit spread; or --credit none, "
            f"when every bond is a government's: {', '.join(bonds)}"
        ]
    asks += [
        f"--stand-in {s}=OTHER: fafnir has no prices for {s} ({why})"
        for s, why in unknown.items()
        if s not in stand_ins
    ]
    asks += [
        f"--dividend-yield {u}=Y: {u}'s annual dividend yield, for the options on it"
        for u in sorted({u for u in options.values() if u})
    ]
    asks += [
        "--riskless-rate R: the annual rate cash earns"
        + (
            f"; the 3-month Treasury yield of {curve['date']} is {curve['three_month']}"
            if curve and curve["three_month"]
            else ""
        )
    ]
    if classes:
        asks += [f"--stock-class NAME, once for each class that is stocks, among: {', '.join(classes)}"]
    inputs = {
        "schema": INPUTS_SCHEMA,
        "portfolio": info.get("portfolio_name"),
        "as_of": args.as_of,
        "versions": versions,
        "history": {"file": args.history, "needed": needed, "added": added, "unknown": unknown},
        "holdings": types,
        "options": options,
        "stale_prices": holdings.get("stale_instruments") or [],
        "asset_classes": classes,
        "not_classified": unclassified,
        "curve": curve,
        "to_state": asks,
    }
    (out / "inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    print(f"{len(types)} holding(s) on {args.as_of}; history in {args.history}: {len(added)} added")
    if unclassified:
        print(f"no asset class recorded for: {', '.join(unclassified)}")
    print("To state for collect:")
    for text in asks:
        print(f"  {text}")
    return 0


# --------------------------------------------------------------------------- #
# collect
# --------------------------------------------------------------------------- #


def read_ips(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Stop(f"cannot read the IPS {path}: {exc}") from exc
    if not str(doc.get("schema", "")).startswith(IPS_SCHEMA_MAJOR) or "risk" not in doc:
        raise Stop(
            f"{path.name} is {doc.get('schema')!r}, not a whole ips/1.x: give the ips.json that "
            "investment-policy's `ips_tool.py validate --json-out` writes"
        )
    return doc


def ips_windows(ips: dict | None) -> dict[tuple[str, int], list[str]]:
    """The VaR runs an IPS's limits need: (frequency, periods) and the confidences of each."""
    runs: dict[tuple[str, int], list[str]] = {}
    for lim in (ips or {}).get("risk", {}).get("limits") or []:
        if lim.get("tool") == "risky" and lim.get("measure") in ("var", "cvar"):
            level = str(Decimal(str(lim["confidence"])))
            held = runs.setdefault((HORIZON_FREQUENCY[lim["horizon"]], int(lim["periods"])), [])
            if level not in held:
                held.append(level)
    return runs


def ips_wants_volatility(ips: dict | None) -> bool:
    limits = (ips or {}).get("risk", {}).get("limits") or []
    return any(lim.get("tool") == "risky" and lim.get("measure") == "volatility" for lim in limits)


def _stocks_down(classes: list[str], fall: Decimal) -> str:
    """The stated scenario, as risky's --scenarios reads one."""
    shown = f"{(fall * 100).normalize():f}"
    lines = [
        "[[scenario]]",
        f'name = "stocks-down-{shown}"',
        f'title = "Stocks down {shown}%, and nothing else moves"',
        'source = "Stated for this report, not observed"',
        'others = "unchanged"',
        "",
        "[scenario.returns]",
        *(f"{json.dumps(c)} = -{fall}" for c in classes),
    ]
    return "\n".join(lines) + "\n"


class Runner:
    """Runs portable's commands into the collect folder, and keeps the register of them."""

    def __init__(self, out: Path, timeout: int) -> None:
        self.out, self.timeout = out, timeout
        self.commands: list[dict] = []

    def one(self, cid: str, argv: list[str]) -> dict:
        meta = run_command(argv, self.out / f"{cid.replace('/', '__')}.json", self.timeout)
        meta["id"] = cid
        return meta

    def all(self, steps: list[tuple[str, list[str]]]) -> list[dict]:
        """Steps that need nothing from each other, a few at a time, registered in their order."""
        with ThreadPoolExecutor(max_workers=4) as pool:
            done = list(pool.map(lambda step: self.one(*step), steps))
        self.commands += done
        return done

    def answer(self, cid: str) -> dict:
        try:
            return json.loads((self.out / f"{cid.replace('/', '__')}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def error(self, cid: str) -> dict:
        return self.answer(cid).get("error") or {}


def collect(args: argparse.Namespace) -> int:
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise Stop(f"{out} is not empty: give each run a new folder")
    out.mkdir(parents=True, exist_ok=True)
    versions = _check_versions({"pt": args.pt, "risky": args.risky})
    ips = read_ips(Path(args.ips)) if args.ips else None
    stated_deltas = _pairs(args.delta, "--delta")
    run = Runner(out, args.timeout)
    common = ["--port", args.port, "--as-of", args.as_of, "--format", "json"]
    pt, risky = [args.pt, *common], [args.risky, *common]
    # ── what is held ──
    basics = [
        ("info", [*pt, "info"]),
        ("holdings", [*pt, "holdings"]),
        ("instruments", [*pt, "instrument", "list"]),
    ]
    for meta in run.all(basics):
        if meta["exit_code"] != 0:
            err = run.error(meta["id"])
            raise Stop(f"pt {meta['id']} was refused: {err.get('message')}\nremedy: {err.get('remedy')}")
    holdings = run.answer("holdings")["data"]
    if holdings.get("unvalued"):
        raise Stop(f"holdings with no price on {args.as_of}: {json.dumps(holdings['unvalued'])}")
    types = held_types(holdings, run.answer("instruments")["data"])
    run.all([(f"instrument/{n}", [*pt, "instrument", "show", s]) for n, s in enumerate(sorted(types), 1)])
    # ── how each command is asked ──
    history = ["--history", args.history]
    stand = [x for s in args.stand_in or [] for x in ("--stand-in", s)]
    # A bond is revalued from its own terms under stress, so there it takes nobody's returns.
    replayed_as = {
        s: o for s, o in _pairs(args.stand_in, "--stand-in").items() if types.get(s) not in SELF_VALUED
    }
    replayed_as |= _pairs(args.stress_stand_in, "--stress-stand-in")
    replayed = [x for s, o in replayed_as.items() for x in ("--stand-in", f"{s}={o}")]
    cash = ["--riskless-rate", args.riskless_rate]
    yields = [x for y in args.dividend_yield or [] for x in ("--dividend-yield", y)]
    vols = [x for v in args.implied_vol or [] for x in ("--implied-vol", v)]
    levels = [x for c in args.confidence or CONFIDENCES for x in ("--confidence", c)]
    wanted = set(PINNED) if not args.quick else set(QUICK)

    def draw(name: str) -> list[str]:
        return ["--charts-dir", str(out / "charts" / name)]

    # ── options first: their deltas are what exposure and the factor commands read them at ──
    deltas = dict(stated_deltas)
    source = {s: "stated" for s in deltas}
    if "option" in types.values():
        argv = [*risky, "greeks", *cash, *yields, *vols, "--surface", *draw("greeks")]
        run.all([("greeks", argv)])
        for under in (run.answer("greeks").get("data") or {}).get("underliers") or []:
            for h in under["holdings"]:
                if h.get("option") and h["symbol"] not in deltas:
                    deltas[h["symbol"]] = h["option"]["per_share"]["delta"]
                    source[h["symbol"]] = "risky greeks"
    delta = [x for s, v in deltas.items() for x in ("--delta", f"{s}={v}")]
    funds = ["--look-through", args.look_through] if args.look_through else []
    model = ["--model", args.model] if args.model else []
    # ── the scenarios ──
    names = list(args.scenario) if args.scenario else list(SCENARIOS)
    files = []
    own: list[str] = []
    if args.stock_class:
        fall = Decimal(args.stocks_down)
        path = out / "stated-scenario.toml"
        path.write_text(_stocks_down(args.stock_class, fall), encoding="utf-8")
        own.append(str(path))
        names.append(f"stocks-down-{(fall * 100).normalize():f}")
    if args.scenarios:
        own.append(args.scenarios)
        text = Path(args.scenarios).read_text(encoding="utf-8")
        named = [a or b for a, b in SCENARIO_NAME.findall(text)]
        if not named:
            raise Stop(f"{args.scenarios} names no scenario: each [[scenario]] needs a name")
        names += [n for n in named if n not in names]  # risky runs only the ones it is asked for
    if len(own) > 1:  # risky reads one file of the owner's
        path = out / "scenarios.toml"
        path.write_text("\n".join(Path(p).read_text(encoding="utf-8") for p in own), encoding="utf-8")
        own = [str(path)]
    files = [x for p in own for x in ("--scenarios", p)]
    credit = [x for c in args.credit or [] for x in ("--credit", c)]

    def stress(chosen: list[str], drawn: bool) -> list[str]:
        picked = [x for n in chosen for x in ("--scenario", n)]
        argv = [*risky, "stress", *history, *files, *picked, *replayed, *cash, *yields, *vols, *credit]
        return [*argv, *(draw("stress") if drawn else [])]

    window = ["--window", str(args.var_window)] if args.var_window else []

    def backtest(periods: int) -> list[str]:
        asked = [*history, *cash, *stand, *window, "--periods", str(periods), "--confidence", "0.95"]
        return [*risky, "backtest", *asked, *draw("backtest")]

    # The report shows what the holdings did, so each volatility and correlation is the sample's own.
    # risky's default estimate is shrunk: it draws the volatilities together, and doubles a bond fund's.
    sampled = ["--covariance", "sample"]

    def vol(*how: str) -> list[str]:
        return [*risky, "vol", *history, *how, *stand, *draw("vol")]

    steps: list[tuple[str, list[str]]] = [
        ("exposure", [*risky, "exposure", *delta, *funds, *draw("exposure")]),
        ("vol", vol(*sampled)),
        ("var", [*risky, "var", *history, *cash, *stand, *window, *levels, *draw("var")]),
        ("backtest", backtest(BACKTEST_PERIODS[0])),
        ("stress", stress(names, True)),
        ("drawdown", [*risky, "drawdown", *history, *cash, *stand, *draw("drawdown")]),
        ("tail", [*risky, "tail", *history, *stand, *window, *draw("tail")]),
    ]
    if not args.no_factors:
        fafnir = [*risky, "--source", "fafnir"]
        steps += [
            ("factors", [*fafnir, "factors", *delta, *funds, *model, *draw("factors")]),
            ("factor-risk", [*fafnir, "factor-risk", *delta, *funds, *model, *draw("factor-risk")]),
        ]
    if "bond" in types.values():
        curve = ["--curve", args.curve, *draw("duration")] if args.curve else []
        steps.append(("duration", [*risky, "duration", *curve]))
    steps = [s for s in steps if s[0] in wanted]
    default_window = args.var_window or 500
    for (frequency, periods), confidences in ips_windows(ips).items():
        covered = {Decimal(c) for c in args.confidence or CONFIDENCES}
        if (frequency, periods) == ("daily", default_window) and {Decimal(c) for c in confidences} <= covered:
            continue
        asked = ["--frequency", frequency, "--window", str(periods)]
        asked += [x for c in confidences for x in ("--confidence", c)]
        steps.append((f"ips-{frequency}-{periods}/var", [*risky, "var", *history, *cash, *stand, *asked]))
    if ips_wants_volatility(ips):
        # An IPS states its limit on risky's default estimate, which investment-policy measured it by.
        steps.append((IPS_VOL, [*risky, "vol", *history, *stand]))
    run.all(steps)
    # ── a second try, where the first refusal names a narrower question risky will answer ──
    first: dict[str, dict] = {}
    still: dict[str, dict] = {}

    def again(cid: str, argv: list[str]) -> bool:
        """Ask *cid* another way. The first answer keeps its place in the register as `cid/first`."""
        at = next(i for i, m in enumerate(run.commands) if m["id"] == cid)
        meta = run.one(f"{cid}-again", argv)
        run.commands = [m for m in run.commands if m["id"] != f"{cid}-again"]
        if meta["exit_code"] != 0:
            run.commands.append(meta)
            still[cid] = refusal_view(run.error(f"{cid}-again")) or {}
            return False
        first[cid] = refusal_view(run.error(cid)) or {}
        still.pop(cid, None)
        kept, name = run.commands[at], cid.replace("/", "__")
        (out / f"{name}.json").rename(out / f"{name}-first.json")
        (out / f"{name}-again.json").rename(out / f"{name}.json")
        kept.update(id=f"{cid}-first", file=f"{name}-first.json")
        meta.update(id=cid, file=f"{name}.json")
        run.commands.append(meta)
        return True

    how: dict[str, str] = {}
    common_months = ["--ragged", "common"]
    if (run.error("vol").get("context") or {}).get("short"):
        if again("vol", vol(*sampled, *common_months)):
            how["vol"] = "over the months every holding shares"
        elif _too_few(run.error("vol-again")) and again("vol", vol(*common_months)):
            how["vol"] = "over the months every holding shares, on risky's default estimate"
        if ips_wants_volatility(ips) and run.error(IPS_VOL):
            again(IPS_VOL, [*risky, "vol", *history, *common_months, *stand])
    elif _too_few(run.error("vol")) and again("vol", vol()):
        how["vol"] = "on risky's default estimate"
    refused = run.error("backtest")
    if refused and not _unsupported(refused) and again("backtest", backtest(BACKTEST_PERIODS[1])):
        how["backtest"] = f"over {BACKTEST_PERIODS[1]} sessions"
    refused_scenarios: dict[str, dict] = {}
    if run.error("stress") and len(names) > 1:
        # One scenario that cannot be run refuses them all. Each is asked alone, and those that
        # answer are run together, so that one chart holds them.
        run.all([(f"alone-{n}/stress", stress([n], False)) for n in names])
        for n in names:
            ref = refusal_view(run.error(f"alone-{n}/stress"))
            if ref:
                refused_scenarios[n] = ref
        good = [n for n in names if n not in refused_scenarios]
        if good:
            again("stress", stress(good, True))
            first.pop("stress", None)  # said scenario by scenario instead
    digest = (
        hashlib.sha256(Path(args.history).read_bytes()).hexdigest() if Path(args.history).is_file() else None
    )
    manifest = {
        "collector": "risk_report.py collect",
        "skill": "market-risk",
        "skill_version": skill_version(),
        "collected_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "port": args.port,
        "as_of": args.as_of,
        "quick": bool(args.quick),
        "versions": versions,
        "history": {"file": args.history, "sha256": digest},
        "stated": {
            "riskless_rate": args.riskless_rate,
            "riskless_source": args.riskless_source,
            "stand_ins": _pairs(args.stand_in, "--stand-in"),
            "stress_stand_ins": _pairs(args.stress_stand_in, "--stress-stand-in"),
            "dividend_yields": _pairs(args.dividend_yield, "--dividend-yield"),
            "implied_volatilities": _pairs(args.implied_vol, "--implied-vol"),
            "deltas": {s: {"delta": v, "source": source[s]} for s, v in deltas.items()},
            "stock_classes": args.stock_class or [],
            "credit": args.credit or [],
            "look_through": Path(args.look_through).name if args.look_through else None,
        },
        "asked_again": {c: {**ref, "how": how.get(c)} for c, ref in first.items() if c in PINNED},
        "refused_again": still,
        "scenarios_asked": names,
        "scenarios_refused": refused_scenarios,
        "commands": run.commands,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    failed = [c for c in run.commands if c["exit_code"] != 0]
    print(
        f"{len(run.commands)} commands run, {len(failed)} returned non-zero; manifest at "
        f"{out / 'manifest.json'}"
    )
    for c in failed:
        err = run.error(c["id"])
        print(f"  exit {c['exit_code']}: {c['id']}: {err.get('code')}: {err.get('message')}")
        if err.get("remedy") and c["id"] in PINNED:
            print(f"    remedy: {err['remedy']}")
    return 0


def _too_few(err: dict) -> bool:
    """Fewer months than holdings: a sample covariance of them would not be one."""
    context = err.get("context") or {}
    return "assets" in context and "observations" in context


def _unsupported(err: dict) -> bool:
    return err.get("code") == "PT-E-RISKY-UNSUPPORTED-INSTRUMENT"


# --------------------------------------------------------------------------- #
# build: checks and charts
# --------------------------------------------------------------------------- #


def total_of(values: Any) -> Decimal:
    with localcontext(CTX):
        return sum((dec(v) or Decimal(0) for v in values), Decimal(0))


def far(a: Any, b: Any, tolerance: Decimal = TOLERANCE) -> bool:
    x, y = dec(a), dec(b)
    if x is None or y is None:
        return x is not y
    with localcontext(CTX):
        return abs(x - y) > tolerance


def _rows_differ(
    kind: str, drawn: list[dict], shown: list[dict], key: tuple[str, ...], fields: tuple
) -> list:
    """Where a drawn row is not the answer's row of the same name, figure for figure."""
    held = {tuple(str(r.get(k)) for k in key): r for r in shown}
    wrong = []
    for row in drawn:
        name = tuple(str(row.get(k)) for k in key)
        other = held.get(name)
        if other is None:
            wrong.append(f"{kind}: {' '.join(name)} is not in the table")
            continue
        for f in fields:
            if dec(row[f]) != dec(other[f]):
                wrong.append(f"{kind} {' '.join(name)} {f}: {row[f]} against {other[f]}")
    if shown and not drawn:
        wrong.append(f"{kind}: nothing is drawn")
    return wrong


def chart_disagreements(kind: str, data: dict, d: dict) -> list[str]:
    """Where a value a chart plots is not the one its command answered, and its table shows."""
    if kind == "risk-share":
        return _rows_differ(kind, data["rows"], d["assets"], ("asset",), ("weight", "share"))
    if kind == "correlation":
        at = {a: i for i, a in enumerate(d["correlation"]["assets"])}
        full = d["correlation"]["matrix"]
        return [
            f"correlation {a} {b}"
            for i, a in enumerate(data["assets"])
            for j, b in enumerate(data["assets"])
            if a not in at or b not in at or dec(data["matrix"][i][j]) != dec(full[at[a]][at[b]])
        ]
    if kind == "losses":
        wrong = _rows_differ(kind, data["lines"], d["measures"], ("confidence",), ("var", "cvar"))
        counted = sum(b["count"] for b in data["bins"])
        if counted != d["sample"]["observations"]:
            wrong.append(f"losses: {counted} returns drawn of {d['sample']['observations']}")
        return wrong
    if kind.startswith("backtest-"):
        line = next((r for r in d["results"] if dec(r["confidence"]) == dec(data["confidence"])), None)
        if line is None:
            return [f"{kind}: no such confidence in the table"]
        beyond = {p["period"] for p in data["points"] if dec(p["loss"]) > dec(p["var"])}
        named = {e["period"] for e in line["exceptions"]}
        wrong = [f"{kind}: {day}" for day in sorted(beyond ^ named)]
        if len(data["points"]) != line["periods"]:
            wrong.append(f"{kind}: {len(data['points'])} periods drawn of {line['periods']}")
        return wrong
    if kind in ("asset-class", "sector", "industry", "country"):
        by = next(b for b in d["breakdowns"] if b["by"] == kind.replace("-", "_"))
        return _rows_differ(kind, data["rows"], by["buckets"], ("kind", "name"), ("net_weight",))
    if kind == "holdings":
        return _rows_differ(kind, data["rows"], d["holdings"], ("symbol",), ("net_weight",))
    if kind == "underwater":
        points = data["points"]
        deepest = min(dec(p["depth"]) for p in points)
        pairs = ((deepest, d["maximum_drawdown"]["depth"]), (points[-1]["depth"], d["current"]["depth"]))
        return [f"underwater: {a} against {b}" for a, b in pairs if dec(a) != dec(b)]
    if kind == "tail":
        return _rows_differ(kind, data["rows"], d["rows"], ("first", "second"), ("normal", "dependence"))
    if kind == "scenarios":
        shown = [{**s, "scenario": s["name"]} for s in d["scenarios"]]
        return _rows_differ(kind, data["rows"], shown, ("scenario",), ("change_weight",))
    if kind == "stress-holdings":
        by_name = {s["name"]: {h["symbol"]: h for h in s["holdings"]} for s in d["scenarios"]}
        wrong = [
            f"stress-holdings {row['symbol']} {name}: {value}"
            for row in data["rows"]
            for name, value in zip(data["scenarios"], row["contributions"], strict=True)
            if dec(value) != dec(by_name[name].get(row["symbol"], {}).get("contribution"))
        ]
        whole = [s["change_weight"] for s in d["scenarios"]]
        return wrong + (
            ["stress-holdings: the book"] if [*map(dec, data["book"])] != [*map(dec, whole)] else []
        )
    if kind == "styles":
        return _rows_differ(kind, data["rows"], d["factors"], ("code",), ("covered_exposure",))
    if kind == "factor-risk":
        return _rows_differ(kind, data["rows"], d["risk"]["components"], ("kind",), ("share",))
    if kind == "key-rates":
        return _rows_differ(kind, data["rows"], d["key_rates"], ("tenor",), ("dv01",))
    if kind == "curve-scenarios":
        return _rows_differ(kind, data["rows"], d["scenarios"], ("name",), ("change", "share_of_bonds"))
    if kind.startswith("surface-"):
        surface = next((s for s in d["surfaces"] if s["underlier"] == data["underlier"]), None)
        same = surface and all(data[k] == surface[k] for k in ("changes", "spot_moves", "volatility_moves"))
        return [] if same else [f"{kind}: {data['underlier']}"]
    return [f"{kind}: this skill does not know the chart"]


def charts_of(name: str, doc: dict | None, run: Path, checks: Checks) -> dict:
    """risky's charts of one answer: each embedded only when its file is the one risky wrote and every
    value it plots is the answer's. Anything else is left out, and T-23 says so."""
    out: dict[str, dict] = {}
    data = (doc or {}).get("data") or {}
    wrong: list[str] = []
    for chart in data.get("charts") or []:
        kind, rel = chart["kind"], f"charts/{name}/{chart['kind']}.svg"
        item = {
            "title": chart["title"],
            "path": None,
            "sha256": chart.get("sha256"),
            "refusal": refusal_view(chart.get("refusal")),
        }
        if chart.get("refusal") is None:
            if not is_the_file_written(run, rel, chart.get("sha256")):
                checks.add(f"chart {name}/{kind}", "warn", "the file is missing or changed since collect")
            else:
                found = chart_disagreements(kind, chart.get("data") or {}, data)
                wrong += found
                item["path"] = None if found else rel
        out[kind] = item
    if out:
        drawn = sum(1 for i in out.values() if i["path"])
        checks.add(
            f"charts agree with risky {name}",
            "fail" if wrong else "ok",
            "; ".join(wrong[:5]) or f"{drawn} chart(s) embedded",
        )
    return out


def _check_contracts(manifest: dict, docs: dict, checks: Checks) -> None:
    """The schema of every risky answer. `load_run` has checked the dates and the versions."""
    for meta in manifest["commands"]:
        doc = docs.get(meta["id"])
        command = meta["id"].split("/")[-1].removesuffix("-first").removesuffix("-again")
        if not doc or doc.get("data") is None or command not in PINNED:
            continue
        if str(doc.get("schema_version", "")).split(".")[0] != str(ENVELOPE_MAJOR):
            checks.add(f"envelope {meta['id']}", "fail", f"schema_version {doc.get('schema_version')}")
        pin(command, doc.get("$schema"), checks, meta["id"], PINNED)


def fafnir_routes(docs: dict[str, dict]) -> dict[str, list[str]]:
    """How each command read fafnir, as portable states it: route to command ids.

    portable says so from 0.52.0, and null where a command read nothing from fafnir. Empty before
    that, or when nothing in the folder read it: the report then makes no claim.
    """
    routes: dict[str, list[str]] = {}
    for name in sorted(docs):
        route = (docs[name] or {}).get("fafnir_route")
        if route:
            routes.setdefault(route, []).append(name)
    return dict(sorted(routes.items()))


def _check_routes(routes: dict[str, list[str]], checks: Checks) -> None:
    if routes:
        told = (f"{FAFNIR_ROUTES.get(r, r)}: {', '.join(names)}" for r, names in routes.items())
        checks.add("fafnir was read one way", "warn" if len(routes) > 1 else "ok", "; ".join(told))


def _check_book(data: dict[str, dict], holdings: dict, checks: Checks) -> None:
    """Every answer is about the one book `pt holdings` values."""
    whole = holdings["total_market_value"]
    wrong = []
    for name in (
        "exposure",
        "vol",
        "var",
        "drawdown",
        "tail",
        "stress",
        "factors",
        "factor-risk",
        "duration",
        "greeks",
    ):
        book = (data.get(name) or {}).get("book") or {}
        found = book.get("total_market_value") or book.get("net_market_value")
        if found is not None and dec(found) != dec(whole):
            wrong.append(f"{name}: {found}")
    hashes = {n: data[n]["hashes"]["book"] for n in ("vol", "var", "drawdown", "tail") if data.get(n)}
    if len(set(hashes.values())) > 1:
        wrong.append(f"book hashes differ: {', '.join(hashes)}")
    checks.add(
        "every answer is about one portfolio, at pt's value",
        "fail" if wrong else "ok",
        "; ".join(wrong) or f"{fmt_money(whole)}",
    )


def _check_sums(data: dict[str, dict], checks: Checks) -> None:
    vol, stress, exposure = data.get("vol"), data.get("stress"), data.get("exposure")
    if vol:
        off = far(total_of(a["contribution"] for a in vol["assets"]), vol["volatility"]["annualized"])
        off = off or far(total_of(a["share"] for a in vol["assets"]), 1)
        checks.add("the contributions sum to the volatility", "fail" if off else "ok")
    if exposure:
        off = [
            b["by"] for b in exposure["breakdowns"] if far(total_of(x["net_weight"] for x in b["buckets"]), 1)
        ]
        checks.add("each exposure table sums to the portfolio", "fail" if off else "ok", ", ".join(off))
    if stress:
        off = [
            s["name"]
            for s in stress["scenarios"]
            if far(total_of(h["contribution"] for h in s["holdings"]), s["change_weight"])
            or total_of(h["change"] for h in s["holdings"]) != dec(s["change"])
        ]
        checks.add("each scenario's holdings sum to its change", "fail" if off else "ok", ", ".join(off))
    if data.get("var"):
        measures = sorted(data["var"]["measures"], key=lambda m: dec(m["confidence"]))
        off = any(dec(m["cvar"]) < dec(m["var"]) for m in measures) or any(
            dec(a["var"]) > dec(b["var"]) for a, b in zip(measures, measures[1:], strict=False)
        )
        checks.add("value at risk rises with confidence, and shortfall is past it", "fail" if off else "ok")


def _check_inputs(manifest: dict, data: dict, holdings: dict, types: dict, checks: Checks) -> None:
    as_of = manifest["as_of"]
    old = sorted(
        {
            f"{r['symbol']} {r['price_date']}"
            for r in holdings["rows"]
            if r.get("price_date") and r["price_date"] != as_of
        }
    )
    checks.add("every price is the report date's", "warn" if old else "ok", ", ".join(old))
    asked = manifest["stated"]["stand_ins"]
    wrong = []
    for name in ("vol", "var", "backtest", "drawdown", "tail"):
        if data.get(name) is not None:
            used = {s["symbol"]: s["stand_in"] for s in data[name].get("stand_ins") or []}
            wrong += [f"{name}: {s}" for s in used if asked.get(s) != used[s]]
    replays = {
        h["symbol"]: h["stand_in"]
        for s in (data.get("stress") or {}).get("scenarios") or []
        for h in s["holdings"]
        if h["stand_in"]
    }
    either = asked | manifest["stated"]["stress_stand_ins"]
    wrong += [f"stress: {s}" for s, o in replays.items() if either.get(s) != o]
    checks.add(
        "every stand-in is one the owner named",
        "fail" if wrong else "ok",
        "; ".join(wrong) or ", ".join(f"{s} takes {o}'s returns" for s, o in either.items()) or "none used",
    )
    for s in (data.get("stress") or {}).get("scenarios") or []:
        moved = any(dec(r["change"]) for r in (s["shocks"].get("rates") or []))
        still = [
            h["symbol"]
            for h in s["holdings"]
            if types.get(h["symbol"]) not in (*SELF_VALUED, "equity", None) and h["how"] == "unchanged"
        ]
        if moved and still:
            checks.add(
                f"funds under {s['name']}",
                "warn",
                f"rates move and {', '.join(still)} do not: a bond fund among them would lose. State "
                "its return",
            )
    session = ((data.get("factors") or {}).get("model") or {}).get("session")
    if session and session != as_of:
        checks.add("the factor model is of the report date", "warn", f"it is of {session}")
    curve = ((data.get("duration") or {}).get("curve") or {}).get("date")
    if curve and curve != as_of:
        checks.add("the yield curve is of the report date", "warn", f"it is of {curve}")


# --------------------------------------------------------------------------- #
# build: the summary
# --------------------------------------------------------------------------- #

ITEMS = {
    "exposure": "Exposure and concentration",
    "vol": "Volatility",
    "var": "Value at risk and expected shortfall",
    "backtest": "Value-at-risk backtest",
    "drawdown": "Drawdown of today's weights",
    "tail": "Holdings that fall together",
    "stress": "Stress tests",
    "factors": "Factor exposure",
    "factor-risk": "Factor and company risk",
    "duration": "Bond risk",
    "greeks": "Option risk",
}


def risk_by_class(vol: dict, classes: dict[str, list[dict]]) -> tuple[list[dict], list[str]]:
    """D1: risky's weights and shares of risk, summed over each asset class the owner declared.

    A holding split between classes is split here by the same weights.
    """
    sums: dict[str, dict[str, Decimal]] = {}
    without = []
    with localcontext(CTX):
        for a in vol["assets"]:
            shares = [{"asset_class": "cash", "weight": "1"}] if a["riskless"] else classes.get(a["asset"])
            if not shares:
                without.append(a["asset"])
                shares = [{"asset_class": "Not recorded", "weight": "1"}]
            for s in shares:
                into = sums.setdefault(s["asset_class"], {"weight": Decimal(0), "share": Decimal(0)})
                for key in ("weight", "share"):
                    into[key] += (dec(a[key]) or Decimal(0)) * dec(s["weight"])
    rows = [{"asset_class": c, "weight": str(v["weight"]), "share": str(v["share"])} for c, v in sums.items()]
    return sorted(rows, key=lambda r: (-dec(r["share"]), r["asset_class"])), without


def without_how(ref: dict) -> dict:
    return {k: v for k, v in ref.items() if k != "how"}


def ips_view(ips: dict, path: Path, data: dict, docs: dict) -> dict:
    """D2: each IPS limit that risky measures, against risky's figure in the limit's own terms."""
    d = ips.get("document") or {}
    vars_ = [data["var"]] if data.get("var") else []
    vars_ += [doc["data"] for cid, doc in docs.items() if cid.endswith("/var") and doc.get("data")]
    rows = []
    for lim in ips["risk"].get("limits") or []:
        bound = lim.get("value") if lim.get("value") is not None else lim.get("amount")
        row = {
            "measure": lim["measure"],
            "terms": None,
            "bound": bound,
            "in_dollars": lim.get("value") is None,
            "value": None,
            "result": "Not measured",
            "reason": None,
            "action": lim.get("action"),
        }
        if lim["tool"] != "risky":
            row["terms"] = lim["view"].replace("_", " ")
            row["result"] = "Not measured here"
            row["reason"] = (
                "on the record: the performance report"
                if lim["tool"] == "pert"
                else "by po: investment-policy's check"
            )
        elif lim["measure"] == "volatility":
            row["terms"] = "ex ante, annualized, risky's default estimate"
            found = (docs.get(IPS_VOL) or {}).get("data") or {}
            row["value"] = (found.get("volatility") or {}).get("annualized")
            row["reason"] = None if row["value"] else "risky gave no figure in these terms (T-22)"
        else:
            frequency, periods = HORIZON_FREQUENCY[lim["horizon"]], int(lim["periods"])
            level = f"{(dec(lim['confidence']) * 100).normalize():f}%"
            row["terms"] = f"one {UNIT[frequency]}, {level}, {periods} {UNIT[frequency]}s"
            found = next(
                (
                    m
                    for v in vars_
                    if v["frequency"] == frequency and v["sample"]["observations"] == periods
                    for m in v["measures"]
                    if dec(m["confidence"]) == dec(lim["confidence"])
                ),
                None,
            )
            key = lim["measure"] + ("_amount" if row["in_dollars"] else "")
            row["value"] = (found or {}).get(key)
            row["reason"] = None if found else "risky gave no figure in these terms (T-22)"
        if row["value"] is not None:
            row["result"] = "Within" if dec(row["value"]) <= dec(bound) else "Breaches"
        rows.append(row)
    return {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "version": d.get("version"),
        "status": d.get("status"),
        "effective_from": d.get("effective_from"),
        "limits": rows,
    }


def build_summary(manifest: dict, docs: dict, checks: Checks, ips_path: Path | None) -> dict:
    run = Path(manifest["_run"])
    info = docs["info"]["data"]
    holdings = docs["holdings"]["data"]
    types = held_types(holdings, docs["instruments"]["data"])
    data = {name: (docs.get(name) or {}).get("data") for name in PINNED}
    _check_book(data, holdings, checks)
    routes = fafnir_routes(docs)
    _check_routes(routes, checks)
    _check_sums(data, checks)
    _check_inputs(manifest, data, holdings, types, checks)
    charts = {name: charts_of(name, docs.get(name), run, checks) for name in PINNED if data[name]}
    classes = {
        doc["data"]["symbol"]: (doc["data"].get("classification") or {}).get("shares") or []
        for cid, doc in docs.items()
        if cid.startswith("instrument/") and doc.get("data")
    }
    by_class, without = risk_by_class(data["vol"], classes) if data["vol"] else ([], [])
    if without:
        checks.add("every holding has an asset class", "warn", f"Not recorded: {', '.join(without)}")
    # Where a narrower question was refused too, its reason is the one to act on.
    refusals = [
        {
            "item": ITEMS[name],
            "command": name,
            "asked_again": None,
            **(manifest["refused_again"].get(name) or ref),
        }
        for name in PINNED
        if (ref := refusal_view((docs.get(name) or {}).get("error")))
    ]
    refusals += [
        {"item": f"Scenario {name}", "command": "stress", "asked_again": None, **ref}
        for name, ref in manifest["scenarios_refused"].items()
        if data["stress"]
    ]
    refusals += [
        {"item": ITEMS[name], "command": name, "asked_again": ref.get("how"), **without_how(ref)}
        for name, ref in manifest["asked_again"].items()
    ]
    refusals += [
        {
            "item": f"{ITEMS[cid.split('/')[1]]} for an IPS limit ({cid.split('/')[0]})",
            "command": cid.split("/")[1],
            "asked_again": None,
            **refusal_view(doc["error"]),
        }
        for cid, doc in docs.items()
        if cid.startswith("ips-") and doc.get("error") and not cid.endswith(("-first", "-again"))
    ]
    ips = None
    if ips_path:
        ips = ips_view(read_ips(ips_path), ips_path, data, docs)
        if ips["status"] != "final":
            checks.add("IPS approved", "warn", f"IPS {ips['version']} is {ips['status']}")
        breached = [r["measure"] for r in ips["limits"] if r["result"] == "Breaches"]
        checks.add("inside the IPS's risk limits", "warn" if breached else "ok", ", ".join(breached))
    notes: dict[str, list[str]] = {}
    seen: set[str] = set()
    for name in PINNED:
        for text in (data[name] or {}).get("footnotes") or []:
            if text not in seen:
                seen.add(text)
                notes.setdefault(name, []).append(text)
    keep = {
        name: {k: v for k, v in (d or {}).items() if k not in DROPPED} or None for name, d in data.items()
    }
    return {
        "schema": REPORT_SCHEMA,
        "generator": {"skill": "market-risk", "version": skill_version(), "script": "risk_report.py"},
        "portfolio": {
            "name": info.get("portfolio_name") or manifest["port"],
            "description": info.get("description"),
            "base_currency": info.get("base_currency"),
            "net_market_value": holdings["total_market_value"],
            "holdings": len(types),
        },
        "as_of": manifest["as_of"],
        "quick": manifest["quick"],
        "sampled": any(c["id"] == "vol" and "sample" in c["argv"] for c in manifest["commands"]),
        "portable_version": docs["info"].get("portable_version"),
        "fafnir_routes": routes,
        "stated": manifest["stated"],
        "history": {"file": Path(manifest["history"]["file"]).name, "sha256": manifest["history"]["sha256"]},
        "types": types,
        **{name.replace("-", "_"): d for name, d in keep.items()},
        "risk_by_class": by_class,
        "ips": ips,
        "charts": charts,
        "refusals": refusals,
        "checks": checks.items,
        "notes": notes,
        "commands": [
            {
                k: m.get(k)
                for k in ("id", "argv", "exit_code", "schema", "schema_version", "generated_at", "file")
            }
            for m in manifest["commands"]
        ],
    }


# Rendered blocks and long series the report does not show. The collect folder has them whole.
DROPPED = ("columns", "charts", "footnotes", "underwater", "covariance", "parts", "title", "theoretical")


# --------------------------------------------------------------------------- #
# build: Markdown
# --------------------------------------------------------------------------- #

THEORETICAL = (
    "Every risk figure here is **theoretical and ex ante**: today's holdings measured over their own past "
    "prices, or under a stated shock. None is a forecast, and none is what the portfolio earned."
)
MEASURES = {"var": "value at risk", "cvar": "expected shortfall", "max_drawdown": "maximum drawdown"}
REST = {
    "not_recorded": "Not recorded",
    "fund_unknown": "Funds, holdings unknown",
    "option_financing": "Option financing",
    "cash": "Cash",
}


def words(text: str | None) -> str:
    """A name as risky's charts write it."""
    if text == "cash":
        return "Cash"
    return (text or "").replace("_", " ").replace("-", " ")


def bold(cells: list[Any]) -> list[Any]:
    return [f"**{c}**" if c not in ("", NULL) else c for c in cells]


def level(confidence: Any) -> str:
    return f"{(dec(confidence) * 100).normalize():f}%"


def signed(value: Any, fmt=fmt_percent) -> str:
    v = dec(value)
    text = fmt(value)
    return f"+{text}" if v is not None and v > 0 else text


def ratio(value: Any) -> str:
    text = fmt_ratio(value)
    return "0.00" if text == "-0.00" else text


def bp(value: Any) -> str:
    v = dec(value)
    return NULL if v is None else f"{v * 10000:+.0f}bp" if v else "0bp"


class Report:
    """Writes the report's Markdown from the summary. Sections and tables keep their numbers even
    when one is not presented, so that a commentary's references hold from one month to the next."""

    def __init__(self, s: dict, chart_prefix: str) -> None:
        self.s = s
        self.figures = Figures(chart_prefix)
        self.L: list[str] = []

    def refusal(self, name: str) -> dict | None:
        return next(
            (
                r
                for r in self.s["refusals"]
                if r["command"] == name and not r["asked_again"] and r["item"] == ITEMS[name]
            ),
            None,
        )

    def add(self, *lines: str) -> None:
        self.L += lines

    def missing(self, name: str) -> bool:
        """Say why a command's figures are absent. True when they are."""
        if self.s[name.replace("-", "_")]:
            return False
        ref = self.refusal(name)
        why = ref["message"] if ref else "not run for this report"
        self.add(f"**{ITEMS[name]}: not measured.** {why[:1].upper()}{why[1:]}".rstrip(".") + ".", "")
        return True

    def figure(self, name: str, kind: str) -> None:
        item = (self.s["charts"].get(name) or {}).get(kind)
        if item:
            why = (item["refusal"] or {}).get(
                "message"
            ) or "the file or its figures do not match risky's (T-23)"
            self.add(*self.figures.place(item["title"], item["path"], why))

    def table(
        self, tid: str, title: str, head: list[str], rows: list, align: list[str] | None = None
    ) -> None:
        self.add(f"**{tid} {title}**", "", *table(head, rows, align), "")

    # ── sections ──

    def summary(self) -> None:
        s = self.s
        cur = s["portfolio"]["base_currency"] or ""
        rows = [["Net market value", f"{fmt_money(s['portfolio']['net_market_value'])} {cur}", "T-3"]]
        vol, var, st, dd = s["vol"], s["var"], s["stress"], s["drawdown"]
        rows.append(
            [
                "Volatility, a year",
                fmt_percent(vol["volatility"]["annualized"]) if vol else "Not measured",
                "T-6",
            ]
        )
        for m in (var or {}).get("measures") or [None]:
            if m is None:
                rows.append(["Value at risk", "Not measured", "T-8"])
                break
            one = f"One {UNIT[var['frequency']]}, {level(m['confidence'])}"
            rows.append(
                [f"{one}: value at risk", f"{fmt_percent(m['var'])}, or {fmt_money(m['var_amount'])}", "T-8"]
            )
            rows.append(
                [
                    f"{one}: expected shortfall",
                    f"{fmt_percent(m['cvar'])}, or {fmt_money(m['cvar_amount'])}",
                    "T-8",
                ]
            )
        if st:
            worst = min(st["scenarios"], key=lambda x: dec(x["change_weight"]))
            rows.append(
                [
                    f"Worst stress test: {words(worst['name'])}",
                    f"{fmt_percent(worst['change_weight'])}, or {fmt_money(worst['change'])}",
                    "T-12",
                ]
            )
        if dd:
            top = dd["maximum_drawdown"]
            rows.append(
                [
                    f"Deepest fall of today's weights since {dd['path']['from']}",
                    fmt_percent(top["depth"]),
                    "T-10",
                ]
            )
        if s["exposure"]:
            c = s["exposure"]["concentration"]
            rows.append(["Largest holding", f"{c['largest']}, {fmt_percent(c['largest_weight'])}", "T-4"])
        if vol:
            top = max(vol["assets"], key=lambda a: dec(a["share"] or 0))
            rows.append(
                [
                    "Largest source of risk",
                    f"{top['asset']}, {fmt_percent(top['share'])} of the risk at "
                    f"{fmt_percent(top['weight'])} "
                    "of the value",
                    "T-6",
                ]
            )
        if s["duration"]:
            rows.append(
                [
                    "Bonds held directly: loss for a rise of one basis point",
                    fmt_money(s["duration"]["together"]["dv01"]),
                    "T-17",
                ]
            )
        rows.append(
            ["Figures not measured", str(sum(1 for r in s["refusals"] if not r["asked_again"])), "T-22"]
        )
        self.add("## 1. Summary", "", THEORETICAL, "")
        self.table("T-1", "Key figures", ["Figure", "Value", "From"], rows, ["l", "r", "l"])
        self.add(COMMENTARY_MARKER, "")
        self.ips()

    def ips(self) -> None:
        v = self.s["ips"]
        if not v:
            self.add("**T-2 Against the investment policy statement:** no IPS was given (`--ips`).", "")
            return

        def show(row: dict, key: str) -> str:
            return fmt_money(row[key]) if row["in_dollars"] else fmt_percent(row[key])

        rows = [
            [
                MEASURES.get(r["measure"], words(r["measure"])),
                r["terms"],
                show(r, "bound"),
                show(r, "value"),
                r["result"] + (f": {r['reason']}" if r["reason"] else ""),
            ]
            for r in v["limits"]
        ]
        title = f"The risk limits of IPS {v['version']} ({v['status']}, effective {v['effective_from']})"
        self.table(
            "T-2", title, ["Limit", "Terms", "At most", "Now", "Result"], rows, ["l", "l", "r", "r", "l"]
        )
        if any(r["measure"] == "volatility" and r["value"] is not None for r in v["limits"]):
            self.add(
                "A volatility limit is read on risky's default estimate, the one it was set by. That "
                "estimate draws the holdings' volatilities toward each other, so it is near the figure in "
                "T-6 and not equal to it.",
                "",
            )
        breached = [r for r in v["limits"] if r["result"] == "Breaches"]
        for r in breached:
            self.add(
                f"The IPS's action on breach of its {MEASURES.get(r['measure'], words(r['measure']))} "
                f"limit: {r['action']}.",
                "",
            )
        if v["status"] != "final":
            self.add("The IPS is a draft: its limits are proposals until the owner approves it.", "")

    def exposure(self) -> None:
        self.add("## 2. What the portfolio is exposed to", "")
        if self.missing("exposure"):
            return
        e = self.s["exposure"]
        by = {b["by"]: b for b in e["breakdowns"]}
        short = any(dec(x["short"] or 0) for b in e["breakdowns"] for x in b["buckets"])

        def rows(b: dict) -> list:
            out = []
            for x in b["buckets"]:
                name = words(x["name"]) if x["name"] else REST[x["kind"]]
                out.append(
                    [
                        name,
                        *([fmt_money(x["long"]), fmt_money(x["short"])] if short else []),
                        fmt_money(x["net"]),
                        fmt_percent(x["net_weight"]),
                    ]
                )
            out.append(
                bold(
                    [
                        "Net market value",
                        *(["", ""] if short else []),
                        fmt_money(e["book"]["net_market_value"]),
                        fmt_percent(1),
                    ]
                )
            )
            return out

        head = ["", *(["Long", "Short"] if short else []), "Net", "Share"]
        self.table("T-3", "Exposure by asset class", ["Asset class", *head[1:]], rows(by["asset_class"]))
        self.figure("exposure", "asset-class")
        c = e["concentration"]
        top = sorted(e["holdings"], key=lambda h: (-abs(dec(h["net_weight"])), h["symbol"]))
        held = [
            [h["symbol"], words(h["instrument_type"]), fmt_money(h["net"]), fmt_percent(h["net_weight"])]
            for h in top[:SHOWN_HOLDINGS]
        ]
        many = f" (the {SHOWN_HOLDINGS} largest of {len(top)})" if len(top) > SHOWN_HOLDINGS else ""
        self.table(
            "T-4", f"Holdings by size{many}", ["Holding", "Type", "Net", "Share"], held, ["l", "l", "r", "r"]
        )
        self.add(
            f"The {min(c['top'], c['holdings'])} largest holdings are {fmt_percent(c['top_weight'])} "
            "of net market "
            f"value. The portfolio is as concentrated as {dec(c['effective_number']):.1f} equal "
            "holdings would be. "
            "A fund counts as one holding.",
            "",
        )
        if e["options"]:
            self.add("An option counts as exposure to its underlier, at its delta (T-21).", "")
        self.figure("exposure", "holdings")
        sector = by["sector"]
        if dec(sector["named_share"] or 0) == 0:
            self.add("**T-5 Exposure by sector:** no holding has a sector recorded in the portfolio.", "")
            return
        self.table("T-5", "Exposure by sector", ["Sector", *head[1:]], rows(sector))
        if sector["fund_unknown"]:
            self.add(f"What these funds hold is not known here: {', '.join(sector['fund_unknown'])}.", "")
        self.figure("exposure", "sector")

    def volatility(self) -> None:
        self.add("## 3. Volatility, and where it comes from", "")
        if self.missing("vol"):
            return
        v = self.s["vol"]
        months = v["sample"]["observations"]
        self.add(
            f"Today's holdings would have varied by **{fmt_percent(v['volatility']['annualized'])} a year**, "
            f"measured over {months} months of their own returns. In about two years of three, a "
            "return would fall "
            "within that distance of its average, if returns were normally distributed.",
            "",
        )
        if not self.s["sampled"]:
            self.add(
                "There are too few months for this many holdings to use their returns as they stand. "
                "risky's default estimate draws the volatilities toward each other instead, so a calm "
                "holding's own volatility is overstated in T-6.",
                "",
            )
        assets = sorted(v["assets"], key=lambda a: (-dec(a["share"] or 0), a["asset"]))
        rows = [
            [
                "Cash" if a["riskless"] else a["asset"],
                fmt_percent(a["weight"]),
                fmt_percent(a["volatility"]),
                fmt_percent(a["contribution"]),
                fmt_percent(a["share"]),
            ]
            for a in assets
        ]
        rows.append(
            bold(
                [
                    "Portfolio",
                    fmt_percent(1),
                    fmt_percent(v["volatility"]["annualized"]),
                    fmt_percent(v["volatility"]["annualized"]),
                    fmt_percent(1),
                ]
            )
        )
        head = ["Holding", "Share of value", "Own volatility", "Adds", "Share of risk"]
        self.table("T-6", "Each holding's part of the volatility", head, rows)
        self.figure("vol", "risk-share")
        by = [
            [words(r["asset_class"]), fmt_percent(r["weight"]), fmt_percent(r["share"])]
            for r in self.s["risk_by_class"]
        ]
        self.table("T-7", "The same, by asset class", ["Asset class", "Share of value", "Share of risk"], by)
        self.add("T-7 sums T-6 over the asset classes recorded in the portfolio (D1).", "")
        self.figure("vol", "correlation")

    def value_at_risk(self) -> None:
        self.add("## 4. Value at risk", "")
        if not self.missing("var"):
            v = self.s["var"]
            unit = UNIT[v["frequency"]]
            rows = [
                [
                    level(m["confidence"]),
                    fmt_percent(m["var"]),
                    fmt_money(m["var_amount"]),
                    fmt_percent(m["cvar"]),
                    fmt_money(m["cvar_amount"]),
                    f"{dec(m['tail_size']).normalize():f}",
                ]
                for m in v["measures"]
            ]
            first = v["measures"][0]
            self.add(
                f"Today's holdings, revalued under each of the last {v['sample']['observations']} "
                f"{unit}s, would have "
                f"lost more than {fmt_percent(first['var'])} on about one {unit} in "
                f"{(1 / (1 - dec(first['confidence']))).normalize():.0f}. Expected shortfall is the "
                "average loss on "
                f"those {unit}s. Neither is scaled to a longer horizon.",
                "",
            )
            head = [
                "Confidence",
                "Value at risk",
                "In money",
                "Expected shortfall",
                "In money",
                f"{unit.title()}s beyond",
            ]
            self.table("T-8", f"One-{unit} value at risk and expected shortfall", head, rows)
            self.add(f"The worst {unit} of the window lost {fmt_percent(v['worst'])}.", "")
            self.figure("var", "losses")
        if self.missing("backtest"):
            return
        b = self.s["backtest"]
        rows = []
        for r in b["results"]:
            tests = [r[k] for k in ("kupiec", "independence", "conditional_coverage")]
            verdict = "Rejected" if any(t["rejected"] for t in tests) else "Not rejected"
            rows.append(
                [
                    level(r["confidence"]),
                    r["periods"],
                    f"{dec(r['expected']).normalize():f}",
                    r["observed"],
                    *(ratio(t["p_value"]) for t in tests),
                    verdict,
                ]
            )
        head = [
            "Confidence",
            "Sessions",
            "Expected",
            "Observed",
            "Kupiec p",
            "Independence p",
            "Joint p",
            "Result",
        ]
        t = b["tested"]
        self.table(
            "T-9",
            f"Did losses pass value at risk as often as they should? {t['first']} to {t['last']}",
            head,
            rows,
            ["l"] + ["r"] * 6 + ["l"],
        )
        self.add(
            f"A p-value below {b['significance']['level']} rejects the measure: losses passed it too "
            "often, too "
            "seldom, or in clusters. Not being rejected is not proof that it is right. Results are of the "
            "holdings on each day, without trades or fees.",
            "",
        )
        for kind in self.s["charts"].get("backtest") or {}:
            self.figure("backtest", kind)

    def falls(self) -> None:
        self.add("## 5. Falls, and what falls together", "")
        if not self.missing("drawdown"):
            d = self.s["drawdown"]
            rows = [
                [
                    r["measure"],
                    fmt_percent(r["change"]),
                    fmt_money(r["amount"]),
                    r["from"] or NULL,
                    r["to"] or NULL,
                    r["recovered"] or NULL,
                ]
                for r in d["rows"]
            ]
            self.table(
                "T-10",
                f"Today's weights over their own past, {d['path']['from']} to {d['path']['to']}",
                ["Measure", "Change", "In today's money", "From", "To", "Recovered"],
                rows,
                ["l", "r", "r", "l", "l", "l"],
            )
            self.add("A hypothetical path. The portfolio's own drawdown is in the performance report.", "")
            limited = d["window"]["limited_by"]
            if limited:
                self.add(
                    f"It starts no earlier because the history of {', '.join(map(str, limited))} does not.",
                    "",
                )
            self.figure("drawdown", "underwater")
        if self.missing("tail"):
            return
        t = self.s["tail"]
        reads = self.s["stated"]["stand_ins"]
        pairs = [
            r
            for r in t["rows"]
            if r["dependence"] is not None
            and reads.get(r["first"], r["first"]) != reads.get(r["second"], r["second"])
        ]
        rows = [
            [
                f"{r['first']} and {r['second']}",
                ratio(r["correlation"]),
                fmt_percent(r["normal"]),
                fmt_percent(r["dependence"]),
                r["together"],
            ]
            for r in pairs[:SHOWN_PAIRS]
        ]
        many = f" (the {SHOWN_PAIRS} highest of {len(pairs)} pairs)" if len(pairs) > SHOWN_PAIRS else ""
        n = t["tail"]["periods"]
        self.table(
            "T-11",
            f"How often two holdings share a worst session{many}",
            ["Pair", "Correlation", "Correlation implies", "Counted", f"Sessions of {n}"],
            rows,
        )
        self.add(
            f"Counted: of one holding's worst {n} sessions, the share that were among the other's "
            "worst too. Above "
            "what the correlation implies, the two fall together more than their correlation shows.",
            "",
        )
        self.figure("tail", "tail")

    def stress(self) -> None:
        self.add("## 6. Stress tests", "")
        if self.missing("stress"):
            for r in self.s["refusals"]:
                if r["command"] == "stress" and r["item"] != ITEMS["stress"]:
                    self.add(f"- {r['item']}: {r['message']}")
            return
        st = self.s["stress"]
        kinds = [("security", "Stocks and funds"), ("bond", "Bonds"), ("option", "Options"), ("cash", "Cash")]
        present = [
            (k, n) for k, n in kinds if any(x["kind"] == k for s in st["scenarios"] for x in s["by_kind"])
        ]
        rows = []
        for s in st["scenarios"]:
            part = {x["kind"]: x["contribution"] for x in s["by_kind"]}
            rows.append(
                [
                    words(s["name"]),
                    signed(s["change_weight"]),
                    fmt_money(s["change"]),
                    *(signed(part.get(k)) for k, _ in present),
                ]
            )
        self.table(
            "T-12",
            "What each scenario would change the portfolio by",
            ["Scenario", "Change", "In money", *(n for _, n in present)],
            rows,
        )
        self.figure("stress", "scenarios")
        symbols: dict[str, list] = {}
        for i, s in enumerate(st["scenarios"]):
            for h in s["holdings"]:
                symbols.setdefault(h["symbol"], [None] * len(st["scenarios"]))[i] = h["contribution"]
        order = sorted(symbols, key=lambda x: min(dec(v) or Decimal(0) for v in symbols[x]))
        rows = [["Cash" if x == "cash" else x, *(signed(v) for v in symbols[x])] for x in order]
        rows.append(bold(["Portfolio", *(signed(s["change_weight"]) for s in st["scenarios"])]))
        self.table(
            "T-13",
            "Each holding's part, as a share of the portfolio",
            ["Holding", *(words(s["name"]) for s in st["scenarios"])],
            rows,
        )
        self.figure("stress", "stress-holdings")
        rows = []
        for s in st["scenarios"]:
            k, w = s["shocks"], s["window"]
            ten = next((r["change"] for r in k["rates"] or [] if dec(r["years"]) == 10), None)
            moves = "; ".join(
                f"{words(x.get('name') or x.get('symbol'))} {signed(x.get('return'))}"
                for x in k["returns"] or []
            )
            rows.append(
                [
                    words(s["name"]),
                    s["title"],
                    f"{w['start']} to {w['end']}" if w else "Stated",
                    "each security's own, over the window" if w else moves or NULL,
                    bp(ten),
                    bp(k["credit_spread"]),
                    NULL if k["volatility"] is None else f"{dec(k['volatility']) * 100:+.1f} points",
                ]
            )
        self.table(
            "T-14",
            "What each scenario assumes",
            [
                "Scenario",
                "What it is",
                "Days",
                "Stocks and funds",
                "10-year yield",
                "Credit spread",
                "Implied volatility",
            ],
            rows,
            ["l", "l", "l", "l", "r", "r", "r"],
        )
        self.add(
            "Each scenario is applied to today's holdings at once, with nothing traded. A replay "
            "gives each security "
            "what it did then, so a company that has changed since is replayed as it was.",
            "",
        )
        taken = sorted(
            {(h["symbol"], h["stand_in"]) for s in st["scenarios"] for h in s["holdings"] if h["stand_in"]}
        )
        if taken:
            self.add(
                "In every replayed window, as the owner named: "
                + ", ".join(f"{a} takes {b}'s return" for a, b in taken)
                + ".",
                "",
            )
        left = [r for r in self.s["refusals"] if r["item"].startswith("Scenario ")]
        for r in left:
            self.add(f"**{r['item']}: not run.** {r['message']}", "")

    def factors(self) -> None:
        self.add("## 7. Factors behind the stocks", "")
        if self.missing("factors"):
            return
        f = self.s["factors"]
        m = f["model"]
        covered = next(x for x in f["shares"] if x["kind"] == "covered")
        self.add(
            f"fafnir's factor model `{m['name']}` version {m['version']}, on {m['session']}, covers "
            f"**{fmt_percent(covered['net_weight'])}** of the portfolio: "
            f"{', '.join(covered['holdings'])}. Nothing "
            "in this section says anything about the rest, and what is not covered is not counted as zero.",
            "",
        )
        ways = [FAFNIR_ROUTES.get(r, r) for r, ids in self.s["fafnir_routes"].items() if "factors" in ids]
        if ways:
            self.add(f"The model was read through fafnir's {ways[0]}.", "")
        styles = sorted(
            (x for x in f["factors"] if x["role"] == "style"),
            key=lambda x: (-abs(dec(x["covered_exposure"] or 0)), x["code"]),
        )
        self.table(
            "T-15",
            "Style exposures of the stocks covered",
            [
                "Style",
                "Exposure of the stocks covered",
                "Part of the whole portfolio's",
                "Largest contributor",
            ],
            [
                [words(x["code"]), ratio(x["covered_exposure"]), ratio(x["exposure"]), x["largest"] or NULL]
                for x in styles
            ],
            ["l", "r", "r", "l"],
        )
        self.add(
            "In standard deviations from the market's average. Zero is the average, not no exposure.", ""
        )
        self.figure("factors", "styles")
        if self.missing("factor-risk"):
            return
        r = self.s["factor_risk"]["risk"]
        parts = {
            "total": "Total",
            "factors": "All factors",
            "market": "Of which the market",
            "styles": "Of which styles",
            "industries": "Of which industries",
            "specific": "Each company's own",
        }
        self.table(
            "T-16",
            "What the covered stocks' risk is made of",
            ["Part", "Share of the risk", "Volatility of the covered stocks alone", "Adds to that"],
            [
                [
                    parts.get(c["kind"], c["kind"]),
                    fmt_percent(c["share"]),
                    fmt_percent(c["covered_volatility"]),
                    fmt_percent(c["contribution"]),
                ]
                for c in r["components"]
            ],
        )
        self.add(
            "The last column is a share of the whole portfolio's value. The model's volatility is "
            "its own forecast, "
            "from factor returns, and is not the volatility of section 3.",
            "",
        )
        self.figure("factor-risk", "factor-risk")

    def bonds(self) -> None:
        self.add("## 8. Bonds held directly", "")
        if "bond" not in self.s["types"].values():
            self.add(
                "No bond is held directly. A bond fund's duration is its manager's to state, and is not "
                "measured here; stress tests give each fund its own past return.",
                "",
            )
            return
        if self.missing("duration"):
            return
        d = self.s["duration"]
        rows = [
            [
                b["symbol"],
                fmt_money(b["value"]),
                b["measured_to"],
                fmt_percent(b["yield"]),
                ratio(b["modified_duration"]),
                ratio((b["curve"] or {}).get("effective_duration")),
                ratio(b["convexity"]),
                fmt_money(b["dv01"]),
            ]
            for b in d["bonds"]
        ]
        t = d["together"]
        rows.append(
            bold(
                [
                    "Together",
                    fmt_money(t["value"]),
                    "",
                    "",
                    ratio(t["modified_duration"]),
                    ratio(t["effective_duration"]),
                    ratio(t["convexity"]),
                    fmt_money(t["dv01"]),
                ]
            )
        )
        self.table(
            "T-17",
            "Bonds: yield, duration, convexity and DV01",
            [
                "Bond",
                "Value",
                "Measured to",
                "Yield",
                "Modified duration",
                "Effective duration",
                "Convexity",
                "DV01",
            ],
            rows,
            ["l", "r", "l"] + ["r"] * 5,
        )
        self.add(
            f"The bonds are {fmt_percent(t['share_of_book'])} of the portfolio. A duration of 5 loses "
            "about 5% for a "
            "rise of one point in yields. DV01 is the loss for a rise of one basis point.",
            "",
        )
        if not d["curve"]:
            self.add("**T-18 A move in the curve:** no yield curve was given (`--curve`).", "")
            return
        self.figure("duration", "key-rates")
        self.table(
            "T-18",
            f"What a move of {bp(d['curve_shock']['size'])[1:]} in the curve would do to the bonds",
            ["Move", "Change", "Share of the bonds"],
            [[words(x["name"]), fmt_money(x["change"]), signed(x["share_of_bonds"])] for x in d["scenarios"]],
        )
        self.add(f"Curve of {d['curve']['date']}: {d['curve']['source']}.", "")
        self.figure("duration", "curve-scenarios")

    def options(self) -> None:
        self.add("## 9. Options", "")
        if "option" not in self.s["types"].values():
            self.add("No option is held.", "")
            return
        if self.missing("greeks"):
            return
        g = self.s["greeks"]
        rows = [
            [
                r["holding"],
                ratio(r["delta"]),
                fmt_money(r["delta_dollars"]),
                fmt_money(r["gamma_dollars"]),
                fmt_money(r["vega"]),
                fmt_money(r["theta"]),
                fmt_money(r["rho"]),
            ]
            for r in g["rows"]
            if r["level"] != "position"
        ]
        self.table(
            "T-19",
            "Greeks of the options and the shares beneath them",
            [
                "Holding",
                "Delta, shares",
                "Delta",
                "Gamma, 1% move",
                "Vega, 1 point",
                "Theta, 1 day",
                "Rho, 1 point",
            ],
            rows,
        )

        def end(x: dict | None) -> str:
            return NULL if not x else "Unlimited" if x["is_unlimited"] else fmt_money(x["amount"])

        rows = [
            [
                words(p["label"] or p["strategy"]),
                ", ".join(p["underliers"]),
                fmt_money(p["value"]),
                (p["at_expiry"] or {}).get("expiry") or NULL,
                end((p["at_expiry"] or {}).get("largest_gain")),
                end((p["at_expiry"] or {}).get("largest_loss")),
            ]
            for p in g["positions"]
        ]
        self.table(
            "T-20",
            "Each option position's largest gain and loss from here to its expiry",
            ["Position", "On", "Value", "Expiry", "Largest gain", "Largest loss"],
            rows,
            ["l", "l", "r", "l", "r", "r"],
        )
        self.add("Each position is read alone: shares held in another position do not cover it.", "")
        for kind in self.s["charts"].get("greeks") or {}:
            self.figure("greeks", kind)

    def back(self) -> None:
        s = self.s
        st = s["stated"]
        rows = [["Riskless rate", fmt_percent(st["riskless_rate"]), st["riskless_source"] or "as stated"]]
        rows += [
            [f"{a}'s returns", f"those of {b}", "stand-in named by the owner"]
            for a, b in st["stand_ins"].items()
        ]
        rows += [
            [f"{a}'s returns in the replays", f"those of {b}", "stand-in named by the owner"]
            for a, b in st["stress_stand_ins"].items()
        ]
        rows += [
            [f"{u}'s dividend yield", fmt_percent(y), "as stated"] for u, y in st["dividend_yields"].items()
        ]
        rows += [
            [f"{o}'s implied volatility", fmt_percent(v), "as stated"]
            for o, v in st["implied_volatilities"].items()
        ]
        rows += [[f"{o}'s delta", ratio(d["delta"]), d["source"]] for o, d in st["deltas"].items()]
        if st["stock_classes"]:
            rows.append(
                [
                    "Classes that are stocks",
                    ", ".join(map(words, st["stock_classes"])),
                    "for the stated scenario",
                ]
            )
        if st["look_through"]:
            rows.append(["What the funds hold", st["look_through"], "the owner's file"])
        rows.append(
            [
                "Price history",
                f"`{s['history']['file']}`",
                f"SHA-256 {(s['history']['sha256'] or NULL)[:16]}…",
            ]
        )
        self.add("## 10. Inputs, refusals and checks", "")
        self.table(
            "T-21", "What was stated for this report", ["Input", "Value", "Source"], rows, ["l", "l", "l"]
        )
        rows = [
            [
                r["item"],
                r["code"] or NULL,
                r["message"] or NULL,
                f"Measured {r['asked_again']}" if r["asked_again"] else "Not measured",
            ]
            for r in s["refusals"]
        ]
        if rows:
            self.table(
                "T-22",
                "Refusals: what risky would not measure, and why",
                ["Item", "Code", "Reason", "Instead"],
                rows,
                ["l"] * 4,
            )
        else:
            self.add("**T-22 Refusals:** none.", "")
        self.table(
            "T-23",
            "Checks",
            ["Check", "Status", "Detail"],
            [[c["check"], c["status"], c["detail"]] for c in s["checks"]],
            ["l", "l", "l"],
        )
        self.add("## 11. Methodology and disclosures", "", "In risky's own words, by command.", "")
        for name, texts in s["notes"].items():
            self.add(f"### {ITEMS[name]}", "", *(f"- {t}" for t in texts), "")
        self.add("## 12. Command register", "")
        self.table(
            "T-24",
            "Every pt and risky command behind this report",
            ["Id", "Exit", "Schema", "Command"],
            register_rows(s["commands"]),
            ["l", "r", "l", "l"],
        )
        self.add(
            "## 13. Disclaimer",
            "",
            "> Every risk figure is theoretical, hypothetical and supplemental information. It "
            "describes the holdings "
            "of one date, measured over past prices or under stated shocks. It is not a forecast, "
            "and it is not the "
            "performance of any portfolio. A loss can be larger than any figure here.",
            "",
            "> This report presents figures computed by portable. It is not investment, tax or legal "
            "advice, and not a "
            "recommendation to buy or sell any security.",
            "",
        )

    def write(self) -> str:
        s, port = self.s, self.s["portfolio"]
        self.add(
            f"# {port['name']}: risk report, {s['as_of']}",
            "",
            f"{port['holdings']} holdings · {fmt_money(port['net_market_value'])} "
            f"{port['base_currency'] or ''} · "
            f"portable {s['portable_version']} · {s['generator']['skill']} {s['generator']['version']}"
            + (" · quick report" if s["quick"] else ""),
            "",
        )
        if port.get("description"):
            self.add(f"*{port['description']}*", "")
        self.summary()
        full = (
            self.exposure,
            self.volatility,
            self.value_at_risk,
            self.falls,
            self.stress,
            self.factors,
            self.bonds,
            self.options,
        )
        for section in (self.volatility, self.value_at_risk, self.stress) if s["quick"] else full:
            section()
        self.back()
        return "\n".join(self.L)


def build(args: argparse.Namespace) -> int:
    run = Path(args.input)
    checks = Checks()
    if not (run / "manifest.json").is_file():
        raise Stop(f"{run} holds no manifest.json: run collect first, and see what it stopped on")
    # The pins are checked here, not by load_run: a risky answer carries its statement, not a disclaimer.
    manifest, docs = load_run(run, checks, {}, REQUIRED)
    _check_contracts(manifest, docs, checks)
    summary = {}
    if not checks.fatal:
        summary = build_summary(manifest, docs, checks, Path(args.ips) if args.ips else None)
        if not any(summary[name] for name in ("vol", "var", "stress", "exposure")):
            checks.add("something is measured", "fail", "risky refused every measure: see the collect folder")
    # A chart that disagrees is left out and reported. Figures that disagree refuse the report.
    fatal = [c for c in checks.fatal if not c["check"].startswith("charts agree")]
    if fatal:
        for c in fatal:
            print(f"refused: {c['check']}: {c['detail']}", file=sys.stderr)
        refused = {"schema": REPORT_SCHEMA, "status": "refused", "checks": checks.items}
        Path(args.json).write_text(json.dumps(refused, indent=2) + "\n", encoding="utf-8")
        return 1
    Path(args.json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        where = Path(args.markdown).resolve().parent
        prefix = Path(os.path.relpath(run.resolve(), where)).as_posix()
        Path(args.markdown).write_text(Report(summary, prefix).write(), encoding="utf-8")
    warn = [c for c in checks.items if c["status"] != "ok"]
    print(f"report built: {len(summary['refusals'])} refusal(s), {len(warn)} warning(s)")
    for r in summary["refusals"]:
        print(f"  {r['item']}: {r['code']}: {r['message']}")
    for c in warn:
        print(f"  {c['status']}: {c['check']}: {c['detail']}")
    return 0


def _fraction(text: str) -> str:
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number") from None
    if not -1 < value < 1:
        raise argparse.ArgumentTypeError(f"{text} is not a fraction: 5% is 0.05")
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="risk_report", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="build the price history and list what the owner must state")
    c = sub.add_parser("collect", help="run pt and risky and save every answer with a manifest")
    for x in (p, c):
        x.add_argument("--port", required=True, help="the .port file, which is only read")
        x.add_argument("--as-of", required=True, help="the report's date, YYYY-MM-DD")
        x.add_argument("--history", required=True, help="the .bmk of price history; prepare makes it")
        x.add_argument(
            "--stand-in",
            action="append",
            metavar="SYMBOL=OTHER",
            help="SYMBOL takes OTHER's returns: a bond, or a holding with a short history",
        )
        x.add_argument("--pt", default="pt")
        x.add_argument("--risky", default="risky")
        x.add_argument("--timeout", type=int, default=900, help="seconds per command")
    p.add_argument("--out", required=True, help="where to write inputs.json and curve.toml")
    p.add_argument("--history-from", default=HISTORY_FROM, help="the first day of a new history")
    p.add_argument("--source", default="fafnir", help="where prices come from: fafnir, or file")
    p.add_argument("--bmk", default="bmk")
    p.add_argument("--duk", default=shutil.which("duk") or "duk")
    p.set_defaults(func=prepare)
    c.add_argument("--out", required=True, help="a new directory for the answers")
    c.add_argument(
        "--riskless-rate", required=True, type=_fraction, help="the annual rate cash earns: 0.0432"
    )
    c.add_argument("--riskless-source", help="where that rate is from, for the report")
    c.add_argument("--stock-class", action="append", metavar="NAME", help="an asset class that is stocks")
    c.add_argument(
        "--stocks-down", default=str(STOCKS_DOWN), type=_fraction, help="their fall in the stated scenario"
    )
    c.add_argument(
        "--scenario",
        action="append",
        metavar="NAME",
        help="in place of the three stored windows, once for each",
    )
    c.add_argument(
        "--scenarios", metavar="FILE", help="a TOML file of the owner's own scenarios, each of them run"
    )
    c.add_argument(
        "--stress-stand-in",
        action="append",
        metavar="SYMBOL=OTHER",
        help="the same in the replayed windows alone, for a holding listed after one",
    )
    c.add_argument(
        "--credit",
        action="append",
        metavar="NAME",
        help="a class or symbol whose bonds pay the credit spread",
    )
    c.add_argument("--curve", help="the yield curve prepare wrote, for bonds held directly")
    c.add_argument("--dividend-yield", action="append", metavar="UNDERLIER=YIELD")
    c.add_argument("--implied-vol", action="append", metavar="OPTION=VOL")
    c.add_argument("--delta", action="append", metavar="OPTION=DELTA", help="in place of risky greeks' own")
    c.add_argument("--look-through", metavar="FILE", help="what the funds hold, as the owner states it")
    c.add_argument("--confidence", action="append", help="value at risk's; default 0.95 and 0.99")
    c.add_argument("--var-window", type=int, help="sessions in value at risk's window; default 500")
    c.add_argument("--model", help="a factor model's NAME@VERSION; default the one in production")
    c.add_argument("--no-factors", action="store_true", help="leave section 7 out: fafnir cannot be reached")
    c.add_argument("--ips", help="an ips.json, so that its value-at-risk limits are run in their own terms")
    c.add_argument("--quick", action="store_true", help="sections 1, 3, 4, 6 and the back matter only")
    c.set_defaults(func=collect)
    b = sub.add_parser("build", help="check the answers and write the summary and the report")
    b.add_argument("--in", dest="input", required=True, help="the directory collect wrote")
    b.add_argument("--json", required=True, help="where to write the JSON summary")
    b.add_argument("--markdown", help="where to write the Markdown report")
    b.add_argument("--ips", help="the same ips.json, to set the portfolio against its risk limits (T-2)")
    b.set_defaults(func=build)
    add_render(sub)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (Stop, OSError) as exc:
        print(f"stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
