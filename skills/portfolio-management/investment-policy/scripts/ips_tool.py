#!/usr/bin/env python3
"""Validate, compute, render and translate an investment policy statement kept as `ips.toml`.

Part of the investment-policy skill. The IPS is one TOML file, schema `ips/1.3`; every other
output is generated from it. Subcommands:

  validate         check the file's structure and the cross-field rules V1 to V28 (Section M.9),
                   and write `ips.json`, the canonical copy other skills read and pin
  required-return  compute the required return from the goals and flows (derivation D1)
  blocks           check the firm's building blocks: its asset classes, funds and reference mix (M.11)
  assumptions      fill the classes fafnir gives no expected return, as the building blocks say (D8)
  optimize         write the optimizer's inputs from fafnir's forecasts, and optimize.sh to run it (D10)
  mixes            write candidate mixes from its answers, and measure.sh to measure them (D9)
  compare          print the candidate mixes side by side, to choose from (T-21)
  render           write ips.md and ips.html, and ips.pdf where a PDF engine is found
  derive           write po's constraints files, the optimization skill's limits, and apply.sh,
                   the pt and bmk commands that put the IPS into a .port (the owner runs them)
  diff             compare two IPS versions element by element
  collect          run portable's read-only commands on the .port as of one date, for check
  check            set the .port and the book against the IPS: its policy, allocation, benchmark,
                   accounts, guidelines and risk limits (Task 3)
  questionnaire    write the firm's risk questionnaire for a client to fill in
  score            score a client's answers to it, and list what to discuss (Section I.6)
  schema           print the JSON Schema of ips/1.3 (assets/ips-1.3.schema.json is this output)

The script computes two figures, the required return (D1) and the questionnaire's score. The SAA's
expected return and risk are read from the po and risky answers the IPS cites, each checked against
its SHA-256; the rest is checks (D2), one named approximation (D3) and formatting. Standard
library only; Python 3.11+.

  python scripts/ips_tool.py validate ips.toml --json-out ips.json
  python scripts/ips_tool.py required-return ips.toml
  python scripts/ips_tool.py blocks building-blocks.toml
  python scripts/ips_tool.py assumptions --blocks building-blocks.toml --cma fafnir.csv --out cma.csv
  python scripts/ips_tool.py optimize --blocks building-blocks.toml --cma cma.csv --cash 0.05 \\
      --stocks 0.40 0.45 0.50 --start 2007-06-29 --as-of 2026-11-30 --out mixes/
  python scripts/ips_tool.py mixes --blocks building-blocks.toml --optimized mixes/ --cash 0.05 \\
      --stocks 0.40 0.45 0.50 --start 2016-12-30 --as-of 2026-11-30 --out mixes/
  python scripts/ips_tool.py compare ips.toml
  python scripts/ips_tool.py render ips.toml --out docs/ [--previous old.toml] [--pdf]
  python scripts/ips_tool.py derive ips.toml --out derived/ --through 2026-11-30
  python scripts/ips_tool.py diff old.toml new.toml
  python scripts/ips_tool.py collect ips.toml --port household.port --as-of 2026-06-30 --out run/ \\
      [--history history.bmk --riskless-rate 0.04]
  python scripts/ips_tool.py check ips.toml --in run/ --out check/
  python scripts/ips_tool.py questionnaire --investments 960000 --out form/ [--pdf]
  python scripts/ips_tool.py score --answers "7 C C A C C C C B B C B"
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import ROUND_CEILING, ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from fractions import Fraction
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    sys.exit("ips_tool.py needs Python 3.11 or later (tomllib)")

SCHEMA = "ips/1.3"
# 1.1 added risk.questionnaires and risk.loss; 1.2 the candidate mixes and who prepared and reviewed the
# IPS; 1.3 the calculated loss limit, in place of a loss the owner states. An older file still reads,
# without the newer fields.
SCHEMAS = ("ips/1.0", "ips/1.1", "ips/1.2", SCHEMA)
SALE_STEP = Decimal("0.05")  # stocks taken off the most allowed when an owner sold in a past fall (M.4)
QUESTIONNAIRE = "1.0"  # the version of the firm's risk questionnaire in use (I.6)
# The file derive writes for portfolio-optimization 0.2.0 and later (its plan's `ips_file`).
OPTIMIZATION_FORMAT = "optimization-ips/1.0"
SKILL_DIR = Path(__file__).resolve().parent.parent

EXIT_USAGE = 2
EXIT_VALIDATION = 4
EXIT_UNAVAILABLE = 5

# The exact phrases portable's GIPS-language lint prohibits (portable CLAUDE.md invariant 11).
PROHIBITED = (
    "gips-compliant",
    "gips compliant",
    "gips-consistent",
    "gips-verified",
    "in compliance with the gips",
    "in accordance with the gips",
    "consistent with the gips",
)

DISCLAIMER = (
    "This investment policy statement was drafted with an analyst skill from the owner's own "
    "statements and decisions, and every decision in it is the owner's. It is not investment, "
    "tax or legal advice. Figures labelled ex ante are estimates from stated history and "
    "assumptions: they are theoretical, and not a forecast that will be met. Taxes are "
    "estimates, and nothing here substitutes for a custodian's tax reporting."
)

CHECK_DISCLAIMER = (
    "This check was made with an analyst skill from portable's own figures on the owner's .port, "
    "set beside the owner's investment policy statement. It decides nothing: what to do about an "
    "item is the owner's decision, by the action the IPS names. It is not investment, tax or "
    "legal advice. Figures labelled ex ante are estimates from the securities' own history: they "
    "are theoretical, and not a forecast that will be met."
)

TOLERANCE = Decimal("1E-12")
RISK_LEVELS = ("below_average", "average", "above_average")

# ── the schema ──────────────────────────────────────────────────────────────────────────────


def _f(kind: str, required: bool = True, **kw: Any) -> dict[str, Any]:
    return {"kind": kind, "required": required, **kw}


def req(kind: str, **kw: Any) -> dict[str, Any]:
    return _f(kind, True, **kw)


def opt(kind: str, **kw: Any) -> dict[str, Any]:
    return _f(kind, False, **kw)


BASIS = {"real": req("bool"), "after_tax": req("bool"), "net_of_fees": req("bool")}
# A set of capital market assumptions may be used to the end of the fourth month after its own.
CMA_MONTHS = 4
# Expected returns fed to po are arithmetic: mean-variance needs the arithmetic mean (M.6).
EXPECTED_BASIS = {**BASIS, "compounding": req("enum", values=["arithmetic"])}
FLOW = {
    "name": req("str"),
    "amount": req("amount"),
    "frequency": req("enum", values=["once", "annual"]),
    "start": req("date"),
    "end": opt("date"),
    "basis": req("enum", values=["real", "nominal"]),
    "note": opt("str"),
}
GOAL = {**FLOW, "priority": req("enum", values=["need", "want", "wish"])}
DATED = {"amount": req("amount"), "date": req("date"), "account": opt("str"), "note": opt("str")}
OWNER_VALUE = {"value": req("decimal"), "source": req("str"), "on": req("date")}
CITED = {"file": req("str"), "sha256": req("sha256")}
EVIDENCE_KINDS = ["po_frontier", "risky_vol", "risky_var"]

SPEC: dict[str, Any] = {
    "schema": req("enum", values=list(SCHEMAS)),
    "document": req(
        "table",
        of={
            "title": req("str"),
            "investor": req("str"),
            "owners": opt("strlist", min=1),  # each person who signs
            "version": req("semver"),
            "status": req("enum", values=["draft", "final"]),
            "effective_from": req("date"),
            "prepared_on": req("date"),
            "approved_on": opt("date"),
            "prepared_by": opt("str"),
            "reviewed_by": opt("str"),
            "reviewed_on": opt("date"),
            "sop_version": opt("str"),
            "plan": opt("table", of=CITED),
            "supersedes": opt("table", of={"version": req("semver"), "sha256": req("sha256")}),
            "review_frequency": req("enum", values=["quarterly", "semiannual", "annual"]),
            "next_review": req("date"),
            "review_triggers": req("strlist", min=1),
            "scope": req("str"),
        },
    ),
    "investor": req(
        "table",
        of={
            "summary": req("str"),
            "stage": req("enum", values=["accumulation", "transition", "distribution"]),
            "circumstances": opt("strlist"),
        },
    ),
    "goals": opt("array", of=GOAL),
    "return_objective": req(
        "table",
        of={
            "required": req("decimal"),
            "desired": opt("decimal"),
            "basis": req("table", of=BASIS),
            "narrative": req("str"),
            "derivation": req(
                "table",
                of={
                    "method": req("enum", values=["spending_rate", "goals"]),
                    "portfolio_value": req("amount"),
                    "annual_spending": opt("amount"),
                    "as_of": opt("date"),
                    "inflation": opt("decimal"),
                    "costs": opt("fraction"),
                    "tax_rate": opt("fraction"),
                    "flows": opt("array", of=FLOW),
                },
            ),
        },
    ),
    "risk": req(
        "table",
        of={
            "ability": req("enum", values=list(RISK_LEVELS)),
            "ability_evidence": req("strlist", min=1),
            "willingness": req("enum", values=list(RISK_LEVELS)),
            "willingness_evidence": req("strlist", min=1),
            "overall": req("enum", values=list(RISK_LEVELS)),
            "gap_note": opt("str"),
            "narrative": req("str"),
            "questionnaires": opt(
                "array",
                of={
                    "person": req("str"),
                    "version": req("str"),
                    "taken_on": req("date"),
                    "investments": req("amount"),
                    "answers": req("str"),
                },
            ),
            "questionnaire_note": opt("str"),
            "loss": opt(
                "table",
                of={
                    "accepted": opt("amount"),  # to ips/1.2
                    "accepted_on": opt("date"),  # to ips/1.2
                    "limit": opt("amount"),
                    "limit_case": opt("str"),
                    "extra_years": opt("enum", values=[0, 1, 2]),
                    "answered_on": opt("date"),
                    "stock_classes": opt("strlist", min=1),
                    "highest_stocks": opt("fraction"),
                    "sold_in_fall": opt("bool"),
                    "past_falls": opt("str"),
                    "exception": opt(
                        "table",
                        of={
                            "amount": req("amount"),
                            "reason": req("str"),
                            "signed_on": opt("date"),
                            "approved_by": opt("str"),
                            "approved_on": opt("date"),
                        },
                    ),
                    "capacity_base": req("amount"),
                    "capacity_hardest": req("amount"),
                    "hardest_case": req("str"),
                    "capacity_source": req("str"),
                    "worst_fall": req("fraction"),
                    "fall_period": req("str"),
                    "fall_source": req("str"),
                    "decision": opt("str"),
                },
            ),
            "total_stocks": opt(
                "table",
                of={
                    "classes": req("strlist", min=1),
                    "act_above": req("fraction"),
                    "never_above": opt("fraction"),
                    "action": req("str"),
                },
            ),
            "limits": req(
                "array",
                min=1,
                of={
                    "measure": req(
                        "enum", values=["volatility", "cvar", "var", "max_drawdown", "tracking_error"]
                    ),
                    "value": opt("fraction"),
                    "amount": opt("amount"),
                    "view": req("enum", values=["ex_ante", "ex_post"]),
                    "tool": req("enum", values=["po", "risky", "pert"]),
                    "annualized": opt("bool"),
                    "horizon": opt("enum", values=["1D", "1M"]),
                    "confidence": opt("fraction"),
                    "periods": opt("int"),
                    "months": opt("int"),
                    "frequency": opt("enum", values=["daily", "monthly"]),
                    "action": req("str"),
                    "note": opt("str"),
                },
            ),
        },
    ),
    "constraints": req(
        "table",
        of={
            "time_horizon": req(
                "table",
                of={
                    "narrative": req("str"),
                    "stages": opt(
                        "array",
                        of={
                            "name": req("str"),
                            "from": req("date"),
                            "to": opt("date"),
                            "note": opt("str"),
                        },
                    ),
                },
            ),
            "liquidity": req(
                "table",
                of={
                    "narrative": req("str"),
                    "reserve": opt("amount"),
                    "set_aside": opt(
                        "array",
                        of={
                            "name": req("str"),
                            "amount": req("amount"),
                            "in_mix": req("bool"),
                            "account": opt("str"),
                            "until": opt("date"),
                            "note": opt("str"),
                        },
                    ),
                    "withdrawals": opt("array", of=DATED),
                    "contributions": opt("array", of=DATED),
                },
            ),
            "taxes": req(
                "table",
                of={
                    "narrative": req("str"),
                    "accounts": opt(
                        "array",
                        of={
                            "name": req("str"),
                            "status": req("enum", values=["taxable", "tax_deferred", "tax_exempt"]),
                            "location": opt("str"),
                            "traded_by": opt("enum", values=["firm", "client"]),
                            "trading_rules": opt("strlist", min=1),
                            "vehicles": opt("map", of=req("strlist", min=1)),
                        },
                    ),
                },
            ),
            "legal": req("table", of={"narrative": req("str")}),
            "unique": req(
                "table",
                of={
                    "narrative": req("str"),
                    "exclusions": opt("strlist"),
                    "hold": opt("array", of={"symbol": req("str"), "reason": req("str")}),
                },
            ),
        },
    ),
    "guidelines": req(
        "table",
        of={
            "narrative": req("str"),
            "permitted": req("strlist", min=1),
            "prohibited": req("strlist"),
            "max_single_security": opt("fraction"),
            "sector_caps": opt("map", of=req("fraction")),
            "vehicles": opt("map", of=req("strlist", min=1)),
        },
    ),
    "saa": req(
        "array",
        min=1,
        of={
            "class": req("classname"),
            "description": req("str"),
            "target": req("fraction"),
            "range": req("range"),
            "corridor": req("fraction"),
            "proxy": req("str"),
            "note": opt("str"),
        },
    ),
    "allocation": req(
        "table",
        of={
            "method": req(
                "enum",
                values=[
                    "owner_stated",
                    "minimum_variance",
                    "mean_variance",
                    "black_litterman",
                    "robust_mean_variance",
                    "resampled_mean_variance",
                    "minimum_cvar",
                    "risk_parity",
                    "hrp",
                    "maximum_diversification",
                    "log_utility",
                    "goals_based",
                    "liability_relative",
                ],
            ),
            "rationale": req("str"),
            "cma": opt(
                "table",
                of={
                    "file": req("str"),
                    "source": req("str"),
                    "as_of": req("date"),
                    "sha256": req("sha256"),
                },
            ),
            "candidates": opt(
                "array",
                of={
                    "name": req("str"),
                    "weights": req("map", of=req("fraction")),
                    "frontier": req("table", of=CITED),
                    "fall": req("table", of=CITED),
                },
            ),
            "choice_reason": opt("str"),
            "evidence": opt(
                "array",
                of={
                    "kind": req("enum", values=EVIDENCE_KINDS),
                    "file": req("str"),
                    "sha256": req("sha256"),
                },
            ),
        },
    ),
    "benchmark": req(
        "table",
        of={
            "name": req("str"),
            "description": req("str"),
            "file": req("str"),
            "base_date": req("date"),
            "rebalance": req("enum", values=["monthly", "quarterly", "semiannual", "annual", "never"]),
            "total_return": req("bool"),
            "narrative": opt("str"),
            "samurai": req(
                "table",
                of={
                    "specified_in_advance": req("bool"),
                    "appropriate": req("bool"),
                    "measurable": req("bool"),
                    "unambiguous": req("bool"),
                    "reflective_of_current_opinions": req("bool"),
                    "accountable": req("bool"),
                    "investable": req("bool"),
                },
            ),
            "risk_free": opt("table", of={"name": req("str"), "file": req("str")}),
        },
    ),
    "rebalancing": req(
        "table",
        of={
            "method": req("enum", values=["calendar", "corridor", "calendar_and_corridor"]),
            "review": req("enum", values=["monthly", "quarterly", "semiannual", "annual"]),
            "rebalance_to": req("enum", values=["target", "edge", "halfway"]),
            "cash_flows_first": req("bool"),
            "tax_aware": req("bool"),
            "max_turnover": opt("fraction"),
            "narrative": req("str"),
        },
    ),
    "implementation": opt(
        "table",
        of={
            "risk_aversion": opt("table", of=OWNER_VALUE),
            "tax_per_dollar_moved": opt("table", of=OWNER_VALUE),
            "expected_returns": opt(
                "table",
                of={
                    "source": req(
                        "enum", values=["supplied", "historical", "equilibrium", "black_litterman"]
                    ),
                    "file": opt("str"),
                    "cited": req("str"),
                    "as_of": req("date"),
                    "basis": req("table", of=EXPECTED_BASIS),
                },
            ),
            "covariance": opt("enum", values=["ledoit_wolf", "sample", "oas", "ewma"]),
            "months": opt("int"),
            "long_term_window": opt("int"),
            "min_trade": opt("amount"),
        },
    ),
    "monitoring": req(
        "table",
        of={
            "performance": req("str"),
            "risk": req("str"),
            "reporting_frequency": req("enum", values=["monthly", "quarterly", "semiannual", "annual"]),
        },
    ),
    "portable": opt("table", of={"port": opt("str"), "min_version": opt("semver")}),
    "provenance": req(
        "map",
        of=req(
            "table",
            of={
                "decided_by": req("enum", values=["owner", "proposed"]),
                "on": req("date"),
                "note": opt("str"),
            },
        ),
    ),
}

PROVENANCE_REQUIRED = (
    "return_objective",
    "risk",
    "constraints",
    "guidelines",
    "saa",
    "benchmark",
    "rebalancing",
)

# The combinations of measure, view and tool a limit may take, and what each must state. The
# conventions are each tool's own: po's CVaR is monthly, risky's VaR is one period of its
# frequency, pert's dispersion is over 36 calendar months (portable ADR 0051, 0061, 0067).
LIMIT_RULES: dict[tuple[str, str, str], dict[str, Any]] = {
    ("volatility", "ex_ante", "po"): {"annualized": True},
    ("volatility", "ex_ante", "risky"): {"annualized": True},
    ("volatility", "ex_post", "pert"): {"annualized": True, "months": 36},
    ("cvar", "ex_ante", "po"): {"horizon": "1M", "confidence": None},
    ("cvar", "ex_ante", "risky"): {"horizon": None, "confidence": None, "periods": None},
    ("var", "ex_ante", "risky"): {"horizon": None, "confidence": None, "periods": None},
    ("max_drawdown", "ex_post", "pert"): {"frequency": None},
    ("tracking_error", "ex_ante", "po"): {"annualized": True},
    ("tracking_error", "ex_post", "pert"): {"annualized": True, "months": 36},
}
AMOUNT_ALLOWED = {
    ("cvar", "ex_ante", "risky"),
    ("var", "ex_ante", "risky"),
    ("max_drawdown", "ex_post", "pert"),
}


class IpsError(Exception):
    """A refusal, with the exit code it carries."""

    def __init__(self, message: str, code: int = EXIT_VALIDATION):
        super().__init__(message)
        self.code = code


# ── values ──────────────────────────────────────────────────────────────────────────────────


def dec(value: Any) -> Decimal:
    """A number as Decimal: a TOML float (parsed as Decimal), an integer, or a decimal string."""
    if isinstance(value, bool):
        raise ValueError("a boolean is not a number")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        try:
            d = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError(f"{value!r} is not a decimal number") from exc
        if not d.is_finite():
            raise ValueError(f"{value!r} is not a finite number")
        return d
    raise ValueError(f"{value!r} is not a number")


def load(path: Path) -> tuple[dict[str, Any], str]:
    """The parsed IPS and the SHA-256 of its bytes."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise IpsError(f"cannot read {path}: {exc}", 3) from exc
    try:
        doc = tomllib.loads(raw.decode("utf-8"), parse_float=Decimal)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise IpsError(f"{path} is not valid TOML: {exc}") from exc
    return doc, hashlib.sha256(raw).hexdigest()


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def q(d: Decimal, places: int = 4) -> Decimal:
    return d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)


def pct(value: Any, places: int = 2) -> str:
    d = dec(value) * 100
    return f"{q(d, places)}%"


