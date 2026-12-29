"""A small synthetic forecast store that answers like ``duk forecast cma`` and ``covariance``.

It builds each class's figures from invented yields, payouts and assumptions, by the shapes norn writes and
fafnir 3.88.0 serves. Every number is made up; none is a real reading or a real estimate. Without a method
named it serves the past average, as fafnir does for a version whose calculations are not marked active.
"""

from __future__ import annotations

import copy
import json
import math
from types import SimpleNamespace

MODEL, HASH = "us_cma_v1", "f" * 64
RISKY = {
    "us_equity": 0.16,
    "intl_developed": 0.17,
    "emerging": 0.21,
    "ust_intermediate": 0.05,
    "us_core_bonds": 0.055,
    "tips": 0.06,
    "municipal": 0.05,
    "commodities": 0.15,
}
MARKET = {
    "dividend": 0.015,
    "buyback": 0.012,
    "valuation": -0.01,
    "intl_developed": 0.03,
    "emerging": 0.028,
    "treasury": 0.04,
    "spread": 0.01,
    "real": 0.018,
    "bill": 0.038,
}


def cc(y: float) -> float:
    return 2 * math.log1p(y / 2)


def bond(y: float, *more: tuple[str, float], name: str = "yield") -> tuple[float, list]:
    roll = 0.001
    first = "real_yield_cc" if name == "real_yield" else "yield_cc"
    return cc(y) + roll, [
        (first, cc(y)),
        ("rolldown", roll),
        (name, y),
        (f"{name}_one_year_shorter", y - 0.0003),
        ("modified_duration", 4.5),
        *more,
    ]


def figure(method: str, cls: str, years: int, m: dict) -> tuple[float, list, list]:
    """(log return, components, stated assumptions) of one class at one horizon."""
    g = 0.015 if cls == "intl_developed" else 0.02
    grow = [("real_growth", math.log1p(g)), ("inflation", math.log1p(0.025))]
    stated = [("inflation", 0.025), ("real_growth", g)]
    decay = 2 / years * (1 - math.exp(-years / 2))
    cash = [("cash_long_run", 0.03), ("cash_tau_years", 2.0)]
    mu_cash = math.log1p(0.03) + (math.log1p(m["bill"]) - math.log1p(0.03)) * decay
    if method.startswith("building_block"):
        c = [("dividend_yield", math.log1p(m["dividend"])), ("net_buyback_yield", -math.log1p(-m["buyback"]))]
        c += grow + ([("valuation", m["valuation"])] if method == "building_block" else [])
        return sum(v for _, v in c), c, stated
    if method == "payout_growth":
        c = [("payout_yield", math.log1p(m[cls])), *grow]
        return sum(v for _, v in c), c, stated
    if method == "yield_rolldown":
        return *bond(m["treasury"]), []
    if method == "credit_spread":
        add = 0.5 * m["spread"]
        more = (("treasury_yield", m["treasury"]), ("corporate_spread", m["spread"]), ("spread_earned", add))
        return *bond(m["treasury"] + add, *more), [("spread_share", 0.5)]
    if method == "yield_ratio":
        return *bond(0.75 * m["treasury"], ("treasury_yield", m["treasury"])), [("yield_ratio", 0.75)]
    if method == "real_yield":
        mu, c = bond(m["real"], name="real_yield")
        pi = math.log1p(0.025)
        return mu + pi, [*c[:2], ("inflation", pi), *c[2:]], [("inflation", 0.025)]
    if method == "cash_path":
        c = [
            ("rate_now", math.log1p(m["bill"])),
            ("rate_long_run", math.log1p(0.03)),
            ("weight_on_now", decay),
        ]
        return mu_cash, c, cash
    if method == "cash_excess":
        c = [("cash", mu_cash), ("cash_half_variance", 0.006**2 / 2), ("excess_return", 0.0)]
        c += [("half_variance", -(RISKY[cls] ** 2) / 2)]
        return sum(v for _, v in c), c, [("excess_return", 0.0), *cash]
    return 0.09, [("average", 0.09)], []


