#!/usr/bin/env python3
"""Save, check, explain, release and watch a set of capital market assumptions served by `duk forecast`.

It computes no return, volatility or correlation. It keeps what fafnir served, compares it with itself and
with the set in use, and refuses a release that the firm's policy does not allow. The rules it applies, with
their numbers, are in references/02-method.md.

Exit codes: 0 done; 1 the set does not pass, or a release or read is refused; 2 bad arguments or input.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import datetime as dt
import hashlib
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    sys.exit("cma_set.py needs Python 3.11 or later (tomllib)")

METHOD_SCHEMA = "cma-method/1.0"
SET_SCHEMA = "cma-set/1.0"
CHECK_SCHEMA = "cma-check/1.0"
NOTE_SCHEMA = "cma-release-note/1.0"
RELEASE_SCHEMA = "cma-release/1.0"

HORIZONS = (3, 5, 10)
USED = 10  # the horizon plans, policies and mixes use
MONTHS_IN_USE = 4
RELEASE_WEEKDAYS = 10
METHOD_MONTHS = 12
PAST_AVERAGE = "trailing"
SAFE_BOND = "ust_intermediate"  # every stock class must be expected to earn more than this
KINDS = ("stocks", "bonds", "cash", "other")

# The limits of the eight checks (M.3), in decimals: 0.01 is one percentage point.
AGREE = 0.0001
MAX_RATIO = 0.6
YIELD_GAP = 0.01
VOL_GAP = 0.25
NEEDS_REASON = 0.005
NEEDS_COO = 0.01

CHECKS = {
    "one_source": "One source",
    "complete": "Complete",
    "returns_agree": "Returns agree",
    "risk_is_paid": "Risk is paid for",
    "pay_not_too_good": "Pay is not too good",
    "bonds_match_yields": "Bonds match their yields",
    "volatilities_agree": "Two volatilities agree",
    "change_explained": "Change is explained",
}
# A reviewer may accept a failure of any other check, with a reason.
NEVER_ACCEPTED = ("one_source", "returns_agree")

# What a row's components hold beside the parts that add up to the return (norn's methodology, section 8).
DETAILS = {
    "yield": "Yield",
    "yield_one_year_shorter": "Yield one year shorter",
    "modified_duration": "Duration",
    "treasury_yield": "Treasury yield",
    "corporate_spread": "Company-bond spread",
    "spread_earned": "Spread earned",
    "real_yield": "Yield above inflation",
    "real_yield_one_year_shorter": "The same, one year shorter",
}
PARTS = {
    "dividend_yield": "Dividends",
    "net_buyback_yield": "Net share buybacks",
    "payout_yield": "Payouts",
    "real_growth": "Growth above inflation",
    "inflation": "Inflation",
    "valuation": "Allowance for price",
    "yield_cc": "Yield",
    "real_yield_cc": "Yield above inflation",
    "rolldown": "Gain as the bond shortens",
    "rate_now": "Today's bill rate",
    "rate_long_run": "Long-run cash rate",
    "cash": "Cash",
    "cash_half_variance": "Half of cash's variance",
    "excess_return": "Return above cash",
    "half_variance": "Less half the variance",
}
# Which stored yield a bond class's return is built from. None of them is computed here.
BUILT_FROM = {
    "yield_rolldown": "yield",
    "credit_spread": "yield",
    "yield_ratio": "yield",
    "real_yield": "real_yield",
}

# fmt: off
COLUMNS = (
    "class_code", "class_name", "origin_date", "horizon_years", "series_code", "exp_return_geo",
    "exp_return_arith", "volatility", "outcome_p05", "outcome_p95", "inflation_assumption", "assumptions",
    "run_id", "model_name", "model_version", "config_hash", "method", "provenance",
)
# fmt: on

LIMITATIONS = (
    "An expected return is an estimate, and not a promise. The range beside it shows chance alone: where the "
    "yearly result would fall nine times in ten if the estimate were exactly right. The estimate may be "
    "wrong too.",
    "Inflation, growth above inflation, the long-run cash rate and the other stated assumptions were chosen. "
    "They were not measured or forecast.",
    "Long horizons leave few separate periods to test against, so no claim is made about how accurate the "
    "figures have been. The record is reviewed with the method.",
    "A figure marked backfilled was worked out later than its date, from data that may have been corrected "
    "since.",
    "The figures are before costs and tax. Municipal bonds are before any tax, although their interest is "
    "free of federal income tax.",
)


class CmaError(Exception):
    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


# ── small helpers ────────────────────────────────────────────────────────────────────────────


def today() -> dt.date:
    return dt.date.today()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_toml(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CmaError(f"cannot read {path}: {exc}", 2) from exc
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise CmaError(f"{path} is not valid TOML: {exc}", 2) from exc


def read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CmaError(f"cannot read {path}: {exc}", 2) from exc
    except ValueError as exc:
        raise CmaError(f"{path} is not valid JSON: {exc}", 2) from exc


def write_json(path: Path, doc: dict[str, Any]) -> None:
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def add_months(day: dt.date, n: int) -> dt.date:
    """The last day of the month ``n`` months after ``day``'s."""
    year, month = divmod(day.year * 12 + day.month - 1 + n, 12)
    return dt.date(year, month + 1, calendar.monthrange(year, month + 1)[1])


def year_after(day: dt.date) -> dt.date:
    last = calendar.monthrange(day.year + 1, day.month)[1]
    return dt.date(day.year + 1, day.month, min(day.day, last))


def weekdays_after(start: dt.date, end: dt.date) -> int:
    days = (start + dt.timedelta(days=i) for i in range(1, (end - start).days + 1))
    return sum(d.weekday() < 5 for d in days)


def pct(x: float | None) -> str:
    return "None" if x is None else f"{x * 100:.2f}"


def pts(x: float) -> str:
    return f"{x * 100:+.2f}"


def table(head: Iterable[str], rows: Iterable[Iterable[Any]], left: int = 1) -> list[str]:
    head = list(head)
    cells = [[str(c).replace("|", "\\|").replace("\n", " ") for c in r] for r in rows]
    marks = ["---" if i < left else "---:" for i in range(len(head))]
    return [f"| {' | '.join(r)} |" for r in (head, marks, *cells)] + [""]


