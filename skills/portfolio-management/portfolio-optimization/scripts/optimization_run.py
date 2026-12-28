#!/usr/bin/env python3
"""Run portable's optimizer from a written plan, and build the optimization report.

Part of the portfolio-optimization skill. Three subcommands:

  check    read a plan (portfolio-optimization-plan/1.2, or older) and refuse what the skill does not
           allow: an unknown flag, a write the plan does not name, a run without its rationale
  collect  run every plan step through `po` as of one date (with `pt`'s reads of a .port
           first), and save every JSON answer with a manifest: the exact command lines, the
           SHA-256 of every input before and after, and the machine the solves ran on
  build    check those answers against the pinned schemas and the plan's IPS limits, test
           every tax-aware proposal against not trading, and write the report's JSON summary
           (portfolio-optimization-report/1.2) and its Markdown tables

Every weight, return, risk figure, trade and tax is po's or pt's. This script computes only
the derivations D1 to D4 listed in references/03-method-selection.md (Section S.9): sums and
comparisons of po's own figures. Standard library only.

  python scripts/optimization_run.py check --plan plan.json
  python scripts/optimization_run.py collect --plan plan.json --out run/
  python scripts/optimization_run.py build --in run/ --json report.json --markdown report.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
PLAN_SCHEMA = "portfolio-optimization-plan/1.2"
# 1.1 adds `ips_file`, and 1.2 a run's `comparison`. Older plans are still read, without them.
PLAN_SCHEMAS = ("portfolio-optimization-plan/1.0", "portfolio-optimization-plan/1.1", PLAN_SCHEMA)
REPORT_SCHEMA = "portfolio-optimization-report/1.2"
# The file investment-policy's `ips_tool.py derive` writes for a plan's `ips_file` (from its
# 0.2.0): the IPS's elements, its limits in this skill's keys, the owner's parameters and holds.
IPS_FILE_FORMAT = ("optimization-ips", 1)
IPS_SCHEMA_MAJOR = "ips/1."
# A limit whose bound is a floor; every other limit is a ceiling. A plan may tighten an IPS's limit,
# never loosen it.
FLOOR_LIMITS = {"min_expected_return", "min_cash"}
# The owner's parameters an IPS may state, and the po flags they are.
IPS_PARAMETERS = ("risk-aversion", "tax-per-dollar-moved", "long-term-window", "min-trade")
# What an IPS's limits apply to: the book of securities (a .port, or a model .bmk of them), or the
# class proxies on which the SAA itself is chosen, where only the portfolio-wide risk limits apply.
IPS_SCOPES = ("book", "saa")
# po-optimize-1.5 and po-frontier-1.3 (log utility, robust and resampled mean-variance) arrived in
# portable 0.28.0; po-propose-1.2 and po-rebalance-1.2 (integer limits) in 0.24.0.
MIN_PORTABLE = (0, 28, 0)
ENVELOPE_MAJOR = 1
# The data contract each po command is read against: same major required, a newer minor accepted
# with a warning, an older one refused.
PINNED = {
    "optimize": ("po-optimize", 1, 5),
    "frontier": ("po-frontier", 1, 3),
    "propose": ("po-propose", 1, 2),
    "rebalance": ("po-rebalance", 1, 2),
}
# Every flag each po command takes (portable 0.30.1), without its leading dashes. Global options
# (--port, --bmk, --as-of, --format) are the script's, and so is every write: --write-to and its
# companions are reached only through a run's `write_target`, and --dry-run and --yes never.
FLAGS: dict[str, set[str]] = {
    "optimize": {
        "objective", "covariance", "months", "ragged", "ewma-lambda", "allow-fewer-observations",
        "expected", "expected-file", "risk-aversion", "riskless-return", "constraints", "history",
        "scenarios", "scenario-count", "block-length", "seed", "confidence", "views", "prior", "tau",
        "robust-confidence", "resamples", "resample-seed", "risk-budgets", "linkage",
    },
    "frontier": {
        "expected", "points", "covariance", "months", "ragged", "ewma-lambda",
        "allow-fewer-observations", "expected-file", "risk-aversion", "riskless-return",
        "constraints", "history", "risk", "scenarios", "scenario-count", "block-length", "seed",
        "confidence", "views", "prior", "tau", "robust-confidence",
    },
    "propose": {
        "target", "cash-weight", "tolerance", "relief", "hold", "account", "tax-aware",
        "tax-per-dollar-moved", "long-term-window", "cost-bps", "min-trade", "min-position",
        "max-holdings",
    },
    "rebalance": {
        "to", "tax-per-dollar-moved", "vehicle", "band", "cash-weight", "no-sales", "raise",
        "long-term-window", "cost-bps", "tolerance", "hold", "location-years", "relocate",
        "distributions", "account", "min-trade", "min-position", "max-holdings",
    },
}  # fmt: skip
BOOLEAN_FLAGS = {"allow-fewer-observations", "tax-aware", "no-sales", "relocate"}
REPEATABLE_FLAGS = {"hold", "account", "vehicle", "raise"}
# Flags whose value is a file: resolved against the plan's folder, hashed before and after.
FILE_FLAGS = {"constraints", "history", "expected-file", "views", "risk-budgets", "distributions"}
WRITE_FLAGS = {"write-to", "reason", "effective-date", "precision", "dry-run", "yes"}
IPS_KEYS = (
    "return_objective", "risk_tolerance", "time_horizon", "liquidity", "taxes",
    "legal_regulatory", "unique_circumstances",
)  # fmt: skip
LIMIT_KEYS = {
    "max_volatility": "volatility, ex ante, annualized",
    "min_expected_return": "expected return, ex ante, annualized",
    "max_cvar": "CVaR, monthly, at the run's confidence",
    "max_turnover": "turnover, one-way, cash included",
    "max_weight": "largest weight in any one asset other than cash",
    "min_cash": "cash weight, at least",
    "max_cash": "cash weight, at most",
    "max_tax": "estimated tax of a proposal, in dollars",
}
RUN_ID = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
NULL = "—"
COMMENTARY_MARKER = "<!-- COMMENTARY: replace this comment with the analyst's commentary (Section R.3). -->"
CTX = Context(prec=34, rounding=ROUND_HALF_EVEN)
BPS_THRESHOLD = Decimal("0.01")
SUM_TOLERANCE = Decimal("0.000001")
# D3's tolerance: a tax-aware proposal may cost at most this many dollars more than not trading
# before it is withheld. po's own tie-break is a millionth of a dollar per dollar traded.
NO_TRADE_TOLERANCE = Decimal("1.00")
MIN_MONTHS_WARNING = 36
# D2 compares a solved figure with an IPS limit within po's own feasibility tolerance, 1e-7: a
# turnover cap of 0.30 holds at 0.3000000000369. A dollar limit is compared exactly.
LIMIT_TOLERANCE = Decimal("0.0000001")


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #


def skill_version() -> str:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    match = re.search(r'^\s+version:\s*"([^"]+)"', text, re.M)
    return match.group(1) if match else "unknown"


def dec(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    return Decimal(str(value))


def fmt_rate(value: Any) -> str:
    """A return or rate: a percentage to two places, or basis points under 1%, as po renders one."""
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        if v != 0 and abs(v) < BPS_THRESHOLD:
            return f"{(v * 10000).quantize(Decimal('0.1'))} bps"
        return f"{(v * 100).quantize(Decimal('0.01'))}%"


def fmt_weight(value: Any) -> str:
    """A weight, always as a percentage to two places, so a column of weights lines up."""
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        return f"{(v * 100).quantize(Decimal('0.01'))}%"


def fmt_money(value: Any) -> str:
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        return f"{v.quantize(Decimal('0.01')):,.2f}"


def fmt_ratio(value: Any, places: str = "0.01") -> str:
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        return f"{v.quantize(Decimal(places)):,}"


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


def sha256(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _vtuple(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text)[:3])


# --------------------------------------------------------------------------- #
# The plan
# --------------------------------------------------------------------------- #


class PlanError(ValueError):
    pass


def read_plan(path: Path) -> dict:
    """Read and check a plan. Every refusal names what to change; nothing is defaulted."""
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlanError(f"cannot read the plan {path}: {exc}") from exc
    problems: list[str] = []
    if plan.get("plan") not in PLAN_SCHEMAS:
        problems.append(f'"plan" must be "{PLAN_SCHEMA}"')
    if "ips_scope" in plan and plan["ips_scope"] not in IPS_SCOPES:
        problems.append(f'"ips_scope" must be one of {", ".join(IPS_SCOPES)}')
    elif plan.get("ips_scope") and "ips_file" not in plan:
        problems.append('"ips_scope" applies to an "ips_file"; there is none')
    if "ips_record" in plan:
        problems.append('"ips_record" is written by the script from ips_file; a plan never states it')
    if "ips_file" in plan:
        if plan.get("plan") == PLAN_SCHEMAS[0]:
            problems.append(f'"ips_file" needs "plan": "{PLAN_SCHEMA}"')
        problems += _apply_ips_file(plan, path.resolve().parent)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(plan.get("as_of", ""))):
        problems.append('"as_of" must be a date, YYYY-MM-DD: there is no default')
    book = plan.get("book") or {}
    if set(book) not in ({"port"}, {"bmk"}):
        problems.append('"book" must name exactly one of "port" or "bmk"')
    ips = plan.get("ips") or {}
    if not ips.get("source") and "ips_file" not in plan:
        problems.append('"ips.source" must say where the IPS came from (a document, or the owner)')
    unknown_ips = set(ips) - {"source", *IPS_KEYS}
    if unknown_ips:
        problems.append(f"unknown IPS keys {sorted(unknown_ips)}: use {', '.join(IPS_KEYS)}")
    limits = plan.get("limits") or {}
    for key, value in limits.items():
        if key not in LIMIT_KEYS:
            problems.append(f"unknown limit {key!r}: use {', '.join(LIMIT_KEYS)}")
            continue
        try:
            Decimal(str(value))
        except ArithmeticError:
            problems.append(f"limit {key} is not a number: {value!r}")
    if isinstance(limits.get("max_volatility"), float) or any(isinstance(v, float) for v in limits.values()):
        problems.append("limits are strings, never JSON numbers, so 0.1 stays exactly 0.1")
    runs = plan.get("runs") or []
    if not runs:
        problems.append('"runs" is empty: a plan runs at least one po command')
    seen: dict[str, dict] = {}
    for n, run in enumerate(runs, 1):
        problems += _check_run(n, run, seen, ips, limits, book)
        if isinstance(run, dict) and run.get("id"):
            seen[run["id"]] = run
    problems += _check_comparisons(plan, runs)
    if problems:
        raise PlanError("the plan is refused:\n  - " + "\n  - ".join(problems))
    return plan


def _read_ips_file(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlanError(f"cannot read the ips_file {path}: {exc}") from exc
    m = re.fullmatch(r"([a-z-]+)/(\d+)\.(\d+)", str(doc.get("format", "")))
    if not m or m.group(1) != IPS_FILE_FORMAT[0] or int(m.group(2)) != IPS_FILE_FORMAT[1]:
        raise PlanError(
            f"the ips_file {path.name} is not {IPS_FILE_FORMAT[0]}/{IPS_FILE_FORMAT[1]}.x "
            f"(found {doc.get('format')!r}): regenerate it with investment-policy 0.2.0 or later "
            "(ips_tool.py derive)"
        )
    ips = doc.get("ips") or {}
    if not str(ips.get("schema", "")).startswith(IPS_SCHEMA_MAJOR):
        raise PlanError(f"the ips_file was derived from {ips.get('schema')!r}; this skill reads ips/1.x")
    return doc


def _apply_ips_file(plan: dict, plan_dir: Path) -> list[str]:
    """Fill the plan from the owner's IPS, and refuse what contradicts it. The IPS's elements become
    the plan's `ips` block; its limits become the plan's, which the plan may tighten but never
    loosen; its parameters and holds go into each run that takes them. Everything filled is listed
    in `ips_record`, so the report says where each value came from."""
    if plan.get("ips"):
        return ['give the IPS as "ips_file" or as "ips", not both: the file is the IPS']
    path = resolve(plan_dir, str(plan["ips_file"]))
    try:
        doc = _read_ips_file(path)
    except PlanError as exc:
        return [str(exc)]
    out: list[str] = []
    meta = doc["ips"]
    scope = plan.get("ips_scope", "book")
    if scope == "saa" and "bmk" not in (plan.get("book") or {}):
        out.append('"ips_scope": "saa" chooses the SAA on a .bmk of the class proxies; the book is a .port')
    if scope == "saa" and "saa_limits" not in doc:
        out.append(
            f"the ips_file {path.name} has no saa_limits: derive it again with investment-policy 0.2.0"
        )
    plan["ips"] = {
        "source": (
            f"IPS {meta.get('version')} ({meta.get('status')}), effective {meta.get('effective_from')}: "
            f"{meta.get('file')}, SHA-256 {meta.get('sha256')}, through {path.name}"
        ),
        **{k: v for k, v in (doc.get("elements") or {}).items() if k in IPS_KEYS and v},
    }
    ips_limits = (doc.get("saa_limits") if scope == "saa" else doc.get("limits")) or {}
    ips_sources = doc.get("limit_sources") or {}
    stated = plan.get("limits") or {}
    merged: dict[str, str] = {}
    sources: dict[str, str] = {}
    for key, value in ips_limits.items():
        merged[key], sources[key] = str(value), f"IPS {ips_sources.get(key, key)}"
    for key, value in stated.items():
        if key not in LIMIT_KEYS or isinstance(value, float):
            merged[key], sources[key] = value, "plan"  # refused below, by the usual rules
            continue
        if key not in ips_limits:
            merged[key], sources[key] = value, "plan"
            continue
        try:
            mine, theirs = Decimal(str(value)), Decimal(str(ips_limits[key]))
        except ArithmeticError:
            merged[key] = value
            continue
        looser = mine < theirs if key in FLOOR_LIMITS else mine > theirs
        if looser:
            out.append(
                f"limit {key} {value} is looser than the IPS's {ips_limits[key]} "
                f"({ips_sources.get(key, key)}): a plan may tighten the IPS, never loosen it"
            )
        elif mine != theirs:
            merged[key] = value
            sources[key] = f"plan, tighter than the IPS's {ips_limits[key]} ({ips_sources.get(key, key)})"
    plan["limits"] = merged
    params = {k: str(v) for k, v in (doc.get("parameters") or {}).items() if k in IPS_PARAMETERS}
    holds = [str(h) for h in doc.get("hold") or []]
    vehicles = doc.get("vehicles") or {}
    filled: list[dict] = []
    for run in plan.get("runs") or []:
        if not isinstance(run, dict) or run.get("command") not in FLAGS:
            continue
        rid, command = run.get("id"), run["command"]
        args = run.setdefault("args", {})
        for flag, value in params.items():
            if flag in args and flag in FLAGS[command]:
                try:
                    same = Decimal(str(args[flag])) == Decimal(value)
                except ArithmeticError:
                    same = False
                # A comparison shows what another trade-off would give. It changes nothing else, and
                # trade_orders.py turns it into orders only with the client's agreement.
                compared = run.get("comparison") is True and flag == "tax-per-dollar-moved"
                if not same and not compared:
                    remedy = (
                        '. To show another trade-off beside it, give the run "comparison": true'
                        if flag == "tax-per-dollar-moved"
                        else ""
                    )
                    out.append(f"run {rid}: --{flag} {args[flag]} contradicts the IPS's {value}{remedy}")
        tax_aware = command == "rebalance" or (command == "propose" and args.get("tax-aware") is True)
        if tax_aware and "port" in (plan.get("book") or {}):
            for flag in ("tax-per-dollar-moved", "long-term-window"):
                own = flag == "tax-per-dollar-moved" and "comparison" in run
                if flag in params and flag not in args and not own:
                    args[flag] = params[flag]
                    filled.append({"run": rid, "flag": flag, "value": params[flag]})
        if command in ("propose", "rebalance") and holds:
            current = args.get("hold")
            current = list(current) if isinstance(current, list) else []
            missing = [h for h in holds if h not in current]
            if missing:
                args["hold"] = current + missing
                filled += [{"run": rid, "flag": "hold", "value": h} for h in missing]
        if command == "rebalance" and args.get("to") == "policy" and vehicles and "vehicle" not in args:
            # po refuses a vehicle for cash: cash is what the other trades leave, not something bought.
            args["vehicle"] = [f"{cls}={sym}" for cls, sym in sorted(vehicles.items()) if cls != "cash"]
            filled += [{"run": rid, "flag": "vehicle", "value": v} for v in args["vehicle"]]
    plan["ips_record"] = {
        "path": str(plan["ips_file"]),
        "scope": scope,
        "sha256": sha256(path),
        "ips": meta,
        "required_return": doc.get("required_return"),
        "limit_sources": sources,
        "parameters": params,
        "filled": filled,
    }
    return out


def _check_comparisons(plan: dict, runs: list) -> list[str]:
    """A comparison is a tax-aware proposal at another tax per dollar moved, set beside at least one
    run that is not a comparison."""
    out: list[str] = []
    marked = [r for r in runs if isinstance(r, dict) and "comparison" in r]
    if marked and plan.get("plan") != PLAN_SCHEMA:
        out.append(f'"comparison" needs "plan": "{PLAN_SCHEMA}"')
    for run in marked:
        args = run.get("args") or {}
        tax_aware = run.get("command") == "rebalance" or args.get("tax-aware") is True
        if run["comparison"] is not True:
            out.append(f'run {run.get("id")}: "comparison" is true, or left out')
        elif run.get("command") not in ("propose", "rebalance") or not tax_aware:
            out.append(f'run {run.get("id")}: only a tax-aware propose or rebalance can be a "comparison"')
        elif "tax-per-dollar-moved" not in args:
            out.append(f"run {run.get('id')}: a comparison states its own --tax-per-dollar-moved")
    commands = {r.get("command") for r in marked}
    base = [r for r in runs if isinstance(r, dict) and "comparison" not in r and r.get("command") in commands]
    if marked and not base:
        out.append("every proposal is a comparison: add the run they are compared with, at the IPS's setting")
    return out


def _check_run(n: int, run: Any, seen: dict[str, dict], ips: dict, limits: dict, book: dict) -> list[str]:
    if not isinstance(run, dict):
        return [f"run {n} is not an object"]
    rid = run.get("id", "")
    where = f"run {rid or n}"
    out: list[str] = []
    if not RUN_ID.match(str(rid)):
        out.append(f"{where}: id must be lowercase letters, digits and hyphens, starting with a letter")
    elif rid in seen:
        out.append(f"{where}: id is used twice")
    command = run.get("command")
    if command not in FLAGS:
        out.append(f"{where}: command must be one of {', '.join(FLAGS)}")
        return out
    for key in ("purpose", "rationale"):
        if not str(run.get(key, "")).strip():
            out.append(f"{where}: {key} is required: every run says why it is run (rule 3)")
    refs = run.get("ips_refs") or []
    if not refs:
        out.append(f"{where}: ips_refs must name the IPS elements or limits that chose this run")
    for ref in refs:
        if ref not in ips and ref not in limits:
            out.append(f"{where}: ips_refs names {ref!r}, which the plan's ips and limits do not state")
    if command in ("propose", "rebalance") and "port" not in book:
        out.append(f"{where}: po {command} trades a .port's accounts; the book is a .bmk")
    args = run.get("args") or {}
    for flag, value in args.items():
        if flag in WRITE_FLAGS:
            out.append(f"{where}: --{flag} is the script's, never a plan's (use write_target for a target)")
        elif flag not in FLAGS[command]:
            out.append(f"{where}: po {command} takes no --{flag}")
        elif flag in BOOLEAN_FLAGS and value is not True:
            out.append(f"{where}: --{flag} is a switch: give it as true, or leave it out")
        elif flag in REPEATABLE_FLAGS and not isinstance(value, list):
            out.append(f"{where}: --{flag} is repeatable: give a list")
        elif isinstance(value, float):
            out.append(f"{where}: --{flag} is a float; give numbers as strings so 0.1 stays 0.1")
    for flag in ("target", "to", "prior"):
        value = args.get(flag)
        if isinstance(value, str) and value.startswith("@"):
            source = seen.get(value[1:])
            if source is None or not source.get("write_target"):
                out.append(f"{where}: --{flag} {value} names no earlier run with a write_target")
    if command == "optimize" and not args.get("objective"):
        out.append(f"{where}: --objective has no default in po; state it")
    if command == "frontier" and not args.get("expected"):
        out.append(f"{where}: --expected has no default in po; state it")
    if command == "rebalance" and not args.get("to"):
        out.append(f"{where}: --to is required: policy, or a custom .bmk")
    if command == "propose" and not args.get("target"):
        out.append(f"{where}: --target is required: a custom .bmk")
    if command in ("propose", "rebalance") and "port" in book:
        tax_aware = command == "rebalance" or args.get("tax-aware") is True
        if tax_aware and "tax-per-dollar-moved" not in args:
            out.append(f"{where}: --tax-per-dollar-moved has no default; state the owner's (Section S.6)")
    target = run.get("write_target")
    if target is not None:
        if command != "optimize":
            out.append(f"{where}: only po optimize writes a target")
        elif not isinstance(target, dict) or not target.get("into") or not target.get("reason"):
            out.append(f"{where}: write_target needs into (a custom .bmk to copy) and reason")
        elif "effective_date" in target and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", target["effective_date"]):
            out.append(f"{where}: write_target.effective_date must be YYYY-MM-DD")
    return out


def resolve(plan_dir: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (plan_dir / path)


def run_argv(run: dict, plan_dir: Path, targets: dict[str, Path]) -> tuple[list[str], dict[str, Path]]:
    """The run's own flags, in the plan's order, with every file resolved. Returns the files read."""
    argv: list[str] = [run["command"]]
    files: dict[str, Path] = {}
    for flag, value in (run.get("args") or {}).items():
        values = value if isinstance(value, list) else [value]
        for v in values:
            if flag in BOOLEAN_FLAGS:
                argv.append(f"--{flag}")
                continue
            text = str(v)
            if flag in ("target", "to", "prior") and text.startswith("@"):
                text = str(targets[text[1:]])
            elif flag in FILE_FLAGS or (flag in ("target", "to", "prior") and text.endswith(".bmk")):
                path = resolve(plan_dir, text)
                files[f"{run['id']}:{flag}"] = path
                text = str(path)
            argv += [f"--{flag}", text]
    return argv, files


# --------------------------------------------------------------------------- #
# check and collect
# --------------------------------------------------------------------------- #


def check(args: argparse.Namespace) -> int:
    try:
        plan = read_plan(Path(args.plan))
    except PlanError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    plan_dir = Path(args.plan).resolve().parent
    targets = {
        r["id"]: Path("<run>") / "targets" / f"{r['id']}.bmk" for r in plan["runs"] if r.get("write_target")
    }
    book_kind, book_value = next(iter(plan["book"].items()))
    book = resolve(plan_dir, book_value)
    missing = [] if book.exists() else [str(book)]
    print(f"plan accepted: {len(plan['runs'])} runs as of {plan['as_of']}")
    for run in plan["runs"]:
        argv, files = run_argv(run, plan_dir, targets)
        if run.get("write_target"):
            files["write_target"] = resolve(plan_dir, run["write_target"]["into"])
        missing += [str(p) for p in files.values() if not p.exists() and str(p) not in missing]
        line = shlex.join(
            ["po", f"--{book_kind}", str(book), "--as-of", plan["as_of"], "--format", "json", *argv]
        )
        print(f"  {run['id']}: {line}")
    for m in missing:
        print(f"missing file: {m}", file=sys.stderr)
    return 3 if missing else 0


def _version(exe: str) -> str:
    try:
        proc = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60)
    except OSError as exc:
        raise SystemExit(f"error: cannot run {exe}: {exc}") from exc
    return proc.stdout.strip()


def _run(argv: list[str], out: Path, timeout: int) -> dict:
    started = datetime.now(timezone.utc)
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    seconds = (datetime.now(timezone.utc) - started).total_seconds()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(proc.stdout, encoding="utf-8")
    if proc.stderr.strip():
        out.with_suffix(".stderr.txt").write_text(proc.stderr, encoding="utf-8")
    meta: dict[str, Any] = {
        "argv": argv,
        "file": str(out.relative_to(out.parents[1])) if out.parent.name == "runs" else out.name,
        "exit_code": proc.returncode,
        "seconds": round(seconds, 1),
    }
    try:
        doc = json.loads(proc.stdout)
    except json.JSONDecodeError:
        meta["unparsed"] = True
        return meta
    for key in ("$schema", "schema_version", "generated_at", "portable_version", "as_of"):
        meta[key.lstrip("$")] = doc.get(key)
    return meta


def environment() -> dict:
    """The machine the solves ran on. po's floats can differ in the last digit across CPUs."""
    cpu, avx512 = None, None
    try:
        info = Path("/proc/cpuinfo").read_text(encoding="utf-8")
        model = re.search(r"^model name\s*:\s*(.+)$", info, re.M)
        cpu = model.group(1).strip() if model else None
        flags = re.search(r"^flags\s*:\s*(.+)$", info, re.M)
        avx512 = ("avx512f" in flags.group(1).split()) if flags else None
    except OSError:
        pass
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu": cpu,
        "avx512": avx512,
        "openblas_coretype": os.environ.get("OPENBLAS_CORETYPE"),
    }