class Store:
    """The runs by month-end. ``market`` changes the invented inputs of one; ``edit(row)`` a served row."""

    def __init__(self) -> None:
        self.runs: dict[str, dict] = {}
        self.edits: list = []
        self.asked: list[list[str]] = []
        self.unit = {
            "--correlation": "correlation",
            "--annualize": "annual covariance of log returns (monthly x 12)",
        }

    def add(self, day: str, run: str | None = None, **market: float) -> None:
        self.runs[day] = {
            "run": run or f"run-{day}",
            "market": MARKET | market,
            "absent": set(),
            "vol": dict(RISKY),
        }

    def lineage(self, day: str, method: str) -> dict:
        return {
            "run_id": self.runs[day]["run"],
            "model_name": MODEL,
            "model_version": "1",
            "config_hash": HASH,
            "method": method,
            "provenance": "live",
        }

    def cma(self, day: str, method: str, cls: str, horizons: list[int]) -> list[dict]:
        run, rows = self.runs[day], []
        for years in horizons:
            mu, components, stated = figure(method, cls, years, run["market"])
            vol = 0.006 if cls == "cash" else run["vol"][cls] * 1.05
            if method == "cash_excess":
                vol = RISKY[cls]
            bands = {f"outcome_p{p}": math.expm1(mu + z * vol / math.sqrt(years))
                     for p, z in (("05", -1.645), ("25", -0.674), ("75", 0.674), ("95", 1.645))}  # fmt: skip
            named = {
                "components": [{"name": k, "value": v} for k, v in components],
                "assumptions": [{"name": k, "value": v, "source": "assumption"} for k, v in stated],
            }
            row = {
                "class_code": cls,
                "class_name": cls.replace("_", " "),
                "origin_date": day,
                "horizon_years": years,
                "horizon_sessions": 252 * years,
                "series_code": "ac_cma_cash" if method == "cash_path" else f"ac_cma_{method}",
                "exp_return_geo": math.expm1(mu),
                "exp_return_arith": math.expm1(mu + vol**2 / 2),
                "volatility": vol,
                **bands,
                "assumption_low": None,
                "assumption_high": None,
                "inflation_assumption": 0.025,
                "real_growth_assumption": 0.02,
                "gap_note": None,
                "assumptions": json.dumps(named),
                **self.lineage(day, method),
            }
            for edit in self.edits:
                edit(row)
            rows.append(row)
        return rows

    def matrix(self, day: str, method: str, flag: str) -> list[dict]:
        vol, rows = self.runs[day]["vol"], []
        for a in vol:
            corr = {b: 1.0 if a == b else 0.3 for b in vol}
            cells = corr if flag == "--correlation" else {b: corr[b] * vol[a] * vol[b] for b in vol}
            rows.append({"class_code": a, **cells, **self.lineage(day, method)})
        return rows

    def answer(self, args: list[str]) -> dict:
        opt = {k: args[args.index(k) + 1] for k in ("--model", "--class", "--date", "--horizon") if k in args}
        day, (name, _, method) = opt["--date"], opt["--model"].partition(":")
        if day not in self.runs:
            raise LookupError(f"no origin of {name} is designated on {day}")
        about = {
            "run_ids": [self.runs[day]["run"]],
            "notes": [],
            "fafnir_version": "3.88.0",
            "origin_date": day,
        }
        if args[0] == "covariance":
            flag = next(f for f in self.unit if f in args)
            more = {"units": self.unit[flag], "n_months": 240, "series_code": f"ac_cov_{method}"}
            return {"provenance": about | more, "rows": self.matrix(day, method, flag)}
        cls = opt["--class"]
        if cls in self.runs[day]["absent"]:
            raise LookupError(f"{name} has no CMA on {day} for {cls}: payout_history_short")
        years = [int(y.rstrip("y")) for y in opt.get("--horizon", "3y,5y,10y").split(",")]
        return {"provenance": about, "rows": self.cma(day, method or "trailing", cls, years)}

    def run(self, cmd: list[str], **_: object) -> SimpleNamespace:
        """In place of subprocess.run."""
        assert cmd[1] == "forecast" and cmd[-1] == "--json"
        self.asked.append(cmd)
        try:
            text = json.dumps(copy.deepcopy(self.answer(cmd[2:-1])))
        except LookupError as exc:
            return SimpleNamespace(returncode=1, stdout="", stderr=f"Error: {exc.args[0]}\n")
        return SimpleNamespace(returncode=0, stdout=text, stderr="")
