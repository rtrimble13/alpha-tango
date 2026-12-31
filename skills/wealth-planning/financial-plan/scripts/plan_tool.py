#!/usr/bin/env python3
"""The financial-plan skill's calculator, checker and renderer. Standard library, Python 3.11 or later.

  validate   check a plan file against the rules V1 to V15
  fall       the worst fall of a mix in price history, for the poor start
  capacity   the largest loss today that still leaves the client's core goals paid for
  project    project every goal level and scenario, and give each goal its result
  reconcile  set the projection beside `beans economic npv --json`
  handover   write the goals and flows the investment-policy skill reads
  render     write the plan, the goals list and the action list as Markdown

One file, plan.toml (schema plan/1.1; 1.0 still reads), is the source. Amounts are in today's dollars and
rates exclude inflation. The arithmetic is Decimal and is described in references/03-method.md. No network
access.
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import io
import json
import re
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation, localcontext
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    sys.exit("plan_tool.py needs Python 3.11 or later (tomllib)")

SCHEMA = "plan/1.1"
# 1.1 says what the balance sheet leaves out (V15), and what a client changed in a recommendation (V11).
# A 1.0 file still reads, and is checked as before.
SCHEMAS = ("plan/1.0", SCHEMA)
OUTPUT_SCHEMA = "plan-results/1.0"
CAPACITY_SCHEMA = "plan-capacity/1.2"
MOST_EXTRA_YEARS = 2  # the most extra years of work the firm counts on (IPS SOP, P6)
SEARCH_YEARS = 15  # how long after the planned stop `capacity --fall` looks for a year that works
EXIT_OK, EXIT_USAGE, EXIT_VALIDATION = 0, 2, 4
D0, D1 = Decimal(0), Decimal(1)
CENT = Decimal("0.01")
LEAST_FALL = Decimal("0.30")
HISTORY_FROM = "2007-10"  # the history must hold the 2007 to 2009 fall

DISCLAIMER = (
    "This plan is an estimate built on the assumptions stated in it. It is not a guarantee, and it is not "
    "tax, legal or insurance advice. Amounts are in today's dollars. Results change when the assumptions do."
)
SUBJECTS = (
    "cash_flow_and_debt",
    "protection",
    "tax",
    "retirement",
    "education",
    "workplace_benefits",
    "estate",
    "special_situations",
)
PROBABILITY = re.compile(
    r"probability of (success|failure)|(chance|likelihood|odds) of (success|failure|running out)|"
    r"success rate|\d+\s*(%|percent)\s*(chance|likely|probability|confiden)",
    re.IGNORECASE,
)


class PlanError(Exception):
    """A plan the tool refuses, with the reason."""


# ── the schema ──────────────────────────────────────────────────────────────────────────────


def req(kind: str, **kw: Any) -> dict[str, Any]:
    return {"kind": kind, "required": True, **kw}


def opt(kind: str, **kw: Any) -> dict[str, Any]:
    return {"kind": kind, "required": False, **kw}


SPEC: dict[str, Any] = {
    "schema": req("enum", values=list(SCHEMAS)),
    "document": req(
        "table",
        of={
            "household": req("str"),
            "version": req("str"),
            "status": req("enum", values=["draft", "final"]),
            "as_of": req("date"),
            "horizon_years": req("int"),
            "prepared_on": req("date"),
            "prepared_by": req("str"),
            "sop_version": req("str"),
            "ebs_file": req("str"),
            "ebs_confirmed_on": opt("date"),
            "reviewed_by": opt("str"),
            "reviewed_on": opt("date"),
            "summary": opt("str"),
            "nothing_left_out": opt("str"),
        },
    ),
    "rates": req(
        "table",
        of={
            "discount": req("dec"),
            "discount_source": req("str"),
            "discount_on": req("date"),
            "inflation": req("dec"),
            "inflation_source": req("str"),
            "advisory_fee": req("dec"),
            "fund_costs": req("dec"),
            "tax_drag": opt("dec"),
            "planning": opt(
                "table",
                of={
                    "model": req("str"),
                    "run_id": req("str"),
                    "origin": req("date"),
                    "horizon": req("enum", values=["10y"]),
                    "mix": req("str"),
                    "inflation_assumption": req("dec"),
                    "classes": req(
                        "array",
                        of={
                            "class": req("str"),
                            "weight": req("dec"),
                            "exp_return_geo": req("dec"),
                            "volatility": opt("dec"),
                        },
                    ),
                },
            ),
        },
    ),
    "dates": opt("dates"),
    "balances": req(
        "array",
        of={
            "name": req("str"),
            "amount": req("dec"),
            "kind": req("enum", values=["usable", "restricted", "kept"]),
            "from": opt("date"),
        },
    ),
    "debts": opt(
        "array",
        of={"name": req("str"), "balance": req("dec"), "nominal_rate": req("dec"), "months": req("int")},
    ),
    "pay": opt(
        "array",
        of={
            "person": req("str"),
            "monthly": req("dec"),
            "growth": req("dec"),
            "start": opt("when"),
            "end": req("when"),
        },
    ),
    "benefits": opt(
        "array",
        of={
            "name": req("str"),
            "monthly": req("dec"),
            "growth": req("dec"),
            "start": req("when"),
            "end": opt("when"),
            "social_security": req("bool"),
        },
    ),
    "saving": opt(
        "array",
        of={
            "into": req("str"),
            "monthly": req("dec"),
            "start": opt("when"),
            "end": req("when"),
            "person": opt("str"),
        },
    ),
    "spending": req(
        "array",
        of={
            "name": req("str"),
            "priority": req("enum", values=["need", "want"]),
            "monthly": req("dec"),
            "growth": req("dec"),
            "start": opt("when"),
            "end": opt("when"),
            "in_ebs": opt("bool"),
        },
    ),
    "left_out": opt("array", of={"name": req("str"), "amount": opt("dec"), "why": req("str")}),
    "goals": opt(
        "array",
        of={
            "name": req("str"),
            "words": req("str"),
            "priority": req("enum", values=["need", "want", "wish"]),
            "in_ebs": req("bool"),
            "order": opt("int"),
            "amount": opt("dec"),
            "date": opt("date"),
            "monthly": opt("dec"),
            "start": opt("when"),
            "end": opt("when"),
            "moves": opt("dates"),
        },
    ),
    "scenarios": req(
        "table",
        of={
            "income_cut": opt("dec"),
            "spending_rise": opt("dec"),
            "benefit_cut": opt("dec"),
            "benefit_source": opt("str"),
            "earlier_years": opt("int"),
            "longer_years": opt("int"),
            "poor_start_fall": opt("dec"),
            "poor_start_basis": opt("str"),
            "not_applicable": opt("strings"),
        },
    ),
    "loss": opt(
        "array",
        of={
            "person": req("str"),
            "spending_share": req("dec"),
            "survivor_benefits": req("dec"),
            "life_cover": opt("dec"),
            "disability_cover": opt("dec"),
            "disability_spending_share": opt("dec"),
            "health_cover": opt("dec"),
            "health_cover_end": opt("when"),
        },
    ),
    "reserve": req(
        "table", of={"months": req("enum", values=[3, 6, 12]), "why": req("str"), "held": req("dec")}
    ),
    "subjects": opt(
        "array",
        of={
            "name": req("enum", values=list(SUBJECTS)),
            "status": req("enum", values=["no_issue", "issue", "out_of_scope"]),
            "note": req("str"),
        },
    ),
    "recommendations": opt(
        "array",
        of={
            "what": req("str"),
            "why": req("str"),
            "cost": req("str"),
            "drawback": req("str"),
            "alternatives": req("strlist"),
            "who": req("str"),
            "by": req("date"),
            "protects_need": opt("bool"),
            "benefits_firm": req("bool"),
            "conflict": opt("str"),
            "refer_to": opt("str"),
            "decision": req("enum", values=["proposed", "accepted", "changed", "declined"]),
            "decided_on": opt("date"),
            "as_decided": opt("str"),
        },
    ),
}


def dec(value: Any) -> Decimal:
    return Decimal(str(value))


def _kind_problem(kind: str, value: Any, spec: dict[str, Any]) -> str | None:
    is_date = isinstance(value, date)
    if kind == "str":
        return None if isinstance(value, str) and value.strip() else "must be text, not empty"
    if kind == "bool":
        return None if isinstance(value, bool) else "must be true or false"
    if kind == "int":
        ok = isinstance(value, int) and not isinstance(value, bool) and value >= 0
        return None if ok else "must be a whole number, zero or more"
    if kind == "date":
        return None if is_date else "must be a date, such as 2026-11-30"
    if kind == "when":
        return None if is_date or isinstance(value, str) else "must be a date, or a name in [dates]"
    if kind == "enum":
        return None if value in spec["values"] else f"must be one of {', '.join(map(str, spec['values']))}"
    if kind == "dec":
        if not isinstance(value, str):
            return 'must be a number in quotes, such as "0.025"'
        try:
            return None if Decimal(value).is_finite() else "must be a finite number"
        except InvalidOperation:
            return "is not a number"
    if kind == "strlist":
        ok = isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)
        return None if ok else "must be a list of text"
    if kind in ("dates", "strings"):
        want: type = date if kind == "dates" else str
        ok = isinstance(value, dict) and all(isinstance(v, want) for v in value.values())
        return None if ok else f"must be a table of {'dates' if kind == 'dates' else 'text'}"
    raise AssertionError(kind)


def check_table(spec: dict[str, Any], doc: dict[str, Any], path: str, problems: list[str]) -> None:
    for key in doc:
        if key not in spec:
            problems.append(f"V1 {path}{key}: not a key of {SCHEMA}")
    for key, s in spec.items():
        where = f"{path}{key}"
        if key not in doc:
            if s["required"]:
                problems.append(f"V1 {where}: required")
            continue
        value = doc[key]
        if s["kind"] == "table":
            if isinstance(value, dict):
                check_table(s["of"], value, where + ".", problems)
            else:
                problems.append(f"V1 {where}: must be a table")
        elif s["kind"] == "array":
            if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
                problems.append(f"V1 {where}: must be a list of tables")
                continue
            for i, item in enumerate(value):
                check_table(s["of"], item, f"{where}[{i}].", problems)
        elif problem := _kind_problem(s["kind"], value, s):
            problems.append(f"V1 {where}: {problem}")


# ── dates and months ────────────────────────────────────────────────────────────────────────


def in_use_until(origin: date) -> date:
    """The last day a set of assumptions may be used: the end of the fourth month after its own."""
    year, month = divmod(origin.year * 12 + origin.month + CMA_MONTHS, 12)
    return date(year, month + 1, 1) - timedelta(days=1)


def months_between(a: date, b: date) -> int:
    """Whole months from a to b, zero when b is not after a: the convention of `beans economic`."""
    if b <= a:
        return 0
    n = (b.year - a.year) * 12 + b.month - a.month
    return max(0, n - (1 if b.day < a.day else 0))


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    m += 1
    for day in range(d.day, 27, -1):
        try:
            return date(y, m, day)
        except ValueError:
            continue
    return date(y, m, d.day)


def month_label(as_of: date, k: int) -> str:
    """The calendar month in which the k-th monthly payment after the as-of date falls."""
    d = add_months(as_of, k)
    return f"{d.year}-{d.month:02d}"


def periodic(rate: Decimal) -> Decimal:
    return (D1 + rate) ** (D1 / 12) - D1


# ── the household's flows ───────────────────────────────────────────────────────────────────


class Case:
    """One goal level under one scenario: the amounts by month, before any investment return."""

    def __init__(self, doc: dict[str, Any], level: dict[str, Any], **change: Any) -> None:
        self.doc, self.level, self.change = doc, level, change
        d = doc["document"]
        self.as_of: date = d["as_of"]
        self.years = d["horizon_years"] + change.get("longer_years", 0)
        self.months = self.years * 12
        self.end_date = add_months(self.as_of, self.months)
        self.dates: dict[str, date] = dict(doc.get("dates", {}))
        for goal in level["goals"]:
            self.dates.update(goal.get("moves", {}))
        if earlier := change.get("earlier_years"):
            first = add_months(self.as_of, 1).replace(day=1)
            stop = self.dates["stop"]
            self.dates["stop"] = max(first, add_months(stop, -12 * earlier))
        self._build()

    def when(self, value: Any, default: date) -> date:
        if value is None:
            return default
        return self.dates[value] if isinstance(value, str) else value

    def _row(self, monthly: Decimal, growth: Decimal, start: Any, end: Any) -> list[tuple[int, Decimal]]:
        """(month, amount) for a monthly row, on the timing `beans economic` uses for a schedule."""
        s0 = self.when(start, self.as_of)
        s = max(s0, self.as_of)
        n = months_between(s, min(self.when(end, self.end_date), self.end_date))
        g = periodic(growth)
        base = monthly * (D1 + g) ** months_between(s0, s)
        first = months_between(self.as_of, s)
        return [(first + i + 1, base * (D1 + g) ** i) for i in range(n) if first + i + 1 <= self.months]

    def _add(self, line: list[Decimal], rows: list[tuple[int, Decimal]], factor: Decimal = D1) -> None:
        for k, amount in rows:
            line[k] += amount * factor

    def _build(self) -> None:
        doc, ch, n = self.doc, self.change, self.months + 1
        self.money_in = [D0] * n
        self.out = [D0] * n
        self.debt = [D0] * n
        lost = ch.get("lost_person")
        cut = D1 - ch.get("income_cut", D0)
        for r in doc.get("pay", []):
            if r["person"] == lost:
                continue
            row = self._row(dec(r["monthly"]), dec(r["growth"]), r.get("start"), r["end"])
            self._add(self.money_in, row, cut)
        survivors = ch.get("survivor_benefits")
        bcut = D1 - ch.get("benefit_cut", D0)
        for r in doc.get("benefits", []):
            if r["social_security"] and survivors is not None:
                continue
            row = self._row(dec(r["monthly"]), dec(r["growth"]), r["start"], r.get("end"))
            self._add(self.money_in, row, bcut if r["social_security"] else D1)
        if survivors is not None:
            starts = [
                self.when(r["start"], self.as_of) for r in doc.get("benefits", []) if r["social_security"]
            ]
            if starts:
                self._add(self.money_in, self._row(survivors, D0, min(starts), None))
        scale = (D1 + ch.get("spending_rise", D0)) * ch.get("spending_share", D1)
        for r in doc["spending"]:
            if r["priority"] == "want" and not self.level["wants"]:
                continue
            row = self._row(dec(r["monthly"]), dec(r["growth"]), r.get("start"), r.get("end"))
            self._add(self.out, row, scale)
        for g in self.level["goals"]:
            if "monthly" in g:
                self._add(self.out, self._row(dec(g["monthly"]), D0, g["start"], g.get("end")))
            elif "amount" in g:
                k = months_between(self.as_of, g["date"])
                if k <= self.months:
                    self.out[max(k, 1)] += dec(g["amount"])
        infl = periodic(dec(doc["rates"]["inflation"]))
        for r in doc.get("debts", []):
            payment = debt_payment(r)
            for k in range(1, min(r["months"], self.months) + 1):
                self.debt[k] += payment / (D1 + infl) ** k  # a fixed payment, in today's dollars
        if health := ch.get("health_cover"):
            self._add(self.out, self._row(health[0], D0, None, health[1]))
        self.net = [i - o - b for i, o, b in zip(self.money_in, self.out, self.debt, strict=True)]
        self.start_usable = sum((dec(b["amount"]) for b in doc["balances"] if b["kind"] == "usable"), D0)
        locked = [
            (months_between(self.as_of, b["from"]) + 1, dec(b["amount"]), b["name"])
            for b in doc["balances"]
            if b["kind"] == "restricted"
        ]
        locked.sort()
        self.buckets = [(k, a) for k, a, _ in locked]
        self.saving = [[D0] * n for _ in locked]  # one line for each restricted account, in that order
        for r in doc.get("saving", []):
            if r.get("person") is None or r["person"] != lost:
                line = self.saving[[name for _, _, name in locked].index(r["into"])]
                self._add(line, self._row(dec(r["monthly"]), D0, r.get("start"), r["end"]))
        self.start_usable += ch.get("extra_cash", D0)
        self.opens = max((k for k, _ in self.buckets), default=1)

    # the projection, M.3
    def project(self, rate: Decimal, fall: Decimal | None = None) -> dict[str, Any]:
        """Month by month: usable money first, then restricted money once it opens."""
        growth = D1 + periodic(rate)
        usable = self.start_usable
        held = [[k, a] for k, a in self.buckets]
        fall_month = self.fall_month() if fall is not None else None
        low, low_month, short, rows = None, 0, None, []
        for k in range(1, self.months + 1):
            if k == fall_month:
                usable *= D1 - fall  # type: ignore[operator]
                held = [[o, a * (D1 - fall)] for o, a in held]  # type: ignore[operator]
            usable *= growth
            for h in held:
                h[1] *= growth
            net = self.net[k]
            for h, line in zip(held, self.saving, strict=True):
                put = min(line[k], max(net, D0))
                h[1] += put
                net -= put
            usable += net
            if usable < 0:
                for h in held:
                    if h[0] <= k and usable < 0 and h[1] > 0:
                        take = min(h[1], -usable)
                        h[1] -= take
                        usable += take
            available = usable + sum((h[1] for h in held if h[0] <= k), D0)
            if low is None or available < low:
                low, low_month = available, k
            if available < -CENT and short is None:
                short = k
            if k % 12 == 0:
                rows.append((k, usable, sum((h[1] for h in held), D0)))
        end = usable + sum((h[1] for h in held), D0)
        return {
            "paid": short is None and end >= -CENT,
            "end": end,
            "end_today": end / (D1 + rate) ** self.years,
            "low": low if low is not None else D0,
            "low_month": self.label(low_month),
            "short": self.label(short) if short else None,
            "years": rows,
        }

    def label(self, k: int) -> str:
        """The month of the k-th payment, or of a dated goal that is counted with it (such as one on the
        first of the next month)."""
        shown = month_label(self.as_of, k)
        dated = [g["date"] for g in self.level["goals"] if "amount" in g]
        months = [f"{d.year}-{d.month:02d}" for d in dated if months_between(self.as_of, d) == k]
        return max([shown, *months])

    def fall_month(self) -> int:
        """The first month without pay: when work stops, or now if it has stopped."""
        last = max((k for k in range(1, self.months + 1) if self.pay_month(k)), default=0)
        return min(last + 1, self.months)

    def pay_month(self, k: int) -> bool:
        if not hasattr(self, "_pay"):
            line = [D0] * (self.months + 1)
            for r in self.doc.get("pay", []):
                self._add(line, self._row(dec(r["monthly"]), dec(r["growth"]), r.get("start"), r["end"]))
            self._pay = line
        return self._pay[k] > 0

    # the required return, M.4
    def required_return(self) -> dict[str, Any]:
        """The one rate at which starting money and every flow net to zero, ignoring what is locked."""
        start = self.start_usable + sum((a for _, a in self.buckets), D0)

        def surplus(r: Decimal) -> Decimal:
            v = D1 / (D1 + periodic(r))
            total = D0
            for k in range(self.months, 0, -1):
                total = (total + self.net[k]) * v
            return start + total

        lo, hi = Decimal("-0.10"), Decimal("0.25")
        grid = [lo + (hi - lo) * i / 70 for i in range(71)]
        signs = [surplus(r) > 0 for r in grid]
        flips = [i for i in range(70) if signs[i] != signs[i + 1]]
        if not flips:
            return {"rate": None, "note": "below -10%" if signs[0] else "above 25%"}
        if len(flips) > 1:
            return {"rate": None, "note": "more than one rate fits; read the projection"}
        a, b = grid[flips[0]], grid[flips[0] + 1]
        low_sign = signs[flips[0]]
        for _ in range(24):
            m = (a + b) / 2
            if (surplus(m) > 0) == low_sign:
                a = m
            else:
                b = m
        return {"rate": (a + b) / 2, "note": None}


def debt_payment(r: dict[str, Any]) -> Decimal:
    i = dec(r["nominal_rate"]) / 12
    bal, n = dec(r["balance"]), r["months"]
    return bal / n if i == 0 else bal * i / (D1 - (D1 + i) ** -n)


# ── levels, scenarios and results ───────────────────────────────────────────────────────────


def priced(goal: dict[str, Any]) -> bool:
    return any(k in goal for k in ("amount", "monthly", "moves"))


def levels(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """The needs; the needs and the wants in the EBS; then each other goal in the client's order."""
    goals = [g for g in doc.get("goals", []) if priced(g)]
    needs = [g for g in goals if g["priority"] == "need"]
    base = [g for g in goals if g["priority"] == "want" and g["in_ebs"]]
    rest = sorted((g for g in goals if g not in needs and g not in base), key=lambda g: g["order"])
    out = [{"name": "Needs", "goals": needs, "wants": False, "adds": needs}]
    out.append({"name": "Needs and wants in the EBS", "goals": needs + base, "wants": True, "adds": base})
    for g in rest:
        out.append({"name": f"And: {g['name']}", "goals": out[-1]["goals"] + [g], "wants": True, "adds": [g]})
    return out