def collect(args: argparse.Namespace) -> int:
    plan_path = Path(args.plan)
    try:
        plan = read_plan(plan_path)
    except PlanError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    plan_dir = plan_path.resolve().parent
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    book_kind, book_value = next(iter(plan["book"].items()))
    book_path = resolve(plan_dir, book_value)
    versions = {"po": _version(args.po)}
    if book_kind == "port":
        versions["pt"] = _version(args.pt)
    for name, text in versions.items():
        if _vtuple(text) < MIN_PORTABLE:
            minimum = ".".join(map(str, MIN_PORTABLE))
            print(f"error: {name} {text or '?'} is older than portable {minimum}", file=sys.stderr)
            return 2

    targets = {r["id"]: out / "targets" / f"{r['id']}.bmk" for r in plan["runs"] if r.get("write_target")}
    inputs: dict[str, Path] = {"book": book_path}
    if plan.get("ips_file"):
        inputs["ips_file"] = resolve(plan_dir, str(plan["ips_file"]))
    argvs: dict[str, list[str]] = {}
    for run in plan["runs"]:
        argv, files = run_argv(run, plan_dir, targets)
        argvs[run["id"]] = argv
        inputs.update(files)
        if run.get("write_target"):
            inputs[f"{run['id']}:write_target"] = resolve(plan_dir, run["write_target"]["into"])
    missing = sorted(f"{k}: {p}" for k, p in inputs.items() if not p.exists())
    if missing:
        print("error: inputs not found:\n  " + "\n  ".join(missing), file=sys.stderr)
        return 3
    before = {k: sha256(p) for k, p in inputs.items()}
    # A copy of each plan's text inputs (constraints, views, budgets, expected returns) goes into
    # the run, so the report can be read beside exactly what po was given.
    copies = out / "inputs"
    for key, path in inputs.items():
        if path.suffix.lower() in (".toml", ".csv") or key == "ips_file":
            copies.mkdir(exist_ok=True)
            shutil.copyfile(path, copies / f"{key.replace(':', '__')}{path.suffix}")
    # The plan as the owner wrote it, and as the script read it, with the IPS filled in: build
    # reads the second, so the report is rebuilt from exactly what was run.
    shutil.copyfile(plan_path, out / "plan-source.json")
    (out / "plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")

    commands: list[dict] = []
    common = [f"--{book_kind}", str(book_path), "--as-of", plan["as_of"], "--format", "json"]

    def step(cid: str, argv: list[str], name: str) -> dict:
        meta = _run(argv, out / name, args.timeout)
        meta["id"] = cid
        commands.append(meta)
        return meta

    if book_kind == "port":
        pt = [args.pt, "--port", str(book_path), "--as-of", plan["as_of"], "--format", "json"]
        step("info", [*pt, "info"], "info.json")
        step("accounts", [*pt, "account", "list"], "accounts.json")
        step("holdings", [*pt, "holdings"], "holdings.json")
        step("drift", [*pt, "allocation", "drift"], "drift.json")
    for run in plan["runs"]:
        rid, argv = run["id"], list(argvs[run["id"]])
        target = run.get("write_target")
        if target:
            # The target is written into a copy in the run folder, never into the owner's file.
            targets[rid].parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(inputs[f"{rid}:write_target"], targets[rid])
            argv += ["--write-to", str(targets[rid]), "--reason", target["reason"]]
            if target.get("effective_date"):
                argv += ["--effective-date", target["effective_date"]]
        step(rid, [args.po, *common, *argv], f"runs/{rid}.json")

    after = {k: sha256(p) for k, p in inputs.items()}
    changed = sorted(k for k in inputs if before[k] != after[k])
    manifest = {
        "collector": "optimization_run.py collect",
        "skill": "portfolio-optimization",
        "skill_version": skill_version(),
        "collected_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "as_of": plan["as_of"],
        "book": {"kind": book_kind, "path": str(book_path)},
        "versions": versions,
        "environment": environment(),
        "inputs": [
            {"key": k, "path": str(inputs[k]), "sha256_before": before[k], "sha256_after": after[k]}
            for k in sorted(inputs)
        ],
        "targets": {k: str(v.relative_to(out)) for k, v in targets.items()},
        "commands": commands,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    failed = [c for c in commands if c["exit_code"] != 0]
    print(
        f"{len(commands)} commands run, {len(failed)} returned non-zero; manifest at {out / 'manifest.json'}"
    )
    for c in failed:
        print(f"  exit {c['exit_code']}: {c['id']}")
    if changed:
        print(f"error: inputs changed while collecting: {', '.join(changed)}", file=sys.stderr)
        return 1
    return 0


# --------------------------------------------------------------------------- #
# build: checks
# --------------------------------------------------------------------------- #


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, check: str, status: str, detail: str = "", run: str | None = None) -> None:
        self.items.append({"check": check, "run": run, "status": status, "detail": detail})

    @property
    def fatal(self) -> list[dict]:
        return [c for c in self.items if c["status"] == "fail"]