def need(doc: dict[str, Any], where: str, **kinds: type) -> None:
    """Refuse a table with a missing, empty, mistyped or unfilled value."""
    for key, kind in kinds.items():
        v = doc.get(key)
        if not isinstance(v, kind) or isinstance(v, (bool, dt.datetime)):
            raise CmaError(f"{where}: needs {key}, a {'date' if kind is dt.date else kind.__name__}", 2)
        if isinstance(v, str) and (not v.strip() or "REPLACE" in v):
            raise CmaError(f"{where}: {key} is not filled in", 2)


def later_or_other(who: str, on: dt.date, by: str, reviewed: dt.date, where: str) -> None:
    """A review is on or after the work, and on a later day when the same person did both."""
    if reviewed < on:
        raise CmaError(f"{where}: reviewed on {reviewed}, before it was prepared on {on}")
    if who.strip().casefold() == by.strip().casefold() and reviewed == on:
        raise CmaError(f"{where}: {by} prepared and reviewed it on the same day; review it on a later day")


# ── the method the firm approved ─────────────────────────────────────────────────────────────


def read_method(path: Path) -> dict[str, Any]:
    d = read_toml(path)
    name = path.name
    if d.get("schema") != METHOD_SCHEMA:
        raise CmaError(f"{name}: schema must be {METHOD_SCHEMA}", 2)
    m = d.get("model") if isinstance(d.get("model"), dict) else {}
    need(m, f"{name} [model]", name=str, version=int, config_hash=str, covariance=str)
    if d.get("status") not in ("draft", "approved"):
        raise CmaError(f"{name}: status must be draft or approved", 2)
    classes = d.get("class") or []
    for c in classes:
        need(c, f"{name} [[class]]", **{"class": str}, kind=str, method=str)
        if c["kind"] not in KINDS:
            raise CmaError(f"{name}: {c['class']}: kind must be one of {', '.join(KINDS)}", 2)
        for key in ("method", "optimizer_method"):
            if c.get(key) == PAST_AVERAGE:
                raise CmaError(f"{name}: {c['class']}: a past average is not an expected return")
    codes = [c["class"] for c in classes]
    if len(set(codes)) != len(codes):
        raise CmaError(f"{name}: a class is listed twice", 2)
    if [c["kind"] for c in classes].count("cash") != 1:
        raise CmaError(f"{name}: needs exactly one class of kind cash", 2)
    stated = d.get("assumption") or []
    for a in stated:
        need(a, f"{name} [[assumption]]", name=str, value=str, source=str, why=str, reviewed_on=dt.date)
        try:
            float(a["value"])
        except ValueError as exc:
            raise CmaError(f"{name}: the value of {a['name']} is not a number", 2) from exc
        if unknown := sorted(set(a.get("classes", [])) - set(codes)):
            raise CmaError(f"{name}: {a['name']} names {', '.join(unknown)}, not a class of this file", 2)
    if not stated:
        raise CmaError(f"{name}: lists no stated assumption", 2)
    if d["status"] == "approved":
        a = d.get("approval") if isinstance(d.get("approval"), dict) else {}
        where = f"{name} [approval]"
        need(a, where, prepared_by=str, reviewed_by=str, approved_by=str, record=str)
        need(a, where, prepared_on=dt.date, reviewed_on=dt.date, approved_on=dt.date)
        later_or_other(a["prepared_by"], a["prepared_on"], a["reviewed_by"], a["reviewed_on"], where)
        if a["approved_on"] < a["reviewed_on"]:
            raise CmaError(f"{where}: approved on {a['approved_on']}, before the review")
    d["sha256"] = sha(path)
    return d


def model_name(method: dict[str, Any]) -> str:
    return f"{method['model']['name']}@{method['model']['version']}"


def reads(method: dict[str, Any]) -> list[tuple[str, str, str]]:
    """(class, use, calculation) for every read: `main`, and `optimizer` where the optimizer's differs."""
    out = []
    for c in method["class"]:
        out.append((c["class"], "main", c["method"]))
        if c.get("optimizer_method"):
            out.append((c["class"], "optimizer", c["optimizer_method"]))
    return out


# ── reading fafnir ───────────────────────────────────────────────────────────────────────────


