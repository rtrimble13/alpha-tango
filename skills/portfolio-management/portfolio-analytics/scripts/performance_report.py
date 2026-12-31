#!/usr/bin/env python3
"""Collect portable's performance figures and build the standardized performance report.

Part of the portfolio-analytics skill. Two subcommands:

  collect  run pt and pert for the portfolio and each account, all as of one date, and
           save every JSON answer with a manifest of the exact command lines
  build    check those answers against the pinned schemas and write the report's JSON
           summary (portfolio-performance-report/1.2) and its Markdown tables, with pert's
           charts embedded beside the tables they draw

Every return, value and risk figure is pert's or pt's. This script computes only the
derivations D1 to D4 listed in references/03-report-method.md, and formats numbers as
pert does (half-even; returns under 1% in basis points). Standard library only.

  python scripts/performance_report.py collect --port my.port --as-of 2025-12-31 --out run/
  python scripts/performance_report.py build --in run/ --json report.json --markdown report.md
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
REPORT_SCHEMA = "portfolio-performance-report/1.2"
# The IPS the report may be set against (section 12): the canonical ips.json that the
# investment-policy skill's `ips_tool.py validate --json-out` writes. Any ips/1.x is read.
IPS_SCHEMA_MAJOR = "ips/1."
MIN_PORTABLE = (0, 30, 0)
ENVELOPE_MAJOR = 1
# The data contract each pert command is read against: same major required, a newer
# minor accepted with a warning, an older one refused.
PINNED = {
    "summary": ("summary", 1, 3),
    "periods": ("periods", 2, 0),
    "risk": ("risk", 1, 2),
    "mwr": ("mwr", 1, 0),
    "after-tax": ("after-tax", 1, 2),
    "chart": ("chart", 1, 0),
}
# What `pert chart` draws for each level (portable ADR 0066). An account is drawn in absolute
# terms: pert gives it no benchmark and no allocation chart.
PORTFOLIO_CHARTS = ("growth", "trailing", "calendar", "monthly", "drawdown", "allocation")
ACCOUNT_CHARTS = ("growth", "drawdown")
# A chart's growth line is linked from pert risk's months, and pert periods' since-inception return
# is linked from its days: the same figure to within this, which is far below any digit shown.
CHART_TOLERANCE = Decimal("1e-20")
BASES = ("gross_of_fees", "net_of_external_costs_only", "net_of_fees", "net_of_all_costs")
BASIS_LABEL = {
    "gross_of_fees": "Gross of fees",
    "net_of_external_costs_only": "Net of external costs only",
    "net_of_fees": "Net of fees",
    "net_of_all_costs": "Net of all costs (supplemental)",
}
HEADLINE_BASIS = "net_of_fees"
NULL = "—"
COMMENTARY_MARKER = "<!-- COMMENTARY: replace this comment with the analyst's commentary (Section R.3). -->"
CTX = Context(prec=34, rounding=ROUND_HALF_EVEN)
BPS_THRESHOLD = Decimal("0.01")
# Before any benchmark is assigned, pert sets the days beside this one (portable ADR 0030).
DEFAULT_BENCHMARK = "Cash (0%)"
BENCHMARK_DEFAULT_CODE = "PT-E-RISK-BENCHMARK-DEFAULT"
CASH_MARK = "†"
CASH_LEGEND = (
    f"{CASH_MARK} {DEFAULT_BENCHMARK} stood beside some or all of these days: no benchmark was assigned, "
    "so pert sets them beside a return of exactly zero, not a market's (portable ADR 0030)."
)
# pert risk's figures, in pert's column order, named as the refusals table names them.
SIDE_FIGURES = {
    "deviation": "std dev",
    "downside_deviation": "downside deviation",
    "sharpe": "Sharpe",
    "sortino": "Sortino",
    "drawdown": "max drawdown",
    "calmar": "Calmar",
}
RELATIVE_FIGURES = {
    "tracking_error": "tracking error",
    "information_ratio": "information ratio",
    "up_capture": "up capture",
    "down_capture": "down capture",
    "beta": "beta",
    "jensens_alpha": "Jensen's alpha",
    "treynor": "Treynor",
    "m_squared": "M²",
}


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #


def skill_version() -> str:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    match = re.search(r'^\s+version:\s*"([^"]+)"', text, re.M)
    return match.group(1) if match else "unknown"


def dec(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def fmt_rate(value: Any) -> str:
    """A return or rate as pert renders one: a percentage, or basis points under 1%."""
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        if v != 0 and abs(v) < BPS_THRESHOLD:
            return f"{(v * 10000).quantize(Decimal('0.1'))} bps"
        return f"{(v * 100).quantize(Decimal('0.01'))}%"


def fmt_money(value: Any) -> str:
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        return f"{v.quantize(Decimal('0.01')):,.2f}"


def fmt_ratio(value: Any) -> str:
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        return f"{v.quantize(Decimal('0.01')):,}"


def fmt_return(view: dict | None) -> str:
    """A return view from :func:`ret_view`, with its annualized and estimated marks."""
    if not view:
        return NULL
    text = fmt_rate(view["value"])
    if view.get("annualized"):
        text += " ann."
    if view.get("estimated"):
        text += " ESTIMATED"
    return text


def marked(text: str, mark: bool) -> str:
    """A benchmark-side figure, marked when Cash (0%) stood beside some of it."""
    return f"{text} {CASH_MARK}" if mark and text != NULL else text


def default_share(label: str | None) -> str | None:
    """'whole' when pert names Cash (0%) as the period's benchmark, 'part' when it names it in a sequence."""
    if not label or DEFAULT_BENCHMARK not in label:
        return None
    return "whole" if label == DEFAULT_BENCHMARK else "part"


def cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(headers: list[str], rows: list[list[Any]], align: list[str] | None = None) -> list[str]:
    align = align or ["l"] + ["r"] * (len(headers) - 1)
    sep = ["---:" if a == "r" else ":---" for a in align]
    out = ["| " + " | ".join(cell(h) for h in headers) + " |", "| " + " | ".join(sep) + " |"]
    out += ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    if not rows:
        out.append("| " + " | ".join([NULL] * len(headers)) + " |")
    return out


def _parse_day(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def shift_years(day: date, count: int) -> date:
    """portable's `shift_years`: month end to month end, so 2024-02-29 goes to 2025-02-28."""
    year = day.year + count
    if day.day == calendar.monthrange(day.year, day.month)[1]:
        return date(year, day.month, calendar.monthrange(year, day.month)[1])
    return date(year, day.month, day.day)


def longer_than_a_year(after: str | None, through: str | None) -> bool:
    """portable's rule (ADR 0045 §5, ADR 0052): only a period longer than a year shows annualized.

    `after` is the day the period is measured from the close of (a ReturnValue's
    `period_start`), `through` its last day. Over exactly one year the annualized
    rate is the cumulative return, so it is shown as a year's return.
    """
    start, end = _parse_day(after), _parse_day(through)
    if start is None or end is None:
        return False
    return end > shift_years(start, 1)


def ret_view(rv: dict | None) -> dict | None:
    """The fields of a pert ReturnValue the report shows, the value kept as its exact string."""
    if not rv or rv.get("value") is None:
        return None
    return {
        "value": rv["value"],
        "method": rv.get("method"),
        "basis": rv.get("basis"),
        "annualized": bool(rv.get("is_annualized"))
        and longer_than_a_year(rv.get("period_start"), rv.get("period_end")),
        "estimated": bool(rv.get("is_estimated")),
        "supplemental": bool(rv.get("is_supplemental")),
        "period_start": rv.get("period_start"),
        "period_end": rv.get("period_end"),
    }


def refusal_view(ref: dict | None) -> dict | None:
    if not ref:
        return None
    return {k: ref.get(k) for k in ("code", "message", "remedy")}


def is_annual(rv: dict | None) -> bool:
    return bool(
        rv and rv.get("is_annualized") and longer_than_a_year(rv.get("period_start"), rv.get("period_end"))
    )


def headline(pair: dict | None) -> dict | None:
    """As `pert summary` shows a row: annualized over more than a year, otherwise cumulative.

    A period under a year is never annualized (PORT-GIPS-B07); one of exactly a year is
    shown as the year's cumulative return, which is what its annualized rate equals.
    """
    if not pair:
        return None
    annualized = pair.get("annualized")
    if is_annual(annualized):
        return annualized
    return pair.get("cumulative") or pair.get("not_annualized") or annualized


# --------------------------------------------------------------------------- #
# collect
# --------------------------------------------------------------------------- #


def _version(exe: str) -> str:
    try:
        proc = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60)
    except OSError as exc:
        raise SystemExit(f"error: cannot run {exe}: {exc}") from exc
    return proc.stdout.strip()


def _vtuple(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text)[:3])


def _run(argv: list[str], out: Path, timeout: int) -> dict:
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    out.write_text(proc.stdout, encoding="utf-8")
    if proc.stderr.strip():
        out.with_suffix(".stderr.txt").write_text(proc.stderr, encoding="utf-8")
    meta: dict[str, Any] = {"argv": argv, "file": out.name, "exit_code": proc.returncode}
    try:
        doc = json.loads(proc.stdout)
    except json.JSONDecodeError:
        meta["unparsed"] = True
        return meta
    for key in ("$schema", "schema_version", "generated_at", "portable_version", "as_of"):
        meta[key.lstrip("$")] = doc.get(key)
    return meta


def _windows(periods_file: Path, as_of: str) -> list[dict]:
    """The change-in-value windows: the portfolio's QTD, YTD, 1, 3 and 5 years and since inception."""
    try:
        rows = json.loads(periods_file.read_text(encoding="utf-8"))["data"]["summary"]
    except (OSError, ValueError, KeyError, TypeError):
        return [{"id": "since_inception", "label": "Since inception", "from": None, "to": as_of}]
    out = []
    for row in rows:
        kind, years = row.get("kind"), row.get("years")
        if kind in ("quarter_to_date", "year_to_date") or (kind == "trailing" and years in (1, 3, 5)):
            req = row.get("requested") or {}
            ident = kind if kind != "trailing" else f"trailing_{years}y"
            out.append({"id": ident, "label": row["label"], "from": req.get("from"), "to": req.get("to")})
        elif kind == "since_inception":
            to = (row.get("requested") or {}).get("to") or as_of
            out.append({"id": "since_inception", "label": row["label"], "from": None, "to": to})
    return out