def pin(command: str, schema: str | None, checks: Checks, rid: str) -> bool:
    name, major_want, minor_want = PINNED[command]
    m = re.match(r"^([a-z-]+)-(\d+)\.(\d+)\.json$", schema or "")
    if not m or m.group(1) != name:
        checks.add("schema", "fail", f"expected {name}-{major_want}.x, found {schema!r}", rid)
        return False
    major, minor = int(m.group(2)), int(m.group(3))
    if major != major_want:
        checks.add("schema", "fail", f"{schema} is not major {major_want}; update the skill", rid)
        return False
    if minor < minor_want:
        checks.add("schema", "fail", f"{schema} is older than {name}-{major_want}.{minor_want}", rid)
        return False
    if minor > minor_want:
        checks.add("schema", "warn", f"{schema} is newer than pinned; new fields are not read", rid)
    else:
        checks.add("schema", "pass", schema or "", rid)
    return True


def load_run(run_dir: Path, checks: Checks) -> tuple[dict, dict, dict[str, dict]]:
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    plan = json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))
    docs: dict[str, dict] = {}
    versions: set[str] = set()
    for meta in manifest["commands"]:
        rid = meta["id"]
        try:
            docs[rid] = json.loads((run_dir / meta["file"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            checks.add("output", "fail", f"no JSON (exit {meta['exit_code']})", rid)
            continue
        doc = docs[rid]
        if doc.get("portable_version"):
            versions.add(doc["portable_version"])
        if doc.get("as_of") not in (None, manifest["as_of"]):
            checks.add("as-of", "fail", f"{doc.get('as_of')} is not {manifest['as_of']}", rid)
    if len(versions) > 1:
        checks.add("one portable version", "fail", ", ".join(sorted(versions)))
    changed = [i["key"] for i in manifest.get("inputs", []) if i["sha256_before"] != i["sha256_after"]]
    if changed:
        checks.add("inputs unchanged", "fail", f"changed while collecting: {', '.join(changed)}")
    else:
        checks.add(
            "inputs unchanged", "pass", f"{len(manifest.get('inputs', []))} files, SHA-256 before and after"
        )
    return manifest, plan, docs


# --------------------------------------------------------------------------- #
# build: views of each answer
# --------------------------------------------------------------------------- #


def refusal(doc: dict | None) -> dict | None:
    if not doc or doc.get("data") is not None:
        return None
    err = doc.get("error") or {}
    return {
        "code": err.get("code"),
        "message": err.get("message"),
        "remedy": err.get("remedy"),
        "exit_code": err.get("exit_code"),
    }


def _diag(d: dict | None) -> dict | None:
    if not d:
        return None
    keys = (
        "solver", "solver_version", "modeller", "status", "iterations", "primal_residual",
        "dual_residual", "duality_gap", "max_violation", "feasibility_tolerance", "options",
    )  # fmt: skip
    return {k: d.get(k) for k in keys}


def _check_solve(diag: dict | None, checks: Checks, rid: str, what: str) -> None:
    if diag is None or diag.get("status") is None:
        return
    if diag["status"] != "optimal":
        checks.add("solver status", "fail", f"{what}: {diag['status']}", rid)
        return
    viol, tol = dec(diag.get("max_violation")), dec(diag.get("feasibility_tolerance"))
    if viol is not None and tol is not None and viol > tol:
        checks.add("constraints hold", "fail", f"{what}: worst violation {viol} over {tol}", rid)
    iters = diag.get("iterations")
    if isinstance(iters, int) and iters < 0:
        checks.add(
            "solver status",
            "warn",
            f"{what}: {diag.get('solver')} reports {iters} in place of an iteration count; the defect "
            "the no-trade check (D3) guards against shows this way, and D3 tests the answer itself",
            rid,
        )


def _limits_view(plan: dict, figures: dict) -> list[dict]:
    """D2: each IPS limit set against the run's own figure. A comparison, never a new figure."""
    out = []
    for key, limit in (plan.get("limits") or {}).items():
        lim = Decimal(str(limit))
        value = figures.get(key)
        if value is None:
            out.append({"limit": key, "bound": str(lim), "value": None, "status": "not measured"})
            continue
        v = Decimal(str(value))
        slack = Decimal(0) if key == "max_tax" else LIMIT_TOLERANCE
        ok = v >= lim - slack if key.startswith("min_") else v <= lim + slack
        out.append({"limit": key, "bound": str(lim), "value": str(v), "status": "pass" if ok else "fail"})
    return out


def optimize_view(rid: str, doc: dict, plan: dict, checks: Checks) -> dict:
    x = doc["data"]
    if x.get("theoretical", {}).get("is_supplemental") is not True or doc.get("disclaimer") is not None:
        checks.add("theoretical label", "fail", "a target not labelled theoretical and supplemental", rid)
    else:
        checks.add("theoretical label", "pass", "theoretical, supplemental, no GIPS disclaimer", rid)
    rows = x.get("rows") or []
    with localcontext(CTX):
        total = sum((dec(r.get("target")) or Decimal(0) for r in rows), Decimal(0))
    budget = next((c for c in x.get("constraints") or [] if c.get("kind") == "budget"), None)
    want = dec((budget or {}).get("parameters", {}).get("total")) if budget else Decimal(1)
    if want is not None and abs(total - want) > SUM_TOLERANCE:
        checks.add("weights sum", "fail", f"target weights sum to {total}, not {want}", rid)
    else:
        checks.add("weights sum", "pass", f"D1: {total}", rid)
    diag = _diag(x.get("diagnostics"))
    _check_solve(diag, checks, rid, "target")
    cov = x.get("covariance") or {}
    obs = cov.get("observations")
    if isinstance(obs, int) and obs < MIN_MONTHS_WARNING:
        checks.add(
            "estimation window",
            "warn",
            f"{obs} monthly observations: estimates from fewer than {MIN_MONTHS_WARNING} months are noisy",
            rid,
        )
    if (cov.get("parameters") or {}).get("fewer_observations_than_assets") == "true":
        checks.add("estimation window", "warn", "fewer observations than assets, accepted on purpose", rid)
    tail = x.get("tail_risk") or None
    robust, log_u, risk = x.get("robust"), x.get("log_utility"), x.get("risk")
    current, target = x.get("current") or {}, x.get("target") or {}
    cash = next((r for r in rows if r.get("asset") == "cash"), None)
    non_cash = [
        dec(r.get("target")) for r in rows if r.get("asset") != "cash" and r.get("target") is not None
    ]
    figures = {
        "max_volatility": target.get("volatility"),
        "min_expected_return": target.get("expected_return"),
        "max_cvar": ((tail or {}).get("target") or {}).get("cvar"),
        "max_turnover": (x.get("turnover") or {}).get("one_way"),
        "max_weight": str(max(non_cash)) if non_cash else None,
        "min_cash": (cash or {}).get("target"),
        "max_cash": (cash or {}).get("target"),
        "max_tax": None,
    }
    limits = _limits_view(plan, figures)
    for lim in limits:
        if lim["status"] == "fail":
            checks.add("IPS limit", "fail", f"{lim['limit']}: {lim['value']} against {lim['bound']}", rid)
    write = x.get("write_back")
    if write:
        move, precision = dec(write.get("largest_move")), dec(write.get("precision"))
        if move is not None and precision is not None and move > precision:
            checks.add("write-back", "fail", f"largest move {move} over the precision {precision}", rid)
        else:
            checks.add(
                "write-back",
                "pass",
                f"written to {Path(str(write.get('file'))).name} from {write.get('effective_date')}",
                rid,
            )
    bl = x.get("black_litterman")
    return {
        "objective": x.get("objective"),
        "book": x.get("book"),
        "rows": rows,
        "current": current,
        "target": target,
        "turnover": x.get("turnover"),
        "covariance": {
            k: cov.get(k)
            for k in ("method", "is_default", "observations", "months", "annualized_by", "source")
        }
        | {"shrinkage": (cov.get("parameters") or {}).get("shrinkage")},
        "expected_returns": (
            {
                k: (x.get("expected_returns") or {}).get(k)
                for k in ("method", "source", "values", "parameters")
            }
            if x.get("expected_returns")
            else None
        ),
        "constraints": x.get("constraints") or [],
        "active": x.get("active") or [],
        "bands": x.get("bands") or [],
        "tail_risk": tail,
        "robust": (
            {
                k: robust.get(k)
                for k in (
                    "confidence",
                    "kappa",
                    "dof",
                    "omega_source",
                    "omega_method",
                    "worst_case_expected_return",
                )
            }
            if robust
            else None
        ),
        "log_utility": log_u,
        "risk": risk,
        "resampling": (
            {
                k: (x.get("resampling") or {}).get(k)
                for k in ("count", "seed", "generator", "spread", "iterations")
            }
            if x.get("resampling")
            else None
        ),
        "black_litterman": (
            {k: bl.get(k) for k in ("risk_aversion", "tau", "tau_default", "prior", "views", "views_file")}
            if bl
            else None
        ),
        "diagnostics": diag,
        "conditioning": (x.get("diagnostics") or {}).get("conditioning"),
        "write_back": write,
        "limits": limits,
        "hashes": x.get("hashes"),
        "theoretical": (x.get("theoretical") or {}).get("statement"),
        "footnotes": x.get("footnotes") or [],
    }


def frontier_view(rid: str, doc: dict, plan: dict, checks: Checks) -> dict:
    x = doc["data"]
    if x.get("theoretical", {}).get("is_supplemental") is not True or doc.get("disclaimer") is not None:
        checks.add("theoretical label", "fail", "a frontier not labelled theoretical and supplemental", rid)
    else:
        checks.add("theoretical label", "pass", "theoretical, supplemental, no GIPS disclaimer", rid)
    points = x.get("points") or []
    for p in points:
        _check_solve(_diag(p.get("diagnostics")), checks, rid, f"point {p.get('number')}")
    risk = x.get("risk") or "variance"
    key = {"cvar": None, "robust": "worst_case_expected_return"}.get(str(risk), "expected_return")
    ordered = True
    if key:
        values = [dec(p.get(key)) for p in points]
        ordered = all(a is None or b is None or b >= a for a, b in zip(values, values[1:], strict=False))
    vols = [dec(p.get("volatility")) for p in points]
    if risk in (None, "variance"):
        ordered = ordered and all(
            a is None or b is None or b >= a - SUM_TOLERANCE for a, b in zip(vols, vols[1:], strict=False)
        )
    checks.add(
        "frontier ordered",
        "pass" if ordered else "warn",
        "each point expects at least the last, at no less risk" if ordered else "points out of order",
        rid,
    )
    limits = plan.get("limits") or {}
    rows = []
    for p in points:
        weights = {w["asset"]: w["weight"] for w in p.get("weights") or []}
        non_cash = [dec(v) for a, v in weights.items() if a != "cash" and v is not None]
        tail = p.get("tail") or {}
        figures = {
            "max_volatility": p.get("volatility"),
            "min_expected_return": p.get("expected_return"),
            "max_cvar": tail.get("cvar"),
            "max_turnover": (p.get("turnover") or {}).get("one_way"),
            "max_weight": str(max(non_cash)) if non_cash else None,
            "min_cash": weights.get("cash"),
            "max_cash": weights.get("cash"),
        }
        fit = _limits_view({"limits": {k: v for k, v in limits.items() if k != "max_tax"}}, figures)
        rows.append(
            {
                "number": p.get("number"),
                "expected_return": p.get("expected_return"),
                "volatility": p.get("volatility"),
                "worst_case_expected_return": p.get("worst_case_expected_return"),
                "cvar": tail.get("cvar"),
                "var": tail.get("var"),
                "turnover": (p.get("turnover") or {}).get("one_way"),
                "weights": weights,
                "within_limits": all(f["status"] != "fail" for f in fit),
                "limits_measured": any(f["status"] != "not measured" for f in fit),
            }
        )
    return {
        "risk": risk,
        "current": x.get("current"),
        "frontier": {k: v for k, v in (x.get("frontier") or {}).items() if k != "maximum_return_solve"},
        "points": rows,
        "constraints": x.get("constraints") or [],
        "tail_risk": x.get("tail_risk"),
        "theoretical": (x.get("theoretical") or {}).get("statement"),
        "footnotes": x.get("footnotes") or [],
    }


def _tax_of(accounts: list[dict]) -> Decimal:
    with localcontext(CTX):
        return sum((dec(a.get("replayed_tax")) or Decimal(0) for a in accounts), Decimal(0))


def _traded(rows: list[dict]) -> Decimal:
    with localcontext(CTX):
        return sum((dec(r.get("gross_amount")) or Decimal(0) for r in rows), Decimal(0))


def no_trade_check(command: str, x: dict) -> dict:
    """D3: a tax-aware answer set against not trading, both priced by po's own objective.

    Not trading is always open to the solve unless a raise or a cap on holdings forbids it, or
    asset location prices where a holding sits. Where it is open, the solve's answer can never cost
    more than it: lambda x distance after + tax + cost x dollars traded <= lambda x distance before.
    """
    params = x.get("parameters") or {}
    if command == "propose":
        tax_aware = params.get("tax_aware")
        if not tax_aware:
            return {"status": "not applicable", "detail": "a pro rata proposal is arithmetic, not a solve"}
        lam, cost_bps = (
            dec(tax_aware.get("tax_per_dollar_moved")),
            dec(tax_aware.get("cost_bps")) or Decimal(0),
        )
        accounts = x.get("accounts") or []
        with localcontext(CTX):
            before = sum((dec(a.get("distance_before")) or Decimal(0) for a in accounts), Decimal(0))
            after = sum((dec(a.get("distance_after")) or Decimal(0) for a in accounts), Decimal(0))
    else:
        lam, cost_bps = dec(params.get("tax_per_dollar_moved")), dec(params.get("cost_bps")) or Decimal(0)
        portfolio = x.get("portfolio") or {}
        before, after = dec(portfolio.get("distance_before")), dec(portfolio.get("distance_after"))
        accounts = x.get("accounts") or []
        if params.get("raises"):
            return {"status": "not applicable", "detail": "a raise makes not trading infeasible"}
        if params.get("location_years") is not None:
            return {"status": "not evaluated", "detail": "asset location prices where holdings sit"}
    caps = x.get("limits") or {}
    if caps.get("max_holdings") is not None and any(
        int(h.get("before") or 0) > int(caps["max_holdings"]) for h in caps.get("holdings") or []
    ):
        return {"status": "not applicable", "detail": "an account holds more than --max-holdings allows"}
    if lam is None or before is None or after is None:
        return {"status": "not evaluated", "detail": "po's answer lacks a distance or lambda"}
    tax, traded = _tax_of(accounts), _traded(x.get("rows") or [])
    with localcontext(CTX):
        trading = lam * after + tax + cost_bps / Decimal(10000) * traded
        standing = lam * before
        excess = trading - standing
    ok = excess <= NO_TRADE_TOLERANCE
    return {
        "status": "pass" if ok else "fail",
        "tax_per_dollar_moved": str(lam),
        "distance_before": str(before),
        "distance_after": str(after),
        "tax": str(tax),
        "traded": str(traded),
        "objective_trading": str(trading),
        "objective_not_trading": str(standing),
        "excess": str(excess),
        "detail": (
            "no worse than not trading"
            if ok
            else f"costs {fmt_money(excess)} more, in po's own objective, than not trading: not an optimum"
        ),
    }


def proposal_view(rid: str, command: str, doc: dict, plan: dict, checks: Checks) -> dict:
    x = doc["data"]
    if not doc.get("disclaimer") or x.get("is_proposal") is not True:
        checks.add("tax disclaimer", "fail", "a proposal without its tax disclaimer", rid)
    else:
        checks.add("tax disclaimer", "pass", "pt's tax disclaimer carried", rid)
    if not x.get("wash_sales_not_detected"):
        checks.add("wash-sale limits", "fail", "a proposal that does not list what it cannot detect", rid)
    model = x.get("tax_model")
    if model:
        _check_solve(_diag(model), checks, rid, "tax-aware solve")
        if x.get("wash_sales"):
            checks.add("wash sales", "fail", "a tax-aware proposal whose replay records a wash sale", rid)
    nt = no_trade_check(command, x)
    if nt["status"] == "fail":
        checks.add("no worse than not trading", "fail", nt["detail"], rid)
    elif nt["status"] == "pass":
        checks.add("no worse than not trading", "pass", f"excess {fmt_money(nt['excess'])}", rid)
    accounts = x.get("accounts") or []
    tax = _tax_of(accounts)
    limits = _limits_view(
        {"limits": {k: v for k, v in (plan.get("limits") or {}).items() if k == "max_tax"}},
        {"max_tax": str(tax)},
    )
    for lim in limits:
        if lim["status"] == "fail":
            checks.add("IPS limit", "fail", f"max_tax: {lim['value']} against {lim['bound']}", rid)
    realized = [r for a in accounts for r in a.get("realized") or []]
    return {
        "title": x.get("title"),
        "target": x.get("target"),
        "parameters": x.get("parameters"),
        "lot_choice": x.get("lot_choice"),
        "trades": x.get("rows") or [],
        "withheld": nt["status"] == "fail",
        "accounts": [
            {
                k: a.get(k)
                for k in (
                    "account",
                    "account_type",
                    "market_value",
                    "cash_before",
                    "cash_after",
                    "distance_before",
                    "distance_after",
                    "replayed_tax",
                    "relief_method",
                    "held",
                )
            }
            for a in accounts
        ],
        "realized": realized,
        "classes": x.get("classes"),
        "portfolio": x.get("portfolio"),
        "excluded_lots": (model or {}).get("excluded_lots") or [],
        "excluded_buys": (model or {}).get("excluded_buys") or [],
        "harvested": (model or {}).get("harvested") or [],
        "deferred": (model or {}).get("deferred") or [],
        "wash_sales": x.get("wash_sales") or [],
        "wash_sales_not_detected": x.get("wash_sales_not_detected") or [],
        "location": x.get("location"),
        "limits_block": x.get("limits"),
        "check": x.get("check"),
        "no_trade": nt,
        "tax": str(tax),
        "ips_limits": limits,
        "diagnostics": _diag(model),
        "statement": x.get("statement"),
        "tax_disclaimer": doc.get("disclaimer"),
        "commissions_modelled": x.get("commissions_modelled"),
    }


def build_summary(manifest: dict, plan: dict, docs: dict[str, dict], checks: Checks) -> dict:
    runs, refusals = [], []
    for run in plan["runs"]:
        rid, command = run["id"], run["command"]
        doc = docs.get(rid)
        meta = next((c for c in manifest["commands"] if c["id"] == rid), {})
        view: dict[str, Any] = {
            "id": rid,
            "command": command,
            "purpose": run.get("purpose"),
            "comparison": run.get("comparison") is True,
            "rationale": run.get("rationale"),
            "ips_refs": run.get("ips_refs") or [],
            "args": run.get("args") or {},
            "argv": meta.get("argv"),
            "exit_code": meta.get("exit_code"),
            "schema": (doc or {}).get("$schema"),
            "warnings": (doc or {}).get("warnings") or [],
            "refusal": refusal(doc),
            "result": None,
        }
        if doc is None:
            refusals.append({"run": rid, "code": None, "message": "no answer", "remedy": None})
        elif view["refusal"]:
            refusals.append({"run": rid, **view["refusal"]})
        elif pin(command, doc.get("$schema"), checks, rid):
            if str(doc.get("schema_version", "")).split(".")[0] != str(ENVELOPE_MAJOR):
                checks.add("envelope", "fail", f"envelope schema_version {doc.get('schema_version')}", rid)
            if command == "optimize":
                view["result"] = optimize_view(rid, doc, plan, checks)
            elif command == "frontier":
                view["result"] = frontier_view(rid, doc, plan, checks)
            else:
                view["result"] = proposal_view(rid, command, doc, plan, checks)
        runs.append(view)
    record = plan.get("ips_record")
    if record:
        meta = record.get("ips") or {}
        if meta.get("status") == "final":
            checks.add("IPS approved", "pass", f"IPS {meta.get('version')}, final")
        else:
            checks.add(
                "IPS approved",
                "warn",
                f"IPS {meta.get('version')} is {meta.get('status')}: its limits are proposals until "
                "the owner approves it",
            )
        if meta.get("effective_from") and meta["effective_from"] > plan["as_of"]:
            checks.add(
                "IPS in force",
                "warn",
                f"the IPS takes effect {meta['effective_from']}, after the plan's date {plan['as_of']}",
            )
    preflight = {k: docs.get(k) for k in ("info", "accounts", "holdings", "drift")}
    info = ((preflight.get("info") or {}).get("data")) or {}
    drift = (preflight.get("drift") or {}).get("data")
    holdings = (preflight.get("holdings") or {}).get("data") or {}
    for key in ("info", "accounts", "holdings"):
        doc = preflight.get(key)
        if manifest["book"]["kind"] == "port" and (doc is None or doc.get("data") is None):
            checks.add("preflight", "fail", f"pt {key} gave no answer", key)
    if (
        manifest["book"]["kind"] == "port"
        and info.get("last_valuation")
        and info["last_valuation"] < plan["as_of"]
    ):
        checks.add(
            "valued through the date",
            "warn",
            f"last valuation {info['last_valuation']} before {plan['as_of']}",
        )
    return {
        "schema": REPORT_SCHEMA,
        "generator": {
            "skill": "portfolio-optimization",
            "version": skill_version(),
            "collected_with": manifest.get("skill_version"),
        },
        "as_of": plan["as_of"],
        "book": {
            "kind": manifest["book"]["kind"],
            "path": manifest["book"]["path"],
            "name": info.get("portfolio_name") or info.get("title"),
            "base_currency": info.get("base_currency"),
            "last_valuation": info.get("last_valuation"),
            "total_market_value": holdings.get("total_market_value"),
        },
        "versions": manifest.get("versions"),
        "environment": manifest.get("environment"),
        "ips": plan.get("ips") or {},
        "limits": plan.get("limits") or {},
        "ips_file": plan.get("ips_record"),
        "drift": (
            {
                "rows": drift.get("rows"),
                "policy_effective_from": (drift.get("policy") or {}).get("effective_from"),
            }
            if isinstance(drift, dict)
            else None
        ),
        "drift_refusal": refusal(preflight.get("drift")),
        "accounts": [
            {k: r.get(k) for k in ("name", "account_type", "cash", "relief", "status")}
            for r in (((preflight.get("accounts") or {}).get("data") or {}).get("rows") or [])
        ],
        "runs": runs,
        "refusals": refusals,
        "checks": checks.items,
        "commands": [
            {k: c.get(k) for k in ("id", "argv", "exit_code", "schema", "seconds", "file")}
            for c in manifest["commands"]
        ],
        "inputs": manifest.get("inputs"),
    }


# --------------------------------------------------------------------------- #
# build: Markdown
# --------------------------------------------------------------------------- #


def _args_text(args: dict) -> str:
    parts = []
    for flag, value in args.items():
        if value is True:
            parts.append(f"--{flag}")
        elif isinstance(value, list):
            parts += [f"--{flag} {v}" for v in value]
        else:
            parts.append(f"--{flag} {value}")
    return " ".join(parts)


def _method(view: dict) -> str:
    args = view["args"]
    if view["command"] == "optimize":
        return args.get("objective", NULL)
    if view["command"] == "frontier":
        return f"frontier in {args.get('risk', 'variance')}"
    if view["command"] == "rebalance":
        return f"rebalance to {args.get('to')}"
    return "tax-aware proposal" if args.get("tax-aware") else "pro rata proposal"


def _weights_table(r: dict) -> list[str]:
    risk_shares = any(row.get("risk_share") is not None for row in r["rows"])
    spread = any(row.get("spread") is not None for row in r["rows"])
    bl = any(row.get("posterior") is not None for row in r["rows"])
    written = any(row.get("written") is not None for row in r["rows"])
    headers = ["Asset", "Current", "Target", "Change"]
    headers += ["Share of risk"] * risk_shares + ["Spread (sd)"] * spread
    headers += ["Equilibrium", "Posterior"] * bl + ["Written"] * written
    rows = []
    for row in r["rows"]:
        line = [row["asset"], fmt_weight(row.get("current")), fmt_weight(row.get("target"))]
        line.append(fmt_weight(row.get("change")))
        if risk_shares:
            line.append(fmt_weight(row.get("risk_share")))
        if spread:
            line.append(fmt_weight(row.get("spread")))
        if bl:
            line += [fmt_rate(row.get("equilibrium")), fmt_rate(row.get("posterior"))]
        if written:
            line.append(fmt_weight(row.get("written")))
        rows.append(line)
    return table(headers, rows)


def _figures_table(r: dict) -> list[str]:
    cur, tgt = r["current"], r["target"]
    rows = [
        [
            "Expected return, annualized",
            fmt_rate(cur.get("expected_return")),
            fmt_rate(tgt.get("expected_return")),
        ],
        ["Volatility, annualized", fmt_rate(cur.get("volatility")), fmt_rate(tgt.get("volatility"))],
    ]
    tail = r.get("tail_risk")
    if tail:
        conf = tail.get("confidence")
        rows.append(
            [
                f"CVaR, monthly, at {conf}",
                fmt_rate((tail.get("current") or {}).get("cvar")),
                fmt_rate((tail.get("target") or {}).get("cvar")),
            ]
        )
        rows.append(
            [
                f"VaR, monthly, at {conf}",
                fmt_rate((tail.get("current") or {}).get("var")),
                fmt_rate((tail.get("target") or {}).get("var")),
            ]
        )
    if r.get("robust"):
        rb = r["robust"]
        worst = rb.get("worst_case_expected_return") or {}
        rows.append(
            [
                f"Worst-case expected return at {rb.get('confidence')}",
                fmt_rate(worst.get("current")),
                fmt_rate(worst.get("target")),
            ]
        )
    if r.get("log_utility"):
        lu = r["log_utility"]
        rows.append(["Mean log growth, monthly", fmt_rate(lu.get("current")), fmt_rate(lu.get("target"))])
    ratio = (r.get("risk") or {}).get("diversification_ratio")
    if ratio:
        rows.append(
            ["Diversification ratio", fmt_ratio(ratio.get("current")), fmt_ratio(ratio.get("target"))]
        )
    turnover = r.get("turnover") or {}
    rows.append(["Turnover, one-way", NULL, fmt_weight(turnover.get("one_way"))])
    return table(["Figure (theoretical, ex ante)", "Book", "Target"], rows)


def _estimates_lines(r: dict) -> list[str]:
    cov = r["covariance"]
    months = cov.get("months") or []
    span = f"{months[0]} to {months[-1]}" if months else NULL
    rows = [
        [
            "Covariance",
            f"{cov.get('method')}{' (po default)' if cov.get('is_default') else ''}",
            f"{cov.get('observations')} months, {span}; shrinkage {cov.get('shrinkage') or NULL}",
        ]
    ]
    er = r.get("expected_returns")
    if er:
        values = ", ".join(f"{v['asset']} {fmt_rate(v['value'])}" for v in er.get("values") or [])
        rows.append(["Expected returns", er.get("method"), values])
    bl = r.get("black_litterman")
    if bl:
        prior = bl.get("prior") or {}
        rows.append(
            [
                "Black-Litterman",
                f"delta {bl.get('risk_aversion')}, tau {fmt_ratio(bl.get('tau'), '0.0001')}"
                + (" (default)" if bl.get("tau_default") else ""),
                f"prior {prior.get('source') or prior.get('kind') or NULL}",
            ]
        )
    if r.get("resampling"):
        rs = r["resampling"]
        rows.append(
            ["Resampling", f"{rs.get('count')} draws, seed {rs.get('seed')}", rs.get("generator") or NULL]
        )
    if r.get("robust"):
        rb = r["robust"]
        rows.append(
            [
                "Robust",
                f"confidence {rb.get('confidence')}, kappa {fmt_ratio(rb.get('kappa'), '0.0001')}",
                f"Omega from {rb.get('omega_source') or NULL}",
            ]
        )
    return table(["Estimate", "Method", "Detail"], rows, ["l", "l", "l"])


def _views_table(r: dict) -> list[str]:
    bl = r.get("black_litterman") or {}
    rows = []
    for v in bl.get("views") or []:
        weights = ", ".join(f"{w['asset']} {w['weight']}" for w in v.get("weights") or [])
        rows.append(
            [
                v.get("number"),
                v.get("kind"),
                weights,
                fmt_rate(v.get("return")),
                v.get("confidence") or "none (He-Litterman)",
                fmt_rate(v.get("prior_value")),
                fmt_rate(v.get("posterior_value")),
                v.get("source"),
                v.get("date"),
            ]
        )
    return table(
        ["View", "Kind", "Portfolio", "Return", "Confidence", "Equilibrium", "Posterior", "Source", "Date"],
        rows,
        ["l", "l", "l", "r", "r", "r", "r", "l", "l"],
    )


def _constraints_table(constraints: list[dict]) -> list[str]:
    rows = []
    for c in constraints:
        for row in c.get("rows") or []:
            rows.append(
                [
                    c.get("name"),
                    "default" if c.get("default") else "stated",
                    row.get("label"),
                    fmt_ratio(row.get("value"), "0.000001"),
                    "binds" if row.get("active") else NULL,
                ]
            )
    return table(
        ["Constraint", "Source", "Row", "Value at target", "Active"], rows, ["l", "l", "l", "r", "l"]
    )


def _limits_table(limits: list[dict]) -> list[str]:
    rows = []
    for lim in limits:
        is_money = lim["limit"] == "max_tax"
        fmt = fmt_money if is_money else fmt_rate
        rows.append(
            [lim["limit"], LIMIT_KEYS[lim["limit"]], fmt(lim["bound"]), fmt(lim["value"]), lim["status"]]
        )
    return table(["Limit", "Measured as", "IPS bound", "Target", "Status"], rows, ["l", "l", "r", "r", "l"])


def _diag_rows(rid: str, what: str, d: dict | None) -> list[list[Any]]:
    if not d:
        return []
    return [
        [
            rid,
            what,
            f"{d.get('solver') or NULL} {d.get('solver_version') or ''}".strip(),
            d.get("status") or NULL,
            d.get("iterations") if d.get("iterations") is not None else NULL,
            d.get("primal_residual") or NULL,
            d.get("dual_residual") or NULL,
            d.get("max_violation") or NULL,
            d.get("feasibility_tolerance") or NULL,
        ]
    ]


def _frontier_lines(r: dict) -> list[str]:
    assets = sorted({a for p in r["points"] for a in p["weights"]}, key=lambda a: (a == "cash", a))
    tail = any(p.get("cvar") is not None for p in r["points"])
    robust = any(p.get("worst_case_expected_return") is not None for p in r["points"])
    headers = ["Point", "Expected return", "Volatility"] + ["Worst case"] * robust + ["CVaR (monthly)"] * tail
    headers += assets + ["Within IPS limits"]
    rows = []
    for p in r["points"]:
        line = [p["number"], fmt_rate(p["expected_return"]), fmt_rate(p["volatility"])]
        if robust:
            line.append(fmt_rate(p.get("worst_case_expected_return")))
        if tail:
            line.append(fmt_rate(p.get("cvar")))
        line += [fmt_weight(p["weights"].get(a)) for a in assets]
        line.append(("yes" if p["within_limits"] else "no") if p["limits_measured"] else NULL)
        rows.append(line)
    cur = r.get("current") or {}
    out = table(headers, rows)
    out += [
        "",
        f"The book, placed by its own figures: expected return {fmt_rate(cur.get('expected_return'))}, "
        f"volatility {fmt_rate(cur.get('volatility'))}.",
    ]
    return out


def _no_trade_lines(r: dict, rid: str) -> list[str]:
    nt = r["no_trade"]
    out: list[str] = []
    out += [f"**T-16 Against not trading (D3): `{rid}`**", ""]
    if nt["status"] in ("pass", "fail"):
        out += table(
            ["", "Not trading", "po's trades"],
            [
                ["Dollars off target", fmt_money(nt["distance_before"]), fmt_money(nt["distance_after"])],
                ["Tax", fmt_money(0), fmt_money(nt["tax"])],
                [
                    f"Objective at {nt['tax_per_dollar_moved']} a dollar moved",
                    fmt_money(nt["objective_not_trading"]),
                    fmt_money(nt["objective_trading"]),
                ],
            ],  # fmt: skip
        )
        out += ["", f"Status: **{nt['status']}**, {nt['detail']}.", ""]
    else:
        out += [f"Status: {nt['status']}, {nt['detail']}.", ""]
    for lim in r["ips_limits"]:
        out.append(
            f"IPS limit {lim['limit']}: {fmt_money(lim['bound'])}, "
            f"proposal {fmt_money(lim['value'])}, {lim['status']}."
        )
    return out


def _proposal_lines(view: dict) -> list[str]:
    r = view["result"]
    rid = view["id"]
    out: list[str] = []
    nt = r["no_trade"]
    if r["withheld"]:
        # Nothing of a withheld answer is shown but the comparison that withheld it: its trades, tax
        # and cash are a solver's mistake, not a proposal (rule 7).
        out += [
            f"**Withheld.** po's answer {nt['detail']} (D3, T-16). Its trades, tax and cash are not "
            "presented. They stay in the JSON summary, so the defect can be reported to portable.",
            "",
        ]
        return out + _no_trade_lines(r, rid)
    out += [f"**T-12 Trades: `{rid}`**", ""]
    trades = [
        [t.get("account"), t.get("side"), t.get("symbol"), t.get("quantity"), fmt_money(t.get("price")),
         fmt_money(t.get("gross_amount")), t.get("lots") or NULL]
        for t in r["trades"]
    ]  # fmt: skip
    out += table(["Account", "Side", "Symbol", "Quantity", "Price", "Amount", "Lots"], trades,
                 ["l", "l", "l", "r", "r", "r", "l"])  # fmt: skip
    out += [
        "",
        "No commission is modelled. Trades are listed in the order they are entered: sales first.",
        "",
    ]
    out += [f"**T-13 Accounts, replayed: `{rid}`**", ""]
    # po rebalance measures dollars off target for the portfolio, po propose for each account.
    by_account = any(a.get("distance_before") is not None for a in r["accounts"])
    acct_rows = []
    for a in r["accounts"]:
        line = [a.get("account"), a.get("account_type"), fmt_money(a.get("market_value")),
                fmt_money(a.get("cash_before")), fmt_money(a.get("cash_after"))]  # fmt: skip
        if by_account:
            line += [fmt_money(a.get("distance_before")), fmt_money(a.get("distance_after"))]
        acct_rows.append(
            line + [fmt_money(a.get("replayed_tax")) if a.get("account_type") == "taxable" else "sheltered"]
        )
    headers = ["Account", "Type", "Value", "Cash before", "Cash after"]
    headers += ["Off target before", "Off target after"] * by_account + ["Tax"]
    out += table(headers, acct_rows, ["l", "l"] + ["r"] * (len(headers) - 2))
    out.append("")
    if r.get("classes"):
        out += [f"**T-14 Classes, replayed: `{rid}`**", ""]
        cls_rows = [
            [c.get("asset_class"), fmt_weight(c.get("target")), fmt_weight(c.get("band")),
             fmt_weight(c.get("weight_before")), c.get("status_before"), fmt_weight(c.get("weight_after")),
             c.get("status_after"), ", ".join(c.get("vehicles") or []) or NULL]
            for c in r["classes"]
        ]  # fmt: skip
        out += table(["Class", "Target", "Band ±", "Before", "Was", "After", "Is", "Vehicles"], cls_rows,
                     ["l", "r", "r", "r", "l", "r", "l", "l"])  # fmt: skip
        out.append("")
    out += [f"**T-15 Tax, replayed: `{rid}`**", ""]
    lots = []
    for x in r["realized"]:
        tax = fmt_money(x.get("estimated_tax")) if x.get("is_taxable") else "sheltered"
        lots.append([x.get("account"), x.get("symbol"), x.get("lot_key"), x.get("quantity"),
                     x.get("holding_period"), x.get("days_held"), fmt_money(x.get("gain")), tax])  # fmt: skip
    headers = ["Account", "Symbol", "Lot", "Quantity", "Term", "Days held", "Gain", "Estimated tax"]
    out += table(headers, lots, ["l", "l", "l", "r", "l", "r", "r", "r"])
    excluded = [
        [x.get("account"), x.get("symbol"), x.get("lot_key") or NULL, x.get("reason"), x.get("detail")]
        for x in r["excluded_lots"]
    ]
    excluded += [[x.get("account"), x.get("symbol"), "buy", x.get("reason"), x.get("detail")]
                 for x in r["excluded_buys"]]  # fmt: skip
    if excluded:
        out += ["", "Lots and buys the solve was not allowed:", ""]
        out += table(["Account", "Symbol", "Lot", "Reason", "Detail"], excluded, ["l", "l", "l", "l", "l"])
    harvested = ", ".join(r["harvested"]) or "none"
    out += ["", f"Estimated tax in all (D4): {fmt_money(r['tax'])}. Harvested: {harvested}. "
            f"Wash sales in the replay: {len(r['wash_sales'])}.", ""]  # fmt: skip
    return out + _no_trade_lines(r, rid)


def render_markdown(s: dict) -> str:
    out: list[str] = []
    book = s["book"]
    name = book.get("name") or Path(book["path"]).name
    out += [
        f"# Portfolio optimization: {name}",
        "",
        f"As of {s['as_of']}. Book: `{Path(book['path']).name}` ({book['kind']}). "
        f"portable {', '.join(f'{k} {v}' for k, v in (s.get('versions') or {}).items())}. "
        f"Skill portfolio-optimization {s['generator']['version']}.",
        "",
        "## 1. Summary",
        "",
        COMMENTARY_MARKER,
        "",
    ]
    fails = [c for c in s["checks"] if c["status"] == "fail"]
    out += [
        f"Runs: {len(s['runs'])}. Refused by po: {len(s['refusals'])}. Checks failed: {len(fails)}.",
        "",
    ]
    out += ["## 2. Investment policy", "", "**T-1 The IPS, as the plan records it**", ""]
    ips = s["ips"]
    out += table(
        ["Element", "Statement"],
        [["Source", ips.get("source", NULL)]]
        + [[k.replace("_", " "), ips[k]] for k in IPS_KEYS if ips.get(k)],
        ["l", "l"],
    )
    out += ["", "**T-2 Measurable limits**", ""]
    record = s.get("ips_file")
    if record:
        sources = record.get("limit_sources") or {}
        out += table(
            ["Limit", "Measured as", "Bound", "From"],
            [
                [k, LIMIT_KEYS[k], fmt_money(v) if k == "max_tax" else fmt_rate(v), sources.get(k, "plan")]
                for k, v in (s.get("limits") or {}).items()
            ],
            ["l", "l", "r", "l"],
        )
        if record.get("scope") == "saa":
            out += [
                "",
                "Scope: the SAA, chosen on the class proxies. Only the IPS's portfolio-wide risk limits "
                "apply; its single-security cap, turnover and cash range are the book's.",
            ]
        req = record.get("required_return") or {}
        if req.get("value"):
            out += [
                "",
                f"The IPS's required return, {fmt_rate(req['value'])} a year, is geometric; po's expected "
                "return is arithmetic, so it is not set as a limit here. investment-policy compares the two "
                "(its D3).",
            ]
        if record.get("filled"):
            out += ["", "Taken from the IPS into the runs:", ""]
            out += [f"- `{f['run']}`: `--{f['flag']} {f['value']}`" for f in record["filled"]]
    else:
        out += table(
            ["Limit", "Measured as", "Bound"],
            [
                [k, LIMIT_KEYS[k], fmt_money(v) if k == "max_tax" else fmt_rate(v)]
                for k, v in (s.get("limits") or {}).items()
            ],
            ["l", "l", "r"],
        )
    if s.get("drift"):
        out += [
            "",
            "**T-3 Allocation against policy, before any trade** "
            f"(policy from {s['drift'].get('policy_effective_from') or NULL})",
            "",
        ]
        rows = [
            [r.get("asset_class") or r.get("class"), fmt_weight(r.get("target")), fmt_weight(r.get("band")),
             fmt_money(r.get("value")), fmt_weight(r.get("weight")), r.get("status")]
            for r in s["drift"].get("rows") or []
        ]  # fmt: skip
        out += table(["Class", "Target", "Band ±", "Value", "Weight", "Status"], rows,
                     ["l", "r", "r", "r", "r", "l"])  # fmt: skip
    elif s.get("drift_refusal"):
        out += ["", f"No allocation policy is read: {s['drift_refusal'].get('message')}"]
    out += ["", "## 3. Method", "", "**T-4 Runs, and why each was chosen**", ""]
    out += table(
        ["Run", "Command", "Method", "IPS elements", "Purpose", "Rationale"],
        [
            [
                f"`{v['id']}`",
                f"po {v['command']}",
                _method(v),
                ", ".join(v["ips_refs"]),
                f"For comparison: {v['purpose']}" if v.get("comparison") else v["purpose"],
                v["rationale"],
            ]
            for v in s["runs"]
        ],  # fmt: skip
        ["l", "l", "l", "l", "l", "l"],
    )
    section = 4
    for view in s["runs"]:
        r = view["result"]
        out += ["", f"## {section}. Run `{view['id']}`: po {view['command']}, {_method(view)}", ""]
        out += [f"`po {view['command']} {_args_text(view['args'])}`", ""]
        if view["refusal"]:
            ref = view["refusal"]
            out += [f"Refused by po ({ref.get('code')}, exit {ref.get('exit_code')}): {ref.get('message')}",
                    "", f"Remedy: {ref.get('remedy') or NULL}"]  # fmt: skip
        elif r is None:
            out += ["Not read: its schema is not one this skill reads (see the checks)."]
        elif view["command"] == "optimize":
            out += [r["theoretical"] or "", "", f"**T-5 Weights: `{view['id']}`**", ""]
            out += _weights_table(r)
            out += ["", f"**T-6 Ex ante figures: `{view['id']}`**", ""]
            out += _figures_table(r)
            out += [
                "",
                "Every figure here is po's, ex ante: an estimate, not a return any account earned.",
                "",
            ]
            out += [f"**T-7 Estimates: `{view['id']}`**", ""] + _estimates_lines(r)
            if r.get("black_litterman"):
                out += ["", f"**T-8 Views: `{view['id']}`**", ""] + _views_table(r)
            out += ["", f"**T-9 Constraints: `{view['id']}`**", ""] + _constraints_table(r["constraints"])
            out += ["", f"**T-10 Against the IPS limits (D2): `{view['id']}`**", ""] + _limits_table(
                r["limits"]
            )
            if r.get("write_back"):
                wb = r["write_back"]
                copy = Path(str(wb.get("file"))).name
                out += ["", f"Written into a copy, `{copy}`, from {wb.get('effective_date')}: weights to "
                        f"{wb.get('precision')} by largest remainder, largest move {wb.get('largest_move')}. "
                        "The owner's own file is unchanged."]  # fmt: skip
        elif view["command"] == "frontier":
            out += [
                r["theoretical"] or "",
                "",
                f"**T-11 Frontier: `{view['id']}`**",
                "",
            ] + _frontier_lines(r)
        else:
            out += _proposal_lines(view)
        for w in view["warnings"]:
            out += ["", f"po warns: {w}"]
        section += 1
    out += ["", f"## {section}. Solver diagnostics", "", "**T-17 Diagnostics**", ""]
    diag_rows: list[list[Any]] = []
    for view in s["runs"]:
        r = view["result"]
        if not r:
            continue
        if view["command"] == "optimize":
            diag_rows += _diag_rows(view["id"], "target", r.get("diagnostics"))
        elif view["command"] in ("propose", "rebalance"):
            diag_rows += _diag_rows(view["id"], "tax-aware solve", r.get("diagnostics"))
    headers = ["Run", "Solve", "Solver", "Status", "Iterations", "Primal residual", "Dual residual"]
    headers += ["Worst violation", "Tolerance"]
    out += table(headers, diag_rows, ["l", "l", "l", "l", "r", "r", "r", "r", "r"])
    section += 1
    out += ["", f"## {section}. Refusals", "", "**T-18 What po would not do**", ""]
    out += table(
        ["Run", "Code", "Message", "Remedy"],
        [
            [f"`{r['run']}`", r.get("code") or NULL, r.get("message") or NULL, r.get("remedy") or NULL]
            for r in s["refusals"]
        ],  # fmt: skip
        ["l", "l", "l", "l"],
    )
    section += 1
    out += ["", f"## {section}. Checks", "", "**T-19 Checks**", ""]
    out += table(
        ["Check", "Run", "Status", "Detail"],
        [[c["check"], c["run"] or NULL, c["status"], c["detail"]] for c in s["checks"]],
        ["l", "l", "l", "l"],
    )
    section += 1
    env = s.get("environment") or {}
    out += ["", f"## {section}. Commands and environment", "", "**T-20 Command register**", ""]
    out += table(
        ["Id", "Exit", "Command"],
        [
            [c["id"], c["exit_code"], shlex.join(Path(a).name if "/" in a else a for a in c["argv"] or [])]
            for c in s["commands"]
        ],  # fmt: skip
        ["l", "r", "l"],
    )
    out += [
        "",
        f"Solved on {env.get('machine') or NULL}, {env.get('cpu') or 'CPU not read'}"
        f"{', AVX-512' if env.get('avx512') else ''}; "
        f"OPENBLAS_CORETYPE {env.get('openblas_coretype') or 'unset'}. "
        "po's floating-point solves can differ in their last digits on another CPU (portable ADR 0061 §7).",
    ]
    section += 1
    out += ["", f"## {section}. Statements", ""]
    statements: list[str] = []
    for view in s["runs"]:
        r = view["result"] or {}
        for key in ("theoretical", "statement", "tax_disclaimer"):
            if r.get(key) and r[key] not in statements:
                statements.append(r[key])
    out += [f"- {t}" for t in statements]
    not_detected = sorted(
        {w for v in s["runs"] for w in ((v["result"] or {}).get("wash_sales_not_detected") or [])}
    )
    if not_detected:
        out += ["- Wash sales not detected: " + "; ".join(not_detected) + "."]
    out += [
        "- This analysis is for the owner's information. It is not investment, tax or legal advice, "
        "and not a recommendation to buy or sell any security. Every figure is an estimate from stated "
        "inputs.",
        "",
    ]
    return "\n".join(out)


def build(args: argparse.Namespace) -> int:
    run_dir = Path(args.inp)
    checks = Checks()
    manifest, plan, docs = load_run(run_dir, checks)
    summary = build_summary(manifest, plan, docs, checks)
    Path(args.json).write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    Path(args.markdown).write_text(render_markdown(summary), encoding="utf-8")
    fails = checks.fatal
    print(f"report written: {args.markdown}, {args.json}; {len(checks.items)} checks, {len(fails)} failed")
    for c in fails:
        print(f"  FAIL {c['check']} [{c['run'] or '-'}]: {c['detail']}")
    return 1 if fails else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="read and check a plan, and print the commands it runs")
    c.add_argument("--plan", required=True)
    c.set_defaults(func=check)
    k = sub.add_parser("collect", help="run the plan through po and save every answer")
    k.add_argument("--plan", required=True)
    k.add_argument("--out", required=True)
    k.add_argument("--po", default="po")
    k.add_argument("--pt", default="pt")
    k.add_argument("--timeout", type=int, default=1800, help="seconds per command")
    k.set_defaults(func=collect)
    b = sub.add_parser("build", help="check the answers and write the report")
    b.add_argument("--in", dest="inp", required=True)
    b.add_argument("--json", required=True)
    b.add_argument("--markdown", required=True)
    b.set_defaults(func=build)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