def duk(program: str, args: list[str], timeout: int) -> dict[str, Any]:
    cmd = [program, "forecast", *args, "--json"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as exc:
        raise CmaError(f"{program} was not found; install fafnir's duk or pass --duk", 2) from exc
    except subprocess.TimeoutExpired as exc:
        raise CmaError(f"no answer in {timeout} seconds: {' '.join(cmd)}") from exc
    if p.returncode:
        said = (p.stderr or p.stdout).strip().splitlines()
        raise CmaError(said[-1].removeprefix("Error: ") if said else f"exit {p.returncode}: {' '.join(cmd)}")
    try:
        doc = json.loads(p.stdout)
        doc["rows"], doc["provenance"]
    except (ValueError, KeyError, TypeError) as exc:
        raise CmaError(f"the answer is not a `duk forecast` one: {' '.join(cmd)}") from exc
    doc["_text"], doc["_command"] = p.stdout, " ".join(cmd)
    return doc


def cma_args(method: dict[str, Any], cls: str, calc: str, day: dt.date, horizon: str | None) -> list[str]:
    args = ["cma", "--model", f"{model_name(method)}:{calc}", "--class", cls, "--date", str(day)]
    return [*args, "--horizon", horizon] if horizon else args


def cma_rows(doc: dict[str, Any], where: str) -> list[dict[str, Any]]:
    rows = doc["rows"]
    if not rows:
        raise CmaError(f"{where}: no rows")
    if missing := [c for c in COLUMNS if c not in rows[0]]:
        raise CmaError(f"{where}: no column {', '.join(missing)}; this fafnir serves another shape")
    return rows


def as_csv(served: list[str]) -> str:
    """The rows of several answers as one CSV like duk's own, each number spelled as it was served."""
    rows = [r for text in served for r in json.loads(text, parse_float=str, parse_int=str)["rows"]]
    head = list(rows[0]) if rows else COLUMNS
    out = io.StringIO()
    w = csv.DictWriter(out, head, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows({k: "" if v is None else v for k, v in r.items()} for r in rows)
    return out.getvalue()


def fetch(
    program: str, args: list[str], timeout: int, into: Path, name: str, log: list[dict[str, Any]]
) -> str:
    doc = duk(program, args, timeout)
    (into / name).write_text(doc["_text"], encoding="utf-8")
    log.append({"file": name, "command": doc["_command"], "fafnir": doc["provenance"].get("fafnir_version")})
    return doc["_text"]


def cmd_save(args: argparse.Namespace) -> int:
    method = read_method(args.method)
    if args.out.exists():
        raise CmaError(f"{args.out} exists; a set is never saved over another")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".cma-", dir=args.out.parent))
    log: list[dict[str, Any]] = []
    absent: dict[str, str] = {}
    served: dict[str, list[str]] = {"main": [], "optimizer": []}
    try:
        (tmp / "served").mkdir()
        for cls, use, calc in reads(method):
            try:
                text = fetch(
                    args.duk,
                    cma_args(method, cls, calc, args.date, None),
                    args.timeout,
                    tmp,
                    f"served/{cls}.{calc}.json",
                    log,
                )
                cma_rows(json.loads(text), f"{cls}, {calc}")
                served[use].append(text)
            except CmaError as exc:
                if exc.code == 2:
                    raise
                absent[f"{cls}/{use}"] = str(exc)
        if not served["main"]:
            raise CmaError(f"no figure was served for {args.date}: {next(iter(absent.values()))}")
        cov = f"{model_name(method)}:{method['model']['covariance']}"
        for name, flag in (("correlation.json", "--correlation"), ("covariance.json", "--annualize")):
            fetch(
                args.duk,
                ["covariance", "--model", cov, "--date", str(args.date), flag],
                args.timeout,
                tmp,
                name,
                log,
            )
        (tmp / "cma.csv").write_text(as_csv(served["main"]), encoding="utf-8")
        if served["optimizer"]:
            (tmp / "cma-optimizer.csv").write_text(as_csv(served["optimizer"]), encoding="utf-8")
        files = sorted(p for p in tmp.rglob("*") if p.is_file())
        write_json(
            tmp / "set.json",
            {
                "schema": SET_SCHEMA,
                "date": str(args.date),
                "model": model_name(method),
                "saved_on": str(today()),
                "absent": absent,
                "reads": log,
                "files": {p.relative_to(tmp).as_posix(): sha(p) for p in files},
            },
        )
        tmp.chmod(0o755)
        tmp.rename(args.out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"Saved {len(files)} files of {model_name(method)} for {args.date} in {args.out}")
    for key, why in absent.items():
        print(f"No figure for {key}: {why}")
    return 0


# ── a saved set ──────────────────────────────────────────────────────────────────────────────


class Set:
    """A saved set, refused when one of its files has changed since it was saved."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.doc = read_json(folder / "set.json")
        if self.doc.get("schema") != SET_SCHEMA:
            raise CmaError(f"{folder / 'set.json'}: schema must be {SET_SCHEMA}", 2)
        for name, was in self.doc["files"].items():
            path = folder / name
            if not path.is_file():
                raise CmaError(f"{folder}: {name} is missing")
            if sha(path) != was:
                raise CmaError(f"{folder}: {name} has changed since it was saved; nobody may edit a figure")
        self.origin = dt.date.fromisoformat(self.doc["date"])
        self.served: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for name in self.doc["files"]:
            if name.startswith("served/"):
                cls, calc = Path(name).stem.split(".", 1)
                self.served[cls, calc] = cma_rows(read_json(folder / name), name)
        self.correlation = read_json(folder / "correlation.json")
        self.covariance = read_json(folder / "covariance.json")

    def rows(self) -> list[dict[str, Any]]:
        return [r for rows in self.served.values() for r in rows]

    def row(self, cls: str, calc: str, years: int = USED) -> dict[str, Any] | None:
        return next((r for r in self.served.get((cls, calc), []) if r["horizon_years"] == years), None)

    def release(self) -> dict[str, Any] | None:
        path = self.folder / "release.json"
        return read_json(path) if path.is_file() else None

    def released(self) -> dict[str, Any]:
        r = self.release()
        if r is None:
            raise CmaError(f"{self.folder} was never released, so it is not a set in use")
        if r["files"] != self.doc["files"]:
            raise CmaError(f"{self.folder}: its files are not the ones that were released")
        return r


def stored(row: dict[str, Any]) -> dict[str, Any]:
    a = row["assumptions"]
    return json.loads(a) if isinstance(a, str) else (a or {})


def parts(row: dict[str, Any]) -> tuple[dict[str, float], dict[str, float]]:
    """The stored parts that add up to the row's log return, and the details stored beside them."""
    c = {x["name"]: float(x["value"]) for x in stored(row).get("components", [])}
    if "weight_on_now" in c:
        w = c.pop("weight_on_now")
        return {"rate_now": w * c["rate_now"], "rate_long_run": (1 - w) * c["rate_long_run"]}, {}
    return {k: v for k, v in c.items() if k not in DETAILS}, {k: v for k, v in c.items() if k in DETAILS}


def split_change(old: dict[str, Any], new: dict[str, Any]) -> list[tuple[str, float]]:
    """How much of the change in the compound return each stored part made. The parts add up in logs, so each
    one's change is scaled by the one factor (the logarithmic mean) that turns the log change into the change
    in the return: the split then adds up exactly."""
    (a, _), (b, _) = parts(old), parts(new)
    lo, hi = sum(a.values()), sum(b.values())
    scale = math.exp(lo) if math.isclose(lo, hi, abs_tol=1e-12) else (math.exp(hi) - math.exp(lo)) / (hi - lo)
    names = [*b, *(k for k in a if k not in b)]
    return [(k, (b.get(k, 0.0) - a.get(k, 0.0)) * scale) for k in names]