def counted_beside(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """The costs this plan counts and the balance sheet does not, whatever the client may choose."""
    return [r for r in doc["spending"] if not r.get("in_ebs", True)] + [
        g for g in doc.get("goals", []) if priced(g) and g["priority"] == "need" and not g["in_ebs"]
    ]


def left_out(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """The known costs that no figure of this plan counts, for every answer that another file cites."""
    return [
        {"name": r["name"], "amount": dec(r["amount"]) if "amount" in r else None, "why": r["why"]}
        for r in doc.get("left_out", [])
    ]


def as_in_ebs(doc: dict[str, Any]) -> dict[str, Any]:
    """The plan without the costs that the balance sheet leaves out, to compare the two (M.5)."""
    beside = counted_beside(doc)
    out = dict(doc)
    out["spending"] = [r for r in doc["spending"] if r not in beside]
    out["goals"] = [g for g in doc.get("goals", []) if g not in beside]
    return out


def cautious_return(doc: dict[str, Any]) -> Decimal:
    """The discount rate less the advisory fee and fund costs: what a locked-in yield leaves (M.1)."""
    r = doc["rates"]
    return dec(r["discount"]) - dec(r["advisory_fee"]) - dec(r["fund_costs"])


def plan_inflation(doc: dict[str, Any]) -> Decimal:
    """The inflation in the planning return, so that required and expected returns share it (M.7)."""
    r = doc["rates"]
    return dec(r["planning"]["inflation_assumption"] if "planning" in r else r["inflation"])


def planning_return(doc: dict[str, Any]) -> Decimal | None:
    """fafnir's class returns at the mix's weights, after fees, fund costs, tax and inflation (M.2)."""
    r = doc["rates"]
    if "planning" not in r:
        return None
    nominal = sum((dec(c["weight"]) * dec(c["exp_return_geo"]) for c in r["planning"]["classes"]), D0)
    net = nominal - dec(r["advisory_fee"]) - dec(r["fund_costs"]) - dec(r["tax_drag"])
    return (D1 + net) / (D1 + dec(r["planning"]["inflation_assumption"])) - D1


def planning_range(doc: dict[str, Any], planning: Decimal | None) -> list[Decimal] | None:
    """Where the yearly result over ten years falls nine times in ten, by chance alone (M.2). The mix's
    volatility is taken as the weighted sum of the classes', which is never too small."""
    classes = doc["rates"].get("planning", {}).get("classes", [])
    if planning is None or not all("volatility" in c for c in classes):
        return None
    vol = sum((dec(c["weight"]) * dec(c["volatility"]) for c in classes), D0)
    step = Z90 * vol / Decimal(10).sqrt()
    return [(D1 + planning) * (sign * step).exp() - D1 for sign in (-1, 1)]


CMA_MONTHS = 4  # a set of capital market assumptions may be used to the end of the fourth month after its own
Z90 = Decimal("1.645")  # nine results in ten lie within this many standard deviations of the middle
SCENARIOS = {
    "income_cut": "Lower income",
    "earlier_years": "Early stop",
    "spending_rise": "Higher spending",
    "benefit_cut": "Lower benefits",
    "longer_years": "Longer life",
    "poor_start_fall": "Poor start",
}


def run(doc: dict[str, Any]) -> dict[str, Any]:
    """Every level under the base case and each scenario, with each goal's result and the cover needed."""
    with localcontext() as ctx:
        ctx.prec = 28
        ctx.rounding = ROUND_HALF_EVEN
        return _run(doc)


def _run(doc: dict[str, Any]) -> dict[str, Any]:
    cautious, planning = cautious_return(doc), planning_return(doc)
    sc = doc["scenarios"]
    out_levels, not_run = [], []
    for level in levels(doc):
        base = Case(doc, level)
        at_cautious = base.project(cautious)
        at_planning = base.project(planning) if planning is not None else None
        tests: dict[str, dict[str, Any]] = {}
        for key, name in SCENARIOS.items():
            if key not in sc:
                continue
            if key == "poor_start_fall":
                if planning is None:
                    if name not in not_run:
                        not_run.append(name)
                    continue
                tests[name] = base.project(planning, dec(sc[key]))
            else:
                value = sc[key] if key.endswith("_years") else dec(sc[key])
                tests[name] = Case(doc, level, **{key: value}).project(cautious)
        fails = [name for name, t in tests.items() if not t["paid"]]
        paid = at_cautious["paid"] or bool(at_planning and at_planning["paid"])
        untested = at_cautious["paid"] and not fails and bool(not_run)  # no gap found, but a test is missing
        if not paid:
            result, why = "Not funded", _shortfall(at_planning or at_cautious)
        elif at_cautious["paid"] and not fails and not not_run:
            result, why = "Secure", "Paid for in the base case and every scenario"
        elif untested:
            result, why = "Conditional", f"passes every scenario that was run; not run: {', '.join(not_run)}"
        else:
            result = "Conditional"
            reasons = [f"fails: {', '.join(fails)}"] if fails else []
            if not at_cautious["paid"]:
                reasons.insert(0, "needs investments to earn more than the cautious return")
            reasons += [f"not run: {', '.join(not_run)}"] if not_run else []
            why = "; ".join(reasons)
        out_levels.append(
            {
                "name": level["name"],
                "adds": [g["name"] for g in level["adds"]],
                "result": result,
                "why": why,
                "untested": untested,
                "required": base.required_return(),
                "base": at_cautious,
                "base_at_planning": at_planning,
                "scenarios": tests,
            }
        )
    return {
        "cautious": cautious,
        "planning": planning,
        "planning_range": planning_range(doc, planning),
        "levels": out_levels,
        "not_run": not_run,
        "protection": [_protect(doc, loss, cautious) for loss in doc.get("loss", [])],
        "reserve": _reserve(doc),
        "goals": _goal_results(doc, out_levels),
    }


def _shortfall(p: dict[str, Any]) -> str:
    return f"short of usable money from {p['short']}" if p["short"] else "runs short by the end of the plan"


def _goal_results(doc: dict[str, Any], results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for r in doc.get("debts", []):
        lv = results[0]  # every level pays the loans
        rows.append(
            {
                "name": f"Loan payments: {r['name']}",
                "priority": "need",
                "result": lv["result"],
                "why": lv["why"],
            }
        )
        rows[-1]["untested"] = lv["untested"]
    for r in doc["spending"]:
        lv = results[0 if r["priority"] == "need" else 1]
        rows.append({"name": r["name"], "priority": r["priority"], "result": lv["result"], "why": lv["why"]})
        rows[-1]["untested"] = lv["untested"]
    by_goal = {name: lv for lv in results for name in lv["adds"]}
    for g in doc.get("goals", []):
        lv = by_goal.get(g["name"])
        rows.append(
            {
                "name": g["name"],
                "priority": g["priority"],
                "result": lv["result"] if lv else "Not yet priced",
                "why": lv["why"] if lv else "The client has not given an amount or a date",
                "untested": bool(lv and lv["untested"]),
            }
        )
    order = {"need": 0, "want": 1, "wish": 2}
    return sorted(rows, key=lambda r: order[r["priority"]])


def _protect(doc: dict[str, Any], loss: dict[str, Any], rate: Decimal) -> dict[str, Any]:
    """The cash needed on the day an income stops, for the needs and for the wants in the EBS (M.6)."""
    out: dict[str, Any] = {"person": loss["person"]}
    for event in ("death", "disability"):
        change: dict[str, Any] = {"lost_person": loss["person"]}
        if event == "death":
            change["spending_share"] = dec(loss["spending_share"])
            change["survivor_benefits"] = dec(loss["survivor_benefits"])
        elif "disability_spending_share" in loss:
            change["spending_share"] = dec(loss["disability_spending_share"])
        if "health_cover" in loss:  # what replaces the family's cover from this person's work
            change["health_cover"] = (dec(loss["health_cover"]), loss.get("health_cover_end"))
        have = loss.get("life_cover" if event == "death" else "disability_cover")
        for name, level in zip(("needs", "wants"), levels(doc)[:2], strict=True):
            need = _cash_needed(doc, level, rate, change)
            out[f"{event}_{name}"] = {
                "needed": need,
                "existing": dec(have) if have is not None else None,
                "gap": max(need - dec(have), D0) if have is not None else None,
            }
    return out


def _cash_needed(
    doc: dict[str, Any], level: dict[str, Any], rate: Decimal, change: dict[str, Any]
) -> Decimal:
    if Case(doc, level, **change).project(rate)["paid"]:
        return D0
    lo, hi = D0, Decimal(1_000_000)
    while not Case(doc, level, **change, extra_cash=hi).project(rate)["paid"]:
        lo, hi = hi, hi * 2
    while hi - lo > 100:
        mid = (lo + hi) / 2
        if Case(doc, level, **change, extra_cash=mid).project(rate)["paid"]:
            hi = mid
        else:
            lo = mid
    return hi.quantize(Decimal(1))


def _reserve(doc: dict[str, Any]) -> dict[str, Any]:
    case = Case(doc, levels(doc)[1])
    monthly = sum(
        (
            row[0][1]
            for r in doc["spending"]
            if (row := case._row(dec(r["monthly"]), dec(r["growth"]), r.get("start"), r.get("end")))
            and row[0][0] == 1
        ),
        D0,
    ) + sum((debt_payment(r) for r in doc.get("debts", [])), D0)
    r = doc["reserve"]
    return {
        "months": r["months"],
        "monthly": monthly,
        "standard": monthly * r["months"],
        "held": dec(r["held"]),
    }


# ── the rules ───────────────────────────────────────────────────────────────────────────────


def _text(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [t for v in value.values() for t in _text(v)]
    if isinstance(value, list):
        return [t for v in value for t in _text(v)]
    return []


def validate(doc: dict[str, Any]) -> list[str]:
    p: list[str] = []
    check_table(SPEC, doc, "", p)
    if p:
        return p
    d, r = doc["document"], doc["rates"]
    as_of, dates = d["as_of"], doc.get("dates", {})
    final = d["status"] == "final"

    # V2 every named date exists
    for part in ("pay", "benefits", "saving", "spending", "goals", "loss"):
        for row in doc.get(part, []):
            for key in ("start", "end", "health_cover_end"):
                if isinstance(row.get(key), str) and row[key] not in dates:
                    p.append(f"V2 {part}: {row[key]!r} is not a name in [dates]")
            for key in row.get("moves", {}):
                if key not in dates:
                    p.append(f"V2 goals: {key!r} is not a name in [dates]")
    if doc.get("pay") and "stop" not in dates:
        p.append("V2 dates.stop: required when anyone is working: the date work stops")
    if d["horizon_years"] < 1:
        p.append("V2 document.horizon_years: must be at least 1")

    # V3 goals: one form each, a date after the as-of date, and an order where one is needed
    orders: list[int] = []
    names = [g["name"] for g in doc.get("goals", [])]
    for g in doc.get("goals", []):
        forms = [k for k in ("amount", "monthly", "moves") if k in g]
        if len(forms) > 1:
            p.append(f"V3 goal {g['name']!r}: give one of amount, monthly or moves")
        if ("amount" in g) != ("date" in g):
            p.append(f"V3 goal {g['name']!r}: an amount needs a date, and a date an amount")
        if "date" in g and g["date"] <= as_of:
            p.append(f"V3 goal {g['name']!r}: its date is not after the as-of date")
        if "date" in g and g["date"] > add_months(as_of, 12 * d["horizon_years"]):
            p.append(f"V3 goal {g['name']!r}: its date is after the end of the plan")
        if "monthly" in g and "start" not in g:
            p.append(f"V3 goal {g['name']!r}: a monthly amount needs a start")
        if g["in_ebs"] and (g["priority"] == "wish" or "moves" in g):
            p.append(
                f"V3 goal {g['name']!r}: a wish, or a goal that moves a date, is not in the EBS base case"
            )
        if not g["in_ebs"] and g["priority"] != "need" and forms:
            if "order" not in g:
                p.append(f"V3 goal {g['name']!r}: order is required: the client's order of preference")
            else:
                orders.append(g["order"])
    if len(orders) != len(set(orders)):
        p.append("V3 goals: two goals have the same order")
    if len(names) != len(set(names)):
        p.append("V3 goals: two goals have the same name")

    # V4 money that is restricted says when it opens; saving goes to such an account
    restricted = {b["name"] for b in doc["balances"] if b["kind"] == "restricted"}
    for b in doc["balances"]:
        if (b["kind"] == "restricted") != ("from" in b):
            p.append(f"V4 balance {b['name']!r}: `from` is for restricted money, and required for it")
        if dec(b["amount"]) < 0:
            p.append(f"V4 balance {b['name']!r}: must not be negative; a debt goes in [[debts]]")
    for s in doc.get("saving", []):
        if s["into"] not in restricted:
            p.append(f"V4 saving into {s['into']!r}: not a restricted balance")
        if "person" in s and s["person"] not in {x["person"] for x in doc.get("pay", [])}:
            p.append(f"V4 saving into {s['into']!r}: {s['person']!r} has no row in [[pay]]")

    # V5 rates: a basis that excludes inflation, and the firm's set in use for the whole mix
    if not Decimal("-0.02") <= dec(r["discount"]) <= Decimal("0.06"):
        p.append("V5 rates.discount: outside -2% to 6%; it must exclude inflation")
    if plan := r.get("planning"):
        if "tax_drag" not in r:
            p.append("V5 rates.tax_drag: required with a planning return; state it, even as 0")
        if sum((dec(c["weight"]) for c in plan["classes"]), D0) != D1:
            p.append("V5 rates.planning.classes: the weights must sum to exactly 1")
        if any(dec(c["weight"]) < 0 for c in plan["classes"]):
            p.append("V5 rates.planning.classes: a weight must not be negative")
        if not plan["origin"] <= as_of <= in_use_until(plan["origin"]):
            p.append(
                f"V5 rates.planning.origin: a set of {plan['origin']} may be used from its date to "
                f"{in_use_until(plan['origin'])}; use the firm's set in use on the as-of date"
            )
        if len({"volatility" in c for c in plan["classes"]}) > 1:
            p.append("V5 rates.planning.classes: give the volatility of every class, or of none")

    # V6 every standard scenario has a size, or a reason it does not apply
    sc = doc["scenarios"]
    na = sc.get("not_applicable", {})
    for key, name in SCENARIOS.items():
        if key not in sc and key not in na:
            p.append(f"V6 scenarios.{key}: give its size, or the reason in not_applicable ({name})")
        if key in sc and key in na:
            p.append(f"V6 scenarios.{key}: has both a size and a reason not to run")
        if key in sc and not key.endswith("_years") and not D0 < dec(sc[key]) < D1:
            p.append(f'V6 scenarios.{key}: must be between 0 and 1, such as "0.20"')
    for key in na:
        if key not in SCENARIOS:
            p.append(f"V6 scenarios.not_applicable.{key}: not a standard scenario")
    if "earlier_years" in sc and "stop" not in dates:
        p.append("V6 scenarios.earlier_years: nobody is working; say so in not_applicable")
    if "benefit_cut" in sc and "benefit_source" not in sc:
        p.append("V6 scenarios.benefit_source: required with benefit_cut")
    if "poor_start_fall" in sc and "poor_start_basis" not in sc:
        p.append("V6 scenarios.poor_start_basis: required with poor_start_fall")
    if "poor_start_fall" in sc and dec(sc["poor_start_fall"]) < LEAST_FALL:
        p.append("V6 scenarios.poor_start_fall: at least 0.30, or the mix's worst fall if larger (`fall`)")

    # V7 each earner has a loss row
    earners = {x["person"] for x in doc.get("pay", [])}
    losses = [x["person"] for x in doc.get("loss", [])]
    if earners != set(losses) or len(losses) != len(set(losses)):
        p.append("V7 loss: give one row for each person in [[pay]], and no other")
    if any("health_cover_end" in x and "health_cover" not in x for x in doc.get("loss", [])):
        p.append("V7 loss.health_cover_end: for health_cover, which is missing")

    # V8 every subject is covered once
    seen = [s["name"] for s in doc.get("subjects", [])]
    for name in SUBJECTS:
        if seen.count(name) != 1 and (final or seen.count(name) > 1):
            p.append(f"V8 subjects: {name} must appear once")

    # V9 to V11 recommendations
    for i, rec in enumerate(doc.get("recommendations", [])):
        where = f"recommendations[{i}]"
        if not rec["alternatives"]:
            p.append(f"V9 {where}: compare at least one alternative, the present course included")
        if rec["benefits_firm"] and "conflict" not in rec:
            p.append(f"V10 {where}: it benefits the firm, so `conflict` must state how and compare the costs")
        if (rec["decision"] != "proposed") != ("decided_on" in rec):
            p.append(f"V11 {where}: a decision needs its date, and a proposal has none")
        if doc["schema"] == SCHEMA and (rec["decision"] == "changed") != ("as_decided" in rec):
            p.append(f"V11 {where}: a changed recommendation, and no other, says as_decided: what was agreed")

    # V12 no probability of success anywhere in the text
    for t in _text(doc):
        if PROBABILITY.search(t):
            p.append(f"V12 text: a plan states no probability of success: {t[:60]!r}")

    # V13 what a final plan needs
    if final:
        for key in ("ebs_confirmed_on", "reviewed_by", "reviewed_on", "summary"):
            if key not in d:
                p.append(f"V13 document.{key}: required in a final plan")
        if d.get("reviewed_by") == d["prepared_by"] and d.get("reviewed_on", as_of) <= d["prepared_on"]:
            p.append("V13 document.reviewed_on: the preparer's own review is on a later day")
        if (d["prepared_on"] - as_of).days > 90:
            p.append("V13 document.prepared_on: more than 90 days after the as-of date; refresh the balances")

    # V15 what the balance sheet leaves out was looked for
    said = bool(counted_beside(doc) or doc.get("left_out"))
    if said and "nothing_left_out" in d:
        p.append("V15 document.nothing_left_out: but the plan lists costs that the balance sheet leaves out")
    if final and doc["schema"] == SCHEMA and not said and "nothing_left_out" not in d:
        p.append(
            "V15 left_out: a final plan counts each cost the balance sheet leaves out (in_ebs = false), "
            "lists it in [[left_out]] with the reason, or says in document.nothing_left_out how you checked"
        )
    return p


def need_problems(doc: dict[str, Any], results: dict[str, Any]) -> list[str]:
    """V14: a need that is not Secure has at least two ways to close the gap."""
    if results["levels"][0]["result"] == "Secure" or results["levels"][0]["untested"]:
        return []
    ways = [r for r in doc.get("recommendations", []) if r.get("protects_need")]
    if len(ways) >= 2:
        return []
    return ["V14 a need is not Secure: give at least two recommendations with protects_need = true"]


# ── the poor start's size ───────────────────────────────────────────────────────────────────


def read_prices(path: Path) -> dict[str, Decimal]:
    """Month to adjusted close, from `duk ph SYMBOL --adj --close --csv -f month`."""
    out: dict[str, Decimal] = {}
    for row in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))):
        if not {"date", "close"} <= set(row) or not row["date"] or not row["close"]:
            raise PlanError(f"{path}: needs the columns date and close, with no empty value")
        month, close = row["date"][:7], dec(row["close"])
        if close <= 0 or month in out:
            raise PlanError(f"{path}: {row['date']}: one positive price a month, please")
        out[month] = close
    if not out:
        raise PlanError(f"{path}: no prices")
    return out


def worst_fall(mix: list[tuple[dict[str, Decimal], Decimal]]) -> dict[str, Any]:
    """The largest drop from a month-end high of the mix, rebalanced monthly (M.5)."""
    if sum((w for _, w in mix), D0) != D1 or any(w <= 0 for _, w in mix):
        raise PlanError("the weights must be positive and sum to exactly 1")
    months = sorted(set.intersection(*(set(p) for p, _ in mix)))
    if not months or months[0] > HISTORY_FROM:
        raise PlanError(f"the common history starts after {HISTORY_FROM}: use a fund with a longer one")
    y, m = map(int, months[0].split("-"))
    want = [f"{(y * 12 + m - 1 + i) // 12}-{(y * 12 + m - 1 + i) % 12 + 1:02d}" for i in range(len(months))]
    if months != want:
        raise PlanError("a month is missing from the common history")
    value = high = D1
    high_month, worst = months[0], (D0, months[0], months[0])
    for a, b in zip(months, months[1:], strict=False):
        value *= sum((w * p[b] / p[a] for p, w in mix), D0)
        if value > high:
            high, high_month = value, b
        if 1 - value / high > worst[0]:
            worst = (1 - value / high, high_month, b)
    return {
        "worst_fall": worst[0],
        "from": worst[1],
        "to": worst[2],
        "history_from": months[0],
        "poor_start_fall": max(LEAST_FALL, worst[0]).quantize(Decimal("0.001")),
    }


def capacity(
    doc: dict[str, Any],
    level_number: int = 2,
    extra_years: int | None = None,
    falls: tuple[Decimal, ...] = (),
) -> dict[str, Any]:
    """The largest loss today that leaves a goal level paid for, in the base case and each scenario.

    The money earns the cautious return, and the loss is never recovered (M.11). Restricted and
    usable money lose the same share.
    """
    found = levels(doc)
    if not 1 <= level_number <= len(found):
        raise PlanError(f"--level must be from 1 to {len(found)}")
    rate = cautious_return(doc)
    level = found[level_number - 1]
    with localcontext() as ctx:
        ctx.prec = 28
        ctx.rounding = ROUND_HALF_EVEN
        cases = {"Base case": Case(doc, level)}
        for key, name in SCENARIOS.items():
            if key in doc["scenarios"] and key != "poor_start_fall":
                value = doc["scenarios"][key]
                cases[name] = Case(doc, level, **{key: value if key.endswith("_years") else dec(value)})
        base = cases["Base case"]
        invested = base.start_usable + sum((a for _, a in base.buckets), D0)
        losses = {name: _largest_loss(case, rate, invested) for name, case in cases.items()}
    hardest = min(losses, key=lambda n: losses[n]["amount"])
    out = {
        "level": level["name"],
        "invested": invested,
        "rate": rate,
        "base": losses["Base case"],
        "hardest": {"scenario": hardest, **losses[hardest]},
        "cases": losses,
        "counted_beside_ebs": [r["name"] for r in counted_beside(doc)],
        "left_out": left_out(doc),
    }
    if extra_years is not None:
        out["limit"] = loss_limit(doc, level_number, extra_years)
    if falls:
        out["falls"] = [earliest_stop(doc, level_number, fall, invested) for fall in falls]
    return out


def working_until(doc: dict[str, Any], years: int) -> dict[str, Any]:
    """The plan with everyone's work ending `years` later (or sooner, when negative)."""
    moved = copy.deepcopy(doc)
    moved["dates"]["stop"] = add_months(moved["dates"]["stop"], 12 * years)
    return moved


def loss_limit(doc: dict[str, Any], level_number: int, extra_years: int) -> dict[str, Any]:
    """The client's loss limit: the least capacity over the cases, after the extra years of work (M.11).

    A forced early stop never sets it, because a person who cannot work cannot work longer.
    """
    if not 0 <= extra_years <= MOST_EXTRA_YEARS:
        raise PlanError(f"--extra-years must be from 0 to {MOST_EXTRA_YEARS}")
    if extra_years and "stop" not in doc.get("dates", {}):
        raise PlanError("--extra-years: nobody in this plan is working, so use 0")
    got = capacity(working_until(doc, extra_years) if extra_years else doc, level_number)
    cases = {name: x for name, x in got["cases"].items() if name != SCENARIOS["earlier_years"]}
    sets = min(cases, key=lambda n: cases[n]["amount"])
    out = {"extra_years": extra_years, "set_by": sets, **cases[sets], "cases": cases}
    if SCENARIOS["earlier_years"] in got["cases"]:
        out["forced_stop"] = capacity(doc, level_number)["cases"][SCENARIOS["earlier_years"]]
    return out


def earliest_stop(doc: dict[str, Any], level_number: int, fall: Decimal, invested: Decimal) -> dict[str, Any]:
    """The first year they could stop work, at the plan's month, after losing `fall` for good."""
    if not D0 <= fall < D1:
        raise PlanError("--fall: a fraction from 0 to below 1, such as 0.27")
    amount, out = fall * invested, {}
    if "stop" not in doc.get("dates", {}):
        return {"fall": fall, "amount": amount, "earliest_stop": None}
    stop, as_of = doc["dates"]["stop"], doc["document"]["as_of"]
    rate = cautious_return(doc)
    with localcontext() as ctx:
        ctx.prec = 28
        ctx.rounding = ROUND_HALF_EVEN
        for key, name in {"": "Base case", **SCENARIOS}.items():
            if key == "earlier_years" or key == "poor_start_fall" or (key and key not in doc["scenarios"]):
                continue
            value = doc["scenarios"].get(key)
            change = {key: value if key.endswith("_years") else dec(value)} if key else {}
            out[name] = None
            for later in range(as_of.year - stop.year, SEARCH_YEARS + 1):
                moved = working_until(doc, later)
                if moved["dates"]["stop"] <= as_of:
                    continue
                case = Case(moved, levels(moved)[level_number - 1], **change)
                if _paid_after(case, rate, amount, invested):
                    out[name] = moved["dates"]["stop"]
                    break
    return {"fall": fall, "amount": amount, "earliest_stop": out}


def _paid_after(case: Case, rate: Decimal, loss: Decimal, invested: Decimal) -> bool:
    """Whether the goals are paid for when usable and restricted money lose the same share today."""
    usable, buckets = case.start_usable, case.buckets
    keep = D1 - loss / invested if invested else D1
    case.start_usable, case.buckets = usable * keep, [(k, a * keep) for k, a in buckets]
    try:
        return bool(case.project(rate)["paid"])
    finally:
        case.start_usable, case.buckets = usable, buckets


def _largest_loss(case: Case, rate: Decimal, invested: Decimal) -> dict[str, Any]:
    """Rounded down to the thousand. Zero, with `paid` false, when the goals fail before any loss."""

    def paid(loss: Decimal) -> bool:
        return _paid_after(case, rate, loss, invested)

    if not paid(D0):
        return {"amount": D0, "share": D0, "paid": False}
    low, high = 0, int(invested // 1000)
    while low < high:
        middle = (low + high + 1) // 2
        low, high = (middle, high) if paid(Decimal(middle * 1000)) else (low, middle - 1)
    amount = Decimal(low * 1000)
    return {"amount": amount, "share": amount / invested if invested else D0, "paid": True}


# ── the plan with the IPS's mix ────────────────────────────────────────────────────────────

RANK = {"Not funded": 0, "Conditional": 1, "Secure": 2}


def read_cma(path: Path) -> list[dict[str, str]]:
    """The 10-year rows of `duk forecast cma --date MONTH-END --horizon 10y --csv`: one set, one date."""
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    needs = {"class_code", "origin_date", "horizon_years", "exp_return_geo", "inflation_assumption"}
    if not rows or not needs | {"model_name", "model_version", "run_id"} <= set(rows[0]):
        raise PlanError(f"{path}: not the CSV of `duk forecast cma`")
    rows = [r for r in rows if r["horizon_years"] == "10"]
    for key in ("origin_date", "model_name", "model_version", "run_id", "inflation_assumption"):
        if len({r[key] for r in rows}) != 1:
            raise PlanError(f"{path}: needs one {key} for its 10-year rows, and has several or none")
    if len({r["class_code"] for r in rows}) != len(rows):
        raise PlanError(f"{path}: a class has more than one 10-year row")
    return rows


def with_mix(doc: dict[str, Any], plan_sha: str, policy: dict[str, Any], cma: Path) -> dict[str, Any]:
    """The plan with the SAA's weights, their approved returns and the SAA's worst fall (M.12)."""
    try:
        cited = policy["document"].get("plan", {}).get("sha256", plan_sha)
        derivation = policy["return_objective"]["derivation"]
        weights = {r["class"]: dec(r["target"]) for r in policy["saa"] if dec(r["target"])}
        fall = dec(policy["risk"]["loss"]["worst_fall"])
    except KeyError as e:
        raise PlanError(f"the IPS file has no {e}") from e
    if cited != plan_sha:
        raise PlanError("the IPS cites another plan file, or this one has changed since")
    if derivation.get("as_of") != doc["document"]["as_of"]:
        raise PlanError(f"the IPS is as of {derivation.get('as_of')}, the plan {doc['document']['as_of']}")
    if "tax_drag" not in doc["rates"]:
        raise PlanError("rates.tax_drag: required with a planning return; state it, even as 0")
    rows = {r["class_code"]: r for r in read_cma(cma)}
    if missing := sorted(set(weights) - set(rows)):
        raise PlanError(
            f"{cma}: no 10-year return for {', '.join(missing)}; it has {', '.join(sorted(rows))}"
        )
    all_vols = all((rows[c].get("volatility") or "").strip() for c in weights)
    one = next(iter(rows.values()))
    theirs = one["inflation_assumption"]
    if dec(derivation.get("inflation", theirs)) != dec(theirs):
        raise PlanError(f"the IPS uses inflation of {derivation['inflation']}, the assumptions {theirs}")
    out = copy.deepcopy(doc)
    out["rates"]["planning"] = {
        "model": f"{one['model_name']}@{one['model_version']}",
        "run_id": one["run_id"],
        "origin": date.fromisoformat(one["origin_date"]),
        "horizon": "10y",
        "mix": "the IPS's strategic asset allocation",
        "inflation_assumption": one["inflation_assumption"],
        "classes": [
            {
                "class": c,
                "weight": str(w),
                "exp_return_geo": rows[c]["exp_return_geo"],
                **({"volatility": rows[c]["volatility"]} if all_vols else {}),
            }
            for c, w in weights.items()
        ],
    }
    if "poor_start_fall" in out["scenarios"]:
        out["scenarios"]["poor_start_fall"] = str(max(LEAST_FALL, fall))
        out["scenarios"]["poor_start_basis"] = "the larger of 0.30 and the IPS's worst fall"
    if problems := validate(out):
        raise PlanError("the plan with this mix is not valid:\n  " + "\n  ".join(problems))
    return out


def compare_levels(before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "name": a["name"],
            "plan": b["result"],
            "with_mix": a["result"],
            "worse": RANK[a["result"]] < RANK[b["result"]],
            "why": a["why"],
        }
        for b, a in zip(before["levels"], after["levels"], strict=True)
    ]


# ── reconcile and handover ──────────────────────────────────────────────────────────────────


def reconcile(doc: dict[str, Any], npv: dict[str, Any]) -> dict[str, Any]:
    """The EBS-level projection at the discount rate, against economic net worth less what is kept (M.5)."""
    for key in (
        "as_of",
        "discount_rate_pct",
        "economic_net_worth",
        "total_economic_liabilities",
        "live_months",
    ):
        if key not in npv:
            raise PlanError(f"the EBS answer has no {key}: use `beans economic npv --file DOC --json`")
    d = doc["document"]
    if npv["as_of"] != d["as_of"].isoformat():
        raise PlanError(f"the EBS is as of {npv['as_of']}, the plan {d['as_of']}")
    if dec(npv["discount_rate_pct"]) / 100 != dec(doc["rates"]["discount"]):
        raise PlanError(f"the EBS discounts at {npv['discount_rate_pct']}%, the plan at another rate")
    if npv["live_months"] != d["horizon_years"] * 12:
        raise PlanError("the EBS and the plan have different horizons")
    with localcontext() as ctx:
        ctx.prec = 28
        same = as_in_ebs(doc)
        mine = Case(same, levels(same)[1]).project(dec(doc["rates"]["discount"]))["end_today"]
        kept = sum((dec(b["amount"]) for b in doc["balances"] if b["kind"] == "kept"), D0)
        theirs = dec(npv["economic_net_worth"]) - kept
        limit = dec(npv["total_economic_liabilities"]) / 100
    return {
        "plan": mine,
        "ebs": theirs,
        "difference": mine - theirs,
        "limit": limit,
        "agrees": abs(mine - theirs) <= limit,
        "not_compared": [r["name"] for r in counted_beside(doc)],
    }


def handover(doc: dict[str, Any], level_number: int, source: str) -> str:
    """[[goals]] and the derivation for ips.toml: real, after tax, net of fees, goals method (M.7)."""
    all_levels = levels(doc)
    if not 1 <= level_number <= len(all_levels):
        raise PlanError(f"level must be 1 to {len(all_levels)}")
    level = all_levels[level_number - 1]
    case = Case(doc, level)
    goals: list[str] = []
    flows: list[str] = []

    def entry(
        kind: str, name: str, amount: Decimal, freq: str, start: date, end: date | None, pr: str
    ) -> None:
        lines = [
            "[[goals]]" if kind == "goal" else "[[return_objective.derivation.flows]]",
            f"name = {json.dumps(name)}",
            f'amount = "{amount.quantize(CENT)}"',
            f'frequency = "{freq}"',
            f"start = {start}",
        ]
        if end:
            lines.append(f"end = {end}")
        lines.append('basis = "real"')
        if kind == "goal":
            lines.append(f'priority = "{pr}"')
        (goals if kind == "goal" else flows).append("\n".join(lines))

    def by_year(months: list[tuple[int, Decimal]]) -> tuple[list[list[tuple[int, Decimal]]], list[date]]:
        """The payments in groups of 12, and the average date of each group."""
        years = [months[i : i + 12] for i in range(0, len(months), 12)]
        half = [(y[0][0] + (len(y) - 1) // 2, 15 * ((len(y) - 1) % 2)) for y in years]
        return years, [add_months(case.as_of, k) + timedelta(days=extra) for k, extra in half]

    def row(kind: str, name: str, monthly: Any, growth: Any, start: Any, end: Any, pr: str = "") -> None:
        years, middle = by_year(case._row(dec(monthly), dec(growth), start, end))
        full = [y for y in years if len(y) == 12]
        if dec(growth) == 0 and full:
            last = middle[len(full) - 1]
            entry(kind, name, sum((a for _, a in full[0]), D0), "annual", middle[0], last, pr)
            years, middle = years[len(full) :], middle[len(full) :]
        for y, m in zip(years, middle, strict=True):
            entry(kind, f"{name} {m.year}", sum((a for _, a in y), D0), "once", m, None, pr)

    with localcontext() as ctx:
        ctx.prec = 28
        for r in doc["spending"]:
            if r["priority"] == "need" or level["wants"]:
                row("goal", r["name"], r["monthly"], r["growth"], r.get("start"), r.get("end"), r["priority"])
        for g in level["goals"]:
            if "monthly" in g:
                row("goal", g["name"], g["monthly"], "0", g["start"], g.get("end"), g["priority"])
            elif "amount" in g:
                entry("goal", g["name"], dec(g["amount"]), "once", g["date"], None, g["priority"])
        for r in doc.get("pay", []):
            row("flow", f"Pay: {r['person']}", r["monthly"], r["growth"], r.get("start"), r["end"])
        for r in doc.get("benefits", []):
            row("flow", r["name"], r["monthly"], r["growth"], r["start"], r.get("end"))
        payments = [(k, a) for k, a in enumerate(case.debt) if a]
        for y, m in zip(*by_year(payments), strict=True):
            entry("goal", f"Debt payments {m.year}", sum((a for _, a in y), D0), "once", m, None, "need")
        value = sum((dec(b["amount"]) for b in doc["balances"] if b["kind"] != "kept"), D0)
        rate = case.required_return()["rate"]
    if value <= 0:
        raise PlanError("there are no investments: the IPS's required return needs a value")
    shown = f"{rate * 100:.2f}%" if rate is not None else "none in range"
    head = [
        f"# From the financial plan of {doc['document']['household']}, version {doc['document']['version']}",
        f"# {source}",
        f"# Goal level {level_number}: {level['name']}.",
        f"# The plan's required return: {shown}, after inflation, tax and fees.",
        *(f"# Counted, and not in the balance sheet: {json.dumps(r['name'])}." for r in counted_beside(doc)),
        *(
            f"# NOT counted here: {json.dumps(r['name'])}"
            + (f", {usd(r['amount'])}" if r["amount"] is not None else "")
            + f". {json.dumps(r['why'])}"
            for r in left_out(doc)
        ),
        "# Paste into ips.toml. Set the rest of [return_objective] in the IPS interview.",
        "",
    ]
    tail = [
        "[return_objective.derivation]",
        'method = "goals"',
        f'portfolio_value = "{value.quantize(CENT)}"  # all investments, without assets that are kept',
        f"as_of = {case.as_of}",
        f'inflation = "{plan_inflation(doc)}"  # used when the required return is nominal',
    ]
    return (
        "\n".join(head) + "\n\n".join(goals) + "\n\n" + "\n".join(tail) + "\n\n" + "\n\n".join(flows) + "\n"
    )


# ── output ──────────────────────────────────────────────────────────────────────────────────


def usd(x: Decimal) -> str:
    q = x.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)
    return f"−${-q:,}" if q < 0 else f"${q + 0:,}"


def pct(x: Decimal | None) -> str:
    return "not set" if x is None else f"{x * 100:.2f}%".replace("-", "−")


def cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(head: list[str], rows: list[list[Any]], right: tuple[int, ...] = ()) -> str:
    rule = ["---:" if i in right else "---" for i in range(len(head))]
    lines = [head, rule, *rows]
    return "\n".join("| " + " | ".join(cell(c) for c in line) + " |" for line in lines)


def to_json(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value.quantize(Decimal("0.000001"))) if abs(value) < 1 else str(value.quantize(CENT))
    if isinstance(value, dict):
        return {k: to_json(v) for k, v in value.items() if k != "years"}
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    return value.isoformat() if isinstance(value, date) else value


def worksheet(doc: dict[str, Any], results: dict[str, Any]) -> str:
    """Year-end balances for every level and scenario, as CSV."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["level", "case", "year_end", "usable", "retirement_accounts", "total"])
    as_of = doc["document"]["as_of"]
    for lv in results["levels"]:
        cases = {
            "Base case": lv["base"],
            "Base case at the planning return": lv["base_at_planning"],
            **lv["scenarios"],
        }
        for name, c in cases.items():
            for k, usable, locked in c["years"] if c else []:
                end = add_months(as_of, k)
                w.writerow(
                    [
                        lv["name"],
                        name,
                        end,
                        usable.quantize(CENT),
                        locked.quantize(CENT),
                        (usable + locked).quantize(CENT),
                    ]
                )
    return buf.getvalue()


def _client(doc: dict[str, Any], text: str) -> str:
    """A level's name for the client: the balance sheet by its full name, and any cost counted beside it."""
    beside = ", and the costs beside it" if counted_beside(doc) else ""
    return text.replace("in the EBS", "in your balance sheet" + beside)


def _result(g: dict[str, Any]) -> str:
    if g["result"] != "Conditional":
        return g["result"]
    return "Conditional: passes every test so far" if g["untested"] else "Conditional: fails a test"


def _case_text(p: dict[str, Any]) -> str:
    return usd(p["end_today"]) if p["paid"] else f"Short from {p['short'] or 'the end'}"


def render(
    doc: dict[str, Any], res: dict[str, Any], sha: str, previous: dict[str, Any] | None
) -> dict[str, str]:
    d, r = doc["document"], doc["rates"]
    recs = sorted(doc.get("recommendations", []), key=lambda x: (not x.get("protects_need", False), x["by"]))
    names = [n for n in SCENARIOS.values() if n in res["levels"][0]["scenarios"]]
    o: list[str] = [f"# Financial plan: {d['household']}", ""]
    if d["status"] == "draft":
        o += ["> **Draft.** Not reviewed, and not for the client yet.", ""]
    o += [
        table(
            ["", ""],
            [
                ["As of", d["as_of"]],
                ["Version", f"{d['version']} ({d['status']})"],
                ["Runs to", add_months(d["as_of"], 12 * d["horizon_years"])],
                ["Prepared", f"{d['prepared_on']}, {d['prepared_by']}"],
                ["Reviewed", f"{d['reviewed_on']}, {d['reviewed_by']}" if "reviewed_on" in d else "Not yet"],
            ],
        ),
        "",
        "*Prepared for this client only.*",
        "",
        "## 1. The answer",
        "",
    ]
    if "summary" in d:
        o += [d["summary"], ""]
    bad = [g for g in res["goals"] if g["priority"] == "need" and g["result"] != "Secure"]
    if bad and res["levels"][0]["untested"]:
        o += [
            f"**One test is missing:** {', '.join(res['not_run'])}, because the firm has no approved "
            "estimate of investment returns yet. Until it is run, no goal can be called Secure.",
            "",
        ]
    elif bad:
        o += [f"**Not every need is Secure:** {', '.join(g['name'] for g in bad)}. {bad[0]['why']}.", ""]
    o += [
        table(
            ["Goal", "Priority", "Result", "Why"],
            [[g["name"], g["priority"], f"**{_result(g)}**", g["why"]] for g in res["goals"]],
        ),
        "",
        "- **Secure:** paid for if investments earn only the cautious return, in the base case and every "
        "scenario, and after a poor start.",
        *(
            [
                "- **Conditional, passes every test so far:** paid for in every test that was run. One test "
                "is missing, so it cannot be called Secure yet."
            ]
            if any(g["untested"] for g in res["goals"])
            else []
        ),
        "- **Conditional, fails a test:** paid for if things go as planned, and short in at least one test.",
        "- **Not funded:** not paid for in the base case, even at the planning return.",
        "",
    ]
    if recs:
        o += (
            ["**First actions**", ""]
            + [f"{i}. {x['what']} ({x['who']}, by {x['by']})" for i, x in enumerate(recs[:3], 1)]
            + [""]
        )
    o += ["## 2. Your goals", ""]
    if doc.get("goals"):
        o += [
            table(
                ["Goal", "In your words", "Priority", "Amount and date"],
                [[g["name"], g["words"], g["priority"], _goal_amount(g)] for g in doc["goals"]],
            ),
            "",
        ]
    o += [
        table(
            ["Living costs", "Priority", "A month", "From", "To"],
            [
                [
                    s["name"],
                    s["priority"],
                    usd(dec(s["monthly"])),
                    _when(doc, s.get("start"), "now"),
                    _when(doc, s.get("end"), "the end of the plan"),
                ]
                for s in doc["spending"]
            ],
            (2,),
        ),
        "",
        *_loans(doc),
        "## 3. What could change the answer",
        "",
        "What is left at the end of the plan, in today's dollars, as each goal is added. Where money runs "
        "short, the month it does.",
        "",
        table(
            ["The plan includes", "Base case", *names, "Return needed"],
            [
                [
                    _client(doc, lv["name"]),
                    _case_text(lv["base"]),
                    *(_case_text(lv["scenarios"][n]) for n in names),
                    pct(lv["required"]["rate"])
                    if lv["required"]["rate"] is not None
                    else lv["required"]["note"],
                ]
                for lv in res["levels"]
            ],
            tuple(range(1, len(names) + 3)),
        ),
        "",
        ("Poor start uses the planning return before and after the fall. " if "Poor start" in names else "")
        + f"{'Every other' if 'Poor start' in names else 'Every'} column uses the cautious return, "
        f"{pct(res['cautious'])}.",
        "",
        "**Closest call in the base case**",
        "",
        table(
            ["The plan includes", "Lowest usable balance", "Month"],
            [
                [_client(doc, lv["name"]), usd(lv["base"]["low"]), lv["base"]["low_month"]]
                for lv in res["levels"]
            ],
            (1,),
        ),
        "",
    ]
    if res["not_run"]:
        o += [f"**Not run:** {', '.join(res['not_run'])}, because no planning return is set.", ""]
    for key, why in doc["scenarios"].get("not_applicable", {}).items():
        o += [f"**Does not apply:** {SCENARIOS[key]}. {why}", ""]
    if res["protection"]:
        rows = []
        for x in res["protection"]:
            for event in ("death", "disability"):
                for lv, label in (("needs", "Needs"), ("wants", "Needs and wants")):
                    c = x[f"{event}_{lv}"]
                    rows.append(
                        [
                            x["person"],
                            event,
                            label,
                            usd(c["needed"]),
                            usd(c["existing"]) if c["existing"] is not None else "not received",
                            usd(c["gap"]) if c["gap"] is not None else "unknown",
                        ]
                    )
        o += [
            "**Cover needed if an income stops now**",
            "",
            table(["Income of", "Event", "To keep", "Needed", "Existing cover", "Gap"], rows, (3, 4, 5)),
            "",
        ]
    v = res["reserve"]
    state = "meets" if v["held"] >= v["standard"] else "is below"
    o += [
        f"**Reserve:** {usd(v['held'])} held, which {state} the standard of {v['months']} months, "
        f"{usd(v['standard'])}. {doc['reserve']['why']}",
        "",
        "## 4. Findings by subject",
        "",
    ]
    if doc.get("subjects"):
        words = {"no_issue": "No issue", "issue": "Issue", "out_of_scope": "Left out"}
        by = {s["name"]: s for s in doc["subjects"]}
        o += [
            table(
                ["Subject", "Finding", "Note"],
                [
                    [n.replace("_", " ").capitalize(), words[by[n]["status"]], by[n]["note"]]
                    for n in SUBJECTS
                    if n in by
                ],
            ),
            "",
        ]
    o += ["## 5. Recommendations", ""]
    for i, x in enumerate(recs, 1):
        o += [
            f"### {i}. {x['what']}",
            "",
            f"- **Why:** {x['why']}",
            f"- **Cost:** {x['cost']}",
            f"- **Main drawback:** {x['drawback']}",
            f"- **Alternatives compared:** {'; '.join(a.rstrip('.; ') for a in x['alternatives'])}",
            f"- **Who and when:** {x['who']}, by {x['by']}",
        ]
        o += [f"- **Refer to:** {x['refer_to']}"] if "refer_to" in x else []
        o += [f"- **Conflict of interest:** {x['conflict']}"] if "conflict" in x else []
        o += [
            f"- **Your decision:** {x['decision']}"
            + (f", {x['decided_on']}" if "decided_on" in x else "")
            + (f". Agreed instead: {x['as_decided']}" if "as_decided" in x else ""),
            "",
        ]
    if not recs:
        o += ["None.", ""]
    o += [
        "## 6. Assumptions",
        "",
        table(
            ["Assumption", "Value", "Source"],
            [
                [
                    "Discount rate, after inflation",
                    pct(dec(r["discount"])),
                    f"{r['discount_source']}, {r['discount_on']}",
                ],
                [
                    "Cautious return, the test for Secure",
                    pct(res["cautious"]),
                    f"The discount rate less {pct(dec(r['advisory_fee']))} advisory fee and "
                    f"{pct(dec(r['fund_costs']))} fund costs",
                ],
                ["Planning return, after inflation, fees and tax", pct(res["planning"]), _planning_source(r)],
                *_planning_range(res),
                [
                    "Inflation, for fixed debt payments",
                    pct(dec(r["inflation"])),
                    r["inflation_source"],
                ],
                *(
                    [
                        [
                            "Fall in a poor start",
                            pct(dec(doc["scenarios"]["poor_start_fall"])),
                            doc["scenarios"]["poor_start_basis"],
                        ]
                    ]
                    if "poor_start_fall" in doc["scenarios"]
                    else []
                ),
                *(
                    [
                        [
                            "Cut in Social Security",
                            pct(dec(doc["scenarios"]["benefit_cut"])),
                            doc["scenarios"]["benefit_source"],
                        ]
                    ]
                    if "benefit_cut" in doc["scenarios"]
                    else []
                ),
                *[
                    [
                        f"{b['name']}, {b['kind']}",
                        usd(dec(b["amount"])),
                        f"usable from {b['from']}"
                        if "from" in b
                        else ("not counted" if b["kind"] == "kept" else ""),
                    ]
                    for b in doc["balances"]
                ],
            ],
            (1,),
        ),
        "",
        *_left_out(doc),
        "## 7. What changed since the last plan",
        "",
        _changes(res, previous),
        "",
        "## 8. About this plan",
        "",
        f"It rests on the economic balance sheet in `{d['ebs_file']}`. Prepared under the financial plan "
        f"SOP, version {d['sop_version']}, with `plan_tool.py` from a plan file with SHA-256 `{sha}`.",
        "",
        DISCLAIMER,
    ]
    goals = [
        f"# Goals: {d['household']}, as of {d['as_of']}",
        "",
        table(
            ["Goal", "Priority", "Result", "Why"],
            [[g["name"], g["priority"], _result(g), g["why"]] for g in res["goals"]],
        ),
    ]
    accepted = [x for x in recs if x["decision"] in ("accepted", "changed")]
    acts = [
        f"# Actions: {d['household']}, as of {d['as_of']}",
        "",
        table(
            ["Action", "Who", "By", "Protects a need", "Status"],
            [
                [
                    x.get("as_decided", x["what"]),
                    x["who"],
                    x["by"],
                    "Yes" if x.get("protects_need") else "No",
                    "Open",
                ]
                for x in accepted
            ],
        )
        if accepted
        else "No recommendation has been accepted yet.",
    ]
    return {
        "plan.md": "\n".join(o) + "\n",
        "goals.md": "\n".join(goals) + "\n",
        "actions.md": "\n".join(acts) + "\n",
    }


def _loans(doc: dict[str, Any]) -> list[str]:
    if not doc.get("debts"):
        return []
    as_of = doc["document"]["as_of"]
    rows = [[r["name"], usd(debt_payment(r)), month_label(as_of, r["months"])] for r in doc["debts"]]
    return [table(["Loan", "A month", "Last payment"], rows, (1,)), ""]


def _left_out(doc: dict[str, Any]) -> list[str]:
    """Section 6's list of what the balance sheet does not count, and whether the plan does."""
    rows = [[r["name"], "Yes", _cost(r), ""] for r in counted_beside(doc)]
    rows += [
        [r["name"], "**No**", usd(r["amount"]) if r["amount"] is not None else "not known", r["why"]]
        for r in left_out(doc)
    ]
    head = ["**What your balance sheet does not count**", ""]
    if rows:
        return [*head, table(["Cost", "Counted in this plan", "Amount", "Why not"], rows), ""]
    if "nothing_left_out" in doc["document"]:
        return [*head, f"Nothing was found. {doc['document']['nothing_left_out']}", ""]
    return []


def _cost(r: dict[str, Any]) -> str:
    return f"{usd(dec(r['monthly']))} a month" if "monthly" in r else _goal_amount(r)


def _planning_range(res: dict[str, Any]) -> list[list[str]]:
    if res["planning"] is None:
        return []
    if res["planning_range"] is None:
        return [["Its range", "Not given", "The plan states no volatility for the classes"]]
    low, high = res["planning_range"]
    return [
        [
            "Its range over ten years, nine times in ten",
            f"{pct(low)} to {pct(high)} a year",
            "Chance alone, if the estimate is exactly right, and a little too wide: it takes every class to "
            "fall at once (M.2)",
        ]
    ]


def _planning_source(r: dict[str, Any]) -> str:
    if "planning" not in r:
        return "fafnir holds no approved capital market assumptions for this date"
    c = r["planning"]
    parts = ", ".join(
        f"{x['class']} {pct(dec(x['weight']))} at {pct(dec(x['exp_return_geo']))}" for x in c["classes"]
    )
    less = (
        f"less {pct(dec(r['advisory_fee']))} fee, {pct(dec(r['fund_costs']))} fund costs and "
        f"{pct(dec(r['tax_drag']))} tax, then {pct(dec(c['inflation_assumption']))} inflation"
    )
    return (
        f"fafnir {c['model']}, run {c['run_id']}, {c['origin']}, 10-year compound returns: {parts}; {less}. "
        "The estimate covers 10 years, and the plan runs longer"
    )


def _when(doc: dict[str, Any], value: Any, default: str) -> str:
    if value is None:
        return default
    return str(doc["dates"][value]) if isinstance(value, str) else str(value)


def _goal_amount(g: dict[str, Any]) -> str:
    if "amount" in g:
        return f"{usd(dec(g['amount']))} on {g['date']}"
    if "monthly" in g:
        return f"{usd(dec(g['monthly']))} a month from {g['start']}"
    if "moves" in g:
        return "; ".join(f"{k} on {v}" for k, v in g["moves"].items())
    return "not yet priced"


def _changes(res: dict[str, Any], previous: dict[str, Any] | None) -> str:
    if previous is None:
        return "This is the first plan."
    old = {g["name"]: g["result"] for g in previous["goals"]}
    new = {g["name"]: g["result"] for g in res["goals"]}
    rows = [
        [n, old.get(n, "not in it"), new.get(n, "dropped")]
        for n in dict.fromkeys([*new, *old])
        if old.get(n) != new.get(n)
    ]
    return table(["Goal", "Last plan", "This plan"], rows) if rows else "No goal's result changed."


# ── commands ────────────────────────────────────────────────────────────────────────────────


def load(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    try:
        return tomllib.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise PlanError(f"{path}: not valid TOML: {e}") from e


def load_valid(path: Path) -> tuple[dict[str, Any], str]:
    doc, sha = load(path)
    if problems := validate(doc):
        raise PlanError(f"{path} is not valid:\n  " + "\n  ".join(problems))
    return doc, sha


def cmd_validate(args: argparse.Namespace) -> None:
    doc, _ = load_valid(args.plan)
    if problems := need_problems(doc, run(doc)):
        raise PlanError("\n".join(problems))
    print(f"{args.plan}: valid")


def cmd_fall(args: argparse.Namespace) -> None:
    mix = []
    for item in args.mix:
        name, _, weight = item.rpartition("=")
        try:
            mix.append((read_prices(Path(name)), Decimal(weight)))
        except InvalidOperation as e:
            raise PlanError(f"{item}: write it as prices.csv=0.60") from e
    with localcontext() as ctx:
        ctx.prec = 28
        print(json.dumps(to_json(worst_fall(mix)), indent=2))


def cmd_project(args: argparse.Namespace) -> None:
    doc, sha = load_valid(args.plan)
    res = run(doc)
    extra: dict[str, Any] = {}
    if args.ips or args.cma:
        if not (args.ips and args.cma):
            raise PlanError("give both --ips and --cma: a mix needs its approved returns")
        policy, ips_sha = load(args.ips)
        doc, before = with_mix(doc, sha, policy, args.cma), res
        res = run(doc)
        extra = {
            "mix": {
                "ips_sha256": ips_sha,
                "cma_sha256": hashlib.sha256(args.cma.read_bytes()).hexdigest(),
                **doc["rates"]["planning"],
                "origin": str(doc["rates"]["planning"]["origin"]),
                "poor_start_fall": doc["scenarios"].get("poor_start_fall"),
            },
            "compared": compare_levels(before, res),
        }
    if args.csv:
        args.csv.write_text(worksheet(doc, res), encoding="utf-8")
    print(
        json.dumps(
            {
                "schema": OUTPUT_SCHEMA,
                "plan_sha256": sha,
                "as_of": str(doc["document"]["as_of"]),
                **extra,
                **to_json(res),
            },
            indent=2,
        )
    )


def cmd_capacity(args: argparse.Namespace) -> None:
    doc, sha = load_valid(args.plan)
    head = {"schema": CAPACITY_SCHEMA, "plan_sha256": sha, "as_of": str(doc["document"]["as_of"])}
    print(
        json.dumps(
            {**head, **to_json(capacity(doc, args.level, args.extra_years, tuple(args.fall)))}, indent=2
        )
    )


def cmd_reconcile(args: argparse.Namespace) -> None:
    doc, _ = load_valid(args.plan)
    try:
        npv = json.loads(args.npv.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PlanError(f"{args.npv}: not JSON: {e}") from e
    out = reconcile(doc, npv)
    print(json.dumps(to_json(out), indent=2))
    if not out["agrees"]:
        raise PlanError(
            "the plan and the EBS differ by more than 1% of the EBS's liabilities: find the cause first"
        )


def cmd_handover(args: argparse.Namespace) -> None:
    doc, sha = load_valid(args.plan)
    cite = f'In [document]: plan = {{ file = {json.dumps(args.plan.name)}, sha256 = "{sha}" }}'
    args.out.write_text(handover(doc, args.level, cite), encoding="utf-8")
    print(f"wrote {args.out}")


def cmd_render(args: argparse.Namespace) -> None:
    doc, sha = load_valid(args.plan)
    res = run(doc)
    if doc["document"]["status"] == "final" and (problems := need_problems(doc, res)):
        raise PlanError("\n".join(problems))
    previous = run(load_valid(args.previous)[0]) if args.previous else None
    args.out.mkdir(parents=True, exist_ok=True)
    stem = f"plan-{doc['document']['as_of']}"
    files = render(doc, res, sha, previous)
    files["worksheet.csv"] = worksheet(doc, res)
    for name, text in files.items():
        target = args.out / (f"{stem}.md" if name == "plan.md" else f"{stem}-{name}")
        target.write_text(text, encoding="utf-8")
        print(f"wrote {target}")


def _fall_fraction(text: str) -> Decimal:
    try:
        return Decimal(text)
    except ArithmeticError as e:
        raise argparse.ArgumentTypeError(f"{text} is not a number") from e


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check, project and render a financial plan (plan/1.1).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    commands = {
        "validate": (cmd_validate, "check the plan file"),
        "fall": (cmd_fall, "the worst fall of a mix in price history"),
        "capacity": (cmd_capacity, "the largest loss the core goals survive, as JSON"),
        "project": (cmd_project, "project every level and scenario, as JSON"),
        "reconcile": (cmd_reconcile, "set the projection beside the EBS"),
        "handover": (cmd_handover, "write the goals and flows for ips.toml"),
        "render": (cmd_render, "write the plan, goals, actions and worksheet"),
    }
    for name, (fn, text) in commands.items():
        s = sub.add_parser(name, help=text)
        s.set_defaults(fn=fn)
        if name == "fall":
            s.add_argument("--mix", action="append", required=True, metavar="PRICES.csv=WEIGHT")
            continue
        s.add_argument("plan", type=Path, help="the plan file, plan.toml")
        if name == "capacity":
            s.add_argument(
                "--level", type=int, default=2, help="the goal level to protect, from 1 (default 2)"
            )
            s.add_argument(
                "--extra-years",
                type=int,
                metavar="N",
                help=f"also give the loss limit, if they would work N years longer (0 to {MOST_EXTRA_YEARS})",
            )
            s.add_argument(
                "--fall",
                type=_fall_fraction,
                action="append",
                default=[],
                metavar="0.27",
                help="also give the earliest year they could stop work after this lasting fall; repeat it",
            )
        if name == "project":
            s.add_argument("--csv", type=Path, help="also write year-end balances here")
            s.add_argument("--ips", type=Path, help="an ips.toml: test the plan with its mix and worst fall")
            s.add_argument("--cma", type=Path, help="with --ips: the CSV of `duk forecast cma --horizon 10y`")
        if name == "reconcile":
            s.add_argument(
                "--npv", type=Path, required=True, help="the answer of `beans economic npv --json`"
            )
        if name == "handover":
            s.add_argument("--level", type=int, required=True, help="the goal level the client kept, from 1")
            s.add_argument("--out", type=Path, required=True)
        if name == "render":
            s.add_argument("--out", type=Path, required=True, help="a folder")
            s.add_argument("--previous", type=Path, help="the last plan's file, for section 7")
    args = ap.parse_args(argv)
    try:
        args.fn(args)
    except PlanError as e:
        print(f"refused: {e}", file=sys.stderr)
        return EXIT_VALIDATION
    except OSError as e:
        print(f"cannot read or write: {e}", file=sys.stderr)
        return EXIT_USAGE
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