def money(value: Any) -> str:
    d = q(dec(value), 2)
    sign = "-" if d < 0 else ""
    whole, frac = f"{abs(d):.2f}".split(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    return f"{sign}${','.join(groups)}.{frac}"


def iso(value: Any) -> str:
    return value.isoformat() if isinstance(value, dt.date) else str(value)


# ── structure ───────────────────────────────────────────────────────────────────────────────

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
SHA = re.compile(r"^[0-9a-f]{64}$")
CLASSNAME = re.compile(r"^[a-z][a-z0-9_]*$")


def check_value(field: dict[str, Any], value: Any, where: str, problems: list[str]) -> None:
    kind = field["kind"]

    def bad(msg: str) -> None:
        problems.append(f"{where}: {msg}")

    if kind == "const":
        if value != field["value"]:
            bad(f"must be {field['value']!r}")
    elif kind == "str":
        if not isinstance(value, str) or not value.strip():
            bad("must be a non-empty string")
    elif kind == "strlist":
        if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
            bad("must be a list of non-empty strings")
        elif len(value) < field.get("min", 0):
            bad(f"needs at least {field['min']} entr{'y' if field['min'] == 1 else 'ies'}")
    elif kind == "bool":
        if not isinstance(value, bool):
            bad("must be true or false")
    elif kind == "int":
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            bad("must be a positive whole number")
    elif kind in ("decimal", "fraction", "amount"):
        try:
            d = dec(value)
        except ValueError as exc:
            bad(str(exc))
            return
        if kind == "fraction" and not (0 <= d <= 1):
            bad("must be a fraction between 0 and 1 (0.05 is 5%)")
        if kind == "amount" and d < 0:
            bad("must not be negative")
    elif kind == "date":
        if not isinstance(value, dt.date) or isinstance(value, dt.datetime):
            bad("must be a TOML date, YYYY-MM-DD, unquoted")
    elif kind == "semver":
        if not isinstance(value, str) or not SEMVER.match(value):
            bad("must be a version such as 1.0.0")
    elif kind == "sha256":
        if not isinstance(value, str) or not SHA.match(value):
            bad("must be a lowercase hex SHA-256")
    elif kind == "classname":
        if not isinstance(value, str) or not CLASSNAME.match(value):
            bad("must be a pt asset-class name: lowercase letters, digits and _")
    elif kind == "enum":
        if value not in field["values"]:
            bad(f"must be one of {', '.join(field['values'])}")
    elif kind == "range":
        if not isinstance(value, list) or len(value) != 2:
            bad("must be [min, max]")
            return
        for i, v in enumerate(value):
            check_value(req("fraction"), v, f"{where}[{i}]", problems)
    elif kind == "table":
        check_table(field["of"], value, where, problems)
    elif kind == "array":
        if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
            bad("must be an array of tables ([[...]])")
            return
        if len(value) < field.get("min", 0):
            bad(f"needs at least {field['min']} entr{'y' if field['min'] == 1 else 'ies'}")
        for i, item in enumerate(value):
            check_table(field["of"], item, f"{where}[{i}]", problems)
    elif kind == "map":
        if not isinstance(value, dict):
            bad("must be a table")
            return
        for k, v in value.items():
            check_value(field["of"], v, f"{where}.{k}", problems)
    else:  # pragma: no cover - a spec error
        raise AssertionError(kind)


def check_table(spec: dict[str, Any], value: Any, where: str, problems: list[str]) -> None:
    if not isinstance(value, dict):
        problems.append(f"{where}: must be a table")
        return
    for key in value:
        if key not in spec:
            # A misspelt key would otherwise drop a limit without a word.
            problems.append(f"{where + '.' if where else ''}{key}: not a key of {SCHEMA}")
    for key, field in spec.items():
        path = f"{where + '.' if where else ''}{key}"
        if key not in value:
            if field["required"]:
                problems.append(f"{path}: required")
            continue
        check_value(field, value[key], path, problems)


# ── the cross-field rules ───────────────────────────────────────────────────────────────────


def strings(node: Any, where: str = "") -> list[tuple[str, str]]:
    if isinstance(node, str):
        return [(where, node)]
    if isinstance(node, dict):
        return [s for k, v in node.items() for s in strings(v, f"{where}.{k}" if where else k)]
    if isinstance(node, list):
        return [s for i, v in enumerate(node) for s in strings(v, f"{where}[{i}]")]
    return []


def rules(doc: dict[str, Any], base: Path) -> list[str]:
    """V1 to V28 (Section M.9). Run only on a structurally valid document."""
    p: list[str] = []
    saa = doc["saa"]
    classes = [row["class"] for row in saa]

    # V1 classes are unique, and cash is one of them.
    if len(set(classes)) != len(classes):
        p.append("V1 saa: a class appears more than once")
    if "cash" not in classes:
        p.append("V1 saa: the built-in class `cash` needs a row, even at a target of 0")
    # V2 targets sum to exactly 1, cash included, as pt requires (portable ADR 0048).
    total = sum((dec(r["target"]) for r in saa), Decimal(0))
    if total != 1:
        p.append(f"V2 saa: targets sum to {total}, not exactly 1")
    for i, row in enumerate(saa):
        lo, hi = (dec(v) for v in row["range"])
        t, c = dec(row["target"]), dec(row["corridor"])
        # V3 the target sits in its tactical range.
        if not lo <= t <= hi:
            p.append(f"V3 saa[{i}] {row['class']}: target {t} is outside its range [{lo}, {hi}]")
        # V4 the corridor sits inside the range, so a rebalance never leaves it.
        elif t - c < lo or t + c > hi:
            p.append(
                f"V4 saa[{i}] {row['class']}: target ± corridor ({t - c} to {t + c}) leaves [{lo}, {hi}]"
            )
    # V5 every class is permitted, and every vehicle names a class.
    g = doc["guidelines"]
    for cls in classes:
        if cls not in g["permitted"]:
            p.append(f"V5 guidelines.permitted: SAA class {cls} is not permitted")
    for cls in g.get("vehicles", {}):
        if cls not in classes:
            p.append(f"V5 guidelines.vehicles.{cls}: not an SAA class")
    # V6 no excluded security is a proxy.
    excluded = {s.upper() for s in doc["constraints"]["unique"].get("exclusions", [])}
    for row in saa:
        if row["proxy"].upper() in excluded:
            p.append(f"V6 saa {row['class']}: proxy {row['proxy']} is excluded by constraints.unique")

    # V7 risk: the lower of ability and willingness governs, and a gap is explained.
    r = doc["risk"]
    lower = min(r["ability"], r["willingness"], key=RISK_LEVELS.index)
    if r["overall"] != lower:
        p.append(f"V7 risk.overall: is {r['overall']}, but the lower of ability and willingness is {lower}")
    if r["ability"] != r["willingness"] and not r.get("gap_note"):
        p.append("V7 risk.gap_note: ability and willingness differ; say why and what was agreed")
    # V8 each limit states its measurement in its tool's convention.
    for i, lim in enumerate(r["limits"]):
        p.extend(limit_problems(i, lim))

    # V9 the required return is the one D1 computes.
    ro = doc["return_objective"]
    try:
        computed = required_return(doc)["required"]
        if q(dec(computed)) != dec(ro["required"]):
            p.append(
                f"V9 return_objective.required: is {ro['required']}, but D1 computes {q(dec(computed))};"
                " run `ips_tool.py required-return` and copy its figure"
            )
    except IpsError as exc:
        p.append(f"V9 return_objective.derivation: {exc}")
    # V10 a goal paid yearly has an end after its start.
    for i, goal in enumerate(doc.get("goals", [])):
        p.extend(flow_problems(f"goals[{i}]", goal))
    for i, flow in enumerate(ro["derivation"].get("flows", [])):
        p.extend(flow_problems(f"return_objective.derivation.flows[{i}]", flow))

    # V11 the benchmark is a total-return series (PORT-GIPS-G01).
    b = doc["benchmark"]
    if b["total_return"] is not True:
        p.append("V11 benchmark.total_return: a price-only benchmark is refused; it must be total return")
    # V12 the document's dates are in order.
    d = doc["document"]
    if d["next_review"] <= d["effective_from"]:
        p.append("V12 document.next_review: must be after effective_from")
    # V13 a final IPS is approved, and every element was decided by the owner.
    prov = doc["provenance"]
    needed = list(PROVENANCE_REQUIRED) + (["implementation"] if "implementation" in doc else [])
    for section in needed:
        if section not in prov:
            p.append(f"V13 provenance.{section}: required; who decided it, and when")
    for section in prov:
        if section not in SPEC or section in ("schema", "provenance"):
            p.append(f"V13 provenance.{section}: not a section of the IPS")
    if d["status"] == "final":
        if "approved_on" not in d:
            p.append("V13 document.approved_on: a final IPS records the owner's approval date")
        for section, entry in prov.items():
            if entry["decided_by"] != "owner":
                p.append(
                    f"V13 provenance.{section}: still proposed; a final IPS holds only the owner's decisions"
                )
    # V14 no compliance claim, in any string.
    for where, text in strings(doc):
        low = text.lower()
        for phrase in PROHIBITED:
            if phrase in low:
                p.append(f"V14 {where}: contains a prohibited compliance claim ({phrase!r})")
    # V15 the evidence and the CMA file are the bytes the IPS recorded.
    alloc = doc["allocation"]
    files = [(f"allocation.evidence[{i}]", e) for i, e in enumerate(alloc.get("evidence", []))]
    if "cma" in alloc:
        files.append(("allocation.cma", alloc["cma"]))
    for i, c in enumerate(alloc.get("candidates", [])):
        files += [(f"allocation.candidates[{i}].{k}", c[k]) for k in ("frontier", "fall")]
    if "plan" in d:
        files.append(("document.plan", d["plan"]))
    for where, entry in files:
        path = (base / entry["file"]).resolve()
        if not path.is_file():
            p.append(f"V15 {where}.file: {entry['file']} not found beside the IPS")
        elif sha256_of(path) != entry["sha256"]:
            p.append(f"V15 {where}.sha256: {entry['file']} has changed since it was recorded")
    # V16 an owner-stated SAA needs no optimizer evidence; an optimized one cites its run.
    if alloc["method"] not in ("owner_stated", "goals_based", "liability_relative") and not any(
        e["kind"] == "po_frontier" for e in alloc.get("evidence", [])
    ):
        p.append(f"V16 allocation.evidence: method {alloc['method']} needs the po run that chose it")
    # V17 sector caps and the single-security cap are fractions below 1 to mean anything.
    if "max_single_security" in g and dec(g["max_single_security"]) == 0:
        p.append("V17 guidelines.max_single_security: 0 would forbid every holding")
    # V18 a held legacy position is not also excluded.
    for i, h in enumerate(doc["constraints"]["unique"].get("hold", [])):
        if h["symbol"].upper() in excluded:
            p.append(f"V18 constraints.unique.hold[{i}]: {h['symbol']} is both held and excluded")
    # V19 a dated withdrawal or contribution falls on or after the effective date.
    liq = doc["constraints"]["liquidity"]
    for key in ("withdrawals", "contributions"):
        for i, item in enumerate(liq.get(key, [])):
            if item["date"] < d["effective_from"]:
                p.append(f"V19 constraints.liquidity.{key}[{i}]: dated before the IPS takes effect")
    # V20 an implementation preference names its source.
    exp = doc.get("implementation", {}).get("expected_returns")
    if exp and exp["source"] == "supplied" and "file" not in exp:
        p.append("V20 implementation.expected_returns.file: supplied expected returns name their file")
    # V21 and V22 came with ips/1.1, V23 and V24 with ips/1.2, and V22's calculated limit with ips/1.3.
    if doc["schema"] == SCHEMAS[0]:
        p.extend(f"V21 risk.{k}: needs schema {SCHEMA}" for k in RISK_1_1 if k in r)
    if doc["schema"] in SCHEMAS[:2]:
        p.extend(f"V23 allocation.{k}: needs schema ips/1.2" for k in ALLOCATION_1_2 if k in alloc)
        p.extend(f"V24 document.{k}: needs schema ips/1.2" for k in DOCUMENT_1_2 if k in d)
    p.extend(total_stocks_problems(doc))
    p.extend(set_aside_problems(doc))
    p.extend(account_problems(doc))
    p.extend(questionnaire_problems(r, d["prepared_on"]))
    p.extend(loss_problems(doc))
    p.extend(review_problems(d))
    if "plan" in d and not any(x.startswith(("V15 document.plan", "V15 allocation.cma")) for x in p):
        p.extend(plan_problems(doc, base))
    if alloc.get("candidates") and not any(x.startswith("V15 allocation.candidates") for x in p):
        p.extend(candidate_problems(doc, base))
    if doc["schema"] not in SCHEMAS[:2] and d["status"] == "final":
        p.extend(final_problems(doc))
    return p


RISK_1_1 = ("questionnaires", "questionnaire_note", "loss")
ALLOCATION_1_2 = ("candidates", "choice_reason")
DOCUMENT_1_2 = ("prepared_by", "reviewed_by", "reviewed_on", "sop_version", "plan")


def total_stocks_problems(doc: dict[str, Any]) -> list[str]:
    """V26: the limit on stocks in total is about the SAA's classes, and the SAA is inside it."""
    x = doc["risk"].get("total_stocks")
    if x is None:
        return []
    where = "V26 risk.total_stocks"
    if doc["schema"] != SCHEMA:
        return [f"{where}: needs schema {SCHEMA}"]
    p, targets = [], {row["class"]: dec(row["target"]) for row in doc["saa"]}
    if strange := sorted(set(x["classes"]) - set(targets)):
        p.append(f"{where}.classes: {', '.join(strange)} has no row in saa")
    named = doc["risk"].get("loss", {}).get("stock_classes")
    if named and set(named) != set(x["classes"]):
        p.append(f"{where}.classes: is not the same list as risk.loss.stock_classes")
    total = sum((targets.get(c, Decimal(0)) for c in set(x["classes"])), Decimal(0))
    if total > dec(x["act_above"]):
        p.append(f"{where}.act_above: the SAA already has {pct(total, 1)} in stocks")
    if "never_above" in x and dec(x["never_above"]) < dec(x["act_above"]):
        p.append(f"{where}.never_above: cannot be less than act_above")
    return p


def set_aside_problems(doc: dict[str, Any]) -> list[str]:
    """V27: money set aside is in a known account, and cash in the mix is enough to hold what counts in it."""
    rows = doc["constraints"]["liquidity"].get("set_aside", [])
    if not rows:
        return []
    where = "V27 constraints.liquidity.set_aside"
    if doc["schema"] != SCHEMA:
        return [f"{where}: needs schema {SCHEMA}"]
    p, accounts = [], {a["name"] for a in doc["constraints"]["taxes"].get("accounts", [])}
    for i, row in enumerate(rows):
        if accounts and "account" in row and row["account"] not in accounts:
            p.append(f"{where}[{i}].account: {row['account']!r} is not in constraints.taxes.accounts")
    value = dec(doc["return_objective"]["derivation"]["portfolio_value"])
    cash = next((r for r in doc["saa"] if r["class"] == "cash"), None)
    inside = sum((dec(r["amount"]) for r in rows if r["in_mix"]), Decimal(0))
    most = (dec(cash["target"]) + dec(cash["corridor"])) * value if cash else Decimal(0)
    if inside > most:
        p.append(
            f"{where}: {money(inside)} counts as cash in the mix, but the cash class holds at most "
            f"{money(most)} before it is rebalanced; raise its target or corridor, or set in_mix = false"
        )
    if set_aside(doc) >= value:
        p.append(f"{where}: the amounts outside the mix leave nothing to invest")
    return p


def set_aside(doc: dict[str, Any]) -> Decimal:
    """The dollars set aside in cash outside the mix."""
    rows = doc["constraints"]["liquidity"].get("set_aside", [])
    return sum((dec(r["amount"]) for r in rows if not r["in_mix"]), Decimal(0))


ACCOUNT_1_3 = ("traded_by", "trading_rules", "vehicles")


def account_problems(doc: dict[str, Any]) -> list[str]:
    """V28: what each account can buy is approved for the class it is listed under."""
    p, classes = [], {row["class"] for row in doc["saa"]}
    approved = doc["guidelines"].get("vehicles", {})
    for a in doc["constraints"]["taxes"].get("accounts", []):
        where = f"V28 constraints.taxes.accounts {a['name']}"
        if doc["schema"] != SCHEMA:
            p += [f"{where}.{k}: needs schema {SCHEMA}" for k in ACCOUNT_1_3 if k in a]
            continue
        for cls, symbols in a.get("vehicles", {}).items():
            if cls not in classes:
                p.append(f"{where}.vehicles.{cls}: not an SAA class")
            elif other := sorted(set(symbols) - set(approved.get(cls, []))):
                p.append(f"{where}.vehicles.{cls}: {', '.join(other)} is not in guidelines.vehicles.{cls}")
    return p


def review_problems(d: dict[str, Any]) -> list[str]:
    """V24: a review follows the work, and a preparer reviews their own on a later day."""
    if "reviewed_on" not in d:
        return []
    if d["reviewed_on"] < d["prepared_on"]:
        return ["V24 document.reviewed_on: before prepared_on"]
    if d.get("reviewed_by") == d.get("prepared_by") and d["reviewed_on"] == d["prepared_on"]:
        return ["V24 document.reviewed_on: the preparer's own review is on a later day"]
    return []


def final_problems(doc: dict[str, Any]) -> list[str]:
    """V21 to V24: what a final file must hold, from ips/1.2."""
    d, r = doc["document"], doc["risk"]
    p = [f"V24 document.{k}: required in a final IPS" for k in DOCUMENT_1_2[:4] if k not in d]
    if doc["return_objective"]["derivation"]["method"] == "goals" and "plan" not in d:
        p.append("V24 document.plan: required in a final IPS whose goals come from a plan")
    if "loss" not in r:
        p.append("V22 risk.loss: required in a final IPS; the losses are compared before approval")
    elif x := r["loss"].get("exception"):
        p += [
            f"V22 risk.loss.exception.{k}: required in a final IPS; the client signs, and the CCO approves"
            for k in ("signed_on", "approved_by", "approved_on")
            if k not in x
        ]
    if not r.get("questionnaires") and not r.get("questionnaire_note"):
        p.append("V21 risk.questionnaire_note: no answers are recorded; say that the owner declined")
    if len(doc["allocation"].get("candidates", [])) < 3:
        p.append("V23 allocation.candidates: a final IPS records at least three mixes the owner was shown")
    return p


def read_plan(doc: dict[str, Any], base: Path) -> dict[str, Any]:
    """The financial plan the IPS cites, with the figures the two share."""
    cited = doc["document"].get("plan")
    if not cited:
        raise IpsError("document.plan: cite the financial plan first")
    path = base / cited["file"]
    if not path.is_file() or sha256_of(path) != cited["sha256"]:
        raise IpsError(f"document.plan: {cited['file']} is missing, or has changed since it was cited")
    plan, _ = load(path)
    if not str(plan.get("schema", "")).startswith("plan/1."):
        raise IpsError(f"document.plan: {cited['file']} is not a plan/1.x file")
    rates, planning = plan["rates"], plan["rates"].get("planning", {})
    return {
        "as_of": plan["document"]["as_of"],
        "value": sum(
            (dec(b["amount"]) for b in plan["balances"] if b["kind"] != "kept"), Decimal(0)
        ).quantize(Decimal("0.01")),
        "inflation": dec(planning.get("inflation_assumption", rates["inflation"])),
        "costs": dec(rates["advisory_fee"]) + dec(rates["fund_costs"]),
        "tax_drag": dec(rates["tax_drag"]) if "tax_drag" in rates else None,
        "origin": planning.get("origin"),
        "model": planning.get("model"),
        "left_out": plan.get("left_out", []),
    }


def left_out_rows(doc: dict[str, Any], base: Path) -> list[list[str]]:
    """The costs that the cited plan says it does not count, so neither does the required return."""
    if "plan" not in doc["document"]:
        return []
    return [
        [r["name"], money(r["amount"]) if "amount" in r else "Not known", r["why"]]
        for r in read_plan(doc, base)["left_out"]
    ]


def plan_problems(doc: dict[str, Any], base: Path) -> list[str]:
    """V25: the figures the plan and the IPS share are the same."""
    try:
        plan = read_plan(doc, base)
    except (IpsError, KeyError) as exc:
        return [f"V25 {exc}" if isinstance(exc, IpsError) else f"V25 document.plan: has no {exc}"]
    der, p = doc["return_objective"]["derivation"], []
    shared = {"as_of": plan["as_of"], "portfolio_value": plan["value"]}
    shared |= {"inflation": plan["inflation"], "costs": plan["costs"]}
    for key, theirs in shared.items():
        if key in der and (der[key] if key == "as_of" else dec(der[key])) != theirs:
            p.append(f"V25 return_objective.derivation.{key}: is {der[key]}, but the plan's is {theirs}")
    exp, cma = doc.get("implementation", {}).get("expected_returns", {}), doc["allocation"].get("cma")
    if cma and "file" in exp and is_forecast(base / cma["file"]):
        try:
            want = expected_returns(doc, plan, base / cma["file"])
            have = read_supplied(base / exp["file"])
        except (IpsError, OSError) as exc:
            return [*p, f"V25 implementation.expected_returns: {exc}"]
        if have != want["returns"]:
            p.append(
                f"V25 implementation.expected_returns.file: {exp['file']} is not the cited assumptions less "
                "the plan's costs; write it again with `expected`"
            )
        for where, entry in (("allocation.cma", cma), ("implementation.expected_returns", exp)):
            if entry["as_of"] != want["origin"]:
                p.append(f"V25 {where}.as_of: is {entry['as_of']}, but the assumptions are {want['origin']}")
    return p


# ── expected returns, from fafnir's assumptions and the plan's costs ────────────────────────

CMA_COLUMNS = {
    "class_code",
    "origin_date",
    "horizon_years",
    "exp_return_arith",
    "inflation_assumption",
    "model_name",
    "model_version",
    "run_id",
}


def _csv_rows(path: Path) -> list[dict[str, str]]:
    try:
        return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    except (OSError, UnicodeDecodeError) as exc:
        raise IpsError(f"cannot read {path}: {exc}", 3) from exc


def is_forecast(path: Path) -> bool:
    """Whether a cited assumptions file is the CSV of `duk forecast cma`, not one the owner made."""
    rows = _csv_rows(path)
    return bool(rows) and set(rows[0]) >= CMA_COLUMNS


def cma_rows(path: Path) -> list[dict[str, str]]:
    """The rows of `duk forecast cma`, refused when one is a past average, which `duk` serves for a class
    whose model has no approved forecast."""
    if not is_forecast(path):
        raise IpsError(f"{path.name}: not the CSV of `duk forecast cma`")
    rows = _csv_rows(path)
    if past := sorted({r["class_code"] for r in rows if r.get("series_code") == "ac_cma_trailing"}):
        raise IpsError(
            f"{path.name}: {', '.join(past)} has a past average (ac_cma_trailing), not a forecast; "
            "save the file again with --class for each class fafnir forecasts"
        )
    return rows


def in_use_until(origin: dt.date) -> dt.date:
    """The last day a set of assumptions may be used: the end of the fourth month after its own."""
    year, month = divmod(origin.year * 12 + origin.month + CMA_MONTHS, 12)
    return dt.date(year, month + 1, 1) - dt.timedelta(days=1)


def too_old(origin: dt.date, as_of: dt.date) -> str:
    return (
        f"the assumptions are of {origin}, which may be used from that date to {in_use_until(origin)}; "
        f"use the firm's set in use on {as_of}"
    )


def read_supplied(path: Path) -> dict[str, Decimal]:
    try:
        return {r["symbol"]: dec(r["expected_return"]) for r in _csv_rows(path)}
    except (KeyError, InvalidOperation) as exc:
        raise IpsError(f"{path.name}: needs the columns symbol and expected_return, both filled in") from exc


def borrowed(cma: Path) -> dict[str, str]:
    """Each class whose 10-year return `assumptions` took from another class, and which one."""
    rows = _csv_rows(cma) if cma.is_file() else []
    return {
        r["class_code"]: r["borrowed_from"]
        for r in rows
        if r.get("borrowed_from") and r.get("horizon_years") == "10"
    }


def borrowed_text(loans: dict[str, str], classes: set[str]) -> str:
    return ", ".join(f"{lab(k)} from {lab(v)}" for k, v in sorted(loans.items()) if k in classes)


def borrowed_note(doc: dict[str, Any], base: Path) -> str:
    """The sentences that mark a borrowed estimate, and tax taken off a tax-exempt one, beside the mixes."""
    cma = doc["allocation"].get("cma")
    used = {k for c in doc["allocation"].get("candidates", []) for k, w in c["weights"].items() if dec(w)}
    text = borrowed_text(borrowed(base / cma["file"]), used) if cma else ""
    note = f" Returns borrowed from another class, because the assumptions give none: {text}." if text else ""
    own_municipal = cma and "municipal" in used and "municipal" not in borrowed(base / cma["file"])
    if own_municipal and doc["document"].get("plan") and read_plan(doc, base)["tax_drag"]:
        note += (
            " The plan's tax is taken off every class alike, municipal bonds included, although their "
            "interest is free of federal income tax. Their return is understated."
        )
    return note


def expected_returns(doc: dict[str, Any], plan: dict[str, Any], cma: Path) -> dict[str, Any]:
    """D7: each class's 10-year arithmetic return less the plan's costs, keyed by the class's proxy."""
    rows = [r for r in cma_rows(cma) if r["horizon_years"] == "10"]
    for key in ("origin_date", "model_name", "model_version", "run_id", "inflation_assumption"):
        if len({r[key] for r in rows}) != 1:
            raise IpsError(f"{cma.name}: needs one {key} for its 10-year rows, and has several or none")
    by_class = {r["class_code"]: r for r in rows}
    if len(by_class) != len(rows):
        raise IpsError(f"{cma.name}: a class has more than one 10-year row")
    one = rows[0]
    origin, inflation = dt.date.fromisoformat(one["origin_date"]), dec(one["inflation_assumption"])
    model = f"{one['model_name']}@{one['model_version']}"
    if plan["tax_drag"] is None:
        raise IpsError("the plan states no rates.tax_drag; state it there, even as 0")
    if inflation != plan["inflation"]:
        raise IpsError(f"the assumptions use inflation of {inflation}, the plan {plan['inflation']}")
    if plan["origin"] and (origin, model) != (plan["origin"], plan["model"]):
        raise IpsError(
            f"the assumptions are {model} of {origin}, but the plan used {plan['model']} of {plan['origin']}"
        )
    if not origin <= plan["as_of"] <= in_use_until(origin):
        raise IpsError(f"{cma.name}: {too_old(origin, plan['as_of'])}")
    used = {r["class"] for r in doc["saa"] if dec(r["target"])}
    for c in doc["allocation"].get("candidates", []):
        used |= {k for k, w in c["weights"].items() if dec(w)}
    have = {c for c, r in by_class.items() if r["exp_return_arith"].strip()}
    if missing := sorted(used - have):
        raise IpsError(
            f"{cma.name}: no 10-year return for {', '.join(missing)}: use fafnir's class codes, and fill a "
            "class it gives none from the building blocks with `assumptions`"
        )
    off = plan["costs"] + plan["tax_drag"]
    returns = {
        r["proxy"]: dec(by_class[r["class"]]["exp_return_arith"]) - off
        for r in doc["saa"]
        if r["class"] in used
    }
    loans = borrowed_text(borrowed(cma), used)
    return {
        "returns": returns,
        "origin": origin,
        "model": model,
        "run": one["run_id"],
        "costs": off,
        "borrowed": loans,
    }


# ── the firm's building blocks ──────────────────────────────────────────────────────────────

BLOCKS_SCHEMA = "building-blocks/1.0"
GROUPS = ("stocks", "bonds", "cash", "other")
BLOCKS_SPEC: dict[str, Any] = {
    "schema": req("const", value=BLOCKS_SCHEMA),
    "document": req(
        "table",
        of={
            "version": req("semver"),
            "status": req("enum", values=["draft", "final"]),
            "as_of": req("date"),
            "prepared_by": opt("str"),
            "reviewed_by": opt("str"),
            "reviewed_on": opt("date"),
            "approved_by": opt("str"),
            "approved_on": opt("date"),
        },
    ),
    "step": req("fraction"),
    # What `optimize` gives po, and why (Section M.12).
    "optimizer": req(
        "table",
        of={
            "risk_aversion": req("decimal"),
            "view_confidence": req("fraction"),
            "robust_confidence": req("fraction"),
            "why": req("str"),
        },
    ),
    "class": req(
        "array",
        min=1,
        of={
            "class": req("classname"),
            "description": req("str"),
            "group": req("enum", values=list(GROUPS)),
            "proxy": req("str"),
            "why": req("str"),
            # A core class has a weight in the firm's reference mix, and may have limits on its share of
            # its group. A class held for a purpose replaces another one.
            "reference": opt("fraction"),
            "min_share": opt("fraction"),
            "max_share": opt("fraction"),
            "purpose": opt("str"),
            "replaces": opt("classname"),
            "max": opt("fraction"),
            # The fafnir class whose return stands in while fafnir gives this one none, and why.
            "borrows": opt("classname"),
            "borrows_why": opt("str"),
            # The fafnir series the optimizer's forecast must be, so that classes compared are made alike.
            "forecast_series": opt("str"),
        },
    ),
}


def blocks_problems(doc: dict[str, Any]) -> list[str]:
    """B1 to B9 (Section M.11), after the structure."""
    p: list[str] = []
    check_table(BLOCKS_SPEC, doc, "", p)
    if p:
        return [x.replace(SCHEMA, BLOCKS_SCHEMA) for x in p]
    d, rows, step = doc["document"], doc["class"], dec(doc["step"])
    names = [r["class"] for r in rows]
    core = {r["class"]: r for r in rows if "reference" in r}
    if len(set(names)) != len(names) or len({r["proxy"] for r in rows}) != len(rows):
        p.append("B1 class: a class or a proxy appears more than once")
    if step == 0 or Decimal(1) % step:
        p.append(f"B2 step: {step} does not divide 1 evenly")
    if (total := sum((dec(r["reference"]) for r in core.values()), Decimal(0))) != 1:
        p.append(f"B3 class: the reference weights sum to {total}, not exactly 1")
    for g in GROUPS[:3]:
        if not any(r["group"] == g and dec(r["reference"]) for r in core.values()):
            p.append(f"B3 class: the reference mix holds nothing in {g}")
    for r in rows:
        where = f"class {r['class']}"
        if ("reference" in r) == ("purpose" in r):
            p.append(f"B4 {where}: has either a weight in the reference mix, or a purpose")
        if "purpose" in r and r.get("replaces") not in core:
            p.append(f"B4 {where}: a class held for a purpose replaces a class of the reference mix")
        if "reference" in r and r["group"] == "other":
            p.append(f"B4 {where}: a class in the group other is held only for a purpose")
        if "borrows" in r and ("borrows_why" not in r or r["borrows"] == r["class"]):
            p.append(f"B5 {where}: a borrowed estimate names another class, and says why")
    for r in core.values() if not p else ():
        low, high = dec(r.get("min_share", 0)), dec(r.get("max_share", 1))
        if not low <= reference_shares(doc, r["group"])[r["class"]] <= high:
            p.append(f"B6 class {r['class']}: the reference mix is outside the limits {low} to {high}")
    stocks = [r for r in core.values() if r["group"] == "stocks"]
    if len({"forecast_series" in r for r in stocks}) > 1:
        p.append("B9 class: either every class of stocks names its forecast_series, or none does")
    o = doc["optimizer"]
    if dec(o["risk_aversion"]) <= 0 or not all(
        0 < dec(o[k]) < 1 for k in ("view_confidence", "robust_confidence")
    ):
        p.append("B8 optimizer: the risk aversion is above 0, and each confidence between 0 and 1")
    if d["status"] == "final":
        needs = ("prepared_by", "reviewed_by", "reviewed_on", "approved_by", "approved_on")
        p += [f"B7 document.{k}: needed in a final file" for k in needs if k not in d]
    return p


def reference_shares(blocks: dict[str, Any], group: str) -> dict[str, Decimal]:
    """Each core class's part of its group in the firm's reference mix."""
    rows = {
        r["class"]: dec(r["reference"]) for r in blocks["class"] if r["group"] == group and "purpose" not in r
    }
    return {k: w / sum(rows.values()) for k, w in rows.items()}


def load_blocks(path: Path) -> tuple[dict[str, Any], str]:
    doc, sha = load(path)
    if p := blocks_problems(doc):
        raise IpsError(f"{path} is not a valid {BLOCKS_SCHEMA}:\n  " + "\n  ".join(p))
    return doc, sha


def fill_assumptions(blocks: dict[str, Any], cma: Path) -> tuple[str, dict[str, str]]:
    """D8: fafnir's CSV, with the returns of each listed class it gives none taken from the class the
    building blocks name. A class fafnir covers keeps its own."""
    rows = cma_rows(cma)
    if "borrowed_from" in rows[0]:
        raise IpsError(f"{cma.name}: is already filled; start from fafnir's own file")
    figures = [c for c in rows[0] if c.startswith("exp_return")]
    keep = {*CMA_COLUMNS, *figures}
    every = {(r["class_code"], r["horizon_years"]): {**r, "borrowed_from": ""} for r in rows}
    have = {k: r for k, r in every.items() if all(r[c].strip() for c in figures)}
    horizons = list(dict.fromkeys(h for _, h in have))
    loans, wrong = {}, []
    for row in blocks["class"]:
        name, source = row["class"], row.get("borrows")
        lacks = [h for h in horizons if (name, h) not in have]
        if not lacks:
            continue
        if lacks != horizons:
            wrong.append(f"{name}: has a return at some horizons and not others")
        elif not source:
            wrong.append(
                f"{name}: fafnir gives no expected return, and the building blocks name none to borrow"
            )
        elif not all((source, h) in have for h in horizons):
            wrong.append(f"{name}: borrows from {source}, which has no expected return either")
        else:
            loans[name] = source
            for h in horizons:
                lender = have[source, h]
                own = every.get((name, h)) or {k: v if k in keep else "" for k, v in lender.items()}
                every[name, h] = {
                    **own,
                    **{c: lender[c] for c in figures},
                    "class_code": name,
                    "borrowed_from": source,
                }
    if wrong:
        raise IpsError("\n  ".join([f"{cma.name}: cannot be filled:", *wrong]))
    text = io.StringIO()
    writer = csv.DictWriter(text, [*rows[0], "borrowed_from"], lineterminator="\n")
    writer.writeheader()
    writer.writerows(every.values())
    return text.getvalue(), loans


def step_limits(blocks: dict[str, Any], group: str, total: Decimal) -> dict[str, tuple[Decimal, Decimal]]:
    """The least and most of each core class in a group's total, in whole steps inside the firm's limits."""
    step, out = dec(blocks["step"]), {}
    for r in blocks["class"]:
        if r["group"] == group and "reference" in r:
            steps = total * dec(r.get("min_share", 0)) / step
            least = steps.to_integral_value(rounding=ROUND_CEILING) * step
            out[r["class"]] = least, max(total * dec(r.get("max_share", 1)) // step * step, least)
    return out


def round_split(
    total: Decimal, shares: dict[str, Decimal], step: Decimal, most: dict[str, Decimal]
) -> dict[str, Decimal]:
    """D9: a total divided by the shares into whole steps that add up to it. The largest remainders round
    up, but none past the most a class may hold, and the class listed first wins a tie."""
    out = {k: (total * s // step) * step for k, s in shares.items()}
    short = int((total - sum(out.values(), Decimal(0))) / step)
    by_need = sorted(shares, key=lambda k: out[k] - total * shares[k])
    for k in [k for k in by_need if out[k] + step <= most[k]][:short]:
        out[k] += step
    if sum(out.values(), Decimal(0)) != total:
        raise IpsError(f"the firm's limits leave no way to divide {total} among {', '.join(shares)}")
    return {k: v for k, v in out.items() if v}


def group_totals(step: Decimal, stocks: Decimal, cash: Decimal) -> dict[str, Decimal]:
    totals = {"stocks": stocks, "bonds": 1 - stocks - cash, "cash": cash}
    if min(totals.values()) < 0 or any(v % step for v in totals.values()):
        raise IpsError(
            f"stocks {stocks} and cash {cash}: every weight is a multiple of {step}, up to 1 in all"
        )
    return totals


def build_mix(
    blocks: dict[str, Any],
    stocks: Decimal,
    cash: Decimal,
    hold: dict[str, Decimal],
    answer: dict[str, Decimal] | None = None,
) -> dict[str, Decimal]:
    """One mix in whole steps: the totals in stocks and cash, each group divided as the optimizer's answer
    is, or as the reference mix is without one, then what is held for a purpose."""
    step, listed = dec(blocks["step"]), {r["class"]: r for r in blocks["class"]}
    mix: dict[str, Decimal] = {}
    for g, total in group_totals(step, stocks, cash).items():
        shares = reference_shares(blocks, g)
        if answer and total:
            held = {k: max(answer.get(k, Decimal(0)), Decimal(0)) for k in shares}
            shares = {k: w / sum(held.values()) for k, w in held.items()}
        most = {k: high for k, (_, high) in step_limits(blocks, g, total).items()}
        mix |= round_split(total, shares, step, most)
    if any(v % step for v in hold.values()):
        raise IpsError(f"a class held for a purpose is a multiple of {step}")
    for name, weight in hold.items():
        row = listed.get(name)
        if not row or "purpose" not in row:
            raise IpsError(f"{name}: is not a class the building blocks list for a purpose")
        if weight > dec(row.get("max", 1)):
            raise IpsError(f"{name}: {weight} is over the most the building blocks allow, {row['max']}")
        left = mix.get(row["replaces"], Decimal(0)) - weight
        if left < 0:
            raise IpsError(f"{name}: replaces {row['replaces']}, and the mix holds less than {weight} of it")
        mix[row["replaces"]], mix[name] = left, weight
    return {k: mix[k] for k in listed if mix.get(k)}


def forecasts(blocks: dict[str, Any], cmas: list[Path], as_of: dt.date) -> dict[str, Any]:
    """D10: fafnir's 10-year arithmetic return of each class of the reference mix, less cash's. A class
    fafnir gives none, or that borrows one, has no forecast: Black-Litterman then infers its return. A class
    whose building block names a series takes that one, so that all stocks are forecast the same way."""
    core = [r for r in blocks["class"] if "reference" in r]
    rows: dict[str, list[dict[str, str]]] = {r["class"]: [] for r in core}
    for cma in cmas:
        for r in cma_rows(cma):
            mine = r["class_code"] in rows and dec(r["horizon_years"]) == 10
            if mine and r["exp_return_arith"].strip() and not r.get("borrowed_from"):
                rows[r["class_code"]].append(r)
    names, own = ", ".join(c.name for c in cmas), {}
    for r in core:
        k, series = r["class"], r.get("forecast_series")
        has = [x for x in rows[k] if not series or x.get("series_code") == series]
        if rows[k] and not has:
            raise IpsError(
                f"{names}: no {series} for {k}, the series its building block names; save it with "
                "`duk forecast cma --model NAME@VERSION:METHOD --class CODE` and pass both files"
            )
        if len({x["exp_return_arith"] for x in has}) > 1:
            raise IpsError(f"{names}: more than one 10-year return for {k}")
        if has:
            own[k] = has[0]
    cash = [r["class"] for r in core if r["group"] == "cash"]
    if missing := [c for c in cash if c not in own]:
        raise IpsError(
            f"{names}: no 10-year return for {', '.join(missing)}, which the others are set against"
        )
    found = [r["class"] for r in core if r["group"] != "cash" and r["class"] in own]
    if not found:
        raise IpsError(f"{names}: no 10-year return for any class of stocks or bonds")
    keys = ("origin_date", "model_name", "model_version", "run_id")
    which = {tuple(r[k] for k in keys) for r in own.values()}
    if len(which) > 1:
        raise IpsError(f"{names}: more than one date, model or run")
    origin, model, version, run = which.pop()
    if not dt.date.fromisoformat(origin) <= as_of <= in_use_until(dt.date.fromisoformat(origin)):
        raise IpsError(f"{names}: {too_old(dt.date.fromisoformat(origin), as_of)}")
    riskless = dec(own[cash[0]]["exp_return_arith"])
    return {
        "excess": {k: dec(own[k]["exp_return_arith"]) - riskless for k in found},
        "none": [r["class"] for r in core if r["group"] != "cash" and r["class"] not in own],
        "volatility": {k: dec(v) for k in found if (v := (own[k].get("volatility") or "").strip())},
        "series": {k: own[k].get("series_code") or "Not given" for k in found},
        "origin": origin,
        "source": f"{model} {version}, run {run}",
        "run": run,
    }


def views_text(blocks: dict[str, Any], sha: str, f: dict[str, Any]) -> str:
    """Each forecast as an absolute view, for `po --views`."""
    proxy = {r["class"]: r["proxy"] for r in blocks["class"]}
    out = [f"# Generated by ips_tool.py optimize from building blocks {sha}: regenerate, do not edit."]
    for k, excess in f["excess"].items():
        out += [
            "",
            "[[view]]",
            'kind = "absolute"',
            f"asset = {_toml_str(proxy[k])}",
            f"return = {excess:f}",
            f"source = {_toml_str(f['source'])}",
            f"date = {f['origin']}",
            f"confidence = {dec(blocks['optimizer']['view_confidence']):f}",
        ]
    return "\n".join([*out, ""])


def covariance_text(
    blocks: dict[str, Any], sha: str, f: dict[str, Any], cmas: list[Path], path: Path
) -> tuple[str, int]:
    """D11: the volatilities of fafnir's assumptions with the correlations of the same run, for
    `po --covariance supplied`, and the months the correlations were estimated from. Cash is riskless."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        about, rows = d["provenance"], {r["class_code"]: r for r in d["rows"]}
        months, runs, unit = int(about["n_months"]), about["run_ids"], about["units"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise IpsError(f"{path.name}: not the JSON of `duk forecast covariance --correlation`") from exc
    if unit != "correlation":
        raise IpsError(f"{path.name}: holds the {unit}; save it again with --correlation")
    if (about["origin_date"], runs) != (f["origin"], [f["run"]]):
        raise IpsError(
            f"{path.name}: run {', '.join(map(str, runs))} of {about['origin_date']}, "
            f"but the returns are from run {f['run']} of {f['origin']}"
        )
    vol = {}
    for r in (r for c in cmas for r in cma_rows(c) if dec(r["horizon_years"]) == 10):
        if (r.get("volatility") or "").strip():
            vol[r["class_code"]] = dec(r["volatility"])
    vol |= f["volatility"]
    risky = [r for r in blocks["class"] if r["group"] != "cash"]
    held = [r for r in risky if r["class"] in rows and r["class"] in vol]
    if missing := [r["class"] for r in risky if "reference" in r and r not in held]:
        raise IpsError(f"no volatility or no correlation for {', '.join(missing)}; run without --correlation")
    riskless = [r["proxy"] for r in blocks["class"] if r["group"] == "cash"]
    matrix = []
    for i, a in enumerate(held):
        cells = []
        for j, b in enumerate(held):
            x, y = (Decimal(str(rows[p["class"]][q["class"]])) for p, q in ((a, b), (b, a)))
            if abs(x - (1 if i == j else y)) > Decimal("1E-9"):
                raise IpsError(f"{path.name}: {a['class']} and {b['class']} are not a correlation")
            cells.append("1" if i == j else f"{(x if i < j else y).quantize(Decimal('1E-12')):f}")
        matrix.append(f"    [{', '.join(cells)}],")

    def names(symbols: list[str]) -> str:
        return ", ".join(_toml_str(s) for s in symbols)

    text = [
        f"# Generated by ips_tool.py optimize from building blocks {sha}: regenerate, do not edit.",
        'kind = "correlation"',
        'unit = "annual_fraction"',
        f"source = {_toml_str(f['source'] + ', ' + str(about['series_code']))}",
        f"run = {_toml_str(f['run'])}",
        f"date = {f['origin']}",
        f"assets = [{names([r['proxy'] for r in held])}]",
        f"riskless = [{names(riskless)}]",
        "matrix = [",
        *matrix,
        "]",
        "",
        "[volatilities]",
        *(f"{r['proxy']} = {vol[r['class']]:f}" for r in held),
        "",
    ]
    return "\n".join(text), months


def limits_text(blocks: dict[str, Any], sha: str, stocks: Decimal, cash: Decimal) -> str:
    """The limits of one mix, for `po --constraints`: each total, and each class's share of its group in
    whole steps inside the firm's limits, so that rounding the answer cannot break one."""
    proxy = {r["class"]: r["proxy"] for r in blocks["class"]}
    low, high, groups = {}, {}, []
    for g, total in group_totals(dec(blocks["step"]), stocks, cash).items():
        limits = step_limits(blocks, g, total)
        for k, (least, most) in limits.items():
            low[proxy[k]], high[proxy[k]] = least, most
        members = ", ".join(_toml_str(proxy[k]) for k in limits)
        groups += [
            "",
            "[[group]]",
            f'name = "{g}"',
            f"members = [{members}]",
            f"min = {total:f}",
            f"max = {total:f}",
        ]

    def table(limits: dict[str, Decimal]) -> str:
        return "{ " + ", ".join(f"{k} = {v:f}" for k, v in limits.items()) + " }"

    return "\n".join(
        [
            f"# Generated by ips_tool.py optimize from building blocks {sha}: regenerate, do not edit.",
            "[box]",
            "long_only = true",
            f"min_by_asset = {table(low)}",
            f"max_by_asset = {table(high)}",
            *groups,
            "",
        ]
    )


COVARIANCE = "covariance.toml"


def mix_name(stocks: Decimal) -> str:
    return f"stocks-{_num((stocks * 100).normalize())}"


BUILD_BMK = """build() {  # name, base date, last date, then SYMBOL=WEIGHT for each fund
  local name=$1 start=$2 end=$3 b x
  shift 3
  rm -f "$name.bmk" "$name.bmk-shm" "$name.bmk-wal"
  b=(bmk --bmk "$name.bmk")
  {
    bmk init "$name.bmk" --name "$name" --description "A mix of asset classes" --base-date "$start"
    for x in "$@"; do "${b[@]}" --as-of "$start" security add "${x%%=*}"; done
    "${b[@]}" methodology set --weighting custom --rebalance quarterly --effective-from "$start"
    "${b[@]}" reconstitute "$@" --effective-date "$start"
    "${b[@]}" refresh --through "$end"
    "${b[@]}" schedule propose
    "${b[@]}" schedule accept
    "${b[@]}" build
  } >"$name.log"
}"""


def optimize_script(
    blocks: dict[str, Any], sha: str, stocks: list[Decimal], start: dt.date, as_of: dt.date, supplied: int = 0
) -> str:
    """`supplied` is the months behind the correlations of covariance.toml, or 0 when there is none."""
    o = blocks["optimizer"]
    months = (as_of.year - start.year) * 12 + as_of.month - start.month
    risk = f"--covariance sample --months {months}"
    if supplied:
        # po's own default for tau, one over the months the covariance was estimated from.
        tau = (Decimal(1) / supplied).quantize(Decimal("1E-6"))
        risk = f"--covariance supplied --covariance-file {COVARIANCE} --tau {tau:f}"
    mix = " ".join(
        f"{r['proxy']}={_num(r['reference'])}" for r in blocks["class"] if dec(r.get("reference", 0))
    )
    return f"""#!/usr/bin/env bash
# Finds the best division of each mix. Generated by ips_tool.py optimize from building blocks
# {blocks["document"]["version"]} (SHA-256 {sha}): regenerate, do not edit. Writes only in this folder.
# Prices come from fafnir: bmk reads PORTABLE_SOURCE (fafnir).
set -euo pipefail
cd "$(dirname "$0")"
export PORTABLE_SOURCE="${{PORTABLE_SOURCE:-fafnir}}"
{BUILD_BMK}
build reference {iso(start)} {iso(as_of)} {mix}
for name in {" ".join(mix_name(s) for s in stocks)}; do
  po --bmk reference.bmk --as-of {iso(as_of)} --format json optimize \\
    --objective robust_mean_variance --robust-confidence {dec(o["robust_confidence"]):f} \\
    --risk-aversion {dec(o["risk_aversion"]):f} --expected black_litterman --views views.toml --prior book \\
    {risk} --constraints "$name.limits.toml" >"$name.optimize.json"
done
echo "wrote an answer for each mix"
"""


def read_answer(blocks: dict[str, Any], folder: Path, stocks: Decimal, as_of: dt.date) -> dict[str, Any]:
    """po's answer for one mix, once it is shown to be the run `optimize` wrote."""
    name = mix_name(stocks)
    path = folder / f"{name}.optimize.json"
    o, proxy = blocks["optimizer"], {r["proxy"]: r["class"] for r in blocks["class"]}
    reference = {r["proxy"]: dec(r["reference"]) for r in blocks["class"] if dec(r.get("reference", 0))}
    risk = folder / COVARIANCE
    supplied = risk.is_file()
    try:
        d = json.loads(path.read_text(encoding="utf-8"))["data"]
        bl, asked = d["black_litterman"], d["objective"]["parameters"]
        same = {
            "date": d["book"]["as_of"] == iso(as_of),
            "method": d["objective"]["name"] == "robust_mean_variance",
            "settings": dec(asked["risk_aversion"]) == dec(o["risk_aversion"])
            and dec(asked["robust_confidence"]) == dec(o["robust_confidence"])
            and all(dec(v["confidence"]) == dec(o["view_confidence"]) for v in bl["views"]),
            "reference mix": {w["asset"]: dec(w["weight"]) for w in bl["prior"]["weights"]} == reference,
            "forecasts": d["hashes"]["views"] == sha256_of(folder / "views.toml"),
            "limits": d["hashes"]["constraints"] == sha256_of(folder / f"{name}.limits.toml"),
            "volatility forecast": d["hashes"].get("covariance") == (sha256_of(risk) if supplied else None),
            "solution": d["diagnostics"]["status"] == "optimal",
        }
        weights = {proxy[r["asset"]]: dec(r["target"]) for r in d["rows"]}
        cov = bl["posterior_covariance"]
        vol = {proxy[a]: dec(cov["matrix"][i][i]).sqrt() for i, a in enumerate(cov["assets"])}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise IpsError(f"{path}: not po's answer for this mix; run optimize.sh") from exc
    if wrong := [k for k, ok in same.items() if not ok]:
        raise IpsError(
            f"{path.name}: another {' and '.join(wrong)} than the building blocks give; run optimize.sh"
        )
    return {"weights": weights, "volatility": vol}


def measure_script(
    blocks: dict[str, Any],
    sha: str,
    mixes: dict[str, dict[str, Decimal]],
    start: dt.date,
    as_of: dt.date,
    supplied: bool = False,
) -> str:
    proxy = {r["class"]: r["proxy"] for r in blocks["class"]}
    funds = [proxy[k] for k in proxy if any(k in m for m in mixes.values())]
    out = [
        "#!/usr/bin/env bash",
        f"# Measures the candidate mixes. Generated by ips_tool.py mixes from building blocks "
        f"{blocks['document']['version']}",
        f"# (SHA-256 {sha}): regenerate, do not edit. Writes only in this folder.",
        "#",
        "# Usage: PLAN_TOOL=path/to/plan_tool.py [EXPECTED=expected.csv] ./measure.sh",
        "#   PLAN_TOOL  the financial-plan skill's script, for the worst fall",
        "#   EXPECTED   what `ips_tool.py expected` wrote. Without it po uses past average returns, only to",
        "#              find the volatility: leave the expected returns' basis out of the IPS.",
        "#   MONTHS     the months of history po reads (60)"
        + (f". Not read with EXPECTED: {COVARIANCE} gives the volatility" if supplied else ""),
        "# Prices come from fafnir through duk, and bmk reads PORTABLE_SOURCE (fafnir).",
        "set -euo pipefail",
        ': "${PLAN_TOOL:?the path of plan_tool.py}"',
        'history=(--months "${MONTHS:-60}")',
        "returns=(--expected historical)",
        'if [[ -n "${EXPECTED:-}" ]]; then',
        '  returns=(--expected supplied --expected-file "$(realpath "$EXPECTED")")',
        *(["  history=()"] if supplied else []),
        "fi",
        'PLAN_TOOL=$(realpath "$PLAN_TOOL")',
        'cd "$(dirname "$0")"',
        'export PORTABLE_SOURCE="${PORTABLE_SOURCE:-fafnir}"',
        *([f"history+=(--covariance supplied --covariance-file {COVARIANCE})"] if supplied else []),
        "mkdir -p prices",
        f"for s in {' '.join(funds)}; do",
        f'  duk ph "$s" --adj --close -f month -s 1999-01-01 -e {iso(as_of)} --csv \\',
        '    -o "prices/$s.csv" >/dev/null',
        "done",
        BUILD_BMK,
        "measure() {  # name, then SYMBOL=WEIGHT for each fund",
        "  local name=$1 x mix=()",
        "  shift",
        f'  build "$name" {iso(start)} {iso(as_of)} "$@"',
        f'  po --bmk "$name.bmk" --as-of {iso(as_of)} --format json frontier "${{returns[@]}}" --points 2 \\',
        '    "${history[@]}" >"$name.frontier.json"',
        '  for x in "$@"; do mix+=(--mix "prices/${x%%=*}.csv=${x#*=}"); done',
        '  python3 "$PLAN_TOOL" fall "${mix[@]}" >"$name.fall.json"',
        "}",
        "sha() { sha256sum \"$1\" | cut -d' ' -f1; }",
        'here=$(basename "$PWD")',
        'echo "# Paste into the IPS, beside this folder." >candidates.toml',
    ]
    for name, mix in mixes.items():
        weights = ", ".join(f"{k} = {_toml_str(_num(w))}" for k, w in mix.items())
        out += [
            "",
            f"measure {name} " + " ".join(f"{proxy[k]}={_num(w)}" for k, w in mix.items()),
            "cat >>candidates.toml <<EOF",
            "",
            "[[allocation.candidates]]",
            f"name = {_toml_str(name)}",
            f"weights = {{ {weights} }}",
            f'frontier = {{ file = "$here/{name}.frontier.json", sha256 = "$(sha {name}.frontier.json)" }}',
            f'fall = {{ file = "$here/{name}.fall.json", sha256 = "$(sha {name}.fall.json)" }}',
            "EOF",
        ]
    return "\n".join([*out, 'echo "wrote candidates.toml"', ""])


def load_questionnaire(version: str) -> dict[str, Any]:
    """The firm's questions and scoring: assets/risk-questionnaire-VERSION.json, for a website to read too."""
    path = SKILL_DIR / "assets" / f"risk-questionnaire-{version}.json"
    if not re.fullmatch(r"\d+\.\d+", version) or not path.is_file():
        raise ValueError(f"there is no questionnaire version {version!r}")
    return json.loads(path.read_text(encoding="utf-8"))


def question_text(text: str, investments: Decimal) -> str:
    """Put the dollars in: {0.25} is a quarter of the investments, to 2 significant digits; {1:3} is to 3."""

    def amount(found: re.Match[str]) -> str:
        value = Decimal(found[1]) * investments
        step = Decimal(1).scaleb(max(value.adjusted() - int(found[2] or 2) + 1, 0))
        return f"${int((value / step).quantize(Decimal(1), ROUND_HALF_UP) * step):,}"

    return re.sub(r"\{([\d.]+)(?::(\d))?\}", amount, text)


def read_answers(questions: list[dict[str, Any]], text: str) -> dict[str, int]:
    """Each answer by question: the number on a scale, or the option's place from 0."""
    given = text.replace(",", " ").upper().split()
    if len(given) != len(questions):
        raise ValueError(f"needs {len(questions)} answers, and has {len(given)}")
    out = {}
    for i, (question, one) in enumerate(zip(questions, given, strict=True), 1):
        if scale := question.get("scale"):
            allowed = {str(n): n for n in range(scale["from"], scale["to"] + 1)}
        else:
            allowed = {chr(65 + n): n for n in range(len(question["options"]))}
        if one not in allowed:
            raise ValueError(f"question {i} must be from {next(iter(allowed))} to {list(allowed)[-1]}")
        out[question["id"]] = allowed[one]
    return out


def score_questionnaire(form: dict[str, Any], text: str) -> dict[str, Any]:
    """The score from 0 to 100, its band, the national comparison and the answers to discuss."""
    answers = read_answers(form["questions"], text)
    points = {
        question["id"]: answers[question["id"]] * question["scale"]["points_each"]
        if "scale" in question
        else question["options"][answers[question["id"]]]["points"]
        for question in form["questions"]
    }
    most = form["score"]["max_points"]
    score = (200 * sum(points.values()) + most) // (2 * most)  # rounds half up, in whole numbers
    band = next(b["name"] for b in form["score"]["bands"] if b["from"] <= score <= b["to"])

    def average(about: str) -> Fraction:
        ids = [question["id"] for question in form["questions"] if question["about"] == about]
        return Fraction(sum(points[i] for i in ids), len(ids))

    def holds(when: dict[str, Any]) -> bool:
        low, high = when.get("score", (0, 100))
        gap = when.get("bolder")
        return (
            low <= score <= high
            and all(answers[i] in chosen for i, chosen in when.get("answers", {}).items())
            and (gap is None or average(gap["about"]) - average(gap["than"]) >= gap["by"])
        )

    compare = form["compare"]
    return {
        "version": form["version"],
        "status": form["status"],
        "score": score,
        "band": band,
        "percent_lower": compare["percent_lower"][answers[compare["question"]]],
        "percent_lower_of": compare["group"],
        "discuss": [flag["text"] for flag in form["flags"] if any(holds(w) for w in flag["when"])],
    }


def questionnaire_model(form: dict[str, Any], investments: Decimal) -> list[tuple[Any, ...]]:
    """The form a client fills in. It shows no points and no score."""
    model: list[tuple[Any, ...]] = [
        ("title", form["title"]),
        ("p", form["intro"]),
        ("p", "Your name: ______________________________    Date: ____________________"),
    ]
    for i, question in enumerate(form["questions"], 1):
        model.append(("h3", f"{i}. {question_text(question['text'], investments)}"))
        if scale := question.get("scale"):
            ends = f"{scale['from']} is {scale['low'].lower()}. {scale['to']} is {scale['high'].lower()}."
            model.append(("p", f"{ends} Your number: ______"))
        else:
            options = [question_text(o["text"], investments) for o in question["options"]]
            model.append(("list", [f"{chr(65 + n)}. {text}" for n, text in enumerate(options)]))
    blanks = ", ".join(f"{i}: ____" for i in range(1, len(form["questions"]) + 1))
    model.append(("h3", "Your answers: a number for question 1, then a letter for each"))
    model.append(("p", blanks))
    model.append(
        (
            "p",
            "You may decline to answer. Your answers help your adviser understand how you feel about risk. "
            f"They do not choose your investments. Questionnaire version {form['version']}.",
        )
    )
    return model


def questionnaire_problems(r: dict[str, Any], prepared_on: dt.date) -> list[str]:
    """V21: the answers can be scored and are recent, and what they raise was discussed."""
    p, discuss = [], []
    for i, row in enumerate(r.get("questionnaires", [])):
        where = f"V21 risk.questionnaires[{i}]"
        if not 0 <= (prepared_on - row["taken_on"]).days <= 366:
            p.append(f"{where}.taken_on: must be in the year before document.prepared_on")
        if dec(row["investments"]) < 1000:
            p.append(f"{where}.investments: must be the amount the questions were shown with, 1000 or more")
        try:
            form = load_questionnaire(row["version"])
        except ValueError as exc:
            p.append(f"{where}.version: {exc}")
            continue
        try:
            got = score_questionnaire(form, row["answers"])
        except ValueError as exc:
            p.append(f"{where}.answers: {exc}")
            continue
        if got["band"] != r["willingness"]:
            got["discuss"].insert(0, f"The score, {got['score']}, is {lab(got['band']).lower()}.")
        discuss += [f"{row['person']}: {text}" for text in got["discuss"]]
    if discuss and not r.get("questionnaire_note"):
        p.append(
            "V21 risk.questionnaire_note: say what was discussed, and why willingness is right. "
            + " ".join(discuss)
        )
    return p


def loss_amount(doc: dict[str, Any]) -> Decimal:
    """D5: the SAA's worst past fall, in dollars, on the value the required return starts from."""
    value = dec(doc["return_objective"]["derivation"]["portfolio_value"])
    return dec(doc["risk"]["loss"]["worst_fall"]) * value


LOSS_1_2 = ("accepted", "accepted_on")
LOSS_1_3 = (
    "limit",
    "limit_case",
    "extra_years",
    "answered_on",
    "stock_classes",
    "highest_stocks",
    "sold_in_fall",
    "past_falls",
)


def stocks_in(x: dict[str, Any], weights: dict[str, Decimal]) -> Decimal:
    return sum((w for c, w in weights.items() if c in x["stock_classes"]), Decimal(0))


def most_stocks(x: dict[str, Any]) -> Decimal:
    """D13: the most in stocks the limit allows, less one step if an owner sold in a past fall."""
    step = SALE_STEP if x["sold_in_fall"] else Decimal(0)
    return max(Decimal(0), dec(x["highest_stocks"]) - step)


def loss_problems(doc: dict[str, Any]) -> list[str]:
    """V22: the SAA's worst past fall against the client's limit and what the plan can absorb."""
    x = doc["risk"].get("loss")
    if x is None:
        return []
    new = doc["schema"] == SCHEMA
    needed, others = (LOSS_1_3, LOSS_1_2) if new else (LOSS_1_2, (*LOSS_1_3, "exception"))
    p = [f"V22 risk.loss.{k}: required by {doc['schema']}" for k in needed if k not in x]
    p += [f"V22 risk.loss.{k}: not used by {doc['schema']}" for k in others if k in x]
    if p:
        return p
    fall = loss_amount(doc)
    if dec(x["capacity_hardest"]) > dec(x["capacity_base"]):
        p.append("V22 risk.loss.capacity_hardest: cannot be more than capacity_base")
    if new:
        p += limit_breaches(doc, x, fall)
    elif fall > dec(x["accepted"]):
        p.append(
            f"V22 risk.loss: the SAA once fell {money(fall)}, more than the {money(x['accepted'])} accepted"
        )
    if fall > dec(x["capacity_base"]):
        p.append(
            f"V22 risk.loss: the SAA once fell {money(fall)}, more than the {money(x['capacity_base'])} "
            "the core goals can absorb"
        )
    elif fall > dec(x["capacity_hardest"]) and not x.get("decision"):
        p.append(
            f"V22 risk.loss.decision: the SAA once fell {money(fall)}, more than the "
            f"{money(x['capacity_hardest'])} the core goals can absorb if {x['hardest_case']} also happens; "
            "record what the client decided"
        )
    return p


def limit_breaches(doc: dict[str, Any], x: dict[str, Any], fall: Decimal) -> list[str]:
    """V22, from ips/1.3: the calculated limit, the step for a past sale, and the exception to them."""
    p, targets = [], {row["class"]: dec(row["target"]) for row in doc["saa"]}
    if strange := sorted(set(x["stock_classes"]) - set(targets)):
        p.append(f"V22 risk.loss.stock_classes: {', '.join(strange)} has no row in saa")
    if dec(x["limit"]) > dec(x["capacity_base"]) and x["extra_years"] == 0:
        p.append("V22 risk.loss.limit: cannot be more than capacity_base without extra years of work")
    stocks, most = stocks_in(x, targets), most_stocks(x)
    over = []
    if fall > dec(x["limit"]):
        over.append(f"the SAA once fell {money(fall)}, more than the limit of {money(x['limit'])}")
    if stocks > most:
        after = " after the step for a past sale" if x["sold_in_fall"] else ""
        over.append(f"the SAA has {pct(stocks, 1)} in stocks, more than the {pct(most, 1)} allowed{after}")
    exc = x.get("exception")
    if exc is None:
        p += [f"V22 risk.loss: {text}. Choose less risk, or record an exception" for text in over]
        return p
    where = "V22 risk.loss.exception"
    if not over:
        p.append(f"{where}: the SAA is within the limit, so no exception is needed")
    if fall > dec(exc["amount"]):
        p.append(
            f"{where}.amount: the SAA once fell {money(fall)}, more than the {money(exc['amount'])} signed"
        )
    if dec(exc["amount"]) > dec(x["capacity_base"]):
        p.append(f"{where}.amount: no exception goes above capacity_base, {money(x['capacity_base'])}")
    if "approved_by" in exc and exc["approved_by"] == doc["document"].get("prepared_by"):
        p.append(f"{where}.approved_by: cannot be the person who prepared the IPS")
    if "signed_on" in exc and "approved_on" in exc and exc["approved_on"] < exc["signed_on"]:
        p.append(f"{where}.approved_on: before the client signed")
    return p


def limit_rows(x: dict[str, Any]) -> list[list[str]]:
    """T-4's rows for the calculated limit."""
    years = f"{x['extra_years']} more year{'' if x['extra_years'] == 1 else 's'} of work"
    step = (
        "They sold in a past fall, so one step of 5 points is taken off" if x["sold_in_fall"] else "No step"
    )
    rows = [
        [
            "Loss limit, calculated from the plan",
            money(x["limit"]),
            f"The largest lasting loss after which the core goals are still paid for in every setback "
            f"tested, with {years} if needed (their answer, {iso(x['answered_on'])}). "
            f"Set by: {x['limit_case']}. A forced early stop is shown apart",
        ],
        ["Most in stocks allowed", pct(most_stocks(x), 1), f"{step}. In past falls: {x['past_falls']}"],
    ]
    if exc := x.get("exception"):
        signed = f"signed {iso(exc['signed_on'])}" if "signed_on" in exc else "not yet signed"
        approved = (
            f"approved by {exc['approved_by']}, {iso(exc['approved_on'])}"
            if "approved_by" in exc and "approved_on" in exc
            else "not yet approved"
        )
        rows.append(
            ["Exception above the limit", money(exc["amount"]), f"{exc['reason']} ({signed}; {approved})"]
        )
    return rows


def risk_rows(doc: dict[str, Any]) -> list[list[str]]:
    """T-4's rows for the questionnaire and for the losses in dollars."""
    r = doc["risk"]
    rows = []
    for row in r.get("questionnaires", []):
        got = score_questionnaire(load_questionnaire(row["version"]), row["answers"])
        rows.append(
            [
                f"Questionnaire: {row['person']}",
                f"{got['score']} of 100, {lab(got['band']).lower()}",
                f"The firm's questionnaire {got['version']} ({got['status']}), {iso(row['taken_on'])}. "
                "An input to willingness; it decides nothing",
            ]
        )
    if x := r.get("loss"):
        if "limit" in x:
            rows += limit_rows(x)
        else:
            stated = f"Stated on {iso(x['accepted_on'])}"
            rows.append(["Largest loss the client accepts", money(x["accepted"]), stated])
        rows += [
            ["Largest loss the core goals can absorb", money(x["capacity_base"]), x["capacity_source"]],
            [f"The same, if {x['hardest_case']} also happens", money(x["capacity_hardest"]), "As above"],
            [
                "Worst past fall of the strategic allocation",
                f"{money(loss_amount(doc))} ({pct(x['worst_fall'], 1)})",
                f"{x['fall_period']}; {x['fall_source']}. History, not a forecast or a floor",
            ],
        ]
    return rows


def limit_problems(i: int, lim: dict[str, Any]) -> list[str]:
    where = f"risk.limits[{i}]"
    key = (lim["measure"], lim["view"], lim["tool"])
    rule = LIMIT_RULES.get(key)
    if rule is None:
        allowed = "; ".join(f"{m} {v} by {t}" for m, v, t in LIMIT_RULES)
        return [
            f"V8 {where}: {key[0]} {key[1]} measured by {key[2]} is not a measurement portable makes "
            f"({allowed})"
        ]
    out = []
    has_value, has_amount = "value" in lim, "amount" in lim
    if has_value == has_amount:
        out.append(f"V8 {where}: state exactly one of value (a fraction) or amount (dollars)")
    if has_amount and key not in AMOUNT_ALLOWED:
        out.append(f"V8 {where}: only risky's VaR and CVaR and pert's drawdown may be in dollars")
    for field, want in rule.items():
        if field not in lim:
            out.append(f"V8 {where}.{field}: required for {key[0]} by {key[2]} ({convention(key)})")
        elif want is not None and lim[field] != want:
            out.append(f"V8 {where}.{field}: must be {want!r} for {key[0]} by {key[2]} ({convention(key)})")
    for field in ("annualized", "horizon", "confidence", "periods", "months", "frequency"):
        if field in lim and field not in rule:
            out.append(f"V8 {where}.{field}: {key[0]} by {key[2]} takes no {field}")
    return out


def convention(key: tuple[str, str, str]) -> str:
    return {
        ("volatility", "ex_ante", "po"): "annualized, from po's covariance",
        ("volatility", "ex_ante", "risky"): "annualized, risky vol",
        ("volatility", "ex_post", "pert"): "the three-year standard deviation, 36 monthly returns",
        ("cvar", "ex_ante", "po"): "monthly, at a stated confidence, never annualized",
        ("cvar", "ex_ante", "risky"): "one period of a stated frequency, over a stated window",
        ("var", "ex_ante", "risky"): "one period of a stated frequency, over a stated window",
        ("max_drawdown", "ex_post", "pert"): "peak to trough, from pert risk",
        ("tracking_error", "ex_ante", "po"): "annualized, against the policy benchmark",
        ("tracking_error", "ex_post", "pert"): "annualized, over pert risk's 36 months",
    }[key]


def flow_problems(where: str, flow: dict[str, Any]) -> list[str]:
    if flow["frequency"] == "annual":
        if "end" not in flow:
            return [f"V10 {where}.end: a yearly flow needs an end date"]
        if flow["end"] < flow["start"]:
            return [f"V10 {where}.end: before its start"]
    elif "end" in flow:
        return [f"V10 {where}.end: a one-time flow has no end"]
    return []


def validate(doc: dict[str, Any], base: Path) -> list[str]:
    problems: list[str] = []
    check_table(SPEC, doc, "", problems)
    if problems:
        return problems
    return rules(doc, base)


# ── D1: the required return ─────────────────────────────────────────────────────────────────


def _years(start: dt.date, end: dt.date) -> Decimal:
    # Actual/365, stated in M.3.
    return Decimal((end - start).days) / Decimal(365)


def _schedule(flow: dict[str, Any]) -> list[dt.date]:
    if flow["frequency"] == "once":
        return [flow["start"]]
    dates, year = [], flow["start"].year
    while True:
        try:
            day = flow["start"].replace(year=year)
        except ValueError:  # 29 February in a common year
            day = dt.date(year, 2, 28)
        if day > flow["end"]:
            return dates
        dates.append(day)
        year += 1


def required_return(doc: dict[str, Any]) -> dict[str, Any]:
    """D1, in Decimal at 34 digits. Returns the figure and every step that made it."""
    ro = doc["return_objective"]
    basis, der = ro["basis"], ro["derivation"]
    method = der["method"]
    v = dec(der["portfolio_value"])
    if v <= 0:
        raise IpsError("portfolio_value must be positive")

    def need(key: str, why: str) -> Decimal:
        if key not in der:
            raise IpsError(f"{key} is required: {why}; state it, even as 0")
        return dec(der[key])

    infl = None if basis["real"] else need("inflation", "the required return is nominal")
    tax = None if basis["after_tax"] else need("tax_rate", "the required return is before tax")
    costs = None if basis["net_of_fees"] else need("costs", "the required return is gross of fees")
    if tax is not None and tax >= 1:
        raise IpsError("tax_rate must be below 1")
    steps: list[dict[str, str]] = []
    with localcontext() as ctx:
        ctx.prec = 34
        ctx.rounding = ROUND_HALF_EVEN
        if method == "spending_rate":
            spend = need("annual_spending", "the spending-rate method divides it by the value")
            base = spend / v
            steps.append({"step": "spending rate S / V", "value": str(base)})
            infl_in_base = False
        else:
            base = _goal_rate(doc, v, infl, steps)
            infl_in_base = True
        r = base
        if tax is not None and tax != 0:
            r = r / (1 - tax)
            steps.append({"step": "before tax: r / (1 - t)", "value": str(r)})
        if infl is not None and not infl_in_base:
            r = (1 + r) * (1 + infl) - 1
            steps.append({"step": "nominal: (1 + r)(1 + inflation) - 1", "value": str(r)})
        if costs is not None and costs != 0:
            r = (1 + r) * (1 + costs) - 1
            steps.append({"step": "gross of fees: (1 + r)(1 + costs) - 1", "value": str(r)})
    return {
        "method": method,
        "basis": {**basis, "compounding": "geometric"},
        "steps": steps,
        "required": str(r),
        "rounded": str(q(r)),
    }


def _goal_rate(doc: dict[str, Any], v: Decimal, infl: Decimal | None, steps: list[dict[str, str]]) -> Decimal:
    der = doc["return_objective"]["derivation"]
    if "as_of" not in der:
        raise IpsError("as_of is required by the goals method: the date the value is measured")
    t0 = der["as_of"]
    goals = doc.get("goals", [])
    if not goals:
        raise IpsError("the goals method needs at least one goal")
    flows: list[tuple[Decimal, Decimal]] = []  # (years from t0, signed nominal-or-real amount)
    real = doc["return_objective"]["basis"]["real"]
    for sign, items, label in ((-1, goals, "goal"), (1, der.get("flows", []), "flow")):
        for item in items:
            for day in _schedule(item):
                if day <= t0:
                    raise IpsError(f"{label} {item['name']!r} pays on {day}, not after as_of {t0}")
                t = _years(t0, day)
                amount = dec(item["amount"])
                if item["basis"] == "real" and not real:
                    amount = amount * (1 + infl) ** t  # type: ignore[operator]
                elif item["basis"] == "nominal" and real:
                    raise IpsError(
                        f"{label} {item['name']!r} is nominal but the required return is real; "
                        "state it in today's dollars"
                    )
                flows.append((t, sign * amount))

    def surplus(r: Decimal) -> Decimal:
        return v + sum((a / (1 + r) ** t for t, a in flows), Decimal(0))

    lo, hi = Decimal("-0.5"), Decimal("1.0")
    grid = [lo + (hi - lo) * Decimal(k) / 300 for k in range(301)]
    signs = [surplus(r) > 0 for r in grid]
    changes = sum(1 for a, b in zip(signs, signs[1:], strict=False) if a != b)
    if changes == 0:
        raise IpsError("no rate between -50% and 100% funds the goals from the value and flows")
    if changes > 1:
        raise IpsError(
            "more than one rate funds the goals: the flows change sign more than once; restate them"
        )
    a, b = lo, hi
    fa = surplus(a)
    while b - a > TOLERANCE:
        m = (a + b) / 2
        fm = surplus(m)
        if (fm > 0) == (fa > 0):
            a, fa = m, fm
        else:
            b = m
    r = (a + b) / 2
    steps.append(
        {
            "step": f"the one rate at which the value and {len(flows)} dated flows fund every goal "
            f"({'real' if real else 'nominal'}, Actual/365, bisection to 1e-12)",
            "value": str(r),
        }
    )
    return r


# ── evidence: the SAA's figures from po and risky ──────────────────────────────────────────

PINNED = {"po_frontier": ("po-frontier", 1), "risky_vol": ("risky-vol", 1), "risky_var": ("risky-var", 1)}


def read_evidence(doc: dict[str, Any], base: Path) -> dict[str, Any]:
    """The po and risky answers the IPS cites, each on the policy benchmark, schema pinned."""
    out: dict[str, Any] = {}
    for e in doc["allocation"].get("evidence", []):
        path = base / e["file"]
        answer = json.loads(path.read_text(encoding="utf-8"))
        name, major = PINNED[e["kind"]]
        stated = str(answer.get("$schema", ""))
        m = re.match(rf"^{re.escape(name)}-(\d+)\.(\d+)\.json$", stated)
        if not m or int(m.group(1)) != major:
            raise IpsError(
                f"{e['file']}: is {stated or 'unversioned'}, and this skill reads {name}-{major}.x"
            )
        data = answer["data"]
        book = data["book"]
        if book["source"] != "bmk" or book["name"] != doc["benchmark"]["name"]:
            raise IpsError(
                f"{e['file']}: was run on {book['name']!r} ({book['source']}), not the policy benchmark "
                f"{doc['benchmark']['name']!r}"
            )
        entry = {"file": e["file"], "as_of": answer.get("as_of"), "portable": answer.get("portable_version")}
        if e["kind"] == "po_frontier":
            tail = data.get("tail_risk")
            entry.update(
                expected_return=data["current"]["expected_return"],
                volatility=data["current"]["volatility"],
                source=data["expected_returns"].get("method"),
                tail=None
                if tail is None
                else {
                    "confidence": tail["confidence"],
                    "cvar": tail["current"]["cvar"],
                    "var": tail["current"]["var"],
                },
            )
        elif e["kind"] == "risky_vol":
            entry.update(volatility=data["volatility"]["annualized"], months=data["sample"]["observations"])
        else:
            entry.update(
                horizon=data["horizon"],
                periods=data["window"]["periods"],
                measures=[
                    {"confidence": m_["confidence"], "var": m_["var"], "cvar": m_["cvar"]}
                    for m_ in data["measures"]
                ],
            )
        out[e["kind"]] = entry
    return out


def returns_verdict(doc: dict[str, Any], method: str | None = None) -> str | None:
    """Why a po run's expected return cannot be set beside the required return, or None when it can.
    "Not tested" means that it is not an estimate the IPS stands behind, so it is not printed either."""
    exp = doc.get("implementation", {}).get("expected_returns")
    if not exp:
        return "Not tested: the IPS does not state the expected returns' basis"
    if "historical" in (method, exp["source"]):
        return "Not tested: the run used average past returns, which are not an estimate"
    if {k: exp["basis"][k] for k in BASIS} != doc["return_objective"]["basis"]:
        return "Not compared: the expected returns and the required return are on different bases"
    return None


def geometric(arithmetic: Decimal, volatility: Decimal) -> Decimal:
    """D3: the arithmetic return less half the variance."""
    with localcontext() as ctx:
        ctx.prec = 34
        return arithmetic - volatility * volatility / 2


def ten_year_range(growth: Decimal, volatility: Decimal) -> str:
    """D12: where the yearly compound result over ten years falls nine times in ten, by chance alone."""
    with localcontext() as ctx:
        ctx.prec = 34
        step = Decimal("1.645") * volatility / Decimal(10).sqrt()
        low, high = ((1 + growth) * (sign * step).exp() - 1 for sign in (-1, 1))
    return f"{pct(low, 1)} to {pct(high, 1)}"


def read_candidates(doc: dict[str, Any], base: Path) -> list[dict[str, Any]]:
    """D6: each mix the owner was shown, from its own po run and `plan_tool.py fall` answer."""
    value = dec(doc["return_objective"]["derivation"]["portfolio_value"])
    required = dec(doc["return_objective"]["required"])
    saa = {row["class"]: dec(row["target"]) for row in doc["saa"]}
    proxies = {row["proxy"]: row["class"] for row in doc["saa"]}
    out = []
    for c in doc["allocation"].get("candidates", []):
        frontier = json.loads((base / c["frontier"]["file"]).read_text(encoding="utf-8"))
        name, major = PINNED["po_frontier"]
        if not str(frontier.get("$schema", "")).startswith(f"{name}-{major}."):
            raise IpsError(f"{c['frontier']['file']}: is not a {name}-{major}.x answer")
        fall = json.loads((base / c["fall"]["file"]).read_text(encoding="utf-8"))
        if not {"worst_fall", "from", "to"} <= set(fall):
            raise IpsError(f"{c['fall']['file']}: is not an answer of `plan_tool.py fall`")
        data, weights = frontier["data"], {k: dec(w) for k, w in c["weights"].items()}
        arithmetic, volatility = (dec(data["current"][k]) for k in ("expected_return", "volatility"))
        # With supplied returns, the run's own return shows whether it was made at these weights.
        given = {v["asset"]: dec(v["value"]) for v in data["expected_returns"].get("values", [])}
        implied = None
        if data["expected_returns"].get("method") == "supplied" and set(given) <= set(proxies):
            implied = sum((weights.get(proxies[a], Decimal(0)) * v for a, v in given.items()), Decimal(0))
        growth = geometric(arithmetic, volatility)
        comparable = returns_verdict(doc, data["expected_returns"].get("method")) is None
        out.append(
            {
                "name": c["name"],
                "weights": weights,
                "agrees": implied is None or abs(implied - arithmetic) < Decimal("1E-6"),
                "chosen": {k: w for k, w in weights.items() if w} == {k: w for k, w in saa.items() if w},
                "growth": growth if comparable else None,
                "reaches": growth >= required if comparable else None,
                "volatility": volatility,
                "fall": dec(fall["worst_fall"]),
                "period": f"{fall['from']} to {fall['to']}",
                "dollars": dec(fall["worst_fall"]) * value,
            }
        )
    return out


def candidate_problems(doc: dict[str, Any], base: Path) -> list[str]:
    """V23: the mixes are whole, one of them is the SAA, and more risk than the goals need has a reason."""
    try:
        mixes = read_candidates(doc, base)
    except (IpsError, KeyError, ValueError) as exc:
        return [f"V23 allocation.candidates: {exc}"]
    p, classes = [], {row["class"] for row in doc["saa"]}
    if len({m["name"] for m in mixes}) != len(mixes):
        p.append("V23 allocation.candidates: a name appears more than once")
    for i, m in enumerate(mixes):
        where = f"V23 allocation.candidates[{i}] {m['name']}"
        if sum(m["weights"].values(), Decimal(0)) != 1:
            p.append(f"{where}: the weights do not sum to exactly 1")
        if extra := sorted(set(m["weights"]) - classes):
            p.append(f"{where}: {', '.join(extra)} has no row in saa; add it, with a target of 0 if unused")
        if not m["agrees"]:
            p.append(f"{where}: the po run's return is not the one these weights give; was it another mix?")
    chosen = [m for m in mixes if m["chosen"]]
    if len(chosen) != 1:
        return [*p, "V23 allocation.candidates: exactly one must have the SAA's targets"]
    mix, loss = chosen[0], doc["risk"].get("loss")
    if loss and abs(dec(loss["worst_fall"]) - mix["fall"]) > Decimal("0.0005"):
        p.append(
            f"V23 risk.loss.worst_fall: is {loss['worst_fall']}, but {mix['name']}'s answer is {mix['fall']}"
        )
    if loss and set(LOSS_1_3) <= set(loss):
        for m in mixes:
            stocks, highest = stocks_in(loss, m["weights"]), dec(loss["highest_stocks"])
            within = m["dollars"] <= dec(loss["limit"])
            if (within and stocks >= highest + SALE_STEP) or (not within and stocks <= highest):
                p.append(
                    f"V22 risk.loss.highest_stocks: {m['name']}, with {pct(stocks, 1)} in stocks, is "
                    f"{'within' if within else 'over'} the limit in dollars, but {loss['highest_stocks']} "
                    "says otherwise"
                )
    enough = [m for m in mixes if m["reaches"] and m["fall"] < mix["fall"]]
    if mix["reaches"] and enough and not doc["allocation"].get("choice_reason"):
        least = min(enough, key=lambda m: m["fall"])
        p.append(
            f"V23 allocation.choice_reason: {least['name']} also reaches the required return with a "
            f"smaller worst fall; say why the owner chose {mix['name']}"
        )
    return p


def candidate_rows(doc: dict[str, Any], mixes: list[dict[str, Any]]) -> list[list[str]]:
    """T-21's rows, the least risky mix first."""
    loss, rows = doc["risk"].get("loss", {}), []
    for m in sorted(mixes, key=lambda m: m["fall"]):
        weights = ", ".join(f"{lab(k)} {pct(w, 0)}" for k, w in m["weights"].items() if w)
        accepted = absorb = "Not stated"
        if "accepted" in loss:
            accepted = "Within" if m["dollars"] <= dec(loss["accepted"]) else "Exceeds"
        elif set(LOSS_1_3) <= set(loss):
            within = m["dollars"] <= dec(loss["limit"]) and stocks_in(loss, m["weights"]) <= most_stocks(loss)
            accepted = "Within" if within else "Exceeds"
        if "capacity_base" in loss and "capacity_hardest" in loss:
            absorb = (
                "Within"
                if m["dollars"] <= dec(loss["capacity_hardest"])
                else "Only if nothing else goes wrong"
                if m["dollars"] <= dec(loss["capacity_base"])
                else "Exceeds"
            )
        rows.append(
            [
                m["name"] + (" (chosen)" if m["chosen"] else ""),
                weights,
                f"{pct(m['fall'], 1)}, ${m['dollars']:,.0f}",
                accepted,
                absorb,
                "Not tested"
                if m["growth"] is None
                else f"{pct(m['growth'], 1)} ({ten_year_range(m['growth'], m['volatility'])})",
                "Not tested" if m["reaches"] is None else "Yes" if m["reaches"] else "No",
                pct(m["volatility"], 1),
            ]
        )
    return rows


CANDIDATE_HEADERS = [
    "Mix",
    "Weights",
    "Worst past fall",
    "Against the loss limit",
    "Against what the core goals can absorb",
    "Estimated return",
    "Reaches the required return",
    "Volatility",
]
CANDIDATE_NOTE = (
    "The falls are history, not forecasts or floors, and are in dollars of the portfolio today. Estimated "
    "returns and volatility are portable's, theoretical, and compound returns are approximated (D3). "
    "The range beside a return is where the yearly result over ten years would fall nine times in ten, by "
    "chance alone, if the estimate were exactly right (D12). The estimate may be wrong too."
)


def saa_checks(doc: dict[str, Any], ev: dict[str, Any]) -> list[dict[str, str]]:
    """D2, the IPS's limits against the SAA's own ex-ante figures, and D3 for the return."""
    rows: list[dict[str, str]] = []
    ro = doc["return_objective"]
    fr = ev.get("po_frontier")
    if fr:
        arith, vol = dec(fr["expected_return"]), dec(fr["volatility"])
        geo = geometric(arith, vol)
        verdict = returns_verdict(doc, fr["source"]) or (
            "Meets" if geo >= dec(ro["required"]) else "Falls short"
        )
        rows.append(
            {
                "check": "Expected return against the required return",
                "ips": f"{pct(ro['required'])} required (geometric)",
                "saa": "Not tested"
                if verdict.startswith("Not tested")
                else f"{pct(arith)} arithmetic; about {pct(geo)} geometric (D3). Over ten years, "
                f"{ten_year_range(geo, vol)} a year nine times in ten (D12)",
                "source": fr["file"],
                "verdict": verdict,
            }
        )
    for i, lim in enumerate(doc["risk"]["limits"]):
        key = (lim["measure"], lim["view"], lim["tool"])
        figure, source = None, None
        if key == ("volatility", "ex_ante", "po") and fr:
            figure, source = dec(fr["volatility"]), fr["file"]
        elif key == ("cvar", "ex_ante", "po") and fr and fr["tail"] and "value" in lim:
            # po's CVaR is monthly at the run's one confidence (portable ADR 0061, #90 part 2).
            if dec(fr["tail"]["confidence"]) == dec(lim["confidence"]):
                figure, source = dec(fr["tail"]["cvar"]), fr["file"]
        elif key == ("volatility", "ex_ante", "risky") and "risky_vol" in ev:
            figure, source = dec(ev["risky_vol"]["volatility"]), ev["risky_vol"]["file"]
        elif key in (("var", "ex_ante", "risky"), ("cvar", "ex_ante", "risky")) and "risky_var" in ev:
            rv = ev["risky_var"]
            horizon = {"1D": "one session", "1M": "one month"}[lim["horizon"]]
            if rv["horizon"] == horizon and rv["periods"] == lim["periods"] and "value" in lim:
                for m in rv["measures"]:
                    if dec(m["confidence"]) == dec(lim["confidence"]):
                        figure, source = dec(m[lim["measure"]]), rv["file"]
        label = f"{lim['measure'].replace('_', ' ')} ({lim['view'].replace('_', ' ')}, {lim['tool']})"
        limit_text = pct(lim["value"]) if "value" in lim else money(lim["amount"])
        if figure is None:
            ex_post = lim["view"] == "ex_post"
            rows.append(
                {
                    "check": f"Limit {i + 1}: {label}",
                    "ips": f"at most {limit_text}",
                    "saa": "ex post: measured on the portfolio's own record" if ex_post else "not measured",
                    "source": "",
                    "verdict": "Monitored" if ex_post else "Not measured: no cited run in this convention",
                }
            )
        else:
            rows.append(
                {
                    "check": f"Limit {i + 1}: {label}",
                    "ips": f"at most {limit_text}",
                    "saa": pct(figure),
                    "source": source or "",
                    "verdict": "Within" if figure <= dec(lim["value"]) else "Breaches",
                }
            )
    return rows


# ── canonical JSON ──────────────────────────────────────────────────────────────────────────


def to_json(node: Any) -> Any:
    if isinstance(node, dict):
        return {k: to_json(v) for k, v in sorted(node.items())}
    if isinstance(node, list):
        return [to_json(v) for v in node]
    if isinstance(node, Decimal):
        return str(node)
    if isinstance(node, dt.date):
        return node.isoformat()
    return node


def canonical(doc: dict[str, Any], sha: str, name: str) -> str:
    body = to_json(doc)
    body["source"] = {"file": name, "sha256": sha}
    return json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# ── the document model ──────────────────────────────────────────────────────────────────────

LABEL = {
    "below_average": "Below average",
    "average": "Average",
    "above_average": "Above average",
    "calendar": "Calendar",
    "corridor": "Corridor (percentage-of-portfolio bands)",
    "calendar_and_corridor": "Calendar review with corridor triggers",
    "target": "back to target",
    "edge": "back to the edge of the corridor",
    "halfway": "halfway back to target",
    "taxable": "Taxable",
    "tax_deferred": "Tax-deferred",
    "tax_exempt": "Tax-exempt",
}


def lab(value: Any) -> str:
    return LABEL.get(str(value), str(value).replace("_", " "))


def yesno(value: bool) -> str:
    return "Yes" if value else "No"


def basis_text(b: dict[str, Any]) -> str:
    return ", ".join(
        [
            "real" if b["real"] else "nominal",
            "after tax" if b["after_tax"] else "before tax",
            "net of fees" if b["net_of_fees"] else "gross of fees",
        ]
    )


def goal_rows(goals: list[dict[str, Any]], plain: bool = False) -> list[list[str]]:
    """T-1's rows. Payments that differ only by the year in their name, such as a loan's for each year or
    the last part of a yearly cost, are one row. `plain` rounds to dollars and shortens the dates."""
    show = dollars if plain else money
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for goal in goals:
        name = re.sub(r" (19|20|21)\d\d$", "", goal["name"])
        groups.setdefault((name, goal["basis"], goal["priority"]), []).append(goal)

    def span(first: dt.date, last: dt.date) -> str:
        if not plain:
            return f"{iso(first)} to {iso(last)}"
        return str(first.year) if first.year == last.year else f"{first.year} to {last.year}"

    rows = []
    for (name, basis, priority), group in groups.items():
        yearly = [g for g in group if g["frequency"] == "annual"]
        once = [g for g in group if g["frequency"] == "once"]
        parts = [(show(g["amount"]), f"Yearly, {span(g['start'], g['end'])}") for g in yearly]
        if len(once) == 1:
            on = once[0]["start"]
            parts.append((show(once[0]["amount"]), f"{on:%B} {on.year}" if plain else iso(on)))
        elif once:
            amounts, dates = [dec(g["amount"]) for g in once], [g["start"] for g in once]
            low, high, total = show(min(amounts)), show(max(amounts)), show(sum(amounts, Decimal(0)))
            each = low if low == high else f"{low} to {high}"
            parts.append(
                (f"{each} each, {total} in all", f"{len(once)} payments, {span(min(dates), max(dates))}")
            )
        amount, when = ("; then ".join(p[i] for p in parts) for i in (0, 1))
        rows.append([name if len(group) > 1 else group[0]["name"], amount, when, basis, priority])
    return rows


def build_model(
    doc: dict[str, Any], sha: str, base: Path, previous: dict[str, Any] | None
) -> list[tuple[Any, ...]]:
    """The IPS as blocks: ("title", text), ("h", id, text), ("p", text), ("list", items),
    ("table", id, caption, headers, rows). Markdown and HTML are both written from this."""
    d, inv, ro, risk = doc["document"], doc["investor"], doc["return_objective"], doc["risk"]
    con, g, b, rb = doc["constraints"], doc["guidelines"], doc["benchmark"], doc["rebalancing"]
    m: list[tuple[Any, ...]] = [("title", f"{d['title']}: {d['investor']}")]
    status = "Final" if d["status"] == "final" else "Draft: not yet approved by the owner"
    m.append(
        (
            "table",
            "T-0",
            "Document",
            ["Item", "Value"],
            [
                ["Version", d["version"]],
                ["Status", status],
                ["Effective from", iso(d["effective_from"])],
                ["Prepared on", iso(d["prepared_on"])],
                *([["Prepared by", d["prepared_by"]]] if "prepared_by" in d else []),
                *(
                    [["Reviewed by", f"{d.get('reviewed_by', 'Not stated')}, {iso(d['reviewed_on'])}"]]
                    if "reviewed_on" in d
                    else []
                ),
                *([["Procedure", d["sop_version"]]] if "sop_version" in d else []),
                *(
                    [["Financial plan", f"{d['plan']['file']} (SHA-256 {d['plan']['sha256'][:12]})"]]
                    if "plan" in d
                    else []
                ),
                ["Approved on", iso(d["approved_on"]) if "approved_on" in d else "Not yet approved"],
                [
                    "Supersedes",
                    f"{d['supersedes']['version']} (SHA-256 {d['supersedes']['sha256'][:12]})"
                    if "supersedes" in d
                    else "None",
                ],
                ["Review", f"{lab(d['review_frequency']).capitalize()}; next by {iso(d['next_review'])}"],
                ["Source file SHA-256", sha],
            ],
        )
    )

    m += [("h", "1", "1. Purpose and scope"), ("p", d["scope"])]
    m += [("p", "The IPS is reviewed when any of these occurs:"), ("list", d["review_triggers"])]

    m += [("h", "2", "2. Investor circumstances and goals"), ("p", inv["summary"])]
    m.append(("p", f"Life stage: {lab(inv['stage'])}."))
    if inv.get("circumstances"):
        m.append(("list", inv["circumstances"]))
    if doc.get("goals"):
        rows = goal_rows(doc["goals"])
        m.append(("table", "T-1", "Goals", ["Goal", "Amount", "When", "Dollars", "Priority"], rows))

    m.append(("h", "3", "3. Return objective"))
    m.append(("p", ro["narrative"]))
    rr = required_return(doc)
    rows = [["Required return", pct(ro["required"]), f"Geometric; {basis_text(ro['basis'])}"]]
    if "desired" in ro:
        rows.append(["Desired return", pct(ro["desired"]), f"Geometric; {basis_text(ro['basis'])}"])
    m.append(("table", "T-2", "Return objective", ["Objective", "Rate", "Basis"], rows))
    if rows := left_out_rows(doc, base):
        m.append(
            ("p", "The financial plan does not count these costs, so the required return does not either.")
        )
        m.append(("table", "T-22", "Costs left out of the plan", ["Cost", "Amount", "Why"], rows))
    der = ro["derivation"]
    inputs = [["Method", lab(rr["method"])], ["Portfolio value", money(der["portfolio_value"])]]
    for key, fmt in (
        ("annual_spending", money),
        ("as_of", iso),
        ("inflation", pct),
        ("tax_rate", pct),
        ("costs", pct),
    ):
        if key in der:
            inputs.append([key.replace("_", " ").capitalize(), fmt(der[key])])
    inputs += [[s["step"], pct(s["value"], 4)] for s in rr["steps"]]
    m.append(("table", "T-3", "Required return: inputs and steps (D1)", ["Input or step", "Value"], inputs))

    m.append(("h", "4", "4. Risk objective"))
    m.append(("p", risk["narrative"]))
    m.append(
        (
            "table",
            "T-4",
            "Risk tolerance",
            ["Dimension", "Assessment", "Evidence"],
            [
                ["Ability to bear risk", lab(risk["ability"]), "; ".join(risk["ability_evidence"])],
                [
                    "Willingness to bear risk",
                    lab(risk["willingness"]),
                    "; ".join(risk["willingness_evidence"]),
                ],
                ["Overall tolerance", lab(risk["overall"]), "The lower of ability and willingness governs"],
                *risk_rows(doc),
            ],
        )
    )
    if risk.get("gap_note"):
        m.append(("p", f"Ability and willingness differ. {risk['gap_note']}"))
    if risk.get("questionnaire_note"):
        m.append(("p", f"On the questionnaire: {risk['questionnaire_note']}"))
    if risk.get("loss", {}).get("decision"):
        m.append(("p", f"On the losses: {risk['loss']['decision']}"))
    rows = []
    for i, lim in enumerate(risk["limits"]):
        key = (lim["measure"], lim["view"], lim["tool"])
        detail = [convention(key)]
        if "confidence" in lim:
            detail.append(f"{pct(lim['confidence'], 1)} confidence")
        if "horizon" in lim:
            detail.append({"1D": "one session", "1M": "one month"}[lim["horizon"]])
        if "periods" in lim:
            detail.append(f"{lim['periods']} periods")
        if "frequency" in lim:
            detail.append(lim["frequency"])
        value = pct(lim["value"]) if "value" in lim else money(lim["amount"])
        rows.append(
            [
                str(i + 1),
                lim["measure"].replace("_", " ").capitalize(),
                f"At most {value}",
                lim["view"].replace("_", " "),
                "; ".join(detail),
                f"`{lim['tool']}`",
                lim["action"],
            ]
        )
    if x := risk.get("total_stocks"):
        never = f"; never left above {pct(x['never_above'], 1)}" if "never_above" in x else ""
        rows.append(
            [
                str(len(rows) + 1),
                "Stocks in total",
                f"Act above {pct(x['act_above'], 1)}{never}",
                "as held",
                "the weights of " + ", ".join(f"`{c}`" for c in x["classes"]) + ", added",
                "`pt`",
                x["action"],
            ]
        )
    m.append(
        (
            "table",
            "T-5",
            "Risk limits: each names how it is measured",
            ["#", "Measure", "Limit", "View", "Convention", "Measured by", "On breach"],
            rows,
        )
    )

    m.append(("h", "5", "5. Constraints"))
    m += [("h3", "5.1 Time horizon"), ("p", con["time_horizon"]["narrative"])]
    if con["time_horizon"].get("stages"):
        rows = [
            [s["name"], iso(s["from"]), iso(s["to"]) if "to" in s else "Open", s.get("note", "")]
            for s in con["time_horizon"]["stages"]
        ]
        m.append(("table", "T-6", "Stages", ["Stage", "From", "To", "Note"], rows))
    liq = con["liquidity"]
    m += [("h3", "5.2 Liquidity"), ("p", liq["narrative"])]
    if "reserve" in liq:
        m.append(("p", f"Liquidity reserve: {money(liq['reserve'])}."))
    if liq.get("set_aside"):
        rows = [
            [
                x["name"],
                money(x["amount"]),
                "Counts as cash in the mix" if x["in_mix"] else "Outside the mix",
                x.get("account", ""),
                iso(x["until"]) if "until" in x else "Open",
                x.get("note", ""),
            ]
            for x in liq["set_aside"]
        ]
        head = ["For", "Amount", "Counted", "Account", "Until", "Note"]
        m.append(("table", "T-23", "Money set aside", head, rows))
    dated = [
        ["Withdrawal", money(w["amount"]), iso(w["date"]), w.get("account", "")]
        for w in liq.get("withdrawals", [])
    ]
    dated += [
        ["Contribution", money(c["amount"]), iso(c["date"]), c.get("account", "")]
        for c in liq.get("contributions", [])
    ]
    if dated:
        m.append(("table", "T-7", "Known cash flows", ["Flow", "Amount", "Date", "Account"], dated))
    tx = con["taxes"]
    m += [("h3", "5.3 Taxes"), ("p", tx["narrative"])]
    if tx.get("accounts"):
        rows = [[a["name"], lab(a["status"]), a.get("location", "")] for a in tx["accounts"]]
        m.append(
            (
                "table",
                "T-8",
                "Accounts and asset location",
                ["Account", "Tax status", "Location guidance"],
                rows,
            )
        )
        rows = [
            [
                a["name"],
                {"firm": "The firm", "client": "The client"}.get(a.get("traded_by", ""), "Not stated"),
                "; ".join(f"{c}: {', '.join(v)}" for c, v in a.get("vehicles", {}).items()) or "Not listed",
                "; ".join(a.get("trading_rules", [])) or "None recorded",
            ]
            for a in tx["accounts"]
            if set(ACCOUNT_1_3) & set(a)
        ]
        if rows:
            head = ["Account", "Who trades", "Funds for each class", "The account's own rules"]
            m.append(("table", "T-24", "What each account can buy", head, rows))
    m += [("h3", "5.4 Legal and regulatory"), ("p", con["legal"]["narrative"])]
    un = con["unique"]
    m += [("h3", "5.5 Unique circumstances"), ("p", un["narrative"])]
    if un.get("exclusions"):
        m.append(("p", f"Excluded securities: {', '.join(un['exclusions'])}."))
    if un.get("hold"):
        rows = [[h["symbol"], h["reason"]] for h in un["hold"]]
        m.append(("table", "T-9", "Positions held as they are", ["Security", "Reason"], rows))

    m += [("h", "6", "6. Investment guidelines"), ("p", g["narrative"])]
    rows = [["Permitted asset classes", ", ".join(g["permitted"])]]
    rows.append(
        [
            "Prohibited",
            ", ".join(g["prohibited"]) if g["prohibited"] else "Nothing beyond the classes not permitted",
        ]
    )
    if "max_single_security" in g:
        rows.append(["Largest single security", f"At most {pct(g['max_single_security'])} of the portfolio"])
    for sector, cap in sorted(g.get("sector_caps", {}).items()):
        rows.append([f"Sector cap: {sector}", f"At most {pct(cap)}"])
    for cls, symbols in sorted(g.get("vehicles", {}).items()):
        rows.append([f"Approved vehicles: {cls}", ", ".join(symbols)])
    m.append(("table", "T-10", "Guidelines", ["Guideline", "Rule"], rows))

    alloc = doc["allocation"]
    m += [("h", "7", "7. Strategic asset allocation"), ("p", alloc["rationale"])]
    rows = []
    for row in doc["saa"]:
        lo, hi = row["range"]
        t, c = dec(row["target"]), dec(row["corridor"])
        rows.append(
            [
                f"`{row['class']}`",
                row["description"],
                pct(t),
                f"{pct(lo)} to {pct(hi)}",
                f"±{pct(c)} ({pct(t - c)} to {pct(t + c)})",
                row["proxy"],
            ]
        )
    m.append(
        (
            "table",
            "T-11",
            "Strategic targets, tactical ranges and rebalancing corridors",
            ["Class", "Description", "SAA target", "TAA range", "Corridor", "Proxy"],
            rows,
        )
    )
    m.append(("p", f"Method: {lab(alloc['method'])}."))
    if "cma" in alloc:
        cma = alloc["cma"]
        m.append(
            ("p", f"Capital-market assumptions: {cma['source']}, as of {iso(cma['as_of'])} ({cma['file']}).")
        )
    if alloc.get("candidates"):
        rows = candidate_rows(doc, read_candidates(doc, base))
        m.append(("table", "T-21", "The mixes considered", CANDIDATE_HEADERS, rows))
        note = CANDIDATE_NOTE + borrowed_note(doc, base)
        m.append(("p", f"The required return is {pct(ro['required'])}. {note}"))
        if "choice_reason" in alloc:
            m.append(("p", f"Why this mix: {alloc['choice_reason']}"))
    ev = read_evidence(doc, base)
    if ev:
        rows = [[c["check"], c["ips"], c["saa"], c["source"], c["verdict"]] for c in saa_checks(doc, ev)]
        m.append(
            (
                "table",
                "T-12",
                "The SAA against the objectives (ex ante, theoretical)",
                ["Check", "IPS", "SAA", "Source", "Result"],
                rows,
            )
        )
        m.append(
            (
                "p",
                "Every SAA figure above is portable's, computed on the policy benchmark and labelled "
                "theoretical by it: an estimate from stated history and assumptions, never a forecast "
                "that will be met, and never linked to a return the portfolio earned. D3 approximates "
                "a geometric return as the arithmetic return less half the variance.",
            )
        )
    else:
        m.append(
            ("p", "The SAA's ex-ante return and risk have not been measured: no po or risky run is cited.")
        )

    m += [("h", "8", "8. Benchmark")]
    if b.get("narrative"):
        m.append(("p", b["narrative"]))
    rows = [
        ["Name", b["name"]],
        ["Description", b["description"]],
        ["Composition", ", ".join(f"{r['proxy']} {pct(r['target'])}" for r in doc["saa"])],
        ["Rebalanced", lab(b["rebalance"])],
        ["Return series", "Total return, every distribution reinvested"],
        ["Index file", b["file"]],
    ]
    if "risk_free" in b:
        rows.append(["Risk-free rate", f"{b['risk_free']['name']} ({b['risk_free']['file']})"])
    m.append(("table", "T-13", "Policy benchmark", ["Item", "Value"], rows))
    names = {
        "specified_in_advance": "Specified in advance",
        "appropriate": "Appropriate to the mandate",
        "measurable": "Measurable",
        "unambiguous": "Unambiguous",
        "reflective_of_current_opinions": "Reflective of current investment opinions",
        "accountable": "Accountable: owned by the decision-maker",
        "investable": "Investable",
    }
    rows = [[names[k], yesno(v)] for k, v in b["samurai"].items()]
    m.append(("table", "T-14", "Benchmark criteria", ["Criterion", "Met"], rows))
    if not all(b["samurai"].values()):
        m.append(("p", "The benchmark does not meet every criterion above; the IPS accepts it knowing so."))

    m += [("h", "9", "9. Rebalancing"), ("p", rb["narrative"])]
    rows = [
        ["Method", lab(rb["method"])],
        ["Review", lab(rb["review"]).capitalize()],
        ["When a corridor is breached, rebalance", lab(rb["rebalance_to"])],
        ["Use cash flows first", yesno(rb["cash_flows_first"])],
        ["Tax-aware", yesno(rb["tax_aware"])],
    ]
    if "max_turnover" in rb:
        rows.append(["Turnover at one rebalance", f"At most {pct(rb['max_turnover'])}, one way"])
    m.append(("table", "T-15", "Rebalancing policy", ["Rule", "Policy"], rows))

    mon = doc["monitoring"]
    m += [("h", "10", "10. Monitoring and review")]
    m.append(
        (
            "table",
            "T-16",
            "Monitoring",
            ["Area", "Practice"],
            [
                ["Performance", mon["performance"]],
                ["Risk", mon["risk"]],
                ["Reporting", lab(mon["reporting_frequency"]).capitalize()],
            ],
        )
    )

    imp = doc.get("implementation")
    m.append(("h", "A", "Appendix A. Implementation in portable"))
    rows = [
        ["Asset classes, targets and corridors", "`pt allocation class add`, `pt allocation target set`"],
        [
            "Policy benchmark",
            f"`bmk` (custom weights, {b['rebalance']}), `pt benchmark import`, `pt benchmark assign`",
        ],
        ["TAA ranges, security and sector caps, exclusions", "`po` constraints file (`ips_tool.py derive`)"],
        ["Risk limits", "Each limit's tool, as table T-5 names it"],
    ]
    if "risk_free" in b:
        rows.insert(2, ["Risk-free rate", "`pt benchmark import`, `pt risk-free assign`"])
    m.append(("table", "T-17", "Where each element is applied", ["Element", "Applied by"], rows))
    if imp:
        rows = []
        for key, what in (
            ("risk_aversion", "Risk aversion (δ)"),
            ("tax_per_dollar_moved", "Tax per dollar moved (λ)"),
        ):
            if key in imp:
                e = imp[key]
                rows.append([what, str(e["value"]), f"{e['source']}, {iso(e['on'])}"])
        if "expected_returns" in imp:
            e = imp["expected_returns"]
            rows.append(
                [
                    "Expected returns",
                    e["source"] + (f" ({e['file']})" if "file" in e else ""),
                    f"{e['cited']}, as of {iso(e['as_of'])}; {basis_text(e['basis'])}",
                ]
            )
        for key, what in (
            ("covariance", "Covariance"),
            ("months", "Estimation window, months"),
            ("long_term_window", "Long-term window, days"),
        ):
            if key in imp:
                rows.append([what, str(imp[key]), "Owner's preference"])
        if "min_trade" in imp:
            rows.append(["Smallest trade", money(imp["min_trade"]), "Owner's preference"])
        m.append(("table", "T-18", "Preferences for the optimizer", ["Parameter", "Value", "Source"], rows))

    m.append(("h", "B", "Appendix B. Changes from the previous version"))
    if previous is None:
        m.append(("p", "No previous version was given."))
    else:
        changes = diff(previous, doc)
        if changes:
            rows = [[c["path"], c["change"], c["before"], c["after"]] for c in changes]
            m.append(("table", "T-19", "Changes", ["Element", "Change", "Before", "After"], rows))
        else:
            m.append(("p", "No element changed."))

    m.append(("h", "C", "Appendix C. Who decided each element"))
    rows = [
        [
            section,
            "The owner" if e["decided_by"] == "owner" else "Proposed, awaiting the owner",
            iso(e["on"]),
            e.get("note", ""),
        ]
        for section, e in doc["provenance"].items()
    ]
    m.append(("table", "T-20", "Provenance", ["Element", "Decided by", "On", "Note"], rows))

    m += [("h", "D", "Appendix D. Disclaimer"), ("p", DISCLAIMER)]
    if d["status"] == "final":
        m.append(("p", f"Approved by the owner on {iso(d['approved_on'])}."))
    return m


def dollars(value: Any) -> str:
    """Whole dollars, for the page the client reads."""
    return money(q(dec(value), 0)).removesuffix(".00")


def share(value: Any) -> str:
    """A percentage without a trailing .0."""
    return pct(value, 2).rstrip("%").rstrip("0").rstrip(".") + "%"


def _stop(text: str) -> str:
    return text if text.endswith((".", "!", "?")) else text + "."


def spoken(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _plain_loss(doc: dict[str, Any]) -> list[tuple[Any, ...]]:
    x = doc["risk"].get("loss")
    if x is None:
        return [("p", "How much this mix has lost in the past has not been measured yet.")]
    m: list[tuple[Any, ...]] = [("h", "loss", "How much you could lose")]
    m.append(
        (
            "p",
            f"In the worst fall in our price history ({x['fall_period']}), this mix would have lost "
            f"{share(x['worst_fall'])}. On your money today that is **{dollars(loss_amount(doc))}**. It is "
            "history, and the next fall can be larger.",
        )
    )
    rows = []
    if "limit" in x:
        years = f"{x['extra_years']} more year{'' if x['extra_years'] == 1 else 's'} of work"
        rows.append(
            [
                "Your loss limit",
                dollars(x["limit"]),
                "We worked it out from your plan: the most you could lose for good and still pay for your "
                f"main goals in every setback we tested, with {years} if needed",
            ]
        )
        rows.append(["Most in stocks", share(most_stocks(x)), "The most that keeps a fall within the limit"])
    else:
        rows.append(
            [
                "The largest loss you said you accept",
                dollars(x["accepted"]),
                f"You told us on {iso(x['accepted_on'])}",
            ]
        )
    if exc := x.get("exception"):
        rows.append(["The larger loss you chose to allow", dollars(exc["amount"]), exc["reason"]])
    rows += [
        ["What your main goals can absorb", dollars(x["capacity_base"]), "If nothing else goes wrong"],
        ["The same, in the hardest setback", dollars(x["capacity_hardest"]), x["hardest_case"]],
    ]
    m.append(("table", "", "", ["", "Amount", "What it means"], rows))
    if x.get("decision"):
        m.append(("p", f"What you decided about it: {x['decision']}"))
    return m


def _plain_return(doc: dict[str, Any], base: Path) -> str:
    """Whether the mix is estimated to earn what the goals need, or that nobody has tested it."""
    ro = doc["return_objective"]
    b = ro["basis"]
    after = [w for w, on in (("tax", b["after_tax"]), ("our fee and fund costs", b["net_of_fees"])) if on]
    need = f"To pay for these goals, your investments must earn {share(ro['required'])} a year"
    need += " above rising prices" if b["real"] else ", rising prices included"
    need += f", after {spoken(after)}. " if after else ", before tax and costs. "
    row = next(
        (r for r in saa_checks(doc, read_evidence(doc, base)) if r["check"].startswith("Expected")), None
    )
    if row and row["verdict"] in ("Meets", "Falls short"):
        fr = read_evidence(doc, base)["po_frontier"]
        vol = dec(fr["volatility"])
        geo = geometric(dec(fr["expected_return"]), vol)
        ends = "which is enough" if row["verdict"] == "Meets" else "**which is not enough**"
        return (
            f"{need}We estimate that this mix will earn about {pct(geo, 1)} a year, {ends}. Over ten years "
            f"the result could be {ten_year_range(geo, vol)} a year, even if our estimate is right."
        )
    return f"{need}**We have not tested whether this mix will earn that.**"


def build_plain(doc: dict[str, Any], sha: str, base: Path) -> list[tuple[Any, ...]]:
    """The same IPS in plain words, for the client to read and sign (R.7)."""
    d, risk, con = doc["document"], doc["risk"], doc["constraints"]
    g, rb = doc["guidelines"], doc["rebalancing"]
    final = d["status"] == "final"
    m: list[tuple[Any, ...]] = [("title", f"Your investment policy in plain words: {d['investor']}")]
    m.append(
        (
            "p",
            f"Version {d['version']}, prepared {iso(d['prepared_on'])}. "
            + ("" if final else "**Draft: not yet approved.** ")
            + "The full version says the same in more detail, and it governs if the two differ. Both come "
            f"from one file (SHA-256 {sha[:12]}).",
        )
    )
    m += [("h", "goals", "What the money is for"), ("p", doc["investor"]["summary"])]
    if doc.get("goals"):
        rows = [[r[0], r[1], r[2], r[4].capitalize()] for r in goal_rows(doc["goals"], plain=True)]
        m.append(("table", "", "", ["Goal", "Amount", "When", "How much it matters"], rows))
    m.append(("p", _plain_return(doc, base)))
    if rows := left_out_rows(doc, base):
        m.append(("p", "Your plan does not count these costs, so that figure does not either:"))
        m.append(("list", [f"{name} ({amount.removesuffix('.00')}): {why}" for name, amount, why in rows]))
    m += _plain_loss(doc)

    m.append(("h", "mix", "Your mix"))
    funds = g.get("vehicles", {})
    rows = []
    for row in doc["saa"]:
        t, c = dec(row["target"]), dec(row["corridor"])
        act = f"{share(max(t - c, Decimal(0)))} to {share(t + c)}"
        if t or c:
            rows.append(
                [row["description"], share(t), act, ", ".join(funds.get(row["class"], [])) or "None named"]
            )
    if x := risk.get("total_stocks"):
        total = stocks_in({"stock_classes": x["classes"]}, {r["class"]: dec(r["target"]) for r in doc["saa"]})
        act = f"up to {share(x['act_above'])}"
        act += f", never left above {share(x['never_above'])}" if "never_above" in x else ""
        rows.append(["**All stocks together**", f"**{share(total)}**", act, ""])
    m.append(("table", "", "", ["Part", "Target", "We leave it alone within", "Funds we may use"], rows))
    for x in con["liquidity"].get("set_aside", []):
        how = "It counts as cash in this mix." if x["in_mix"] else "It is outside this mix."
        until = f" until {iso(x['until'])}" if "until" in x else ""
        m.append(("p", f"Set aside: {dollars(x['amount'])} for {x['name']}{until}. {how}"))

    m.append(("h", "do", "What we will do"))
    items = [
        f"Look at the mix each {EACH[rb['review']]}, and bring a part that is outside its limits "
        f"{lab(rb['rebalance_to'])}" + (", using new money first" if rb["cash_flows_first"] else "") + ".",
        f"Report to you each {EACH[doc['monitoring']['reporting_frequency']]}.",
    ]
    for lim in risk["limits"]:
        if lim["measure"] == "max_drawdown":
            size = dollars(lim["amount"]) if "amount" in lim else share(lim["value"])
            items.append(f"If your investments fall {size} from their highest point: {_stop(lim['action'])}")
    if x := risk.get("total_stocks"):
        items.append(f"If stocks together pass {share(x['act_above'])}: {_stop(x['action'])}")
    m.append(("list", items))
    yours = [a for a in con["taxes"].get("accounts", []) if a.get("traded_by") == "client"]
    if yours:
        m.append(
            ("p", f"You make the changes yourself, from our list, in: {spoken([a['name'] for a in yours])}.")
        )

    m.append(("h", "not", "What we will not do or buy"))
    items = [*g["prohibited"]]
    if "max_single_security" in g:
        items.append(f"Hold more than {share(g['max_single_security'])} in one company or issuer")
    if ex := con["unique"].get("exclusions"):
        items.append(f"Buy {spoken(ex)}, which you asked us to leave out")
    items += [f"Sell {h['symbol']}: {h['reason']}" for h in con["unique"].get("hold", [])]
    items.append("Change this policy without your approval in writing")
    m.append(("list", items))
    m.append(
        (
            "p",
            f"We review this policy with you by {iso(d['next_review'])}, or sooner if one of these happens:",
        )
    )
    m.append(("list", d["review_triggers"]))

    m.append(("h", "sign", "Approval"))
    m.append(
        (
            "p",
            f"I have read this page and the full version. I approve version {d['version']} of the investment "
            f"policy, in force from {iso(d['effective_from'])}.",
        )
    )
    rows = [[name, "", ""] for name in d.get("owners", [d["investor"]])]
    rows.append([f"For the firm{': ' + d['prepared_by'] if 'prepared_by' in d else ''}", "", ""])
    if exc := risk.get("loss", {}).get("exception"):
        rows.append(
            [
                f"For the larger loss, the CCO{': ' + exc['approved_by'] if 'approved_by' in exc else ''}",
                "",
                "",
            ]
        )
    m.append(("table", "", "", ["Name", "Signature", "Date"], rows))
    if "reviewed_on" in d:
        m.append(
            ("p", f"Reviewed on {iso(d['reviewed_on'])} by {d.get('reviewed_by', 'a reviewer not named')}.")
        )
    if final:
        m.append(("p", f"Approval recorded on {iso(d['approved_on'])}."))
    m.append(("p", DISCLAIMER))
    return m


EACH = {"monthly": "month", "quarterly": "quarter", "semiannual": "half-year", "annual": "year"}


def _md_cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def to_markdown(model: list[tuple[Any, ...]]) -> str:
    out: list[str] = []
    for block in model:
        kind = block[0]
        if kind == "title":
            out.append(f"# {block[1]}")
        elif kind == "h":
            out.append(f"## {block[2]}")
        elif kind == "h3":
            out.append(f"### {block[1]}")
        elif kind == "p":
            out.append(str(block[1]))
        elif kind == "list":
            out.append("\n".join(f"- {item}" for item in block[1]))
        elif kind == "table":
            _, tid, caption, headers, rows = block
            lines = [f"**{tid}. {caption}**", ""] if tid else []
            lines.append("| " + " | ".join(_md_cell(h) for h in headers) + " |")
            lines.append("|" + "---|" * len(headers))
            lines += ["| " + " | ".join(_md_cell(c) for c in row) + " |" for row in rows]
            out.append("\n".join(lines))
    return "\n\n".join(out) + "\n"


def _inline(text: Any) -> str:
    """Escape, then render `code` and **bold**, the only inline markup the models use."""
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", html.escape(str(text)))
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)


def to_html(model: list[tuple[Any, ...]]) -> str:
    css_path = SKILL_DIR / "assets" / "ips.css"
    css = css_path.read_text(encoding="utf-8") if css_path.is_file() else ""
    title = next(b[1] for b in model if b[0] == "title")
    body: list[str] = []
    for block in model:
        kind = block[0]
        if kind == "title":
            body.append(f"<h1>{_inline(block[1])}</h1>")
        elif kind == "h":
            body.append(f'<h2 id="s{html.escape(block[1])}">{_inline(block[2])}</h2>')
        elif kind == "h3":
            body.append(f"<h3>{_inline(block[1])}</h3>")
        elif kind == "p":
            body.append(f"<p>{_inline(block[1])}</p>")
        elif kind == "list":
            items = "".join(f"<li>{_inline(i)}</li>" for i in block[1])
            body.append(f"<ul>{items}</ul>")
        elif kind == "table":
            _, tid, caption, headers, rows = block
            head = "".join(f"<th>{_inline(h)}</th>" for h in headers)
            trs = "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>" for row in rows)
            name = f"<caption>{html.escape(tid)}. {_inline(caption)}</caption>" if tid else ""
            attr = f' id="{html.escape(tid)}"' if tid else ""
            body.append(f"<table{attr}>{name}<thead><tr>{head}</tr></thead><tbody>{trs}</tbody></table>")
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{html.escape(str(title))}</title>\n<style>\n{css}</style>\n</head>\n<body>\n"
        + "\n".join(body)
        + "\n</body>\n</html>\n"
    )


# ── PDF ─────────────────────────────────────────────────────────────────────────────────────

CHROME_NAMES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome")


def find_pdf_engine() -> tuple[str, str | None]:
    """("weasyprint", None), ("chrome", path), or ("", None) when neither is here."""
    try:
        import weasyprint  # noqa: F401

        return "weasyprint", None
    except Exception:  # noqa: BLE001 - an import that fails for any reason means no engine
        pass
    override = os.environ.get("IPS_CHROME")
    if override and Path(override).is_file():
        return "chrome", override
    for name in CHROME_NAMES:
        found = shutil.which(name)
        if found:
            return "chrome", found
    return "", None


def write_pdf(html_path: Path, pdf_path: Path) -> str:
    engine, binary = find_pdf_engine()
    if engine == "weasyprint":
        import weasyprint

        weasyprint.HTML(filename=str(html_path)).write_pdf(str(pdf_path))
        return "WeasyPrint"
    if engine == "chrome":
        with tempfile.TemporaryDirectory() as profile:
            cmd = [
                binary,
                "--headless",
                "--no-sandbox",
                "--no-first-run",
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-gpu",
                f"--user-data-dir={profile}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                html_path.resolve().as_uri(),
            ]
            done = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        if done.returncode != 0 or not pdf_path.is_file():
            raise IpsError(
                f"{binary} could not print the PDF: {done.stderr.strip()[-400:]}", EXIT_UNAVAILABLE
            )
        return Path(binary).name
    raise IpsError(
        "no PDF engine: install WeasyPrint, or Chromium or Chrome (or set IPS_CHROME to its path); "
        "ips.md and ips.html were written",
        EXIT_UNAVAILABLE,
    )


# ── derive: po's constraints, the optimization limits, and apply.sh ────────────────────────


def _num(value: Any) -> str:
    return format(dec(value), "f")


def _toml_str(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def constraints_book(doc: dict[str, Any], sha: str) -> str:
    """For po on the .port: the security cap, exclusions, a group per class at its TAA range,
    sector caps, turnover, and the ex-ante tracking-error and CVaR caps."""
    g, saa = doc["guidelines"], doc["saa"]
    lines = [
        f"# po constraints for the book, from {doc['document']['title']} {doc['document']['version']}",
        f"# (ips.toml SHA-256 {sha}). Generated by ips_tool.py derive: regenerate, do not edit.",
        "",
        "[box]",
        "long_only = true",
    ]
    if "max_single_security" in g:
        lines.append(f"max = {_num(g['max_single_security'])}  # guidelines.max_single_security")
    excluded = doc["constraints"]["unique"].get("exclusions", [])
    # An approved vehicle is a diversified fund, exempt from the single-security cap (M.6); po's
    # `max` binds every asset not named here, so each vehicle is given its own cap of 1.
    vehicles = sorted(_vehicles(doc) - set(excluded)) if "max_single_security" in g else []
    caps = [f"{_toml_str(s)} = 0" for s in excluded] + [f"{_toml_str(s)} = 1" for s in vehicles]
    if caps:
        why = " and ".join(
            w
            for w, on in (("constraints.unique.exclusions", excluded), ("guidelines.vehicles", vehicles))
            if on
        )
        lines.append(f"max_by_asset = {{ {', '.join(caps)} }}  # {why}")
    for row in saa:
        lo, hi = row["range"]
        lines += [
            "",
            "[[group]]  # the TAA range of saa." + row["class"],
            f"name = {_toml_str(row['class'])}",
            f"asset_class = {_toml_str(row['class'])}",
            f"min = {_num(lo)}",
            f"max = {_num(hi)}",
        ]
    if x := doc["risk"].get("total_stocks"):
        lines += [
            "",
            f"# risk.total_stocks, at most {_num(x['act_above'])} in {' + '.join(x['classes'])}, is NOT set",
            "# here: a group names one class. Check it on the answer, and with `ips_tool.py check`.",
        ]
    for sector, cap in sorted(g.get("sector_caps", {}).items()):
        lines += ["", "[[group]]  # guidelines.sector_caps", f"name = {_toml_str('sector: ' + sector)}"]
        lines += [f"sector = {_toml_str(sector)}", f"max = {_num(cap)}"]
    if "max_turnover" in doc["rebalancing"]:
        lines += [
            "",
            "[turnover]",
            f"max = {_num(doc['rebalancing']['max_turnover'])}  # rebalancing.max_turnover",
        ]
    for lim in doc["risk"]["limits"]:
        key = (lim["measure"], lim["view"], lim["tool"])
        if key == ("tracking_error", "ex_ante", "po"):
            lines += ["", "[tracking_error]", f"max = {_num(lim['value'])}"]
            lines += [f"benchmark = {_toml_str(doc['benchmark']['file'])}", "assigned = true"]
        elif key == ("cvar", "ex_ante", "po"):
            lines += [
                "",
                "[cvar]",
                f"max = {_num(lim['value'])}  # monthly; run po at --confidence {_num(lim['confidence'])}",
            ]
    return "\n".join(lines) + "\n"


def constraints_saa(doc: dict[str, Any], sha: str) -> str:
    """For po on a class-level proxy .bmk, when the SAA is chosen by optimization: each proxy
    held inside its class's TAA range."""
    lows = ", ".join(f"{_toml_str(r['proxy'])} = {_num(r['range'][0])}" for r in doc["saa"])
    highs = ", ".join(f"{_toml_str(r['proxy'])} = {_num(r['range'][1])}" for r in doc["saa"])
    return (
        f"# po constraints for choosing the SAA on the proxies, from {doc['document']['title']} "
        f"{doc['document']['version']}\n# (ips.toml SHA-256 {sha}). Generated by ips_tool.py derive: "
        "regenerate, do not edit.\n\n[box]\nlong_only = true\n"
        f"min_by_asset = {{ {lows} }}\nmax_by_asset = {{ {highs} }}\n"
    )


def optimization_limits(doc: dict[str, Any], sha: str, name: str) -> dict[str, Any]:
    """The portfolio-optimization plan's `limits` (its S.7), and where each came from."""
    limits: dict[str, str] = {}
    sources: dict[str, str] = {}
    for i, lim in enumerate(doc["risk"]["limits"]):
        key = (lim["measure"], lim["view"], lim["tool"])
        if key == ("volatility", "ex_ante", "po"):
            limits["max_volatility"], sources["max_volatility"] = _num(lim["value"]), f"risk.limits[{i}]"
        elif key == ("cvar", "ex_ante", "po"):
            limits["max_cvar"], sources["max_cvar"] = _num(lim["value"]), f"risk.limits[{i}]"
    g = doc["guidelines"]
    exempt = sorted(_vehicles(doc))
    if "max_single_security" in g and not exempt:
        limits["max_weight"], sources["max_weight"] = (
            _num(g["max_single_security"]),
            "guidelines.max_single_security",
        )
    if "max_turnover" in doc["rebalancing"]:
        limits["max_turnover"] = _num(doc["rebalancing"]["max_turnover"])
        sources["max_turnover"] = "rebalancing.max_turnover"
    cash = next(r for r in doc["saa"] if r["class"] == "cash")
    limits["min_cash"], limits["max_cash"] = _num(cash["range"][0]), _num(cash["range"][1])
    sources["min_cash"] = sources["max_cash"] = "saa.cash.range"
    imp = doc.get("implementation", {})
    params = {}
    if "risk_aversion" in imp:
        params["risk-aversion"] = _num(imp["risk_aversion"]["value"])
    if "tax_per_dollar_moved" in imp:
        params["tax-per-dollar-moved"] = _num(imp["tax_per_dollar_moved"]["value"])
    if "long_term_window" in imp:
        params["long-term-window"] = str(imp["long_term_window"])
    if "min_trade" in imp:
        params["min-trade"] = _num(imp["min_trade"])
    ro = doc["return_objective"]
    d = doc["document"]
    out: dict[str, Any] = {
        "format": OPTIMIZATION_FORMAT,
        "ips": {
            "file": name,
            "sha256": sha,
            "version": d["version"],
            "schema": doc["schema"],
            "status": d["status"],
            "effective_from": iso(d["effective_from"]),
        },
        # The IPS's elements as the plan's `ips` block holds them (portfolio-optimization S.1).
        "elements": plan_elements(doc),
        # Not a limit: po's expected return is arithmetic and this is geometric, so it is never
        # set as min_expected_return, which po's figure would be compared with directly.
        "required_return": {
            "value": _num(ro["required"]),
            "basis": {**ro["basis"], "compounding": "geometric"},
        },
        "limits": limits,
        "limit_sources": sources,
        # For choosing the SAA on the class proxies (portfolio-optimization's `ips_scope = "saa"`):
        # only the portfolio-wide risk limits apply. A single-security cap, turnover and the cash
        # range are the book's: on proxies each class is one holding and cash is a fund.
        "saa_limits": {k: v for k, v in limits.items() if k in ("max_volatility", "max_cvar")},
        "proxies": {r["class"]: r["proxy"] for r in doc["saa"]},
        "parameters": params,
        "hold": [h["symbol"] for h in doc["constraints"]["unique"].get("hold", [])],
        "exclusions": list(doc["constraints"]["unique"].get("exclusions", [])),
        "vehicles": {k: v[0] for k, v in sorted(doc["guidelines"].get("vehicles", {}).items())},
    }
    if "max_single_security" in g:
        # The cap exempts the approved vehicles (M.6), which max_weight, one figure over every
        # asset, cannot say: it is not a limit then, and po applies it from constraints-book.toml.
        out["max_single_security"] = {
            "value": _num(g["max_single_security"]),
            "exempt": exempt,
            "applied_as": "limits.max_weight" if not exempt else "constraints-book.toml [box]",
        }
    exp = imp.get("expected_returns")
    if exp:
        out["expected_returns"] = {
            "source": exp["source"],
            **({"file": exp["file"]} if "file" in exp else {}),
            "cited": exp["cited"],
            "as_of": iso(exp["as_of"]),
            "basis": exp["basis"],
        }
    return out


def rebalance_vehicles(doc: dict[str, Any]) -> str:
    """One argument of `po rebalance` a line: the first fund each account lists for each class."""
    lines = [
        f"--vehicle={a['name']}:{cls}={symbols[0]}"
        for a in doc["constraints"]["taxes"].get("accounts", [])
        for cls, symbols in a.get("vehicles", {}).items()
        if cls != "cash"  # cash is what is left, and po buys nothing for it
    ]
    return "".join(f"{x}\n" for x in lines)


def plan_elements(doc: dict[str, Any]) -> dict[str, str]:
    """One sentence or two per IPS element, from the IPS's own fields, for a plan's `ips` block."""
    ro, r, c = doc["return_objective"], doc["risk"], doc["constraints"]
    ret = f"Required {pct(ro['required'])} a year (geometric; {basis_text(ro['basis'])}), computed by D1"
    if "desired" in ro:
        ret += f"; desired {pct(ro['desired'])}"
    risk = (
        f"Ability {LABEL[r['ability']].lower()}, willingness {LABEL[r['willingness']].lower()}; "
        f"overall {LABEL[r['overall']].lower()}, the lower governing"
    )
    horizon = "; ".join(
        f"{st['name']} from {iso(st['from'])}" + (f" to {iso(st['to'])}" if "to" in st else "")
        for st in c["time_horizon"].get("stages", [])
    )
    liq = c["liquidity"]["narrative"]
    if "reserve" in c["liquidity"]:
        liq += f" Reserve {money(c['liquidity']['reserve'])}."
    u = c["unique"]
    uniq = u["narrative"]
    if u.get("exclusions"):
        uniq += f" Excluded: {', '.join(u['exclusions'])}."
    if u.get("hold"):
        uniq += f" Held as they are: {', '.join(h['symbol'] for h in u['hold'])}."
    return {
        "return_objective": f"{ret}. {ro['narrative']}",
        "risk_tolerance": f"{risk}. {r['narrative']}",
        "time_horizon": c["time_horizon"]["narrative"] + (f" Stages: {horizon}." if horizon else ""),
        "liquidity": liq,
        "taxes": c["taxes"]["narrative"],
        "legal_regulatory": c["legal"]["narrative"],
        "unique_circumstances": uniq,
    }


def _sh(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"


def apply_script(
    doc: dict[str, Any], sha: str, through: dt.date, existing: set[str], security_type: str | None = None
) -> str:
    d, b, saa = doc["document"], doc["benchmark"], doc["saa"]
    eff = iso(d["effective_from"])
    tag = f"IPS {d['version']} (sha256 {sha[:12]})"
    targets = " ".join(f"{r['class']}={_num(r['target'])}:{_num(r['corridor'])}" for r in saa)
    weights = " ".join(f"{r['proxy']}={_num(r['target'])}" for r in saa)
    base = iso(b["base_date"])
    out = [
        "#!/usr/bin/env bash",
        f"# Puts {d['title']} {d['version']} into a .port. Generated by ips_tool.py derive from ips.toml",
        f"# (SHA-256 {sha}): regenerate, do not edit.",
        "#",
        "# Usage: PORTABLE_PORT=household.port ./apply.sh STAGE [--yes]",
        "#   policy            the asset classes, and the SAA targets with their corridors as bands",
        "#   benchmark-build   build the policy benchmark .bmk, up to its proposed dividend schedule",
        "#   benchmark-assign  after reviewing that schedule: build, import and assign the benchmark",
        "# Without --yes each command is printed, not run. Rehearse on a copy of the .port first:",
        "#   cp household.port /tmp/rehearsal.port",
        "#   PORTABLE_PORT=/tmp/rehearsal.port ./apply.sh policy --yes",
        "# bmk refresh reads prices from PORTABLE_SOURCE (fafnir, or files).",
        "set -euo pipefail",
        'stage=${1:?"usage: apply.sh policy|benchmark-build|benchmark-assign [--yes]"}',
        'apply=0; [[ "${2:-}" == "--yes" ]] && apply=1',
        "run() { if ((apply)); then \"$@\"; else printf '%q ' \"$@\"; printf '\\n'; fi; }",
        "yes=(); ((apply)) && yes=(--yes)",
        'case "$stage" in',
        "policy)",
    ]
    for row in saa:
        if row["class"] == "cash" or row["class"] in existing:
            continue
        out.append(
            f"  run pt allocation class add {row['class']} "
            f'--description {_sh(row["description"])} "${{yes[@]}}"'
        )
    out.append(
        f"  run pt allocation target set {targets} --effective-from {eff} "
        f'--note {_sh(tag + ": strategic targets; bands are the corridors")} "${{yes[@]}}"'
    )
    out += ["  ;;", "benchmark-build)", f"  export PORTABLE_BMK={_sh(b['file'])}"]
    out.append(
        f"  run bmk init {_sh(b['file'])} --name {_sh(b['name'])} --description {_sh(b['description'])} "
        f"--base-date {base}"
    )
    for row in saa:
        by_hand = f" --type {security_type} --name {_sh(row['description'])}" if security_type else ""
        out.append(f"  run bmk --as-of {base} security add {row['proxy']}{by_hand}")
    out.append(
        f"  run bmk methodology set --weighting custom --rebalance {b['rebalance']} --effective-from {base}"
    )
    out.append(f"  run bmk reconstitute {weights} --effective-date {base}")
    out.append(f"  run bmk refresh --through {iso(through)}")
    out.append("  run bmk schedule propose")
    out.append('  echo "Review the proposed dividend schedule, then run: apply.sh benchmark-assign" >&2')
    out += ["  ;;", "benchmark-assign)", f"  export PORTABLE_BMK={_sh(b['file'])}"]
    out += ["  run bmk schedule accept", "  run bmk build", "  run bmk validate"]
    out.append(f'  run pt benchmark import {_sh(b["file"])} "${{yes[@]}}"')
    out.append(
        f"  run pt benchmark assign {_sh(b['name'])} --effective-from {eff} --change-type prospective "
        f'--reason {_sh(tag + ": the policy benchmark")} "${{yes[@]}}"'
    )
    if "risk_free" in b:
        rf = b["risk_free"]
        out.append(f'  run pt benchmark import {_sh(rf["file"])} "${{yes[@]}}"')
        out.append(
            f"  run pt risk-free assign {_sh(rf['name'])} --effective-from {eff} "
            f'--reason {_sh(tag + ": the risk-free rate")} "${{yes[@]}}"'
        )
    out += [
        "  ;;",
        '*) echo "unknown stage: $stage" >&2; exit 2 ;;',
        "esac",
        "",
    ]
    return "\n".join(out)


# ── diff ────────────────────────────────────────────────────────────────────────────────────


def _flatten(node: Any, where: str = "") -> dict[str, Any]:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for k, v in node.items():
            out.update(_flatten(v, f"{where}.{k}" if where else k))
        return out
    if isinstance(node, list) and node and all(isinstance(v, dict) for v in node):
        out = {}
        for i, v in enumerate(node):
            label = v.get("class") or v.get("name") or v.get("symbol") or str(i)
            out.update(_flatten(v, f"{where}[{label}]"))
        return out
    return {where: node}


def _show(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(_show(v) for v in value)
    return iso(value) if isinstance(value, dt.date) else str(value)


def diff(old: dict[str, Any], new: dict[str, Any]) -> list[dict[str, str]]:
    a, b = _flatten(old), _flatten(new)
    out = []
    for path in sorted(set(a) | set(b)):
        if path.startswith(("document.", "provenance.")):
            continue
        if path not in a:
            out.append({"path": path, "change": "added", "before": "", "after": _show(b[path])})
        elif path not in b:
            out.append({"path": path, "change": "removed", "before": _show(a[path]), "after": ""})
        elif a[path] != b[path]:
            out.append({"path": path, "change": "changed", "before": _show(a[path]), "after": _show(b[path])})
    return out


# ── JSON Schema ─────────────────────────────────────────────────────────────────────────────

_DECIMAL = {"type": ["string", "number"], "description": "A decimal; a string keeps it exact"}


def json_schema_of(field: dict[str, Any]) -> dict[str, Any]:
    kind = field["kind"]
    if kind == "const":
        return {"const": field["value"]}
    if kind == "str":
        return {"type": "string", "minLength": 1}
    if kind == "strlist":
        return {"type": "array", "items": {"type": "string", "minLength": 1}, "minItems": field.get("min", 0)}
    if kind == "bool":
        return {"type": "boolean"}
    if kind == "int":
        return {"type": "integer", "minimum": 1}
    if kind == "decimal":
        return dict(_DECIMAL)
    if kind == "fraction":
        return {**_DECIMAL, "description": "A fraction from 0 to 1: 0.05 is 5%"}
    if kind == "amount":
        return {**_DECIMAL, "description": "Dollars, not negative"}
    if kind == "date":
        return {"type": "string", "format": "date"}
    if kind == "semver":
        return {"type": "string", "pattern": SEMVER.pattern}
    if kind == "sha256":
        return {"type": "string", "pattern": SHA.pattern}
    if kind == "classname":
        return {"type": "string", "pattern": CLASSNAME.pattern}
    if kind == "enum":
        return {"enum": list(field["values"])}
    if kind == "range":
        return {"type": "array", "items": {**_DECIMAL}, "minItems": 2, "maxItems": 2}
    if kind == "table":
        return object_schema(field["of"])
    if kind == "array":
        return {"type": "array", "items": object_schema(field["of"]), "minItems": field.get("min", 0)}
    if kind == "map":
        return {"type": "object", "additionalProperties": json_schema_of(field["of"])}
    raise AssertionError(kind)  # pragma: no cover


def object_schema(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [k for k, f in spec.items() if f["required"]],
        "properties": {k: json_schema_of(f) for k, f in spec.items()},
    }


def json_schema() -> dict[str, Any]:
    root = object_schema(SPEC)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "ips-1.3.schema.json",
        "title": SCHEMA,
        "description": (
            "An investment policy statement, as the investment-policy skill writes it in TOML. "
            "Dates are TOML dates (strings in ips.json). The structure only: the cross-field "
            "rules V1 to V28 are ips_tool.py validate's."
        ),
        **root,
    }


# ── the command line ────────────────────────────────────────────────────────────────────────


def _load_valid(path: Path) -> tuple[dict[str, Any], str]:
    doc, sha = load(path)
    problems = validate(doc, path.parent)
    if problems:
        raise IpsError(f"{path} is not a valid {SCHEMA}:\n  " + "\n  ".join(problems))
    return doc, sha


def cmd_validate(args: argparse.Namespace) -> int:
    doc, sha = _load_valid(args.ips)
    if args.json_out:
        args.json_out.write_text(canonical(doc, sha, args.ips.name), encoding="utf-8")
    print(
        json.dumps(
            {"valid": True, "schema": doc["schema"], "sha256": sha, "status": doc["document"]["status"]}
        )
    )
    return 0


def cmd_required_return(args: argparse.Namespace) -> int:
    doc, _ = load(args.ips)
    problems: list[str] = []
    check_table(SPEC, doc, "", problems)
    if problems:
        raise IpsError("fix the structure first:\n  " + "\n  ".join(problems))
    print(json.dumps(required_return(doc), indent=2))
    return 0


def cmd_expected(args: argparse.Namespace) -> int:
    doc, _ = load(args.ips)
    problems: list[str] = []
    check_table(SPEC, doc, "", problems)
    # Written before the evidence exists, so only what it reads must be complete.
    if problems := [x for x in problems if x.startswith(("saa", "document.plan", "allocation.candidates"))]:
        raise IpsError("\n  ".join(["the expected returns cannot be written:", *problems]))
    base = args.ips.parent
    out = expected_returns(doc, read_plan(doc, base), args.cma)
    lines = ["symbol,expected_return", *(f"{s},{v}" for s, v in out["returns"].items())]
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cma, made = (_toml_str(os.path.relpath(p, base)) for p in (args.cma, args.out))
    source = _toml_str(f"{out['model']}, run {out['run']}, 10-year arithmetic returns")
    loans = f"; borrowed estimates: {out['borrowed']}" if out["borrowed"] else ""
    cited = _toml_str(
        f"{out['model']} of {out['origin']}, less {out['costs']} a year of costs in the plan{loans}"
    )
    print(
        f"# Paste into the IPS.\n[allocation.cma]\nfile = {cma}\nsource = {source}\nas_of = {out['origin']}\n"
        f'sha256 = "{sha256_of(args.cma)}"\n\n[implementation.expected_returns]\nsource = "supplied"\n'
        f"file = {made}\ncited = {cited}\nas_of = {out['origin']}\n"
        'basis = { real = false, after_tax = true, net_of_fees = true, compounding = "arithmetic" }'
    )
    return 0


def _share_limits(row: dict[str, Any]) -> str:
    text = [
        f"at {w} {pct(row[k], 0)}" for k, w in (("min_share", "least"), ("max_share", "most")) if k in row
    ]
    return f"; {' and '.join(text)} of {row['group']}" if text else ""


def cmd_blocks(args: argparse.Namespace) -> int:
    doc, sha = load_blocks(args.blocks)
    rows = [
        [
            lab(r["class"]),
            r["proxy"],
            f"{pct(r['reference'], 0)} of the reference mix{_share_limits(r)}"
            if "reference" in r
            else f"For a purpose, in place of {lab(r['replaces'])}: {r['purpose']}",
            f"Its own, or {lab(r['borrows'])}'s: {r['borrows_why']}" if "borrows" in r else "Its own",
            r["why"],
        ]
        for r in doc["class"]
    ]
    d = doc["document"]
    headers = ["Class", "Measuring fund", "Used", "Expected return", "Why it is on the list"]
    title = f"Building blocks {d['version']} ({d['status']}), as of {iso(d['as_of'])}"
    o = doc["optimizer"]
    settings = (
        f"Optimizer: risk aversion {_num(o['risk_aversion'])}, {pct(o['view_confidence'], 0)} confidence in "
        f"the forecasts, {pct(o['robust_confidence'], 0)} robust confidence. {o['why']}"
    )
    model = [("table", "B-1", title, headers, rows), ("p", f"{settings} SHA-256 {sha}.")]
    print(to_markdown(model), end="")
    return 0


def cmd_assumptions(args: argparse.Namespace) -> int:
    doc, sha = load_blocks(args.blocks)
    text, loans = fill_assumptions(doc, args.cma)
    args.out.write_text(text, encoding="utf-8")
    print(
        json.dumps(
            {
                "written": str(args.out),
                "sha256": sha256_of(args.out),
                "borrowed": loans,
                "from": {"cma_sha256": sha256_of(args.cma), "building_blocks_sha256": sha},
            },
            indent=2,
        )
    )
    return 0


def _holding(text: str) -> tuple[str, Decimal]:
    name, _, weight = text.partition("=")
    try:
        return name, dec(weight)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text}: write it as class=0.05") from exc


def _fraction(text: str) -> Decimal:
    try:
        value = dec(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    if not 0 <= value <= 1:
        raise argparse.ArgumentTypeError(f"{text}: write 45% as 0.45")
    return value


def _current(blocks: dict[str, Any], as_of: dt.date) -> None:
    reviewed = blocks["document"]["as_of"]
    if not 0 <= (as_of - reviewed).days <= 366:
        raise IpsError(f"the building blocks are as of {reviewed}; review them before a new mix")


def cmd_optimize(args: argparse.Namespace) -> int:
    doc, sha = load_blocks(args.blocks)
    _current(doc, args.as_of)
    f = forecasts(doc, args.cma, args.as_of)
    risk, months = covariance_text(doc, sha, f, args.cma, args.correlation) if args.correlation else ("", 0)
    stocks = sorted(set(args.stocks))
    texts = {f"{mix_name(s)}.limits.toml": limits_text(doc, sha, s, args.cash) for s in stocks}
    texts |= {
        "views.toml": views_text(doc, sha, f),
        "optimize.sh": optimize_script(doc, sha, stocks, args.start, args.as_of, months),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    if risk:
        texts[COVARIANCE] = risk
    else:
        (args.out / COVARIANCE).unlink(missing_ok=True)
    for name, text in texts.items():
        (args.out / name).write_text(text, encoding="utf-8")
    (args.out / "optimize.sh").chmod(0o755)
    rows = [
        [
            lab(k),
            pct(x),
            pct(f["volatility"][k]) if k in f["volatility"] else "Not given",
            f["series"][k],
        ]
        for k, x in f["excess"].items()
    ]
    rows += [[lab(k), "None: inferred from the reference mix", "Not given", "None"] for k in f["none"]]
    title = f"The forecasts given to the optimizer, {f['source']}, as of {f['origin']}"
    print(
        to_markdown(
            [("table", "B-3", title, ["Class", "Return above cash", "Volatility", "fafnir series"], rows)]
        ),
        end="",
    )
    print(
        "\nVolatility: "
        + ("these forecasts." if risk else "from the funds' past prices. Compare it with these forecasts.")
    )
    print(f"\nRun {args.out / 'optimize.sh'}, then mixes with --optimized {args.out}.")
    return 0


def cmd_mixes(args: argparse.Namespace) -> int:
    doc, sha = load_blocks(args.blocks)
    _current(doc, args.as_of)
    hold, stocks = dict(args.hold), sorted(set(args.stocks))
    answers = {s: read_answer(doc, args.optimized, s, args.as_of) for s in stocks} if args.optimized else {}
    mixes = {
        mix_name(s): build_mix(doc, s, args.cash, hold, answers.get(s, {}).get("weights")) for s in stocks
    }
    args.out.mkdir(parents=True, exist_ok=True)
    supplied = bool(answers) and (args.optimized / COVARIANCE).is_file()
    if supplied:
        text = (args.optimized / COVARIANCE).read_text(encoding="utf-8")
        given, used = tomllib.loads(text), {k for m in mixes.values() for k in m}
        known = given["assets"] + given["riskless"]
        if missing := [r["class"] for r in doc["class"] if r["class"] in used and r["proxy"] not in known]:
            raise IpsError(f"{COVARIANCE}: no volatility forecast for {', '.join(missing)}")
        (args.out / COVARIANCE).write_text(text, encoding="utf-8")
    script = args.out / "measure.sh"
    script.write_text(measure_script(doc, sha, mixes, args.start, args.as_of, supplied), encoding="utf-8")
    script.chmod(0o755)
    classes = [r["class"] for r in doc["class"] if any(r["class"] in m for m in mixes.values())]
    rows = [[n, *(pct(m.get(c, 0), 0) for c in classes)] for n, m in mixes.items()]
    print(
        to_markdown([("table", "B-2", "Candidate mixes", ["Mix", *(lab(c) for c in classes)], rows)]), end=""
    )
    if answers:
        measured = next(iter(answers.values()))["volatility"]
        print(
            "\nDivided by the optimizer, then rounded. Volatility it used: "
            + "; ".join(f"{lab(k)} {pct(v)}" for k, v in measured.items())
            + "."
        )
    else:
        print("\nDivided as the reference mix is: no forecast was used.")
    if doc["document"]["status"] != "final":
        print("\nThe building blocks are a draft: not for a client until they are approved.")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    doc, _ = load(args.ips)
    problems: list[str] = []
    check_table(SPEC, doc, "", problems)
    # The mixes are compared before one is chosen, so only what the comparison reads must be complete.
    needs = ("allocation.candidates", "return_objective", "saa", "implementation")
    needs += tuple(f"risk.loss.{k}" for k in ("accepted", *LOSS_1_3))
    problems = [x for x in problems if x.startswith(needs)]
    if problems or not doc.get("allocation", {}).get("candidates"):
        raise IpsError("\n  ".join(["the mixes cannot be compared:", *(problems or ["no candidates"])]))
    for c in doc["allocation"]["candidates"]:
        for key in ("frontier", "fall"):
            path = args.ips.parent / c[key]["file"]
            if not path.is_file() or sha256_of(path) != c[key]["sha256"]:
                raise IpsError(f"{c['name']}: {c[key]['file']} is missing, or has changed since it was cited")
    mixes = read_candidates(doc, args.ips.parent)
    if wrong := [m["name"] for m in mixes if not m["agrees"]]:
        raise IpsError(f"{', '.join(wrong)}: the po run's return is not the one the weights give")
    required = pct(doc["return_objective"]["required"])
    model = [
        ("table", "T-21", "The mixes considered", CANDIDATE_HEADERS, candidate_rows(doc, mixes)),
        ("p", f"The required return is {required}. {CANDIDATE_NOTE}{borrowed_note(doc, args.ips.parent)}"),
    ]
    print(to_markdown(model), end="")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    doc, sha = _load_valid(args.ips)
    previous = _load_valid(args.previous)[0] if args.previous else None
    args.out.mkdir(parents=True, exist_ok=True)
    models = {args.stem: build_model(doc, sha, args.ips.parent, previous)}
    if args.plain:
        models[f"{args.stem}-plain"] = build_plain(doc, sha, args.ips.parent)
    written, engine = [], None
    for stem, model in models.items():
        (args.out / f"{stem}.md").write_text(to_markdown(model), encoding="utf-8")
        html_path = args.out / f"{stem}.html"
        html_path.write_text(to_html(model), encoding="utf-8")
        written += [f"{stem}.md", f"{stem}.html"]
        if args.pdf:
            engine = write_pdf(html_path, args.out / f"{stem}.pdf")
            written.append(f"{stem}.pdf")
    print(json.dumps({"written": written, "pdf_engine": engine, "sha256": sha}))
    return 0


def cmd_derive(args: argparse.Namespace) -> int:
    doc, sha = _load_valid(args.ips)
    args.out.mkdir(parents=True, exist_ok=True)
    existing = {c.strip() for c in (args.existing_classes or "").split(",") if c.strip()}
    files = {
        "constraints-book.toml": constraints_book(doc, sha),
        "constraints-saa.toml": constraints_saa(doc, sha),
        "optimization-ips.json": json.dumps(optimization_limits(doc, sha, args.ips.name), indent=2) + "\n",
        "apply.sh": apply_script(doc, sha, args.through, existing, args.security_type),
    }
    if vehicles := rebalance_vehicles(doc):
        files["rebalance-vehicles.txt"] = vehicles
    for name, text in files.items():
        (args.out / name).write_text(text, encoding="utf-8")
    (args.out / "apply.sh").chmod(0o755)
    print(json.dumps({"written": sorted(files), "sha256": sha}))
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    old, _ = _load_valid(args.old)
    new, _ = _load_valid(args.new)
    print(json.dumps(diff(old, new), indent=2))
    return 0


def cmd_questionnaire(args: argparse.Namespace) -> int:
    if args.investments < 1000:
        raise IpsError("--investments must be 1000 or more")
    try:
        model = questionnaire_model(load_questionnaire(args.version), args.investments)
    except ValueError as exc:
        raise IpsError(str(exc)) from exc
    args.out.mkdir(parents=True, exist_ok=True)
    written = ["risk-questionnaire.md", "risk-questionnaire.html"]
    (args.out / written[0]).write_text(to_markdown(model), encoding="utf-8")
    (args.out / written[1]).write_text(to_html(model), encoding="utf-8")
    if args.pdf:
        write_pdf(args.out / written[1], args.out / "risk-questionnaire.pdf")
        written.append("risk-questionnaire.pdf")
    print(json.dumps({"written": written, "version": args.version, "investments": str(args.investments)}))
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    try:
        print(json.dumps(score_questionnaire(load_questionnaire(args.version), args.answers), indent=2))
    except ValueError as exc:
        raise IpsError(str(exc)) from exc
    return 0


def cmd_schema(args: argparse.Namespace) -> int:
    print(json.dumps(json_schema(), indent=2))
    return 0


# ── Task 3: the book against the IPS (collect and check) ────────────────────────────────────

CHECK_SCHEMA = "ips-check/1.0"
# Each read-only answer check reads, with the schema major it is read against. An answer without
# `$schema` (pt's envelopes for these commands carry none in portable 0.34.0) is read by its
# `command` and the envelope's schema_version major instead.
CHECK_PINNED = {
    "holdings": ("holdings", 2),
    "drift": ("allocation-drift", 1),
    "pert_risk": ("risk", 1),
    "risky_vol": ("risky-vol", 1),
    "risky_var": ("risky-var", 1),
    "po_frontier": ("po-frontier", 1),
}
CHECK_COMMANDS = {
    "info": "info",
    "accounts": "account list",
    "target": "allocation target show",
    "benchmark": "benchmark show",
    "risk_free": "risk-free show",
}
MIN_CHECK_PORTABLE = (0, 34, 0)
HORIZON_FREQUENCY = {"1D": "daily", "1M": "monthly"}


def _vtuple(text: str) -> tuple[int, ...]:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def _tool_version(exe: str) -> str:
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60, check=False)
    except OSError:
        return ""
    return (out.stdout or out.stderr).strip()


def check_runs(doc: dict[str, Any], args: argparse.Namespace) -> list[tuple[str, list[str]]]:
    """The read-only commands collect runs: (id, argv without the executable's global options)."""
    lims = doc["risk"]["limits"]
    runs: list[tuple[str, list[str]]] = [
        ("info", ["pt", "info"]),
        ("accounts", ["pt", "account", "list"]),
        ("target", ["pt", "allocation", "target", "show"]),
        ("drift", ["pt", "allocation", "drift"]),
        ("holdings", ["pt", "holdings", "--by", "instrument"]),
        ("benchmark", ["pt", "benchmark", "show"]),
        ("risk_free", ["pt", "risk-free", "show"]),
    ]
    if any(lim["view"] == "ex_post" for lim in lims):
        runs.append(("pert_risk", ["pert", "risk"]))
    if args.history is None:
        return runs
    hist = ["--history", str(args.history)]
    cash = ["--riskless-rate", args.riskless_rate] if args.riskless_rate is not None else []
    if any((lim["measure"], lim["view"], lim["tool"]) == ("volatility", "ex_ante", "risky") for lim in lims):
        runs.append(("risky_vol", ["risky", "vol", *hist]))
    windows: dict[tuple[str, int], set[str]] = {}
    for lim in lims:
        if lim["tool"] == "risky" and lim["measure"] in ("var", "cvar"):
            key = (HORIZON_FREQUENCY[lim["horizon"]], lim["periods"])
            windows.setdefault(key, set()).add(_num(lim["confidence"]))
    for (freq, periods), confs in sorted(windows.items()):
        conf = [x for c in sorted(confs, key=Decimal) for x in ("--confidence", c)]
        argv = ["risky", "var", *hist, "--frequency", freq, "--window", str(periods), *conf, *cash]
        runs.append((f"risky_var_{freq}_{periods}", argv))
    po_lims = [lim for lim in lims if lim["tool"] == "po" and lim["view"] == "ex_ante"]
    if po_lims:
        # The book's own figures are read from the frontier's `current`, which no expected-return
        # source changes; historical is stated, and the riskless return is the owner's.
        base = ["po", "frontier", "--expected", "historical", "--points", "2", *hist]
        if args.riskless_rate is not None:
            base += ["--riskless-return", args.riskless_rate]
        confs = sorted({_num(lim["confidence"]) for lim in po_lims if lim["measure"] == "cvar"}, key=Decimal)
        if confs and args.po_scenarios:
            for c in confs:
                runs.append((f"po_frontier_{c}", [*base, "--scenarios", "historical", "--confidence", c]))
        else:
            runs.append(("po_frontier", base))
    return runs


def cmd_collect(args: argparse.Namespace) -> int:
    doc, sha = _load_valid(args.ips)
    out: Path = args.out
    if out.exists() and any(out.iterdir()):
        raise IpsError(f"{out} is not empty: collect into a new folder", EXIT_USAGE)
    port = args.port  # as given, so that the manifest names it as the owner did
    if not port.exists():
        raise IpsError(f"{port} does not exist", EXIT_USAGE)
    exes = {"pt": args.pt, "pert": args.pert, "po": args.po, "risky": args.risky}
    runs = check_runs(doc, args)
    versions = {}
    for tool in sorted({argv[0] for _, argv in runs}):
        versions[tool] = _tool_version(exes[tool])
        if _vtuple(versions[tool]) < MIN_CHECK_PORTABLE:
            raise IpsError(
                f"{tool} {versions[tool] or 'not found'}: check needs portable 0.34.0 or later",
                EXIT_UNAVAILABLE,
            )
    out.mkdir(parents=True, exist_ok=True)
    before = sha256_of(port)
    commands = []
    for rid, argv in runs:
        full = [exes[argv[0]], "--port", str(port), "--as-of", args.as_of.isoformat(), "--format", "json"]
        full += argv[1:]
        done = subprocess.run(full, capture_output=True, text=True, timeout=args.timeout, check=False)
        (out / f"{rid}.json").write_text(done.stdout, encoding="utf-8")
        commands.append({"id": rid, "argv": full, "exit_code": done.returncode, "file": f"{rid}.json"})
    after = sha256_of(port)
    manifest = {
        "collector": "ips_tool.py collect",
        "skill_version": _skill_version(),
        "ips": {"file": args.ips.name, "sha256": sha, "version": doc["document"]["version"]},
        "as_of": args.as_of.isoformat(),
        "port": {"path": str(port), "sha256_before": before, "sha256_after": after},
        "history": str(args.history) if args.history else None,
        "riskless_rate": args.riskless_rate,
        "versions": versions,
        "commands": commands,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    failed = [c["id"] for c in commands if c["exit_code"] != 0]
    print(
        json.dumps({"collected": len(commands), "non_zero": failed, "manifest": str(out / "manifest.json")})
    )
    if before != after:
        raise IpsError(f"{port.name} changed while collecting: check reads it and writes nothing", 1)
    return 0


def _skill_version() -> str:
    text = (Path(__file__).resolve().parent.parent / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r'^\s+version:\s*"([^"]+)"', text, re.M)
    return m.group(1) if m else "unknown"


def _answer(folder: Path, rid: str, findings: list[dict[str, Any]]) -> dict[str, Any] | None:
    """One collected answer's data, its schema checked; None with a finding when it has none."""
    path = folder / f"{rid}.json"
    try:
        answer = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        findings.append({"area": "data", "item": rid, "result": "Not measured", "detail": "no JSON answer"})
        return None
    kind = re.sub(r"_(daily|monthly)_\d+$|_0\.\d+$", "", rid)
    if answer.get("data") is None:
        err = answer.get("error") or {}
        findings.append(
            {
                "area": "data",
                "item": rid,
                "result": "Refused",
                "detail": f"{err.get('code', '?')}: {err.get('message', 'no data')}",
            }
        )
        return None
    if kind in CHECK_PINNED:
        name, major = CHECK_PINNED[kind]
        stated = str(answer.get("$schema", ""))
        m = re.match(rf"^{re.escape(name)}-(\d+)\.(\d+)\.json$", stated)
        if not m or int(m.group(1)) != major:
            raise IpsError(f"{rid}.json is {stated or 'unversioned'}; check reads {name}-{major}.x")
    else:
        want = CHECK_COMMANDS[kind]
        if answer.get("command") != want or str(answer.get("schema_version", "")).split(".")[0] != "1":
            raise IpsError(f"{rid}.json is not pt {want}, envelope 1.x")
    data = answer["data"]
    data["_as_of"] = answer.get("as_of") or data.get("as_of")
    data["_portable"] = answer.get("portable_version")
    return data


def _vehicles(doc: dict[str, Any]) -> set[str]:
    return {s for syms in doc["guidelines"].get("vehicles", {}).values() for s in syms}


def conformance(doc: dict[str, Any], folder: Path) -> dict[str, Any]:
    """Task 3: the .port and the book against the IPS. Every figure is portable's; the only
    arithmetic is D4, a security's weight summed over the accounts that hold it."""
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    as_of = manifest["as_of"]
    data_notes: list[dict[str, Any]] = []
    get = {c["id"]: _answer(folder, c["id"], data_notes) for c in manifest["commands"]}
    d = doc["document"]
    rows: dict[str, list[dict[str, Any]]] = {}

    # K-1 the IPS and the book's date.
    info = get.get("info") or {}
    k1 = [
        {
            "item": "IPS status",
            "ips": d["status"],
            "book": "",
            "result": "Approved" if d["status"] == "final" else "Draft: not approved by the owner",
        },
        {
            "item": "In force",
            "ips": f"from {iso(d['effective_from'])}",
            "book": as_of,
            "result": "In force" if iso(d["effective_from"]) <= as_of else "Not yet in force",
        },
        {
            "item": "Next review",
            "ips": iso(d["next_review"]),
            "book": as_of,
            "result": "Not yet due" if iso(d["next_review"]) > as_of else "Overdue",
        },
        {
            "item": "Valued through the date",
            "ips": "",
            "book": info.get("last_valuation") or "",
            "result": "Yes"
            if (info.get("last_valuation") or "") >= as_of
            else "No: value the missing days with pt value",
        },
    ]
    rows["k1"] = k1

    # K-2 accounts and their tax status.
    accts = {r["name"]: r for r in (get.get("accounts") or {}).get("rows", [])}
    k2 = []
    stated = {a["name"]: a for a in doc["constraints"]["taxes"].get("accounts", [])}
    for name in sorted(set(stated) | set(accts)):
        ips_status = stated.get(name, {}).get("status")
        port_status = (accts.get(name) or {}).get("account_type")
        if get.get("accounts") is None:
            result = "Not measured"
        elif ips_status is None:
            result = "Not in the IPS"
        elif port_status is None:
            result = "Not in the .port"
        else:
            result = "Same" if ips_status == port_status else "Differs"
        k2.append({"account": name, "ips": ips_status or "", "book": port_status or "", "result": result})
    rows["k2"] = k2

    # K-3 the stored policy against the SAA, its ranges and corridors.
    target = get.get("target") or {}
    stored = {r["asset_class"]: r for r in target.get("rows", [])}
    k3 = []
    for row in doc["saa"]:
        s = stored.get(row["class"])
        lo, hi = dec(row["range"][0]), dec(row["range"][1])
        if get.get("target") is None:
            k3.append({**_saa(row), "stored": "", "band": "", "result": "Not measured"})
            continue
        if s is None:
            k3.append({**_saa(row), "stored": "", "band": "", "result": "Missing from the .port's policy"})
            continue
        t = dec(s["target"])
        result = (
            "The SAA"
            if t == dec(row["target"])
            else ("A tilt inside the range" if lo <= t <= hi else "Outside the range")
        )
        band = "" if dec(s["band"]) == dec(row["corridor"]) else " (band is not the corridor)"
        k3.append({**_saa(row), "stored": s["target"], "band": s["band"], "result": result + band})
    extra = sorted(set(stored) - {r["class"] for r in doc["saa"]})
    for cls in extra:
        k3.append(
            {"class": cls, "saa": "", "range": "", "corridor": "", "stored": stored[cls]["target"],
             "band": stored[cls]["band"], "result": "In the .port's policy, not in the IPS"}
        )  # fmt: skip
    rows["k3"] = k3
    policy_from = target.get("effective_from")

    # K-4 the book's allocation against the ranges, and the corridors pt measures.
    drift = get.get("drift") or {}
    held = {r["asset_class"]: r for r in drift.get("rows", [])}
    if held and (aside := set_aside(doc)):
        held = _without(held, aside, doc)
    k4 = []
    for row in doc["saa"]:
        r = held.get(row["class"])
        lo, hi = dec(row["range"][0]), dec(row["range"][1])
        if r is None:
            k4.append({**_saa(row), "weight": "", "status": "", "result": "Not measured: not in pt's drift"})
            continue
        w = dec(r["weight"])
        in_range = lo <= w <= hi
        corridor = {"inside": "inside its band", "above": "above its band", "below": "below its band"}.get(
            r.get("status"), r.get("status") or ""
        )
        if not in_range:
            result = "Outside the range"
        elif r.get("status") in ("above", "below"):
            result = "Inside the range; outside the corridor: rebalancing is due"
        else:
            result = "Inside"
        k4.append({**_saa(row), "weight": r["weight"], "status": corridor, "result": result})
    rows["k4"] = k4
    unclassified = list(drift.get("unclassified") or [])

    # K-5 the benchmark and the risk-free series.
    bench = get.get("benchmark") or {}
    rf = get.get("risk_free") or {}
    b = doc["benchmark"]
    in_effect = bench.get("in_effect")
    k5 = [
        {
            "item": "Benchmark",
            "ips": b["name"],
            "book": in_effect or "",
            "result": "Not measured"
            if get.get("benchmark") is None
            else "Differs: no benchmark is assigned"
            if bench.get("is_default")
            else ("Same" if in_effect == b["name"] else "Differs"),
        }
    ]
    if b.get("risk_free"):
        name = b["risk_free"].get("name") if isinstance(b["risk_free"], dict) else b["risk_free"]
        k5.append(
            {
                "item": "Risk-free series",
                "ips": name,
                "book": rf.get("in_effect") or "",
                "result": "Not measured"
                if get.get("risk_free") is None
                else ("Same" if rf.get("in_effect") == name else "Differs"),
            }
        )
    rows["k5"] = k5

    # K-6 the guidelines on the holdings: exclusions, the single-security cap (D4), holds.
    hold = get.get("holdings") or {}
    weights: dict[str, Decimal] = {}
    for r in hold.get("rows", []):
        if r.get("role") == "cash":
            continue
        with localcontext() as ctx:
            ctx.prec = 34
            weights[r["symbol"]] = weights.get(r["symbol"], Decimal(0)) + dec(r["weight"])  # D4
    k6 = []
    for sym in doc["constraints"]["unique"].get("exclusions", []):
        k6.append(
            {"item": f"Excluded: {sym}", "ips": "not held",
             "book": str(weights[sym]) if sym in weights else "",
             "result": "Held: breaches the exclusion" if sym in weights else "Not held"}
        )  # fmt: skip
    cap = doc["guidelines"].get("max_single_security")
    if cap is not None:
        exempt = _vehicles(doc)
        singles = {s: w for s, w in weights.items() if s not in exempt}
        if not hold:
            k6.append({"item": "Largest single security", "ips": cap, "book": "", "result": "Not measured"})
        elif not singles:
            k6.append(
                {"item": "Largest single security", "ips": cap, "book": "",
                 "result": "Within: every holding is an approved vehicle"}
            )  # fmt: skip
        else:
            sym, w = max(singles.items(), key=lambda kv: (kv[1], kv[0]))
            k6.append(
                {"item": f"Largest single security: {sym}", "ips": cap, "book": str(w),
                 "result": "Within" if w <= dec(cap) else "Breaches"}
            )  # fmt: skip
    for h in doc["constraints"]["unique"].get("hold", []):
        k6.append(
            {"item": f"Held as it is: {h['symbol']}", "ips": "held",
             "book": str(weights.get(h["symbol"], "")),
             "result": "Held" if h["symbol"] in weights else "Not held: the IPS expects it"}
        )  # fmt: skip
    rows["k6"] = k6

    # K-7 the risk limits on the book.
    k7 = []
    for i, lim in enumerate(doc["risk"]["limits"]):
        k7.append(_book_limit(i, lim, get, as_of))
    if x := doc["risk"].get("total_stocks"):
        k7.append(_total_stocks(len(k7) + 1, x, held))
    rows["k7"] = k7

    # What needs the owner: every result that is not plainly in order, with the IPS's own action
    # where it names one. Nothing here decides what to do.
    flagged = ("Differs", "Outside", "Breaches", "Missing", "Held:", "Not held", "In the .port",
               "Draft", "Not yet in force", "Overdue", "No:", "Not measured", "Not in the")  # fmt: skip
    attention = []
    for tid in ("k1", "k2", "k3", "k4", "k5", "k6", "k7"):
        for r in rows[tid]:
            res = r["result"]
            if res.startswith(flagged) or "rebalancing is due" in res or "is not the corridor" in res:
                if res == "Not held" and tid == "k6" and r["item"].startswith("Excluded"):
                    continue
                item = r.get("name") or r.get("item") or r.get("class") or r.get("account")
                attention.append(
                    {"table": "K-" + tid[1], "item": item, "result": res, "action": r.get("action", "")}
                )
    return {
        "schema": CHECK_SCHEMA,
        "generator": {
            "skill": "investment-policy",
            "version": _skill_version(),
            "script": "ips_tool.py check",
        },
        "as_of": as_of,
        "ips": manifest["ips"] | {"status": d["status"], "effective_from": iso(d["effective_from"])},
        "port": manifest["port"],
        "versions": manifest["versions"],
        "policy_effective_from": policy_from,
        "unclassified": unclassified,
        "tables": rows,
        "data": data_notes,
        "attention": len(attention),
        "attention_items": attention,
        "commands": manifest["commands"],
    }


def _without(held: dict[str, Any], aside: Decimal, doc: dict[str, Any]) -> dict[str, Any]:
    """D15: pt's allocation with the money set aside outside the mix taken off cash and off the total."""
    with localcontext() as ctx:
        ctx.prec = 34
        values = {c: dec(r["value"]) for c, r in held.items()}
        values["cash"] = values.get("cash", Decimal(0)) - aside
        total = sum(values.values(), Decimal(0))
        if values["cash"] < 0 or total <= 0:
            raise IpsError(
                f"constraints.liquidity.set_aside: {money(aside)} is outside the mix, but the book holds "
                f"only {money(values['cash'] + aside)} in cash"
            )
        out, saa = {}, {r["class"]: r for r in doc["saa"]}
        for cls, value in values.items():
            weight = value / total
            gap = weight - dec(saa[cls]["target"]) if cls in saa else Decimal(0)
            past = cls in saa and abs(gap) > dec(saa[cls]["corridor"])
            status = "inside" if not past else "above" if gap > 0 else "below"
            out[cls] = {"asset_class": cls, "value": str(value), "weight": str(weight), "status": status}
    return out


def _total_stocks(number: int, x: dict[str, Any], held: dict[str, Any]) -> dict[str, Any]:
    out = {"limit": number, "name": f"{number}. Stocks in total", "measure": "the weights in K-4, added"}
    out |= {"ips": x["act_above"], "amount": False, "action": x["action"], "book": "", "source": ""}
    if not set(x["classes"]) <= set(held):
        return {**out, "result": "Not measured", "detail": "pt's drift lacks one of the classes"}
    total = sum((dec(held[c]["weight"]) for c in x["classes"]), Decimal(0))
    never = "never_above" in x and total > dec(x["never_above"])
    out |= {"book": str(total), "source": "drift"}
    out["result"] = "Breaches" if total > dec(x["act_above"]) else "Within"
    return {**out, "detail": f"above the {pct(x['never_above'], 1)} it is never left at" if never else ""}


def _saa(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "class": row["class"],
        "saa": row["target"],
        "range": f"{pct(row['range'][0])} to {pct(row['range'][1])}",
        "corridor": row["corridor"],
    }


def _book_limit(i: int, lim: dict[str, Any], get: dict[str, Any], as_of: str) -> dict[str, Any]:
    key = (lim["measure"], lim["view"], lim["tool"])
    bound = lim.get("value", lim.get("amount"))
    measure = {"var": "VaR", "cvar": "CVaR"}.get(lim["measure"], lim["measure"].replace("_", " "))
    words = [
        measure.capitalize() if measure.islower() else measure,
        lim["view"].replace("_", "-"),
        lim["tool"],
    ]
    if "confidence" in lim:
        words.append(f"{pct(lim['confidence'], 0)}")
    if "horizon" in lim:
        words.append(lim["horizon"])
    out = {
        "limit": i + 1,
        "name": f"{i + 1}. " + ", ".join(words),
        "measure": convention(key),
        "ips": bound,
        "amount": "amount" in lim,
        "action": lim.get("action", ""),
        "book": "",
        "source": "",
        "result": "Not measured",
        "detail": "",
    }

    def verdict(figure: Any, source: str, *, magnitude: bool = False) -> dict[str, Any]:
        f = dec(figure)
        if magnitude:
            f = abs(f)
        out.update(book=str(f), source=source, result="Within" if f <= dec(bound) else "Breaches")
        return out

    if key in (("volatility", "ex_ante", "po"), ("cvar", "ex_ante", "po")):
        if key[0] == "volatility":
            rid = next((k for k in sorted(get) if k.startswith("po_frontier") and get[k]), "po_frontier")
        else:
            rid = f"po_frontier_{_num(lim['confidence'])}"
            rid = rid if rid in get else "po_frontier"
        fr = get.get(rid)
        if not fr:
            out["detail"] = "no po frontier on the book: collect with --history (and --riskless-rate)"
            return out
        if key[0] == "volatility":
            return verdict(fr["current"]["volatility"], rid)
        tail = fr.get("tail_risk")
        if not tail or dec(tail["confidence"]) != dec(lim["confidence"]):
            out["detail"] = "no CVaR at this confidence: collect with --po-scenarios"
            return out
        return verdict(tail["current"]["cvar"], rid)
    if key == ("volatility", "ex_ante", "risky"):
        vol = get.get("risky_vol")
        if not vol:
            out["detail"] = "no risky vol on the book: collect with --history"
            return out
        return verdict(vol["volatility"]["annualized"], "risky_vol")
    if key in (("var", "ex_ante", "risky"), ("cvar", "ex_ante", "risky")):
        rid = f"risky_var_{HORIZON_FREQUENCY[lim['horizon']]}_{lim['periods']}"
        var = get.get(rid)
        if not var:
            out["detail"] = "no risky var on the book in this window: collect with --history"
            return out
        m = next((m for m in var["measures"] if dec(m["confidence"]) == dec(lim["confidence"])), None)
        if m is None:
            out["detail"] = "risky gave no figure at this confidence"
            return out
        field = lim["measure"] + ("_amount" if "amount" in lim else "")
        return verdict(m[field], rid)
    if key == ("tracking_error", "ex_ante", "po"):
        out["detail"] = "measured by portfolio-optimization, whose constraints file names the benchmark"
        return out
    risk = get.get("pert_risk")
    if not risk:
        out["detail"] = "no pert risk answer"
        return out
    row = next((r for r in reversed(risk.get("rows", [])) if r.get("as_of") == as_of), None)
    if key == ("max_drawdown", "ex_post", "pert"):
        if lim.get("frequency") and risk.get("drawdown_periodicity") not in (None, lim["frequency"]):
            out["detail"] = f"pert measured drawdown {risk['drawdown_periodicity']}"
            return out
        si = risk.get("since_inception") or {}
        dd = si.get("portfolio") or {}
        if dd.get("depth") is None:
            out["detail"] = (si.get("portfolio_refusal") or {}).get(
                "message", "pert gave no since-inception drawdown"
            )
            return out
        if "amount" in lim:
            total = (get.get("drift") or {}).get("total_market_value")
            if total is None:
                out["detail"] = "no market value from pt allocation drift"
                return out
            depth = abs(dec(dd["depth"]))
            with localcontext() as ctx:
                ctx.prec = 34
                lost = depth * dec(total) / (1 - depth) if depth < 1 else dec(total)  # D14
            verdict(q(lost, 2), "pert_risk and drift")
        else:
            verdict(dd["depth"], "pert_risk, since inception", magnitude=True)
        if dd.get("peak"):
            recovered = f", recovered {dd['recovery']}" if dd.get("recovery") else ", not yet recovered"
            out["detail"] = f"peak {dd['peak']}, trough {dd['trough']}{recovered}"
        return out
    if row is None:
        out["detail"] = f"pert risk has no row ending {as_of}"
        return out
    if key == ("volatility", "ex_post", "pert"):
        p = row.get("portfolio") or {}
        if p.get("deviation") is None:
            out["detail"] = (p.get("deviation_refusal") or {}).get("message", "")
            return out
        return verdict(p["deviation"], "pert_risk, 36 months")
    rel = row.get("relative") or {}
    if rel.get("tracking_error") is None:
        out["detail"] = (rel.get("tracking_error_refusal") or {}).get("message", "")
        return out
    return verdict(rel["tracking_error"], "pert_risk, 36 months")


def _rate_or_money(value: Any, amount: bool = False) -> str:
    if value in (None, ""):
        return "—"
    return money(value) if amount else pct(value)


def _shown_argv(argv: list[str]) -> str:
    return " ".join([Path(argv[0]).name, *argv[1:]])


def check_markdown(r: dict[str, Any]) -> str:
    t = r["tables"]
    ips = r["ips"]
    L = [
        f"# The book against its IPS, {r['as_of']}",
        "",
        f"IPS {ips['version']} ({ips['status']}), effective {ips['effective_from']}, `{ips['file']}` "
        f"SHA-256 `{ips['sha256']}`. Book `{Path(r['port']['path']).name}`, SHA-256 "
        f"`{r['port']['sha256_before']}`, unchanged by the check. portable "
        + ", ".join(f"{k} {v}" for k, v in sorted(r["versions"].items()))
        + f". Skill investment-policy {r['generator']['version']}.",
        "",
        f"Items needing the owner's attention: {r['attention']}.",
        "",
    ]
    for x in r["attention_items"]:
        act = f" The IPS's action: {x['action']}." if x["action"] else ""
        L.append(f"- {x['table']}, {x['item']}: {x['result']}.{act}")
    if r["attention_items"]:
        L.append("")

    def table(tid: str, caption: str, headers: list[str], body: list[list[Any]]) -> None:
        nonlocal L
        L += [f"**{tid}. {caption}**", "", "| " + " | ".join(headers) + " |"]
        L += ["|" + "|".join("---" for _ in headers) + "|"]
        L += ["| " + " | ".join(_md_cell(c) for c in row) + " |" for row in body]
        L += [""]

    table("K-1", "The IPS and the date", ["Item", "IPS", "Book", "Result"],
          [[x["item"], x["ips"], x["book"], x["result"]] for x in t["k1"]])  # fmt: skip
    table("K-2", "Accounts and their tax status", ["Account", "IPS", ".port", "Result"],
          [[x["account"], x["ips"], x["book"], x["result"]] for x in t["k2"]])  # fmt: skip
    table(
        "K-3",
        "The .port's allocation policy against the SAA"
        + (f" (the policy in force from {pef})" if (pef := r.get("policy_effective_from")) else ""),
        ["Class", "SAA", "Range", "Corridor ±", "Stored target", "Stored band ±", "Result"],
        [[x["class"], _rate_or_money(x["saa"]), x["range"], _rate_or_money(x["corridor"]),
          _rate_or_money(x["stored"]), _rate_or_money(x["band"]), x["result"]] for x in t["k3"]],
    )  # fmt: skip
    table(
        "K-4",
        "The book's allocation against the tactical ranges and corridors",
        ["Class", "SAA", "Range", "Corridor ±", "Weight", "pt's band", "Result"],
        [[x["class"], _rate_or_money(x["saa"]), x["range"], _rate_or_money(x["corridor"]),
          _rate_or_money(x["weight"]), x["status"], x["result"]] for x in t["k4"]],
    )  # fmt: skip
    if r["unclassified"]:
        L += [f"Unclassified holdings, outside every class: {', '.join(map(str, r['unclassified']))}.", ""]
    table("K-5", "The benchmark and the risk-free series", ["Item", "IPS", ".port", "Result"],
          [[x["item"], x["ips"], x["book"], x["result"]] for x in t["k5"]])  # fmt: skip
    table(
        "K-6",
        "The guidelines on the holdings",
        ["Item", "IPS", "Book", "Result"],
        [[x["item"], _rate_or_money(x["ips"]) if x["ips"] not in ("not held", "held") else x["ips"],
          _rate_or_money(x["book"]), x["result"]] for x in t["k6"]],
    )  # fmt: skip
    L += [
        "A security's weight is the sum of its weights in the accounts that hold it (D4). "
        "The cap on a single "
        "security does not apply to an approved vehicle, a diversified fund the IPS names for a class (M.6).",
        "",
    ]
    table(
        "K-7",
        "The risk limits, on the book as it stands",
        ["Limit", "Measured as", "IPS", "Book", "From", "Result", "Note"],
        [[x["name"], x["measure"], _rate_or_money(x["ips"], x["amount"]),
          _rate_or_money(x["book"], x["amount"]),
          x["source"], x["result"], x["detail"]] for x in t["k7"]],
    )  # fmt: skip
    L += [
        "Ex-ante figures are portable's estimates from the securities' own history, labelled theoretical: "
        "never a forecast that will be met. Ex-post figures are pert's, from the portfolio's own record.",
        "",
    ]
    if r["data"]:
        table("K-8", "What portable did not answer", ["Area", "Item", "Result", "Detail"],
              [[x["area"], x["item"], x["result"], x["detail"]] for x in r["data"]])  # fmt: skip
    L += [
        "**K-9. Commands**",
        "",
        *[f"- `{c['id']}` (exit {c['exit_code']}): `{_shown_argv(c['argv'])}`" for c in r["commands"]],
        "",
        f"> {CHECK_DISCLAIMER}",
        "",
    ]
    return "\n".join(L)


def cmd_check(args: argparse.Namespace) -> int:
    doc, sha = _load_valid(args.ips)
    manifest = json.loads((args.inp / "manifest.json").read_text(encoding="utf-8"))
    if manifest["ips"]["sha256"] != sha:
        raise IpsError(
            f"{args.inp} was collected for an IPS with SHA-256 {manifest['ips']['sha256']}, "
            f"not this one ({sha})"
        )
    report = conformance(doc, args.inp)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (args.out / "check.md").write_text(check_markdown(report), encoding="utf-8")
    print(json.dumps({"written": ["check.json", "check.md"], "attention": report["attention"]}))
    return 0


def _date(text: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not YYYY-MM-DD") from exc


def _amount(text: str) -> Decimal:
    try:
        return dec(text.replace(",", ""))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not an amount") from exc


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ips_tool.py", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("validate", help="check the file and write ips.json")
    s.add_argument("ips", type=Path)
    s.add_argument("--json-out", type=Path)
    s.set_defaults(func=cmd_validate)
    s = sub.add_parser("required-return", help="compute the required return (D1)")
    s.add_argument("ips", type=Path)
    s.set_defaults(func=cmd_required_return)
    s = sub.add_parser("expected", help="write po's expected returns: fafnir's, less the plan's costs (D7)")
    s.add_argument("ips", type=Path)
    s.add_argument("--cma", type=Path, required=True, help="the CSV of `duk forecast cma --horizon 10y`")
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(func=cmd_expected)
    s = sub.add_parser("blocks", help="check the firm's building blocks and print them")
    s.add_argument("blocks", type=Path)
    s.set_defaults(func=cmd_blocks)
    s = sub.add_parser("assumptions", help="fill the classes fafnir gives no expected return (D8)")
    s.add_argument("--blocks", type=Path, required=True)
    s.add_argument("--cma", type=Path, required=True, help="the CSV of `duk forecast cma`")
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(func=cmd_assumptions)
    s = sub.add_parser("optimize", help="write the optimizer's inputs for each mix, and the script (D10)")
    s.add_argument("--blocks", type=Path, required=True)
    s.add_argument(
        "--cma", type=Path, nargs="+", required=True, help="the CSV of `duk forecast cma`, one or more"
    )
    s.add_argument(
        "--correlation", type=Path, help="the JSON of `duk forecast covariance --correlation`, same run"
    )
    s.add_argument("--stocks", type=_fraction, nargs="+", required=True, help="total stocks in each mix")
    s.add_argument("--cash", type=_fraction, required=True)
    s.add_argument("--as-of", type=_date, required=True, help="the month-end the mixes are for")
    s.add_argument("--start", type=_date, required=True, help="the first month-end every fund has a price")
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(func=cmd_optimize)
    s = sub.add_parser("mixes", help="write candidate mixes and the script that measures them (D9)")
    s.add_argument("--optimized", type=Path, help="the folder `optimize` wrote, once optimize.sh has run")
    s.add_argument("--blocks", type=Path, required=True)
    s.add_argument("--stocks", type=_fraction, nargs="+", required=True, help="total stocks in each mix")
    s.add_argument("--cash", type=_fraction, required=True)
    s.add_argument(
        "--hold", type=_holding, action="append", default=[], help="a class for a purpose, =weight"
    )
    s.add_argument("--as-of", type=_date, required=True, help="the month-end the mixes are measured on")
    s.add_argument("--start", type=_date, required=True, help="a session at least --months before it, for po")
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(func=cmd_mixes)
    s = sub.add_parser("compare", help="print the candidate mixes side by side, before one is chosen")
    s.add_argument("ips", type=Path)
    s.set_defaults(func=cmd_compare)
    s = sub.add_parser("render", help="write the Markdown, HTML and PDF documents")
    s.add_argument("ips", type=Path)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--stem", default="ips")
    s.add_argument("--previous", type=Path, help="the version this one supersedes, for Appendix B")
    s.add_argument("--plain", action="store_true", help="also write the page in plain words, to sign")
    s.add_argument("--pdf", action="store_true", help="also print each document as a PDF")
    s.set_defaults(func=cmd_render)
    s = sub.add_parser("derive", help="write po constraints, optimization limits and apply.sh")
    s.add_argument("ips", type=Path)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--through", type=_date, required=True, help="the last date the policy .bmk is priced to")
    s.add_argument("--existing-classes", help="pt classes that already exist, comma-separated")
    s.add_argument(
        "--security-type",
        choices=["equity", "etf", "mutual_fund", "adr", "reit"],
        help="add the proxies to the .bmk by hand, as this type, where the source has no security master",
    )
    s.set_defaults(func=cmd_derive)
    s = sub.add_parser("diff", help="compare two versions")
    s.add_argument("old", type=Path)
    s.add_argument("new", type=Path)
    s.set_defaults(func=cmd_diff)
    s = sub.add_parser("collect", help="run portable's read-only commands on the .port, for check")
    s.add_argument("ips", type=Path)
    s.add_argument("--port", type=Path, required=True)
    s.add_argument("--as-of", type=_date, required=True)
    s.add_argument("--out", type=Path, required=True, help="a new folder for the answers")
    s.add_argument("--history", type=Path, help="a .bmk holding the book's securities, for po and risky")
    s.add_argument(
        "--riskless-rate", help="the annual rate cash earns, the owner's; needed when cash is held"
    )
    s.add_argument("--po-scenarios", action="store_true", help="historical scenarios, for a po CVaR limit")
    s.add_argument("--pt", default="pt")
    s.add_argument("--pert", default="pert")
    s.add_argument("--po", default="po")
    s.add_argument("--risky", default="risky")
    s.add_argument("--timeout", type=int, default=900)
    s.set_defaults(func=cmd_collect)
    s = sub.add_parser("check", help="set the collected book against the IPS (Task 3)")
    s.add_argument("ips", type=Path)
    s.add_argument("--in", dest="inp", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(func=cmd_check)
    s = sub.add_parser("questionnaire", help="write the risk questionnaire for a client to fill in")
    s.add_argument("--investments", type=_amount, required=True, help="the client's investments, in dollars")
    s.add_argument("--version", default=QUESTIONNAIRE)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--pdf", action="store_true", help="also print it as a PDF")
    s.set_defaults(func=cmd_questionnaire)
    s = sub.add_parser("score", help="score a client's answers and list what to discuss")
    s.add_argument("--answers", required=True, help='in order, such as "7 C C A C C C C B B C B"')
    s.add_argument("--version", default=QUESTIONNAIRE)
    s.set_defaults(func=cmd_score)
    s = sub.add_parser("schema", help="print the JSON Schema")
    s.set_defaults(func=cmd_schema)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except IpsError as exc:
        print(f"ips_tool.py: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