def moves(method: dict[str, Any], old: Set | None, get: Any) -> list[dict[str, Any]]:
    """Each class's change in its 10-year returns since the set in use. ``get`` gives the new row."""
    out = []
    for cls, use, calc in reads(method):
        new = get(cls, calc)
        before = old.row(cls, calc) if old else None
        if new is None or old is None:
            continue
        if before is None:
            out.append({"class": cls, "use": use, "move": None, "why": f"no {calc} figure in the set in use"})
            continue
        geo, arith = (float(new[k]) - float(before[k]) for k in ("exp_return_geo", "exp_return_arith"))
        out.append(
            {
                "class": cls,
                "use": use,
                "compound": geo,
                "arithmetic": arith,
                "move": max(geo, arith, key=abs),
                "parts": [{"part": PARTS.get(k, k), "points": v * 100} for k, v in split_change(before, new)],
                "details": [
                    {"detail": DETAILS[k], "from": parts(before)[1].get(k), "to": v}
                    for k, v in parts(new)[1].items()
                ],
            }
        )
    return out


# ── the eight checks (M.3) ───────────────────────────────────────────────────────────────────


def smallest_eigenvalue_is_positive(m: list[list[float]]) -> bool:
    """Whether a matrix is positive definite, by whether its Cholesky factor exists."""
    n = len(m)
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = m[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            if i == j:
                if s <= 1e-12:
                    return False
                low[i][i] = math.sqrt(s)
            else:
                low[i][j] = s / low[j][j]
    return True


def check_set(method: dict[str, Any], s: Set, old: Set | None) -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    def say(check: str, cls: str, ok: bool, what: str) -> None:
        results.append({"check": check, "class": cls, "pass": ok, "result": what})

    model, kind = method["model"], {c["class"]: c["kind"] for c in method["class"]}
    want = (model["name"], str(model["version"]), model["config_hash"], str(s.origin))
    runs = {r["run_id"] for r in s.rows()}
    matrices = {"correlation": s.correlation, "annual covariance": s.covariance}
    runs |= {x for d in matrices.values() for x in d["provenance"].get("run_ids", [])}
    listed = {(a["name"], c): float(a["value"]) for a in method["assumption"] for c in a.get("classes", kind)}

    # One source
    for cls, use, calc in reads(method):
        bad = []
        for r in s.served.get((cls, calc), []):
            have = (r["model_name"], str(r["model_version"]), r["config_hash"], str(r["origin_date"]))
            if have != want:
                bad.append(f"is {r['model_name']}@{r['model_version']} of {r['origin_date']}, "
                           f"configuration {str(r['config_hash'])[:12]}")  # fmt: skip
            if r["method"] != calc or r["class_code"] != cls:
                bad.append(f"is {r['class_code']} by {r['method']}")
            for a in stored(r).get("assumptions", []):
                if (a["name"], cls) not in listed:
                    bad.append(f"states {a['name']}, which the method does not list for it")
                elif not math.isclose(listed[a["name"], cls], float(a["value"]), abs_tol=1e-12):
                    bad.append(f"uses {a['name']} of {a['value']}; the method says {listed[a['name'], cls]}")
        say("one_source", label(cls, use), not bad, "; ".join(dict.fromkeys(bad)) or "As the method says")
    for name, d in matrices.items():
        p, first = d["provenance"], d["rows"][0]
        have = (first["model_name"], str(first["model_version"]), first["config_hash"], str(p["origin_date"]))
        ok = have == want and first["method"] == model["covariance"]
        what = f"{first['model_name']}@{first['model_version']} of {p['origin_date']} by {first['method']}"
        say("one_source", f"the {name}", ok, what)
    say("one_source", "the set", len(runs) == 1, "One run" if len(runs) == 1 else f"{len(runs)} runs")

    # Complete
    codes = [r["class_code"] for r in s.correlation["rows"]]
    for cls, use, calc in reads(method):
        gaps = [
            f"no {what} at {y} years"
            for y in HORIZONS
            for key, what in (
                ("exp_return_geo", "compound return"),
                ("exp_return_arith", "arithmetic return"),
                ("volatility", "volatility"),
            )
            if (s.row(cls, calc, y) or {}).get(key) is None
        ]
        if (cls, calc) not in s.served:
            gaps = [f"no figure: {s.doc['absent'].get(f'{cls}/{use}', 'not saved')}"]
        if kind[cls] != "cash" and use == "main" and cls not in codes:
            gaps.append("not in the correlations")
        say("complete", label(cls, use), not gaps, "; ".join(gaps) or "Every figure at 3, 5 and 10 years")
    whole = matrix_problem(s.correlation, "correlation") or matrix_problem(s.covariance, "annual covariance")
    say("complete", "the correlations", whole is None, whole or f"Sound, for {len(codes)} classes")

    # Returns agree
    for cls, use, calc in reads(method):
        bad = []
        for r in s.served.get((cls, calc), []):
            if any(r[k] is None for k in ("exp_return_geo", "exp_return_arith", "volatility")):
                continue
            geo, arith, vol = (float(r[k]) for k in ("exp_return_geo", "exp_return_arith", "volatility"))
            total = math.expm1(sum(parts(r)[0].values()))
            if abs(total - geo) > AGREE:
                bad.append(f"at {r['horizon_years']} years the parts make {pct(total)}%, not {pct(geo)}%")
            implied = (1 + geo) * math.exp(vol**2 / 2) - 1
            if abs(implied - arith) > AGREE:
                bad.append(
                    f"at {r['horizon_years']} years the arithmetic is {pct(arith)}%, not {pct(implied)}%"
                )
        if (cls, calc) in s.served:
            say("returns_agree", label(cls, use), not bad, "; ".join(bad) or "The parts add up")

    ten = {c["class"]: s.row(c["class"], c["method"]) for c in method["class"]}
    arith = {
        k: float(r["exp_return_arith"]) for k, r in ten.items() if r and r["exp_return_arith"] is not None
    }
    vol = {k: float(r["volatility"]) for k, r in ten.items() if r and r["volatility"]}
    cash = next(c for c, k in kind.items() if k == "cash")

    # Risk is paid for; Pay is not too good
    for cls in (c for c in arith if c != cash):
        if cash not in arith:
            say("risk_is_paid", cls, False, "No return on cash to compare with")
            say("pay_not_too_good", cls, False, "No return on cash to compare with")
            continue
        below = [cash] if arith[cls] < arith[cash] else []
        if kind[cls] == "stocks" and arith[cls] <= arith.get(SAFE_BOND, -1.0):
            below.append(SAFE_BOND)
        what = f"{pct(arith[cls])}% against {pct(arith[cash])}% for cash"
        say("risk_is_paid", cls, not below, what + (f"; not above {' or '.join(below)}" if below else ""))
        if cls in vol:
            ratio = (arith[cls] - arith[cash]) / vol[cls]
            say(
                "pay_not_too_good",
                cls,
                ratio <= MAX_RATIO,
                f"{ratio:.2f} of return above cash per unit of risk",
            )

    # Bonds match their yields
    for c in (c for c in method["class"] if c["kind"] == "bonds" and ten[c["class"]]):
        r, name = ten[c["class"]], BUILT_FROM.get(c["method"])
        have = {**parts(r)[1]}
        if name not in have:
            say("bonds_match_yields", c["class"], False, "No yield is stored beside the figure")
            continue
        y = have[name] + (float(r["inflation_assumption"]) if c["method"] == "real_yield" else 0.0)
        gap = float(r["exp_return_geo"]) - y
        say(
            "bonds_match_yields",
            c["class"],
            abs(gap) <= YIELD_GAP,
            f"{pts(gap)} points from a yield of {pct(y)}%",
        )

    # Two volatilities agree
    diagonal = {r["class_code"]: r.get(r["class_code"]) for r in s.covariance["rows"]}
    for cls in (c for c in vol if c != cash):
        if not diagonal.get(cls) or diagonal[cls] <= 0:
            say("volatilities_agree", cls, False, "No variance in the covariance")
            continue
        other = math.sqrt(diagonal[cls])
        gap = vol[cls] / other - 1
        what = f"{pct(vol[cls])}% against {pct(other)}%, {gap * 100:+.0f}%"
        say("volatilities_agree", cls, abs(gap) <= VOL_GAP, what)

    # Change is explained: a reason is given in the release note
    changed = moves(method, old, s.row)
    for m in changed:
        big = m["move"] is None or abs(m["move"]) > NEEDS_REASON
        what = m["why"] if m["move"] is None else f"{pts(m['move'])} points"
        say(
            "change_explained",
            label(m["class"], m["use"]),
            not big,
            what + ("; needs a reason" if big else ""),
        )
    if old is None:
        say("change_explained", "the set", True, "The first set: nothing to compare with")
    return {
        "schema": CHECK_SCHEMA,
        "date": str(s.origin),
        "model": model_name(method),
        "config_hash": model["config_hash"],
        "method_status": method["status"],
        "method_sha256": method["sha256"],
        "run_ids": sorted(runs),
        "compared_with": str(old.origin) if old else None,
        "passed": all(r["pass"] for r in results),
        "checks": results,
        "changes": changed,
    }


def label(cls: str, use: str) -> str:
    return cls if use == "main" else f"{cls} (optimizer)"


def matrix_problem(d: dict[str, Any], what: str) -> str | None:
    rows = {r["class_code"]: r for r in d["rows"]}
    unit = str(d["provenance"].get("units", ""))
    if not unit.startswith(what):
        return f"the {what} file holds the {unit or 'unknown'}"
    try:
        m = [[float(rows[a][b]) for b in rows] for a in rows]
    except (KeyError, TypeError, ValueError):
        return f"the {what} has an empty cell"
    n = range(len(m))
    if any(abs(m[i][j] - m[j][i]) > 1e-9 for i in n for j in n):
        return f"the {what} is not symmetric"
    if what == "correlation" and any(abs(m[i][i] - 1) > 1e-9 for i in n):
        return "a class's correlation with itself is not 1"
    return None if smallest_eigenvalue_is_positive(m) else f"the {what} is not positive definite"


# ── the report ───────────────────────────────────────────────────────────────────────────────


def report(method: dict[str, Any], s: Set, c: dict[str, Any]) -> str:
    draft = method["status"] != "approved"
    out = [f"# Capital market assumptions for {s.origin}", ""]
    if draft:
        out += ["> **The method is a draft. These figures are not for any client.**", ""]
    elif s.release() is None:
        out += ["> **Not released. These figures are not for any client until they are.**", ""]
    kinds = sorted({str(r["provenance"]) for r in s.rows()})
    out += table(
        ["", ""],
        [
            ["Model", c["model"]],
            ["Configuration", f"`{c['config_hash']}`"],
            ["Run", ", ".join(f"`{r}`" for r in c["run_ids"])],
            ["Made", " and ".join(kinds)],
            ["Read from fafnir", s.doc["saved_on"]],
            ["Compared with", c["compared_with"] or "Nothing: this is the first set"],
            [
                "Checks",
                "All passed" if c["passed"] else f"{sum(not r['pass'] for r in c['checks'])} did not pass",
            ],
        ],
        left=2,
    )
    out += ["## T-1 The figures", ""]
    out += ["In percent a year, over 10 years. Costs, tax and inflation are not taken off.", ""]
    rows = []
    for cls, use, calc in reads(method):
        r = s.row(cls, calc)
        if r is None:
            rows.append([label(cls, use), calc, *["None"] * 5])
            continue
        low, high = (None if r[k] is None else float(r[k]) for k in ("outcome_p05", "outcome_p95"))
        three = [
            None if r[k] is None else float(r[k])
            for k in ("exp_return_geo", "exp_return_arith", "volatility")
        ]
        rows.append([label(cls, use), calc, *map(pct, three), pct(low), pct(high)])
    out += table(
        ["Class", "Calculation", "Compound", "Arithmetic", "Volatility", "Low", "High"], rows, left=2
    )
    out += [
        "Low and High are the range for the yearly compound result, nine times in ten, by chance alone.",
        "",
    ]
    out += ["## T-2 The checks", ""]
    found = {(r["check"], r["class"]): r["pass"] for r in c["checks"]}
    cell = {True: "Pass", False: "**No**", None: ""}
    rows = [
        [of, *(cell[found.get((k, of))] for k in CHECKS)]
        for of in dict.fromkeys(r["class"] for r in c["checks"])
    ]
    out += table(["", *CHECKS.values()], rows, left=len(CHECKS) + 1)
    out += ["An empty cell means that the check does not apply. `check.json` holds what each one found.", ""]
    if not c["passed"]:
        out += ["What did not pass:", ""]
        out += [
            f"- **{CHECKS[r['check']]}, {r['class']}:** {r['result']}." for r in c["checks"] if not r["pass"]
        ]
        out += [""]
    if c["changes"]:
        out += [f"## T-3 What changed since {c['compared_with']}", "", "In points of 10-year return.", ""]
        for m in c["changes"]:
            if m["move"] is None:
                out += [f"**{label(m['class'], m['use'])}:** {m['why']}.", ""]
                continue
            shown = [p for p in m["parts"] if abs(p["points"]) >= 0.005]
            split = ", ".join(f"{p['part']} {p['points']:+.2f}" for p in shown) or "No part moved"
            out += [f"**{label(m['class'], m['use'])}: {pts(m['compound'])} compound, "
                    f"{pts(m['arithmetic'])} arithmetic.** {split}."]  # fmt: skip
            skip = (DETAILS["modified_duration"], DETAILS["yield_one_year_shorter"])
            skip += (DETAILS["real_yield_one_year_shorter"],)
            details = [d for d in m["details"] if d["from"] is not None and d["detail"] not in skip]
            seen = [
                f"{d['detail']} {pct(d['from'])}% to {pct(d['to'])}%"
                for d in details
                if abs(d["to"] - d["from"]) > 5e-5
            ]
            out += [f"Behind it: {'; '.join(seen)}.", ""] if seen else [""]
    out += ["## T-4 Stated assumptions", "", "These were chosen, not measured.", ""]
    out += table(
        ["Assumption", "Classes", "Value", "Source", "Last reviewed"],
        [
            [a["name"], ", ".join(a.get("classes", [])) or "all", a["value"], a["source"], a["reviewed_on"]]
            for a in method["assumption"]
        ],
        left=5,
    )
    out += ["## T-5 The parts of each figure", ""]
    out += ["Percent a year, over 10 years, as stored. The parts add up before compounding.", ""]
    for cls, use, calc in reads(method):
        if r := s.row(cls, calc):
            main, beside = parts(r)
            text = ", ".join(f"{PARTS.get(k, k)} {pct(v)}" for k, v in main.items())
            shown = {k: f"{v:.2f} years" if k == "modified_duration" else pct(v) for k, v in beside.items()}
            more = ", ".join(f"{DETAILS[k]} {v}" for k, v in shown.items())
            out += [f"- **{label(cls, use)}:** {text}." + (f" Beside them: {more}." if more else "")]
    p = s.correlation["provenance"]
    codes = [r["class_code"] for r in s.correlation["rows"]]
    out += ["", "## T-6 Correlations", ""]
    out += [
        f"Derived by fafnir from its covariance `{p.get('series_code')}`, over {p.get('n_months')} months.",
        "",
    ]
    out += table(
        ["", *codes],
        [[r["class_code"], *(f"{float(r[k]):.2f}" for k in codes)] for r in s.correlation["rows"]],
    )
    notes = {
        n
        for f in s.doc["files"]
        if f.endswith(".json")
        for n in read_json(s.folder / f)["provenance"].get("notes", [])
    }
    out += ["## Limits of these figures", "", *(f"- {x}" for x in LIMITATIONS)]
    out += [*(f"- No figure for {k.replace('/', ', ')}: {v}" for k, v in s.doc["absent"].items())]
    out += [*(f"- fafnir says: {n}" for n in sorted(notes)), ""]
    return "\n".join(out)


def cmd_method(args: argparse.Namespace) -> int:
    m = read_method(args.method)
    print(f"{args.method}: {model_name(m)}, {m['status']}, {len(m['class'])} classes, "
          f"{len(m['assumption'])} stated assumptions")  # fmt: skip
    if m["status"] == "approved":
        on = m["approval"]["approved_on"]
        print(f"Approved on {on}; review it by {year_after(on)}")
    return 0


def in_use(path: Path | None, first: bool, before: dt.date) -> Set | None:
    if first == bool(path):
        raise CmaError("give --previous, the set in use, or --first when there is none", 2)
    if path is None:
        return None
    s = Set(path)
    s.released()
    if s.origin >= before:
        raise CmaError(f"the set in use is of {s.origin}, not before {before}")
    return s


def cmd_check(args: argparse.Namespace) -> int:
    method, s = read_method(args.method), Set(args.set)
    if s.release():
        raise CmaError(f"{args.set} was released already; its checks are part of the release")
    old = in_use(args.previous, args.first, s.origin)
    c = check_set(method, s, old)
    write_json(args.set / "check.json", c)
    (args.set / "check.md").write_text(report(method, s, c), encoding="utf-8")
    for r in c["checks"]:
        if not r["pass"]:
            print(f"NO   {CHECKS[r['check']]}, {r['class']}: {r['result']}")
    done = sum(r["pass"] for r in c["checks"])
    print(f"{done} of {len(c['checks'])} results passed. Written: {args.set / 'check.md'}")
    return 0 if c["passed"] else 1


# ── release ──────────────────────────────────────────────────────────────────────────────────


def read_note(path: Path) -> dict[str, Any]:
    n = read_toml(path)
    if n.get("schema") != NOTE_SCHEMA:
        raise CmaError(f"{path.name}: schema must be {NOTE_SCHEMA}", 2)
    need(n, path.name, summary=str, prepared_by=str, reviewed_by=str, released_by=str)
    need(n, path.name, prepared_on=dt.date, reviewed_on=dt.date, released_on=dt.date, source_checks=list)
    if len(n["source_checks"]) < 2 or not all(isinstance(x, str) and x.strip() for x in n["source_checks"]):
        raise CmaError(
            f"{path.name}: source_checks needs the two figures the reviewer compared with the source", 2
        )
    if any("REPLACE" in x for x in n["source_checks"]):
        raise CmaError(f"{path.name}: source_checks is not filled in", 2)
    for r in n.get("reason", []):
        need(r, f"{path.name} [[reason]]", **{"class": str}, why=str)
    for r in n.get("accepted", []):
        need(r, f"{path.name} [[accepted]]", **{"class": str}, check=str, why=str)
        if r["check"] not in CHECKS:
            raise CmaError(f"{path.name}: no check is called {r['check']}: {', '.join(CHECKS)}", 2)
        if r["check"] in NEVER_ACCEPTED:
            raise CmaError(
                f"{path.name}: a failure of {CHECKS[r['check']]} is an error, and cannot be accepted"
            )
    return n


def refusals(method: dict[str, Any], s: Set, c: dict[str, Any], n: dict[str, Any]) -> list[str]:
    """Every reason the firm's policy gives against this release."""
    out = []
    released, limit = n["released_on"], add_months(s.origin, MONTHS_IN_USE)
    if method["status"] != "approved":
        out.append("the method is a draft; the COO approves it first")
    else:
        approved = method["approval"]["approved_on"]
        if released < approved:
            out.append(f"the method was approved on {approved}, after the release")
        if released > year_after(approved):
            out.append(
                f"the method was approved on {approved}, more than {METHOD_MONTHS} months before; review it"
            )
    try:
        later_or_other(n["prepared_by"], n["prepared_on"], n["reviewed_by"], n["reviewed_on"], "the set")
    except CmaError as exc:
        out.append(str(exc))
    if n["prepared_on"] < dt.date.fromisoformat(s.doc["saved_on"]):
        out.append(f"prepared on {n['prepared_on']}, before the files were saved on {s.doc['saved_on']}")
    if released < n["reviewed_on"]:
        out.append(f"released on {released}, before the review on {n['reviewed_on']}")
    if released > today():
        out.append(f"the release date, {released}, has not come")
    if released > limit:
        out.append(f"the figures are of {s.origin}, too old to use after {limit}")
    if c["run_ids"] and len(c["run_ids"]) > 1:
        out.append("the files come from more than one run")
    reasons = {r["class"] for r in n.get("reason", [])}
    accepted = {(r["check"], r["class"]) for r in n.get("accepted", [])}
    for r in (r for r in c["checks"] if not r["pass"]):
        cls = r["class"].removesuffix(" (optimizer)")
        if r["check"] == "change_explained":
            if cls not in reasons:
                out.append(f"{r['class']} moved by {r['result'].split(';')[0]}, and the note gives no reason")
        elif (r["check"], r["class"]) not in accepted:
            out.append(f"{CHECKS[r['check']]}, {r['class']}: {r['result']}")
    big = [m for m in c["changes"] if m["move"] is not None and abs(m["move"]) > NEEDS_COO]
    if big:
        coo = n.get("coo") or {}
        names = ", ".join(label(m["class"], m["use"]) for m in big)
        try:
            need(coo, "the note's [coo]", approved_by=str, approved_on=dt.date)
            if not n["prepared_on"] <= coo["approved_on"] <= released:
                out.append(
                    f"the COO's approval, {coo['approved_on']}, is not between preparation and release"
                )
        except CmaError as exc:
            out.append(f"{names} moved by more than one point, so the COO approves the set first: {exc}")
    return out


def cmd_release(args: argparse.Namespace) -> int:
    method, s, n = read_method(args.method), Set(args.set), read_note(args.note)
    if s.release():
        raise CmaError(f"{args.set} was released already")
    old = in_use(args.previous, args.first, s.origin)
    c = check_set(method, s, old)
    if why := refusals(method, s, c, n):
        for w in why:
            print(f"REFUSED  {w}", file=sys.stderr)
        raise CmaError(f"{args.set} was not released: {len(why)} reason{'s' if len(why) > 1 else ''}")
    late = weekdays_after(add_months(s.origin, 0), n["released_on"]) > RELEASE_WEEKDAYS
    write_json(args.set / "check.json", c)
    keep = {k: (str(v) if isinstance(v, dt.date) else v) for k, v in n.items() if k not in ("schema", "coo")}
    if n.get("coo"):
        keep["coo"] = {k: str(v) for k, v in n["coo"].items()}
    r = {
        "schema": RELEASE_SCHEMA,
        "date": str(s.origin),
        "usable_until": str(add_months(s.origin, MONTHS_IN_USE)),
        "model": c["model"],
        "config_hash": c["config_hash"],
        "run_id": c["run_ids"][0],
        "replaces": str(old.origin) if old else None,
        "late": late,
        **keep,
        "method": {"sha256": method["sha256"], **{k: str(v) for k, v in method["approval"].items()}},
        "note_sha256": sha(args.note),
        "check_sha256": sha(args.set / "check.json"),
        "files": s.doc["files"],
    }
    write_json(args.set / "release.json", r)
    (args.set / "check.md").write_text(report(method, s, c), encoding="utf-8")
    (args.set / "release.md").write_text(release_text(r, c), encoding="utf-8")
    print(
        f"Released {c['model']} of {s.origin}, in use until the next set and never after {r['usable_until']}"
    )
    if late:
        print(
            "Late: more than 10 weekdays after the month-end. Unless holidays explain it, log an exception."
        )
    return 0


def release_text(r: dict[str, Any], c: dict[str, Any]) -> str:
    out = [f"# Release note: capital market assumptions for {r['date']}", "", r["summary"].strip(), ""]
    m = r["method"]
    rows = [
        ["Model", f"{r['model']}, configuration `{r['config_hash']}`"],
        ["Run", f"`{r['run_id']}`"],
        ["Method approved", f"{m['approved_by']}, {m['approved_on']}. {m['record']}"],
        ["Prepared", f"{r['prepared_by']}, {r['prepared_on']}"],
        ["Reviewed", f"{r['reviewed_by']}, {r['reviewed_on']}"],
        [
            "COO's approval",
            f"{r['coo']['approved_by']}, {r['coo']['approved_on']}" if "coo" in r else "Not needed",
        ],
        ["Released", f"{r['released_by']}, {r['released_on']}" + (" (late)" if r["late"] else "")],
        ["Replaces", r["replaces"] or "Nothing: this is the first set"],
        ["May be used until", f"The next release, and never after {r['usable_until']}"],
    ]
    out += table(["", ""], rows, left=2)
    out += ["## Compared with the source by the reviewer", "", *(f"- {x}" for x in r["source_checks"]), ""]
    if r.get("reason"):
        by = {m["class"]: pts(m["move"]) + " points" for m in c["changes"] if m["move"] is not None}
        out += ["## Why figures moved", ""]
        out += [f"- **{x['class']}** ({by.get(x['class'], 'new')}): {x['why']}" for x in r["reason"]] + [""]
    if r.get("accepted"):
        out += ["## Checks accepted without passing", ""]
        out += [f"- **{CHECKS[x['check']]}, {x['class']}:** {x['why']}" for x in r["accepted"]] + [""]
    out += [
        "## Files",
        "",
        *table(["File", "SHA-256"], [[k, f"`{v}`"] for k, v in r["files"].items()], left=2),
    ]
    return "\n".join(out)


# ── the monthly check ────────────────────────────────────────────────────────────────────────

LOG = ("checked_on", "month_end", "set_in_use", "model", "run_id", "class", "move_points", "action")


def cmd_watch(args: argparse.Namespace) -> int:
    method, s = read_method(args.method), Set(args.set)
    s.released()
    if args.date <= s.origin:
        raise CmaError(f"{args.date} is not after the set in use, of {s.origin}")
    if s.doc["model"] != model_name(method):
        raise CmaError(f"the set in use is {s.doc['model']}, and the method file {model_name(method)}")
    done = list(csv.DictReader(io.StringIO(args.log.read_text("utf-8")))) if args.log.is_file() else []
    if any(r["month_end"] == str(args.date) and r["set_in_use"] == str(s.origin) for r in done):
        raise CmaError(f"{args.log} already has {args.date} against the set of {s.origin}")
    new: dict[tuple[str, str], dict[str, Any]] = {}
    missing = []
    for cls, use, calc in reads(method):
        try:
            doc = duk(args.duk, cma_args(method, cls, calc, args.date, f"{USED}y"), args.timeout)
            (row,) = [r for r in cma_rows(doc, cls) if r["horizon_years"] == USED]
        except CmaError as exc:
            if exc.code == 2:
                raise
            missing.append(f"{label(cls, use)}: {exc}")
            continue
        if (row["method"], row["config_hash"]) != (calc, method["model"]["config_hash"]):
            raise CmaError(
                f"{label(cls, use)}: {row['method']}, configuration {row['config_hash']}: not the method's"
            )
        if str(row["origin_date"]) != str(args.date):
            raise CmaError(f"{label(cls, use)}: served {row['origin_date']}, not {args.date}")
        new[cls, calc] = row
    runs = {r["run_id"] for r in new.values()}
    if len(runs) > 1:
        raise CmaError("the figures come from more than one run; ask again")
    got = [m for m in moves(method, s, lambda c, k: new.get((c, k))) if m["move"] is not None]
    if not got:
        raise CmaError(f"no figures for {args.date}: {missing[0] if missing else 'nothing to compare'}")
    top = max(got, key=lambda m: abs(m["move"]))
    start = abs(top["move"]) > NEEDS_COO
    action = "release a new set" if start else "none"
    if missing:
        action += f"; no figure for {len(missing)}"
    line = dict(
        zip(
            LOG,
            (
                str(today()),
                str(args.date),
                str(s.origin),
                model_name(method),
                next(iter(runs)),
                label(top["class"], top["use"]),
                f"{top['move'] * 100:+.2f}",
                action,
            ),
            strict=True,
        )
    )
    args.log.parent.mkdir(parents=True, exist_ok=True)
    fresh = not args.log.is_file()
    with args.log.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, LOG, lineterminator="\n")
        if fresh:
            w.writeheader()
        w.writerow(line)
    print(f"{args.date}: the largest move since {s.origin} is {line['class']}, {line['move_points']} points")
    for m in missing:
        print(f"No figure for {m}")
    print("More than one point: release a new set from this month-end." if start else "The set in use stays.")
    if args.date > add_months(s.origin, MONTHS_IN_USE):
        print(f"The set in use could not be used after {add_months(s.origin, MONTHS_IN_USE)}.")
    return 0