def collect(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    versions = {"pt": _version(args.pt), "pert": _version(args.pert)}
    for name, text in versions.items():
        if _vtuple(text) < MIN_PORTABLE:
            minimum = ".".join(map(str, MIN_PORTABLE))
            print(f"error: {name} {text or '?'} is older than portable {minimum}", file=sys.stderr)
            return 2
    common = ["--port", args.port, "--as-of", args.as_of, "--format", "json"]
    pt, pert = [args.pt, *common], [args.pert, *common]
    est = ["--estimate", args.estimate] if args.estimate else []
    commands: list[dict] = []

    def step(cid: str, level: str, account: str | None, argv: list[str], name: str) -> dict:
        meta = _run(argv, out / name, args.timeout)
        meta.update(id=cid, level=level, account=account)
        commands.append(meta)
        return meta

    step("info", "portfolio", None, [*pt, "info"], "info.json")
    acct_meta = step("accounts", "portfolio", None, [*pt, "account", "list"], "accounts.json")
    if acct_meta["exit_code"] != 0:
        print("error: `pt account list` failed; see accounts.json", file=sys.stderr)
        return 1
    rows = json.loads((out / "accounts.json").read_text(encoding="utf-8"))["data"]["rows"]
    if args.account:
        known = {r["name"] for r in rows}
        missing = [a for a in args.account if a not in known]
        if missing:
            print(f"error: no account named {', '.join(missing)}", file=sys.stderr)
            return 2
        rows = [r for r in rows if r["name"] in args.account]
    levels = [("portfolio", None, [])] + [
        (f"account-{r['account_id']}", r["name"], ["--account", r["name"]]) for r in rows
    ]

    step("portfolio/summary", "portfolio", None, [*pert, "summary", *est], "portfolio__summary.json")
    for level, name, acct in levels:
        step(f"{level}/periods", level, name, [*pert, "periods", *acct, *est], f"{level}__periods.json")
        step(f"{level}/risk", level, name, [*pert, "risk", *acct, *est], f"{level}__risk.json")
        if not args.no_after_tax:
            step(
                f"{level}/after-tax",
                level,
                name,
                [*pert, "after-tax", *acct, *est],
                f"{level}__after-tax.json",
            )
    charts = not args.no_charts and not args.estimate
    if charts:
        # pert chart draws measured figures only: with --estimate the tables would hold figures
        # the charts do not, so no chart is drawn (portable ADR 0066).
        for level, name, acct in levels:
            kinds = [] if name is None else [x for k in ACCOUNT_CHARTS for x in ("--chart", k)]
            step(
                f"{level}/chart",
                level,
                name,
                [*pert, "chart", *acct, *kinds, "--out-dir", str(out / "charts" / level)],
                f"{level}__chart.json",
            )
    windows = _windows(out / "portfolio__periods.json", args.as_of)
    for level, name, acct in levels:
        for w in windows:
            span = (["--from", w["from"]] if w["from"] else []) + ["--to", w["to"]]
            step(
                f"{level}/mwr/{w['id']}",
                level,
                name,
                [*pert, "mwr", *acct, *span, *est],
                f"{level}__mwr__{w['id']}.json",
            )

    manifest = {
        "collector": "performance_report.py collect",
        "skill": "portfolio-analytics",
        "skill_version": skill_version(),
        "collected_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "port": args.port,
        "as_of": args.as_of,
        "estimate": args.estimate,
        "after_tax": not args.no_after_tax,
        "charts": charts,
        "versions": versions,
        "accounts": [{"account_id": r["account_id"], "name": r["name"]} for r in rows],
        "windows": windows,
        "commands": commands,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    failed = [c for c in commands if c["exit_code"] != 0]
    print(
        f"{len(commands)} commands run, {len(failed)} returned non-zero; manifest at {out / 'manifest.json'}"
    )
    for c in failed:
        print(f"  exit {c['exit_code']}: {c['id']}")
    return 0


# --------------------------------------------------------------------------- #
# build: checks
# --------------------------------------------------------------------------- #


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, check: str, status: str, detail: str = "") -> None:
        self.items.append({"check": check, "status": status, "detail": detail})

    @property
    def fatal(self) -> list[dict]:
        return [c for c in self.items if c["status"] == "fail"]


def _pin(command: str, schema: str | None, checks: Checks, ident: str) -> None:
    expected = PINNED.get(command)
    if not expected:
        return
    m = re.match(r"^([a-z-]+)-(\d+)\.(\d+)\.json$", schema or "")
    if not m or m.group(1) != expected[0]:
        checks.add(f"schema {ident}", "fail", f"expected {expected[0]}-{expected[1]}.x, found {schema!r}")
        return
    major, minor = int(m.group(2)), int(m.group(3))
    if major != expected[1]:
        checks.add(f"schema {ident}", "fail", f"{schema} is not major {expected[1]}; update the skill")
    elif minor < expected[2]:
        checks.add(
            f"schema {ident}", "fail", f"{schema} is older than {expected[0]}-{expected[1]}.{expected[2]}"
        )
    elif minor > expected[2]:
        checks.add(f"schema {ident}", "warn", f"{schema} is newer than pinned; new fields are not read")


def load_run(run: Path, checks: Checks) -> tuple[dict, dict[str, dict]]:
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    docs: dict[str, dict] = {}
    disclaimers: set[str] = set()
    versions: set[str] = set()
    for meta in manifest["commands"]:
        ident = meta["id"]
        try:
            doc = json.loads((run / meta["file"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            checks.add(
                f"output {ident}",
                "fail" if ident in ("info", "accounts") else "warn",
                f"no JSON (exit {meta['exit_code']})",
            )
            continue
        docs[ident] = doc
        command = ident.split("/")[1] if "/" in ident else ident
        if doc.get("data") is None and doc.get("error"):
            # A refusal: portable's error document carries no schema, only the error. It is
            # reported as a refusal, never treated as a broken contract.
            if ident in ("info", "accounts"):
                checks.add(f"output {ident}", "fail", doc["error"].get("message") or "refused")
            continue
        if str(doc.get("schema_version", "")).split(".")[0] != str(ENVELOPE_MAJOR) and command in PINNED:
            checks.add(f"envelope {ident}", "fail", f"envelope schema_version {doc.get('schema_version')}")
        if command in PINNED:
            _pin(command, doc.get("$schema"), checks, ident)
            if doc.get("disclaimer"):
                disclaimers.add(doc["disclaimer"])
            elif doc.get("data") is not None:
                checks.add(f"disclaimer {ident}", "fail", "a pert result without its disclaimer")
        if doc.get("as_of") not in (None, manifest["as_of"]):
            checks.add(f"as-of {ident}", "fail", f"{doc.get('as_of')} is not {manifest['as_of']}")
        if doc.get("portable_version"):
            versions.add(doc["portable_version"])
    if len(versions) > 1:
        checks.add("one portable version", "fail", ", ".join(sorted(versions)))
    if len(disclaimers) > 1:
        checks.add("one disclaimer", "warn", f"{len(disclaimers)} different disclaimers")
    manifest["_disclaimer"] = next(iter(disclaimers), None)
    manifest["_run"] = str(run)
    return manifest, docs


# --------------------------------------------------------------------------- #
# build: views
# --------------------------------------------------------------------------- #


def _basis_return(row: dict, basis: str) -> dict | None:
    for b in row.get("returns") or []:
        if b.get("basis") == basis:
            return b
    return None


def period_view(row: dict) -> dict:
    req = row.get("requested") or {}
    view: dict[str, Any] = {
        "label": row.get("label"),
        "kind": row.get("kind"),
        "from": row.get("start") or req.get("from"),
        "to": row.get("end") or req.get("to"),
        "days": row.get("days"),
        "ending_value": row.get("ending_value"),
        "accounts_holding_value": row.get("accounts_holding_value"),
        "partial": bool(row.get("partial")),
        "refusal": refusal_view(row.get("refusal")),
        "bases": {},
    }
    head = None
    for basis in BASES:
        b = _basis_return(row, basis)
        if not b:
            continue
        h = headline(b)
        view["bases"][basis] = ret_view(h)
        if basis == HEADLINE_BASIS:
            head = h
            view["return"] = ret_view(h)
            view["cumulative"] = ret_view(b.get("cumulative"))
            view["active"] = ret_view(
                b.get("active_annualized") if is_annual(h) else b.get("active_cumulative")
            )
    bm = row.get("benchmark")
    if bm:
        annual = is_annual(head)
        view["benchmark"] = {
            "label": bm.get("label"),
            "default": default_share(bm.get("label")),
            "return": ret_view(bm.get("annualized") if annual else bm.get("return")),
            "refusal": refusal_view(bm.get("refusal")),
        }
    view["disclosures"] = row.get("disclosures")
    return view


def change_view(window: dict, doc: dict | None, meta: dict | None) -> dict:
    view: dict[str, Any] = {"window": window["id"], "label": window["label"]}
    if not doc or doc.get("data") is None:
        err = (doc or {}).get("error")
        view["refusal"] = refusal_view(err) or {
            "code": None,
            "message": f"exit {(meta or {}).get('exit_code')}",
        }
        return view
    d = doc["data"]
    per = d.get("period") or {}
    beg, end = dec(d.get("beginning_value")), dec(d.get("ending_value"))
    paid = dec((d.get("flows") or {}).get("net_paid_in"))
    view.update(
        {
            "from": per.get("start"),
            "to": per.get("end"),
            "requested_from": per.get("requested_start"),
            "beginning_value": d.get("beginning_value"),
            "net_contributions": (d.get("flows") or {}).get("net_paid_in"),
            "flow_count": (d.get("flows") or {}).get("count"),
            "ending_value": d.get("ending_value"),
            "is_estimated": d.get("is_estimated"),
        }
    )
    if window.get("from") and per.get("requested_start") and per.get("start") != per.get("requested_start"):
        view["refusal"] = {
            "code": None,
            "message": f"the window from {per['requested_start']} starts before the track record began on "
            f"{per.get('start')}; a shorter period is never shown in its place, as pert periods refuses it",
            "remedy": None,
        }
        return view
    if None not in (beg, end, paid):
        with localcontext(CTX):
            view["investment_result"] = str(end - beg - paid)  # D1
    for r in d.get("returns") or []:
        if r.get("basis") == HEADLINE_BASIS:
            view["mwr"] = ret_view(r.get("mwr"))
    twr = d.get("twr") or {}

    def basis_of(group: list | None) -> dict | None:
        return next((x for x in group or [] if x and x.get("basis") == HEADLINE_BASIS), None)

    view["twr"] = ret_view(
        headline({"annualized": basis_of(twr.get("annualized")), "cumulative": basis_of(twr.get("returns"))})
    )
    return view


def _drawdown(found: dict | None, refusal: dict | None = None) -> dict:
    """pert's drawdown: depth, peak, trough and recovery. No peak means no fall from a peak."""
    found = found or {}
    return {
        "depth": found.get("depth"),
        "peak": found.get("peak"),
        "trough": found.get("trough"),
        "recovery": found.get("recovery"),
        "refusal": refusal_view(refusal),
    }


def _benchmark_default(rel: dict, months: int | None) -> dict | None:
    """How many of a row's months pert set beside Cash (0%), from its relative refusal."""
    for key in RELATIVE_FIGURES:
        ref = rel.get(f"{key}_refusal") or {}
        if ref.get("code") == BENCHMARK_DEFAULT_CODE:
            ctx = ref.get("context") or {}
            return {
                "months": ctx.get("months"),
                "of": months,
                "first": ctx.get("first"),
                "benchmark_from": ctx.get("benchmark_from"),
            }
    return None


def risk_view(doc: dict | None, *, relative: bool) -> dict:
    if not doc or doc.get("data") is None:
        return {"refusal": refusal_view((doc or {}).get("error"))}
    d = doc["data"]
    rows = []
    for row in d.get("rows") or []:
        side = {}
        for who in ("portfolio", "benchmark") if relative else ("portfolio",):
            s = row.get(who) or {}
            dd = _drawdown(s.get("drawdown"), s.get("drawdown_refusal"))
            refusals = {k: refusal_view(s.get(f"{k}_refusal")) for k in SIDE_FIGURES}
            refusals["drawdown"] = dd["refusal"]
            side[who] = {
                "deviation": s.get("deviation"),
                "downside_deviation": s.get("downside_deviation"),
                "sharpe": s.get("sharpe"),
                "sortino": s.get("sortino"),
                # The row's 36 months annualized: Calmar's numerator, at the risk basis.
                "annualized_return": s.get("annualized_return"),
                "calmar": s.get("calmar"),
                "drawdown": dd["depth"],
                "peak": dd["peak"],
                "trough": dd["trough"],
                "recovery": dd["recovery"],
                "refusal": next((r for r in refusals.values() if r), None),
                "refusals": refusals,
            }
        item = {
            "label": row.get("label"),
            "as_of": row.get("as_of"),
            "from": row.get("from"),
            "months": row.get("months_counted"),
            "is_annual_period_end": row.get("is_annual_period_end"),
            "is_estimated": row.get("is_estimated"),
            "disclosure": row.get("disclosure"),
            **side,
        }
        if relative:
            rel = row.get("relative") or {}
            item["relative"] = {
                k: rel.get(k)
                for k in (
                    *RELATIVE_FIGURES,
                    "benchmark_m_squared",
                    "active_annualized",
                    "up_months",
                    "down_months",
                    "flat_months",
                )
            }
            refusals = {k: refusal_view(rel.get(f"{k}_refusal")) for k in RELATIVE_FIGURES}
            item["relative"]["refusals"] = refusals
            item["relative"]["refusal"] = next((r for r in refusals.values() if r), None)
            item["benchmark_default"] = _benchmark_default(rel, row.get("months_counted"))
        rows.append(item)
    si = d.get("since_inception") or {}
    since = {
        "from": si.get("from"),
        "to": si.get("to"),
        "is_estimated": si.get("is_estimated"),
        "portfolio": _drawdown(si.get("portfolio"), si.get("portfolio_refusal")),
    }
    if relative:
        since["benchmark"] = _drawdown(si.get("benchmark"), si.get("benchmark_refusal"))
    return {
        "basis": d.get("basis"),
        "drawdown_periodicity": d.get("drawdown_periodicity"),
        "rows": rows,
        "since_inception_drawdown": since["portfolio"]["depth"],
        "since_inception_benchmark_drawdown": since["benchmark"]["depth"] if relative else None,
        "since_inception": since,
        "risk_free": d.get("risk_free"),
        "risk_adjusted": d.get("risk_adjusted"),
        "risk_free_disclosures": d.get("risk_free_disclosures") or [],
        "benchmark_disclosures": d.get("benchmark_disclosures") or [],
    }


def after_tax_view(doc: dict | None) -> dict:
    if not doc or doc.get("data") is None:
        return {"refusal": refusal_view((doc or {}).get("error"))}
    d = doc["data"]
    rows = []
    for row in (d.get("summary") or []) + (d.get("fiscal_years") or []):
        rows.append(
            {
                "label": row.get("label"),
                "kind": row.get("kind"),
                "before_tax": ret_view(row.get("before_tax_annualized") or row.get("before_tax_cumulative")),
                "after_tax": ret_view(headline(row.get("after_tax"))),
                "mark_to_liquidation": ret_view(headline(row.get("mark_to_liquidation"))),
                "ending_value": row.get("ending_value"),
                "taxes_by_kind": row.get("taxes_by_kind"),
                "refusal": refusal_view(row.get("refusal")),
            }
        )
    return {
        "rows": rows,
        "sheltered_accounts": d.get("sheltered_accounts") or [],
        "wash_sales_not_detected": d.get("wash_sales_not_detected") or [],
        "tax_disclaimer": d.get("tax_disclaimer"),
        "standard": d.get("standard"),
    }


def _notes(*blocks: dict | None) -> list[str]:
    out: list[str] = []
    for block in blocks:
        for key in ("notes", "footnotes", "benchmark_disclosures", "risk_free_disclosures"):
            for text in (block or {}).get(key) or []:
                if isinstance(text, str) and not text.startswith("[") and text not in out:
                    out.append(text)
    return out


def _refusals(
    level: str, account: str | None, source: str, items: list[tuple[str, dict | None]]
) -> list[dict]:
    return [
        {"level": level, "account": account, "source": source, "item": item, **ref}
        for item, ref in items
        if ref
    ]


def _risk_refusals(level: str, account: str | None, risk: dict) -> list[dict]:
    """One entry per distinct refusal in a row, naming the figures it empties unless it empties them all."""
    out: list[dict] = []
    for row in risk.get("rows") or []:
        cells: list[tuple[str, dict | None]] = []
        for who in ("portfolio", "benchmark"):
            side = row.get(who)
            if side is None:
                continue
            prefix = "" if who == "portfolio" else "benchmark "
            cells += [(prefix + SIDE_FIGURES[k], ref) for k, ref in side["refusals"].items()]
        if row.get("relative") is not None:
            cells += [(RELATIVE_FIGURES[k], ref) for k, ref in row["relative"]["refusals"].items()]
        grouped: dict[tuple, tuple[dict, list[str]]] = {}
        for name, ref in cells:
            if ref:
                grouped.setdefault((ref.get("code"), ref.get("message")), (ref, []))[1].append(name)
        for ref, names in grouped.values():
            item = row["label"] if len(names) == len(cells) else f"{row['label']}: {', '.join(names)}"
            out += _refusals(level, account, "risk", [(item, ref)])
    since = risk.get("since_inception") or {}
    for who, name in (("portfolio", "max drawdown"), ("benchmark", "benchmark max drawdown")):
        ref = (since.get(who) or {}).get("refusal")
        out += _refusals(level, account, "risk", [(f"Since inception: {name}", ref)])
    out += _refusals(level, account, "risk", [("all", risk.get("refusal"))])
    return out


def level_view(level: str, account: str | None, docs: dict, manifest: dict, *, relative: bool) -> dict:
    periods_doc = docs.get(f"{level}/periods")
    pdata = (periods_doc or {}).get("data") or {}
    summary_rows = [period_view(r) for r in pdata.get("summary") or []]
    years = [period_view(r) for r in pdata.get("fiscal_years") or []]
    meta_by_id = {m["id"]: m for m in manifest["commands"]}
    changes = [
        change_view(w, docs.get(f"{level}/mwr/{w['id']}"), meta_by_id.get(f"{level}/mwr/{w['id']}"))
        for w in manifest["windows"]
    ]
    risk = risk_view(docs.get(f"{level}/risk"), relative=relative)
    after = after_tax_view(docs.get(f"{level}/after-tax")) if manifest.get("after_tax") else None
    by_label = {r["label"]: r for r in summary_rows + years}
    for row in (after or {}).get("rows") or []:
        same = by_label.get(row["label"])
        if same and same.get("return"):
            row["before_tax"] = same["return"]
    refusals = _refusals(
        level, account, "periods", [(r["label"], r["refusal"]) for r in summary_rows + years]
    )
    refusals += _refusals(level, account, "mwr", [(c["label"], c.get("refusal")) for c in changes])
    if periods_doc is None or periods_doc.get("data") is None:
        refusals += _refusals(
            level, account, "periods", [("all", refusal_view((periods_doc or {}).get("error")))]
        )
    refusals += _risk_refusals(level, account, risk)
    si = next((r for r in summary_rows if r["kind"] == "since_inception"), None)
    if relative and risk.get("since_inception"):
        # The since-inception drawdown spans the since-inception period, so pert's benchmark
        # label for that period says whether Cash (0%) stood beside some of it.
        risk["since_inception"]["benchmark_default"] = ((si or {}).get("benchmark") or {}).get("default")
    return {
        "level": "portfolio" if level == "portfolio" else "account",
        "account": account,
        "track_records": pdata.get("track_records"),
        "periods": summary_rows,
        "fiscal_years": years,
        "change_in_value": changes,
        "risk": risk,
        "after_tax": after,
        "disclosures": (si or {}).get("disclosures"),
        "notes": _notes(pdata, (docs.get(f"{level}/risk") or {}).get("data")),
        "benchmark_disclosures": pdata.get("benchmark_disclosures") or [],
        "refusals": refusals,
    }


# --------------------------------------------------------------------------- #
# build: charts
# --------------------------------------------------------------------------- #


def _period_rows(docs: dict, level: str) -> dict[str, dict]:
    pdata = (docs.get(f"{level}/periods") or {}).get("data") or {}
    return {r["label"]: r for r in (pdata.get("summary") or []) + (pdata.get("fiscal_years") or [])}


def _chart_disagreements(kind: str, data: dict, level: str, docs: dict) -> list[str]:
    """Where a chart's plotted figure is not its table's: every figure must be pert's, twice."""
    found: list[str] = []
    rows = _period_rows(docs, level)

    def table_value(label: str, basis: str, annualized: bool) -> str | None:
        b = _basis_return(rows[label], basis) or {}
        return ((b.get("annualized") if annualized else b.get("cumulative")) or {}).get("value")

    if kind == "growth":
        si = next((r for r in rows.values() if r.get("kind") == "since_inception"), None)
        if si is not None:
            value = dec(table_value(si["label"], data["basis"], False))
            if value is None or abs(dec(data["cumulative"]) - value) > CHART_TOLERANCE:
                found.append(f"growth ends at {data['cumulative']}, since inception is {value}")
    elif kind in ("trailing", "calendar"):
        for group in data.get("groups") or []:
            if group.get("portfolio") is None or group["label"] not in rows:
                continue
            value = table_value(group["label"], data["basis"], bool(group.get("is_annualized")))
            if group["portfolio"] != value:
                found.append(f"{kind} {group['label']}: {group['portfolio']} against {value}")
    elif kind == "monthly":
        for row in data.get("rows") or []:
            if row.get("year_return") is None or row["label"] not in rows:
                continue
            value = table_value(row["label"], data["basis"], False)
            if row["year_return"] != value:
                found.append(f"monthly {row['label']}: {row['year_return']} against {value}")
    elif kind == "drawdown":
        risk = (docs.get(f"{level}/risk") or {}).get("data") or {}
        since = (risk.get("since_inception") or {}).get("portfolio") or {}
        if (
            risk.get("basis") == data["basis"]
            and since.get("depth") is not None
            and data["deepest"]["depth"] != since["depth"]
        ):
            found.append(f"drawdown {data['deepest']['depth']} against {since['depth']}")
    elif kind == "allocation":
        alloc = ((docs.get("portfolio/summary") or {}).get("data") or {}).get("allocation") or {}
        weights = {c["asset_class"]: c.get("weight") for c in alloc.get("classes") or []}
        for row in data.get("rows") or []:
            if row["asset_class"] in weights and row["weight"] != weights[row["asset_class"]]:
                found.append(f"allocation {row['asset_class']}: {row['weight']} against T-9")
    return found


def chart_view(level: str, docs: dict, manifest: dict, checks: Checks) -> dict | None:
    """pert chart's files for *level*: each checked against its checksum and its table.

    A chart is embedded only when its file is the one pert wrote and every figure it plots is the
    figure its table shows. Anything else is reported in T-20 and the chart is left out.
    """
    if not manifest.get("charts"):
        return None
    doc = docs.get(f"{level}/chart")
    if doc is None:
        return {
            "refusal": {"code": None, "message": "pert chart gave no answer", "remedy": None},
            "charts": [],
        }
    if doc.get("data") is None:
        return {"refusal": refusal_view(doc.get("error")), "charts": []}
    run = Path(manifest["_run"])
    items: list[dict] = []
    disagreements: list[str] = []
    for chart in doc["data"].get("charts") or []:
        kind = chart["kind"]
        item = {
            "kind": kind,
            "title": chart["title"],
            "path": None,
            "sha256": chart.get("sha256"),
            "refusal": refusal_view(chart.get("refusal")),
        }
        if chart.get("refusal") is None:
            rel = f"charts/{level}/{kind}.svg"
            try:
                written = (run / rel).read_bytes()
            except OSError:
                written = None
            if written is None or hashlib.sha256(written).hexdigest() != chart.get("sha256"):
                checks.add(f"chart {level}/{kind}", "warn", "the file is missing or changed since collect")
            else:
                wrong = _chart_disagreements(kind, chart.get("data") or {}, level, docs)
                if wrong:
                    disagreements += wrong
                else:
                    item["path"] = rel
        items.append(item)
    drawn = sum(1 for i in items if i["path"])
    checks.add(
        f"charts agree with the tables, {level}",
        "fail" if disagreements else "ok",
        "; ".join(disagreements) or f"{drawn} chart(s) embedded",
    )
    return {"refusal": None, "charts": items}


def _chart_refusals(level: str, account: str | None, view: dict | None) -> list[dict]:
    if view is None:
        return []
    items = [("all", view["refusal"])] + [(c["kind"], c["refusal"]) for c in view["charts"]]
    return _refusals(level, account, "chart", items)


def build_summary(manifest: dict, docs: dict, checks: Checks) -> dict:
    info = (docs.get("info") or {}).get("data") or {}
    acct_rows = {r["name"]: r for r in ((docs.get("accounts") or {}).get("data") or {}).get("rows") or []}
    portfolio = level_view("portfolio", None, docs, manifest, relative=True)
    summary_data = (docs.get("portfolio/summary") or {}).get("data") or {}
    portfolio["allocation"] = summary_data.get("allocation")
    portfolio["allocation_refusal"] = refusal_view(summary_data.get("allocation_refusal"))
    portfolio["valuation"] = summary_data.get("valuation")
    portfolio["supplemental_net_of_all_costs"] = summary_data.get("supplemental")
    summary_notes = _notes(summary_data)
    portfolio["notes"] = summary_notes + [n for n in portfolio["notes"] if n not in summary_notes]
    portfolio["charts"] = chart_view("portfolio", docs, manifest, checks)
    portfolio["refusals"] += _chart_refusals("portfolio", None, portfolio["charts"])

    def ending(view: dict) -> str | None:
        si = next((r for r in view["periods"] if r["kind"] == "since_inception"), None)
        if si and si.get("ending_value"):
            return si["ending_value"]
        si_change = next((c for c in view["change_in_value"] if c["window"] == "since_inception"), None)
        return (si_change or {}).get("ending_value")

    total = dec(ending(portfolio))
    last = info.get("last_valuation")
    if last and last < manifest["as_of"]:
        checks.add(
            "valued through the report date",
            "warn",
            f"the last valuation is {last}, before {manifest['as_of']}: run `pt value` through the "
            "report date, or report as of the last valuation",
        )
    accounts = []
    for a in manifest["accounts"]:
        level = f"account-{a['account_id']}"
        view = level_view(level, a["name"], docs, manifest, relative=False)
        view["charts"] = chart_view(level, docs, manifest, checks)
        view["refusals"] += _chart_refusals(level, a["name"], view["charts"])
        row = acct_rows.get(a["name"], {})
        value = dec(ending(view))
        share = None
        if value is not None and total:
            with localcontext(CTX):
                share = str(value / total)  # D2
        view.update(
            {
                "account_id": a["account_id"],
                "type": row.get("account_type"),
                "custodian": row.get("custodian"),
                "status": row.get("status"),
                "ending_value": str(value) if value is not None else None,
                "share_of_total": share,
            }
        )
        accounts.append(view)
    values = [dec(a["ending_value"]) for a in accounts]
    if total is not None and accounts and None not in values and len(accounts) == len(acct_rows):
        with localcontext(CTX):
            gap = sum(values) - total  # D3: a check, never a reported figure
        status = "ok" if abs(gap) <= Decimal("0.01") else "warn"
        checks.add("accounts sum to the portfolio", status, f"difference {gap}")
    refusals = portfolio["refusals"] + [r for a in accounts for r in a["refusals"]]
    for meta in manifest["commands"]:
        if meta["exit_code"] != 0 and not any(r["source"] in meta["id"] for r in refusals):
            refusals.append(
                {
                    "level": meta["level"],
                    "account": meta.get("account"),
                    "source": meta["id"],
                    "item": "command",
                    "code": None,
                    "message": f"exit {meta['exit_code']}",
                    "remedy": None,
                }
            )

    def value_of(rv: dict | None) -> str | None:
        return (rv or {}).get("value")

    gross_same = all(
        value_of(r["bases"].get("gross_of_fees")) == value_of(r["bases"].get("net_of_external_costs_only"))
        for r in portfolio["periods"] + portfolio["fiscal_years"]
        if r["bases"]
    )  # D4: a presentation choice, not a figure
    return {
        "schema": REPORT_SCHEMA,
        "generator": {
            "skill": "portfolio-analytics",
            "version": skill_version(),
            "script": "performance_report.py",
        },
        "portfolio": {
            "name": info.get("portfolio_name") or manifest.get("port"),
            "description": info.get("description"),
            "base_currency": info.get("base_currency"),
            "inception_date": info.get("inception_date"),
            "fiscal_year_end": info.get("fiscal_year_end"),
            "last_valuation": info.get("last_valuation"),
        },
        "as_of": manifest["as_of"],
        "estimate": manifest.get("estimate"),
        "portable_version": (docs.get("info") or {}).get("portable_version")
        or manifest["versions"].get("pert"),
        "headline_basis": HEADLINE_BASIS,
        "gross_equals_net_of_external_costs_only": gross_same,
        "total_portfolio": portfolio,
        "accounts": accounts,
        "refusals": refusals,
        "checks": checks.items,
        "disclaimer": manifest.get("_disclaimer"),
        "commands": [
            {
                k: m.get(k)
                for k in ("id", "argv", "exit_code", "schema", "schema_version", "generated_at", "file")
            }
            for m in manifest["commands"]
        ],
    }


# --------------------------------------------------------------------------- #
# build: against the IPS (section 12)
# --------------------------------------------------------------------------- #


class IpsError(ValueError):
    pass


def read_ips(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise IpsError(f"cannot read the IPS {path}: {exc}") from exc
    if not str(doc.get("schema", "")).startswith(IPS_SCHEMA_MAJOR):
        raise IpsError(
            f"{path.name} is {doc.get('schema')!r}, not ips/1.x: give the ips.json that investment-policy's "
            "`ips_tool.py validate --json-out` writes"
        )
    for key in ("document", "return_objective", "risk", "saa", "benchmark"):
        if key not in doc:
            raise IpsError(f"{path.name} has no {key!r}: it is not a whole IPS")
    return doc


def _within(value: Any, bound: Any, *, ceiling: bool = True) -> str:
    v, b = dec(value), dec(bound)
    if v is None or b is None:
        return "Not measured"
    return "Within" if (v <= b if ceiling else v >= b) else "Breaches"  # D5: a comparison only


def _current_benchmark(periods: list[dict]) -> str | None:
    """The benchmark beside the latest days: the shortest period's label, after its last change."""
    for row in periods:
        label = (row.get("benchmark") or {}).get("label")
        if label:
            return label.split(" then ")[-1]
    return None


def ips_view(ips: dict, path: Path, portfolio: dict, as_of: str) -> dict:
    """The portfolio set against its IPS. Every figure is pert's or the IPS's own; the only work
    here is comparing one with the other (D5). Nothing is linked and nothing is re-derived."""
    d, ro, bmk = ips["document"], ips["return_objective"], ips["benchmark"]
    raw = path.read_bytes()
    view: dict[str, Any] = {
        "file": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "source_sha256": ips.get("source", {}).get("sha256") if isinstance(ips.get("source"), dict) else None,
        "schema": ips["schema"],
        "version": d.get("version"),
        "status": d.get("status"),
        "effective_from": d.get("effective_from"),
        "next_review": d.get("next_review"),
    }
    # The benchmark.
    current = _current_benchmark(portfolio.get("periods") or [])
    if current is None:
        verdict = "Not measured"
    elif current == DEFAULT_BENCHMARK:
        verdict = "Differs: no benchmark is assigned"
    else:
        verdict = "Same" if current == bmk.get("name") else "Differs"
    view["benchmark"] = {"ips": bmk.get("name"), "assigned": current, "result": verdict}
    # Allocation against the SAA, its tactical ranges and corridors.
    alloc = portfolio.get("allocation") or {}
    held = {c["asset_class"]: c for c in alloc.get("classes") or []}
    rows = []
    for row in ips["saa"]:
        c = held.get(row["class"])
        lo, hi = row["range"]
        weight = (c or {}).get("weight")
        if c is None:
            in_range = "Not measured"
        else:
            in_range = "Inside" if dec(lo) <= dec(weight) <= dec(hi) else "Outside"
        stored = (c or {}).get("target")
        if stored is None:
            target_status = "Not in the .port's policy"
        elif dec(stored) == dec(row["target"]):
            target_status = "The SAA"
        elif dec(lo) <= dec(stored) <= dec(hi):
            target_status = "A tilt inside the range"
        else:
            target_status = "Outside the range"
        band = (c or {}).get("band")
        rows.append(
            {
                "class": row["class"],
                "saa": row["target"],
                "range": [lo, hi],
                "corridor": row["corridor"],
                "stored_target": stored,
                "stored_band": band,
                "weight": weight,
                "weight_in_range": in_range,
                "target": target_status,
                "band_is_corridor": None if band is None else dec(band) == dec(row["corridor"]),
            }
        )
    extra = sorted(set(held) - {r["class"] for r in ips["saa"]})
    view["allocation"] = {
        "as_of": alloc.get("as_of"),
        "rows": rows,
        "classes_not_in_ips": extra,
        "refusal": portfolio.get("allocation_refusal") if not alloc else None,
    }
    # Limits: the ex-post ones pert measures; ex-ante ones belong to po and risky.
    risk = portfolio.get("risk") or {}
    latest = next((r for r in reversed(risk.get("rows") or []) if r.get("as_of") == as_of), None)
    side = (latest or {}).get("portfolio") or {}
    rel = (latest or {}).get("relative") or {}
    limits = []
    for i, lim in enumerate(ips["risk"].get("limits") or []):
        item: dict[str, Any] = {
            "index": i,
            "measure": lim["measure"],
            "view": lim["view"],
            "tool": lim["tool"],
            "bound": lim.get("value") or lim.get("amount"),
            "in_dollars": "value" not in lim,
            "action": lim.get("action"),
            "value": None,
            "result": None,
            "reason": None,
        }
        if lim["view"] != "ex_post":
            item["result"] = "Not measured here"
            item["reason"] = f"ex ante: measured on the book by {lim['tool']}, not by pert"
        elif latest is None and lim["measure"] in ("volatility", "tracking_error"):
            item["result"] = "Not measured"
            item["reason"] = f"pert risk has no 36-month row ending {as_of}"
        elif lim["measure"] == "volatility":
            item["value"] = side.get("deviation")
            ref = (side.get("refusals") or {}).get("deviation")
            item["result"] = _within(item["value"], item["bound"])
            item["reason"] = (ref or {}).get("message")
        elif lim["measure"] == "tracking_error":
            if latest.get("benchmark_default"):
                item["result"] = "Not measured"
                item["reason"] = f"some of the 36 months stood beside {DEFAULT_BENCHMARK}"
            else:
                item["value"] = rel.get("tracking_error")
                item["result"] = _within(item["value"], item["bound"])
                item["reason"] = ((rel.get("refusals") or {}).get("tracking_error") or {}).get("message")
        elif lim["measure"] == "max_drawdown":
            periodicity = risk.get("drawdown_periodicity")
            if "value" not in lim:  # a bound in dollars is never set beside pert's fraction
                item["result"] = "Not measured"
                item["reason"] = "the IPS states it in dollars: `ips_tool.py check` measures it"
            elif lim.get("frequency") and periodicity and lim["frequency"] != periodicity:
                item["result"] = "Not measured"
                item["reason"] = (
                    f"the IPS states a {lim['frequency']} drawdown; pert measured it {periodicity}"
                )
            else:
                depth = risk.get("since_inception_drawdown")
                item["value"] = depth
                magnitude = None if depth is None else str(abs(dec(depth)))
                item["result"] = _within(magnitude, item["bound"])
                item["reason"] = None if depth is not None else "pert gives no since-inception drawdown"
        else:
            item["result"] = "Not measured"
            item["reason"] = "pert has no figure for this measure"
        limits.append(item)
    view["limits"] = {"basis": risk.get("basis"), "months_to": as_of, "rows": limits}
    # The return earned, beside the return required: never linked, never a test of the IPS.
    basis = ro.get("basis") or {}
    comparable = basis.get("real") is False and basis.get("after_tax") is False
    fee = HEADLINE_BASIS if basis.get("net_of_fees", True) else "gross_of_fees"
    earned = []
    for row in portfolio.get("periods") or []:
        rv = (row.get("bases") or {}).get(fee)
        if not rv or not rv.get("annualized"):
            continue  # under a year, pert does not annualize, and neither is it set beside a rate
        earned.append(
            {
                "period": row["label"],
                "from": row.get("from"),
                "to": row.get("to"),
                "return": rv["value"],
                "basis": fee,
                "relation": None
                if not comparable
                else ("Above" if dec(rv["value"]) >= dec(ro["required"]) else "Below"),
            }
        )
    view["return"] = {
        "required": ro.get("required"),
        "basis": basis,
        "comparable": comparable,
        "reason": None
        if comparable
        else "the IPS's required return is "
        + ", ".join(w for w, on in (("real", basis.get("real")), ("after tax", basis.get("after_tax"))) if on)
        + "; pert's time-weighted returns are nominal and before tax",
        "rows": earned,
    }
    return view


def _ips_section(v: dict | None) -> list[str]:
    L = ["## 12. Against the investment policy statement", ""]
    if not v:
        return L + ["Not presented: no IPS was given (`build --ips`).", ""]
    L += [
        f"IPS {v['version']} ({v['status']}), effective {v['effective_from']}, next review "
        f"{v.get('next_review') or NULL}: `{v['file']}`, SHA-256 `{v['sha256']}`"
        + (f", from the IPS file with SHA-256 `{v['source_sha256']}`." if v.get("source_sha256") else "."),
        "",
    ]
    if v["status"] != "final":
        L += ["The IPS is a draft: its limits and allocation are proposals until the owner approves it.", ""]
    b = v["benchmark"]
    L += [
        "**T-22 The benchmark the IPS names, and the one assigned**",
        "",
        *table(
            ["IPS benchmark", "Assigned in the .port", "Result"],
            [[b["ips"] or NULL, b["assigned"] or NULL, b["result"]]],
            ["l", "l", "l"],
        ),
        "",
    ]
    a = v["allocation"]
    L += [
        "**T-23 Allocation against the SAA, its tactical ranges and corridors, on "
        f"{a.get('as_of') or NULL}**",
        "",
    ]
    L += table(
        [
            "Class",
            "SAA",
            "Range",
            "Corridor ±",
            "Stored target",
            "Stored band ±",
            "Weight",
            "Weight in range",
            "Stored target is",
        ],
        [
            [
                r["class"],
                fmt_rate(r["saa"]),
                f"{fmt_rate(r['range'][0])} to {fmt_rate(r['range'][1])}",
                fmt_rate(r["corridor"]),
                fmt_rate(r["stored_target"]),
                fmt_rate(r["stored_band"])
                + ("" if r["band_is_corridor"] in (None, True) else " (not the corridor)"),
                fmt_rate(r["weight"]),
                r["weight_in_range"],
                r["target"],
            ]
            for r in a["rows"]
        ],
        ["l", "r", "r", "r", "r", "r", "r", "l", "l"],
    )
    if a["classes_not_in_ips"]:
        L += ["", f"Classes held but not in the IPS: {', '.join(a['classes_not_in_ips'])}."]
    lim = v["limits"]
    L += [
        "",
        f"**T-24 The IPS's risk limits, on pert's figures to {lim['months_to']} "
        f"({BASIS_LABEL.get(lim.get('basis') or '', lim.get('basis') or NULL).lower()})**",
        "",
        *table(
            ["Limit", "Measure", "View", "Tool", "IPS bound", "pert", "Result", "Note"],
            [
                [
                    r["index"] + 1,
                    r["measure"].replace("_", " "),
                    r["view"].replace("_", " "),
                    r["tool"],
                    fmt_rate(r["bound"]) if not r["in_dollars"] else f"${dec(r['bound']):,.2f}",
                    fmt_rate(r["value"]),
                    r["result"],
                    r["reason"] or "",
                ]
                for r in lim["rows"]
            ],
            ["r", "l", "l", "l", "r", "r", "l", "l"],
        ),
        "",
        "A drawdown is set against the IPS by its depth, since inception. Volatility and tracking error are "
        "the three-year figures from 36 monthly returns, annualized, as T-6 and T-7 show them.",
        "",
    ]
    ret = v["return"]
    L += ["**T-25 Returns earned, set beside the IPS's required return**", ""]
    if not ret["rows"]:
        L += ["Not presented: no period longer than a year has an annualized return.", ""]
    else:
        L += table(
            ["Period", "From", "To", "Time-weighted return, ann.", "Required return", "Earned is"],
            [
                [
                    r["period"],
                    r.get("from") or NULL,
                    r.get("to") or NULL,
                    fmt_rate(r["return"]),
                    fmt_rate(ret["required"]),
                    r["relation"] or "Not compared",
                ]
                for r in ret["rows"]
            ],
            ["l", "l", "l", "r", "r", "l"],
        )
        L += [""]
        if not ret["comparable"]:
            L += [f"Not compared: {ret['reason']}.", ""]
    L += [
        "The required return is what the IPS's goals need from here on; the returns are what the portfolio "
        "earned over past windows. They are set side by side for reference only: neither is linked to the "
        "other, and a past return above or below the requirement is not a test of the IPS.",
        "",
    ]
    return L


# --------------------------------------------------------------------------- #
# build: Markdown
# --------------------------------------------------------------------------- #

TRAILING = ("quarter_to_date", "year_to_date", "trailing", "since_inception", "month_to_date")


def _note(view: dict) -> str:
    parts = []
    if view.get("refusal"):
        parts.append(view["refusal"].get("code") or "refused")
    if view.get("partial"):
        parts.append("partial")
    bm = view.get("benchmark") or {}
    if bm.get("refusal"):
        parts.append("benchmark: " + (bm["refusal"].get("code") or "refused"))
    elif bm.get("default"):
        parts.append(f"benchmark: {bm.get('label')}")
    return "; ".join(parts)


def _cash_rows(rows: list[dict]) -> bool:
    return any((r.get("benchmark") or {}).get("default") for r in rows)


def _legend(show: bool) -> list[str]:
    return [CASH_LEGEND, ""] if show else []


def _periods_table(rows: list[dict], *, relative: bool) -> list[str]:
    head = ["Period", "From", "To", "Return (TWR, net of fees)"]
    if relative:
        head += ["Benchmark", "Active"]
    head += ["Ending value", "Accounts", "Note"]
    body = []
    for r in rows:
        line = [r["label"], r.get("from") or NULL, r.get("to") or NULL, fmt_return(r.get("return"))]
        if relative:
            bm = r.get("benchmark") or {}
            cash = bool(bm.get("default"))
            line += [marked(fmt_return(bm.get("return")), cash), marked(fmt_return(r.get("active")), cash)]
        acct = r.get("accounts_holding_value")
        line += [fmt_money(r.get("ending_value")), NULL if acct is None else acct, _note(r)]
        body.append(line)
    return table(head, body, ["l", "l", "l"] + ["r"] * (len(head) - 4) + ["l"])


def _bases_table(rows: list[dict], gross_same: bool) -> list[str]:
    bases = [b for b in BASES if not (gross_same and b == "net_of_external_costs_only")]
    head = ["Period"] + [
        "Gross of fees = net of external costs only"
        if (gross_same and b == "gross_of_fees")
        else BASIS_LABEL[b]
        for b in bases
    ]
    body = [[r["label"]] + [fmt_return(r["bases"].get(b)) for b in bases] for r in rows if r["bases"]]
    return table(head, body)


def _change_table(changes: list[dict], account: str | None = None) -> list[str]:
    head = (["Account"] if account is not None else []) + [
        "Window",
        "From",
        "To",
        "Beginning value",
        "Net contributions",
        "Investment result",
        "Ending value",
        "MWR, net of fees",
        "TWR, net of fees",
    ]
    body = []
    for c in changes:
        lead = [account] if account is not None else []
        if c.get("refusal"):
            body.append(lead + [c["label"]] + [NULL] * 8)
            continue
        body.append(
            lead
            + [
                c["label"],
                c.get("from") or NULL,
                c.get("to") or NULL,
                fmt_money(c.get("beginning_value")),
                fmt_money(c.get("net_contributions")),
                fmt_money(c.get("investment_result")),
                fmt_money(c.get("ending_value")),
                fmt_return(c.get("mwr")),
                fmt_return(c.get("twr")),
            ]
        )
    lead = 1 if account is None else 2
    return table(head, body, ["l"] * (lead + 2) + ["r"] * (len(head) - lead - 2))


def _codes(refusals: list[dict | None]) -> list[str]:
    out: list[str] = []
    for ref in refusals:
        if ref and ref.get("code") and ref["code"] not in out:
            out.append(ref["code"])
    return out


def _cash_note(row: dict) -> list[str]:
    bd = row.get("benchmark_default")
    if not bd:
        return []
    n, of = bd.get("months"), bd.get("of")
    if n is None or of is None:
        return [f"benchmark: {DEFAULT_BENCHMARK} in some months"]
    return [f"benchmark: {n} of {of} months {DEFAULT_BENCHMARK}"]


def _side_cells(side: dict, cash: bool) -> list[str]:
    """pert's order: deviation, downside deviation, Sharpe, Sortino, drawdown, Calmar (ADR 0051, 0065)."""
    cells = [
        fmt_rate(side.get("deviation")),
        fmt_rate(side.get("downside_deviation")),
        fmt_ratio(side.get("sharpe")),
        fmt_ratio(side.get("sortino")),
        fmt_rate(side.get("drawdown")),
        fmt_ratio(side.get("calmar")),
    ]
    return [marked(c, cash) for c in cells]


SIDE_HEAD = ["Std dev, 3 yr", "Downside deviation", "Sharpe", "Sortino", "Max drawdown", "Calmar"]


def _risk_table(risk: dict) -> tuple[list[str], bool]:
    """T-6: each period's figures for the portfolio, then the benchmark's, computed the same way."""
    head = ["Period", "As of", "Months", "Series", *SIDE_HEAD, "Note"]
    body = []
    cash_any = False
    for r in risk.get("rows") or []:
        lead = [r["label"], r.get("as_of") or NULL, NULL if r.get("months") is None else r["months"]]
        mine = r["portfolio"]
        body.append(
            [
                *lead,
                "Portfolio",
                *_side_cells(mine, False),
                "; ".join(_codes(list(mine["refusals"].values()))),
            ]
        )
        theirs = r.get("benchmark")
        if theirs is None:
            continue
        cash = bool(r.get("benchmark_default"))
        cells = _side_cells(theirs, cash)
        cash_any = cash_any or any(c.endswith(CASH_MARK) for c in cells)
        note = _cash_note(r) + _codes(list(theirs["refusals"].values()))
        body.append([*lead, "Benchmark", *cells, "; ".join(note)])
    return table(head, body, ["l", "l", "r", "l"] + ["r"] * len(SIDE_HEAD) + ["l"]), cash_any


def _relative_table(risk: dict) -> tuple[list[str], bool]:
    """T-7: the portfolio against its benchmark over the same 36 months (ADR 0054, 0065)."""
    head = [
        "Period",
        "As of",
        "Tracking error",
        "Info ratio",
        "Up capture",
        "Down capture",
        "Beta",
        "Jensen's alpha",
        "Treynor",
        "M²",
        "Benchmark M²",
        "Note",
    ]
    body = []
    cash_any = False
    for r in risk.get("rows") or []:
        rel = r.get("relative") or {}
        cash = bool(r.get("benchmark_default"))
        bm_m2 = marked(fmt_rate(rel.get("benchmark_m_squared")), cash)
        cash_any = cash_any or bm_m2.endswith(CASH_MARK)
        body.append(
            [
                r["label"],
                r.get("as_of") or NULL,
                fmt_rate(rel.get("tracking_error")),
                fmt_ratio(rel.get("information_ratio")),
                fmt_ratio(rel.get("up_capture")),
                fmt_ratio(rel.get("down_capture")),
                fmt_ratio(rel.get("beta")),
                fmt_rate(rel.get("jensens_alpha")),
                fmt_rate(rel.get("treynor")),
                fmt_rate(rel.get("m_squared")),
                bm_m2,
                "; ".join(_cash_note(r) + _codes(list((rel.get("refusals") or {}).values()))),
            ]
        )
    return table(head, body, ["l", "l"] + ["r"] * (len(head) - 3) + ["l"]), cash_any


ARITHMETIC_NOTE = (
    "Jensen's alpha, Treynor and M² are arithmetic annualized figures, not compounded returns: set them "
    "beside each other, not beside the time-weighted returns in T-2 (portable ADR 0065)."
)


def _drawdown_cells(dd: dict | None) -> list[str]:
    """Depth, peak, trough and recovery, in pert's words when there was no fall or no recovery."""
    dd = dd or {}
    if dd.get("depth") is None:
        return [NULL] * 4
    if not dd.get("peak") or not dd.get("trough"):
        return [fmt_rate(dd["depth"]), NULL, NULL, "no fall from a peak"]
    return [fmt_rate(dd["depth"]), dd["peak"], dd["trough"], dd.get("recovery") or "not recovered"]


def _drawdown_heading(risk: dict) -> str:
    daily = risk.get("drawdown_periodicity") == "daily"
    return "read at every valuation day" if daily else "read at month-end closes"


def _drawdown_table(risk: dict) -> tuple[list[str], bool]:
    """The portfolio's and the benchmark's drawdowns for each T-6 row pert measured, then since inception."""
    head = ["Window", "From", "To", "Series", "Max drawdown", "Peak", "Trough", "Recovered"]
    body: list[list[str]] = []
    cash_any = False

    def add(label: str, start: str | None, end: str | None, mine: dict, theirs: dict | None, cash: bool):
        nonlocal cash_any
        body.append([label, start or NULL, end or NULL, "Portfolio", *_drawdown_cells(mine)])
        if theirs is not None:
            cells = _drawdown_cells(theirs)
            cells[0] = marked(cells[0], cash)
            cash_any = cash_any or (cash and cells[0] != NULL)
            body.append([label, start or NULL, end or NULL, "Benchmark", *cells])

    for r in risk.get("rows") or []:
        mine = {k: r["portfolio"].get(k) for k in ("peak", "trough", "recovery")}
        mine["depth"] = r["portfolio"].get("drawdown")
        b = r.get("benchmark")
        theirs = None
        if b is not None:
            theirs = {k: b.get(k) for k in ("peak", "trough", "recovery")}
            theirs["depth"] = b.get("drawdown")
        if mine["depth"] is None and (theirs or {}).get("depth") is None:
            continue
        add(
            f"3 yr to {r.get('as_of')}",
            r.get("from"),
            r.get("as_of"),
            mine,
            theirs,
            bool(r.get("benchmark_default")),
        )
    si = risk.get("since_inception") or {}
    if si:
        add(
            "Since inception",
            si.get("from"),
            si.get("to"),
            si.get("portfolio") or {},
            si.get("benchmark"),
            bool(si.get("benchmark_default")),
        )
    return table(head, body, ["l", "l", "l", "l", "r", "l", "l", "l"]), cash_any


def _key_figures(s: dict) -> list[str]:
    p = s["total_portfolio"]
    by_kind = {r["kind"] if r["kind"] != "trailing" else f"t{r['label']}": r for r in p["periods"]}
    rows = []
    si = by_kind.get("since_inception") or {}
    rows.append(
        ["Ending value", f"{fmt_money(si.get('ending_value'))} {s['portfolio'].get('base_currency') or ''}"]
    )
    for key, label in (
        ("quarter_to_date", "Quarter to date"),
        ("year_to_date", "Year to date"),
        ("t1 year", "1 year"),
        ("since_inception", "Since inception"),
    ):
        r = by_kind.get(key)
        if not r:
            continue
        bm = r.get("benchmark") or {}
        cash = bool(bm.get("default"))
        rows.append(
            [
                f"{label}: TWR net of fees / benchmark / active",
                f"{fmt_return(r.get('return'))} / {marked(fmt_return(bm.get('return')), cash)} / "
                f"{marked(fmt_return(r.get('active')), cash)}",
            ]
        )
    si_change = next((c for c in p["change_in_value"] if c["window"] == "since_inception"), {})
    rows.append(
        [
            "Since inception: MWR beside TWR, net of fees",
            f"{fmt_return(si_change.get('mwr'))} beside {fmt_return(si_change.get('twr'))}",
        ]
    )
    annual = [r for r in (p["risk"].get("rows") or []) if r.get("is_annual_period_end")]
    if annual:
        r = annual[-1]
        risk_basis = BASIS_LABEL.get(p["risk"].get("basis"), NULL).lower()
        rows.append(
            [
                f"Risk at {r['label']} ({risk_basis}): std dev, 3 yr / Sharpe / Sortino / max drawdown",
                f"{fmt_rate(r['portfolio']['deviation'])} / {fmt_ratio(r['portfolio']['sharpe'])} / "
                f"{fmt_ratio(r['portfolio']['sortino'])} / {fmt_rate(r['portfolio']['drawdown'])}",
            ]
        )
        rel = r.get("relative") or {}
        rows.append(
            [
                f"Relative at {r['label']}: tracking error / information ratio / beta / Jensen's alpha",
                f"{fmt_rate(rel.get('tracking_error'))} / {fmt_ratio(rel.get('information_ratio'))} / "
                f"{fmt_ratio(rel.get('beta'))} / {fmt_rate(rel.get('jensens_alpha'))}",
            ]
        )
    alloc = p.get("allocation") or {}
    outside = [
        c["asset_class"] for c in alloc.get("classes") or [] if c.get("status") not in ("inside", None)
    ]
    if alloc:
        rows.append(["Allocation classes outside their bands", ", ".join(outside) or "none"])
    rows.append(["Refusals (periods or figures not measured)", str(len(s["refusals"]))])
    return table(["Figure", "Value"], rows, ["l", "r"])


def render_markdown(s: dict, chart_prefix: str = ".") -> str:
    """The report. *chart_prefix* is the collect folder, relative to the report's own folder."""
    p, port = s["total_portfolio"], s["portfolio"]
    gen = s["generator"]
    figures = [0]

    def figure(view: dict, kind: str) -> list[str]:
        """F-n: pert's chart, embedded; or why there is none, in its place (portable ADR 0066)."""
        charts = view.get("charts")
        if charts is None:
            return []
        item = next((c for c in charts["charts"] if c["kind"] == kind), None)
        if item is None and charts.get("refusal") is None:
            return []
        figures[0] += 1
        title = (item or {}).get("title") or f"{kind.capitalize()} chart"
        if item is None or item["path"] is None:
            why = (item or {}).get("refusal") or charts.get("refusal")
            reason = (why or {}).get("message") or "the file or its figures do not match pert's (T-20)"
            return [f"**F-{figures[0]} {title}**: not drawn: {reason}.", ""]
        href = "/".join(part for part in (chart_prefix, item["path"]) if part not in ("", "."))
        href = f"<{href}>" if " " in href else href
        return [f"**F-{figures[0]} {title}**", "", f"![{title}]({href})", ""]

    L: list[str] = [
        f"# {port.get('name')}: performance report through {s['as_of']}",
        "",
        f"Currency {port.get('base_currency') or NULL} · inception {port.get('inception_date') or NULL} · "
        f"fiscal year end {port.get('fiscal_year_end') or NULL} · portable {s.get('portable_version')} · "
        f"{gen['skill']} {gen['version']}",
        "",
    ]
    if port.get("description"):
        L += [f"*{port['description']}*", ""]
    if s.get("estimate"):
        L += [
            f"**Estimates allowed** (`--estimate {s['estimate']}`): figures marked ESTIMATED are not part of "
            "the track record.",
            "",
        ]
    key_rows = [
        r for r in p["periods"] if r["kind"] in ("quarter_to_date", "year_to_date", "since_inception")
    ]
    key_rows += [r for r in p["periods"] if r["kind"] == "trailing" and r["label"] == "1 year"]
    L += ["## 1. Summary", "", "**T-1 Key figures**", "", *_key_figures(s), ""]
    L += [*_legend(_cash_rows(key_rows)), COMMENTARY_MARKER, ""]
    L += [
        "## 2. Total portfolio: returns against the benchmark",
        "",
        "**T-2 Periods to date, trailing and since inception** (annualized for a year or more, otherwise "
        "cumulative)",
        "",
        *_periods_table(p["periods"], relative=True),
        "",
        *_legend(_cash_rows(p["periods"])),
        *figure(p, "growth"),
        *figure(p, "trailing"),
        "**T-3 Fiscal years**",
        "",
        *_periods_table(p["fiscal_years"], relative=True),
        "",
        *_legend(_cash_rows(p["fiscal_years"])),
        *figure(p, "calendar"),
        *figure(p, "monthly"),
    ]
    L += [
        "## 3. Total portfolio: returns by fee basis",
        "",
        "**T-4 Time-weighted return at each basis**",
        "",
        *_bases_table(p["periods"] + p["fiscal_years"], s["gross_equals_net_of_external_costs_only"]),
        "",
    ]
    L += [
        "## 4. Total portfolio: change in value",
        "",
        "**T-5 Beginning value, net contributions, investment result and ending value**",
        "",
        *_change_table(p["change_in_value"]),
        "",
        "Investment result is the ending value less the beginning value less net contributions (D1). "
        "The money-weighted return is shown only beside the time-weighted return over the same days.",
        "",
    ]
    dd_table, dd_cash = _drawdown_table(p["risk"])
    risk_table, risk_cash = _risk_table(p["risk"])
    rel_table, rel_cash = _relative_table(p["risk"])
    risk_basis = BASIS_LABEL.get(p["risk"].get("basis"), NULL).lower()
    L += [
        "## 5. Total portfolio: risk and risk-adjusted return",
        "",
        f"**T-6 Risk and risk-adjusted figures, {risk_basis}: the portfolio, then the benchmark**",
        "",
        *risk_table,
        "",
        *_legend(risk_cash),
        f"**T-7 Relative to the benchmark, {risk_basis}, over the same 36 months**",
        "",
        *rel_table,
        "",
        ARITHMETIC_NOTE,
        "",
        *_legend(rel_cash),
        f"**T-8 Maximum drawdowns: peak, trough and recovery, {_drawdown_heading(p['risk'])}**",
        "",
        *dd_table,
        "",
        *_legend(dd_cash),
        *figure(p, "drawdown"),
    ]
    alloc = p.get("allocation") or {}
    L += ["## 6. Total portfolio: allocation against policy", ""]
    if alloc:
        L += [
            f"**T-9 Allocation on {alloc.get('as_of')}, policy from {alloc.get('policy_effective_from')}, "
            f"{fmt_money(alloc.get('total_market_value'))} at market value**",
            "",
            *table(
                ["Class", "Target", "Band ±", "Weight", "Difference", "Value", "Status"],
                [
                    [
                        c["asset_class"],
                        fmt_rate(c.get("target")),
                        fmt_rate(c.get("band")),
                        fmt_rate(c.get("weight")),
                        fmt_rate(c.get("difference")),
                        fmt_money(c.get("value")),
                        c.get("status"),
                    ]
                    for c in alloc.get("classes") or []
                ],
                ["l", "r", "r", "r", "r", "r", "l"],
            ),
            "",
        ]
        if alloc.get("unclassified"):
            L += [f"Unclassified holdings: {len(alloc['unclassified'])}.", ""]
    else:
        reason = (p.get("allocation_refusal") or {}).get("message") or "no allocation policy"
        L += [f"Not presented: {reason}.", ""]
    L += figure(p, "allocation")
    accts = s["accounts"]
    L += [
        "## 7. Accounts: overview",
        "",
        "**T-10 Accounts**",
        "",
        *table(
            ["Account", "Type", "Custodian", "Status", "Ending value", "Share of total"],
            [
                [
                    a["account"],
                    a.get("type") or NULL,
                    a.get("custodian") or NULL,
                    a.get("status") or NULL,
                    fmt_money(a.get("ending_value")),
                    fmt_rate(a.get("share_of_total")),
                ]
                for a in accts
            ],
            ["l", "l", "l", "l", "r", "r"],
        ),
        "",
        "Accounts are reported in absolute terms only: pert assigns a benchmark to the portfolio, not to "
        "an account. Account returns are not additive: transfers between accounts are flows for each account "
        "and net to zero for the portfolio (PORT-GIPS-B02).",
        "",
    ]
    labels = [r["label"] for r in p["periods"]]
    L += [
        "## 8. Accounts: returns",
        "",
        "**T-11 Time-weighted return, net of fees, by period**",
        "",
        *table(
            ["Account"] + labels,
            [
                [a["account"]]
                + [
                    fmt_return(next((r.get("return") for r in a["periods"] if r["label"] == lab), None))
                    for lab in labels
                ]
                for a in accts
            ],
        ),
        "",
    ]
    years = sorted({r["label"] for a in accts for r in a["fiscal_years"]})
    L += [
        "**T-12 Time-weighted return, net of fees, by fiscal year**",
        "",
        *table(
            ["Account"] + years,
            [
                [a["account"]]
                + [
                    fmt_return(next((r.get("return") for r in a["fiscal_years"] if r["label"] == y), None))
                    for y in years
                ]
                for a in accts
            ],
        ),
        "",
    ]
    for a in accts:
        L += figure(a, "growth")
    L += ["## 9. Accounts: change in value", "", "**T-13 Change in value by account**", ""]
    rows: list[str] = []
    for a in accts:
        part = _change_table(a["change_in_value"], account=a["account"])
        rows += part if not rows else part[2:]
    L += [*rows, ""]
    L += ["## 10. Accounts: risk", "", "**T-14 Risk figures by account** (absolute only)", ""]
    risk_rows = []
    for a in accts:
        annual = [r for r in a["risk"].get("rows") or [] if r.get("is_annual_period_end")]
        r = annual[-1] if annual else None
        mine = (r or {}).get("portfolio") or {}
        risk_rows.append(
            [
                a["account"],
                (r or {}).get("label") or NULL,
                BASIS_LABEL.get(a["risk"].get("basis"), NULL),
                *_side_cells(mine, False),
                fmt_rate(a["risk"].get("since_inception_drawdown")),
                "; ".join(_codes(list((mine.get("refusals") or {}).values()))),
            ]
        )
    L += [
        *table(
            [
                "Account",
                "Latest year end",
                "Basis",
                *[h.replace("Max drawdown", "Max drawdown, 3 yr") for h in SIDE_HEAD],
                "Max drawdown, since inception",
                "Note",
            ],
            risk_rows,
            ["l", "l", "l"] + ["r"] * (len(SIDE_HEAD) + 1) + ["l"],
        ),
        "",
    ]
    dd_rows = []
    for a in accts:
        annual = [r for r in a["risk"].get("rows") or [] if r.get("is_annual_period_end")]
        r = annual[-1] if annual else None
        if r is not None:
            three = {k: r["portfolio"].get(k) for k in ("peak", "trough", "recovery")}
            three["depth"] = r["portfolio"].get("drawdown")
            dd_rows.append(
                [a["account"], f"3 yr to {r.get('as_of')}", r.get("from") or NULL, r.get("as_of") or NULL]
                + _drawdown_cells(three)
            )
        si = a["risk"].get("since_inception") or {}
        if si:
            dd_rows.append(
                [a["account"], "Since inception", si.get("from") or NULL, si.get("to") or NULL]
                + _drawdown_cells(si.get("portfolio"))
            )
    heading = _drawdown_heading(accts[0]["risk"]) if accts else "read at month-end closes"
    L += [
        f"**T-15 Maximum drawdowns by account: peak, trough and recovery, {heading}**",
        "",
        *table(
            ["Account", "Window", "From", "To", "Max drawdown", "Peak", "Trough", "Recovered"],
            dd_rows,
            ["l", "l", "l", "l", "r", "l", "l", "l"],
        ),
        "",
    ]
    for a in accts:
        L += figure(a, "drawdown")
    L += [
        "## 11. Supplemental information",
        "",
        "Everything in this section is **SUPPLEMENTAL INFORMATION** (PORT-GIPS-H08): it supplements the "
        "returns above and does not replace them.",
        "",
    ]
    supp = p.get("supplemental_net_of_all_costs") or {}
    if supp.get("rows"):
        L += [
            "**T-16 Net of all costs, total portfolio (supplemental)**",
            "",
            *table(
                ["Period", "From", "To", "Return"],
                [
                    [
                        r["label"],
                        r.get("from") or NULL,
                        r.get("to") or NULL,
                        fmt_return(ret_view(r.get("return"))),
                    ]
                    for r in supp["rows"]
                ],
                ["l", "l", "l", "r"],
            ),
            "",
        ]
    if p.get("after_tax") is not None:
        at_rows = []
        for who, view in [("Total portfolio", p)] + [(a["account"], a) for a in accts]:
            at = view.get("after_tax") or {}
            for r in at.get("rows") or []:
                at_rows.append(
                    [
                        who,
                        r["label"],
                        fmt_return(r.get("before_tax")),
                        fmt_return(r.get("after_tax")),
                        fmt_return(r.get("mark_to_liquidation")),
                    ]
                )
        L += [
            "**T-17 After-tax returns (supplemental)**",
            "",
            *table(
                [
                    "Level",
                    "Period",
                    "Before tax, net of fees",
                    "After tax, pre-liquidation",
                    "After tax, mark-to-liquidation",
                ],
                at_rows,
                ["l", "l", "r", "r", "r"],
            ),
            "",
        ]
        sheltered = sorted(
            {n for v in [p] + accts for n in ((v.get("after_tax") or {}).get("sheltered_accounts") or [])}
        )
        if sheltered:
            L += [f"Sheltered accounts (no tax is charged inside them): {', '.join(sheltered)}.", ""]
    L += _ips_section(s.get("ips"))
    L += [
        "## 13. Data quality, refusals and checks",
        "",
        "**T-18 Valuation and data disclosures, since inception**",
        "",
    ]
    dq_rows = []
    for who, view in [("Total portfolio", p)] + [(a["account"], a) for a in accts]:
        d = view.get("disclosures") or {}
        dq_rows.append(
            [
                who,
                len(d.get("large_flow_days") or []),
                len(d.get("stale_price_days") or []),
                len(d.get("estimated_days") or []),
                fmt_rate(d.get("level5_share")),
                len(d.get("unpriced_holdings") or []),
            ]
        )
    L += [
        *table(
            [
                "Level",
                "Large-flow days",
                "Stale-price days",
                "Estimated days",
                "Level-5 share",
                "Unpriced holdings",
            ],
            dq_rows,
        ),
        "",
    ]
    for v in p.get("valuation") or []:
        L += [f"Level-5 share, {v.get('label')} ({v.get('on')}): {fmt_rate(v.get('share'))}."]
    L += [
        "",
        "**T-19 Refusals** (what pert would not measure, and why)",
        "",
        *table(
            ["Level", "Source", "Item", "Code", "Reason"],
            [
                [
                    r.get("account") or "Total portfolio",
                    r["source"],
                    r["item"],
                    r.get("code") or NULL,
                    r.get("message") or NULL,
                ]
                for r in s["refusals"]
            ],
            ["l", "l", "l", "l", "l"],
        ),
        "",
        "**T-20 Checks**",
        "",
        *table(
            ["Check", "Status", "Detail"],
            [[c["check"], c["status"], c["detail"]] for c in s["checks"]],
            ["l", "l", "l"],
        ),
        "",
    ]
    L += ["## 14. Methodology and disclosures", ""]
    for text in p.get("notes") or []:
        L += [f"- {text}"]
    for tr in p.get("track_records") or []:
        L += [
            f"- Track record from {tr.get('inception')}"
            + (f" to {tr.get('termination')}." if tr.get("termination") else ", continuing.")
        ]
    L += [
        "",
        "## 15. Command register",
        "",
        "**T-21 Every pt and pert command behind this report**",
        "",
        *table(
            ["Id", "Exit", "Schema", "Command"],
            [
                [
                    c["id"],
                    c["exit_code"],
                    c.get("schema") or NULL,
                    "`" + shlex.join([Path(c["argv"][0]).name, *c["argv"][1:]]) + "`",
                ]
                for c in s["commands"]
            ],
            ["l", "r", "l", "l"],
        ),
        "",
    ]
    L += ["## 16. Disclaimer", "", f"> {s.get('disclaimer') or NULL}", ""]
    taxes = {(v.get("after_tax") or {}).get("tax_disclaimer") for v in [p] + accts} - {None}
    for text in sorted(taxes):
        L += [f"> {text}", ""]
    L += [
        "> This report presents figures computed by portable. It is not investment, tax or legal advice, "
        "and not a recommendation to buy or sell any security.",
        "",
    ]
    return "\n".join(L)


def build(args: argparse.Namespace) -> int:
    run = Path(args.input)
    checks = Checks()
    manifest, docs = load_run(run, checks)
    if checks.fatal:
        for c in checks.fatal:
            print(f"refused: {c['check']}: {c['detail']}", file=sys.stderr)
        Path(args.json).write_text(
            json.dumps({"schema": REPORT_SCHEMA, "status": "refused", "checks": checks.items}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        return 1
    summary = build_summary(manifest, docs, checks)
    summary["ips"] = None
    if args.ips:
        try:
            ips = read_ips(Path(args.ips))
        except IpsError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2
        summary["ips"] = ips_view(ips, Path(args.ips), summary["total_portfolio"], manifest["as_of"])
        if summary["ips"]["status"] != "final":
            checks.add(
                "IPS approved", "warn", f"IPS {summary['ips']['version']} is {summary['ips']['status']}"
            )
        if (summary["ips"].get("effective_from") or "") > manifest["as_of"]:
            checks.add(
                "IPS in force",
                "warn",
                f"the IPS takes effect {summary['ips']['effective_from']}, after the report date",
            )
    Path(args.json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        where = Path(args.markdown).resolve().parent
        prefix = Path(os.path.relpath(run.resolve(), where)).as_posix()
        Path(args.markdown).write_text(render_markdown(summary, prefix), encoding="utf-8")
    warn = [c for c in checks.items if c["status"] == "warn"]
    print(
        f"report built: {len(summary['accounts'])} account(s), {len(summary['refusals'])} refusal(s), "
        f"{len(warn)} warning(s)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="performance_report", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect", help="run pt and pert and save every answer with a manifest")
    c.add_argument("--port", required=True, help="the .port file")
    c.add_argument("--as-of", required=True, help="the report's date, YYYY-MM-DD")
    c.add_argument("--out", required=True, help="a new directory for the answers")
    c.add_argument("--account", action="append", help="limit to these accounts (repeatable); default all")
    c.add_argument("--estimate", help="pass --estimate MAX_SHARE to pert; off unless the user asks")
    c.add_argument("--no-after-tax", action="store_true", help="skip pert after-tax")
    c.add_argument("--no-charts", action="store_true", help="skip pert chart (also skipped with --estimate)")
    c.add_argument("--pt", default="pt")
    c.add_argument("--pert", default="pert")
    c.add_argument("--timeout", type=int, default=900, help="seconds per command")
    c.set_defaults(func=collect)
    b = sub.add_parser("build", help="check the answers and write the summary and the tables")
    b.add_argument("--in", dest="input", required=True, help="the directory collect wrote")
    b.add_argument("--json", required=True, help="where to write the JSON summary")
    b.add_argument("--markdown", help="where to write the Markdown tables")
    b.add_argument("--ips", help="an ips.json from investment-policy, to set the portfolio against (§12)")
    b.set_defaults(func=build)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