# ── the command line ─────────────────────────────────────────────────────────────────────────


def day(text: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date like 2030-06-28") from exc


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cma_set.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)

    def add(name: str, func: Any, text: str, *, folder: bool = True, online: bool = False) -> Any:
        s = sub.add_parser(name, help=text)
        s.add_argument("--method", type=Path, required=True, help="the firm's method file (method.toml)")
        if folder:
            s.add_argument("--set", type=Path, required=True, help="the folder of the set")
        if online:
            s.add_argument("--duk", default="duk")
            s.add_argument("--timeout", type=int, default=120, help="seconds for each read")
        s.set_defaults(func=func)
        return s

    def previous(s: Any) -> None:
        s.add_argument("--previous", type=Path, help="the folder of the set in use")
        s.add_argument("--first", action="store_true", help="there is no set in use")

    add("method", cmd_method, "check the method file", folder=False)
    s = add("save", cmd_save, "save a month-end's figures as fafnir serves them", folder=False, online=True)
    s.add_argument("--date", type=day, required=True, help="the month's last trading day")
    s.add_argument("--out", type=Path, required=True, help="a new folder")
    previous(add("check", cmd_check, "run the eight checks and split each change into its parts"))
    s = add("release", cmd_release, "release the set, or say why not")
    s.add_argument("--note", type=Path, required=True, help="the release note (release-note.toml)")
    previous(s)
    s = add("watch", cmd_watch, "compare a later month-end with the set in use", online=True)
    s.add_argument("--date", type=day, required=True, help="the month's last trading day")
    s.add_argument("--log", type=Path, required=True, help="the monthly log (checks.csv)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except CmaError as exc:
        print(f"cma_set.py: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
