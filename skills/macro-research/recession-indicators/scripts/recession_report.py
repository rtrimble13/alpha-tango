#!/usr/bin/env python3
"""Stated rules, checks and tables for recession-indicators (Section I of the skill).

It reads the saved answers of ``duk macro ... --json`` (or of the fafnir MCP tools that
wrap the same reads) and writes one JSON summary and, on request, its Markdown tables.
It computes only rules with no estimated parameter, each from values of one as-of read,
so from one vintage set:

- the Sahm rule from ``UNRATE`` (Sahm 2019): the three-month average less the lowest
  three-month average of the previous twelve months, against 0.50 percentage point;
- the four-week average of initial claims;
- the runs of inversion of ``T10Y3M``, ``T10Y2Y`` and ``T10YFF``.

Everything else is carried as stored: the composites, the filtered regime probability,
the recession labels with fafnir's flags, and the registry's measured leads and lags. It
computes no probability and no label date. A read that is not the one asked for (another
as-of date, latest for as-of, a bare read, a truncated answer, a row available on or
after the as-of date) is refused.

Usage:

    python scripts/recession_report.py --as-of 2026-12-24 --reads reads/ \
        --out summary.json [--tables tables.md] \
        [--composites-missing REASON] [--regime-missing REASON]

``--reads`` is a directory holding ``UNRATE.json``, ``ICSA.json``, ``T10Y3M.json``,
``T10Y2Y.json``, ``T10YFF.json``, ``USREC.json`` and ``series.json``; where they could be
read, ``composites.json`` and ``regime.json``; and, only when the user asked for the
cross-check, ``SAHMREALTIME.vendor.json``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

SCHEMA = "recession-indicators/1.0"
SKILL_VERSION = "0.1.0"
AS_OF_LABEL = "as known before the session of {}"
LATEST_LABEL = "LATEST (REVISED): today's knowledge of the whole history, not what was known on any past date"
NEXT_SESSION_RULE = "a value published on day d is used only for a session after d"
SPREADS = ("T10Y3M", "T10Y2Y", "T10YFF")
SAHM_THRESHOLD = Fraction(1, 2)
#: T-4 lists runs of at least this many daily observations, about one month of trading.
LISTED_RUN = 21
#: A run holding a hole longer than this many calendar days is marked.
RUN_HOLE_DAYS = 7
REGIME_LABEL = "filtered probability; not a forecast"


class ReportError(ValueError):
    """The reads cannot be reported as given; the message says why."""


# --------------------------------------------------------------------------- #
# Reads
# --------------------------------------------------------------------------- #
def load_json(path: Path) -> dict:
    if not path.is_file():
        raise ReportError(f"{path}: missing; save this read first (Section 2 of SKILL.md)")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReportError(f"{path}: not JSON ({exc}); the read failed or was cut short") from exc
    if not isinstance(doc, dict) or "lineage" not in doc or "rows" not in doc:
        raise ReportError(f"{path}: not a duk macro JSON answer (no lineage and rows)")
    if doc.get("truncated"):
        raise ReportError(f"{path}: the answer was truncated; narrow the range or raise the limit")
    return doc


def load_read(path: Path, read: str) -> dict:
    doc = load_json(path)
    if doc["lineage"].get("stored") is False:
        raise ReportError(f"{path}: live vendor data, not fafnir's; it is never a figure here")
    if doc["lineage"].get("read") != read:
        raise ReportError(f"{path}: expected the {read} read, found {doc['lineage'].get('read')!r}")
    return doc


def check_when(doc: dict, as_of: str | None, name: str) -> None:
    """The read is as of ``as_of``, or latest when that is None, and nothing in it was
    unknown then (fafnir ADR 0032 section 3: ``available_on`` before the date)."""
    lineage = doc["lineage"]
    if str(lineage.get("requested", "")).startswith("none"):
        raise ReportError(f"{name}: a bare read, latest by default; say --as-of DATE or --latest")
    want = as_of or "latest"
    if lineage.get("as_of") != want:
        raise ReportError(f"{name}: read as of {lineage.get('as_of')!r}, not {want!r}")
    if as_of is None:
        return
    for row in doc["rows"]:
        if row.get("available_on") and row["available_on"] >= as_of:
            raise ReportError(
                f"{name}: {row['code']} {row['obs_date']} became available on {row['available_on']}, "
                f"which is not before {as_of}: the read is not point in time"
            )


def load_values(path: Path, as_of: str | None, codes: list[str] | None, panel: str | None = None) -> dict:
    doc = load_read(path, "panel_indicators")
    check_when(doc, as_of, path.name)
    args = doc["lineage"].get("args", {})
    want = {"panel": panel, "transform": "level", "grid": "native"}
    if codes is not None:
        want["codes"] = codes
    for key, value in want.items():
        if args.get(key) != value:
            raise ReportError(f"{path.name}: {key} is {args.get(key)!r}, not {value!r}")
    doc["rows"].sort(key=lambda r: (r["code"], r["obs_date"]))
    return doc


def text(value: Fraction | None, places: int = 4) -> str | None:
    """A computed figure as decimal text, rounded for the summary only."""
    if value is None:
        return None
    return str(round(Decimal(value.numerator) / Decimal(value.denominator), places))


def vintage(row: dict) -> dict:
    return {k: row.get(k) for k in ("available_on", "realtime_start", "vintage_source")}


def flags_of(rows: list[dict]) -> list[str]:
    return [k for k in ("strict_gap", "dated_by_rule", "hindsight") if any(r.get(k) for r in rows)]


# --------------------------------------------------------------------------- #
# The Sahm rule
# --------------------------------------------------------------------------- #
def month_back(month: dt.date, n: int) -> dt.date:
    index = month.year * 12 + month.month - 1 - n
    return dt.date(index // 12, index % 12 + 1, 1)


def three_month_average(rates: dict[dt.date, Fraction], month: dt.date) -> Fraction | None:
    """The mean of the month and the two before it, or None if any has no value."""
    window = [rates.get(month_back(month, i)) for i in range(3)]
    return None if any(v is None for v in window) else sum(window) / 3


def sahm_at(rates: dict[dt.date, Fraction], month: dt.date) -> dict:
    """The Sahm indicator for ``month``: its three-month average less the lowest of the
    twelve before it. Where some of the twelve cannot be computed, the lowest is taken
    over the rest, which can only be as low or higher, so the figure is a lower bound."""
    current = three_month_average(rates, month)
    earlier = {m: three_month_average(rates, m) for m in (month_back(month, i) for i in range(1, 13))}
    known = {m: v for m, v in earlier.items() if v is not None}
    if current is None or not known:
        return {"month": month.isoformat(), "indicator": None, "averages_known": len(known)}
    low = min(known.values())
    return {
        "month": month.isoformat(),
        "indicator": current - low,
        "average": current,
        "low": low,
        "low_month": max(m for m, v in known.items() if v == low).isoformat(),
        "averages_known": len(known),
    }


def rate_that_would_signal(rates: dict[dt.date, Fraction], month: dt.date, average: Fraction) -> dict | None:
    """With exactly one month missing from the averages of the twelve before ``month``,
    the highest rate that month could have had and still have made the rule signal."""
    target = 3 * (average - SAHM_THRESHOLD)  # the sum of a three-month window at the threshold
    missing, highest = set(), None
    for i in range(1, 13):
        window = [month_back(month, i + j) for j in range(3)]
        gone = [m for m in window if rates.get(m) is None]
        missing.update(gone)
        if len(gone) == 1:
            rate = target - sum(rates[m] for m in window if m not in gone)
            highest = rate if highest is None else max(highest, rate)
    if len(missing) != 1 or highest is None:
        return None
    return {"month": missing.pop().isoformat(), "rate_at_or_below": text(highest, 2)}


def sahm_block(doc: dict) -> dict:
    block: dict[str, Any] = {
        "series": "UNRATE",
        "formula": "three-month average less the lowest three-month average of the previous 12 months",
        "threshold": "0.50",
        "units": "percentage points",
        "reference": "Sahm (2019), Direct Stimulus Payments to Individuals, The Hamilton Project",
        "threshold_note": "the 0.50 threshold was calibrated on revised data",
    }
    rows = doc["rows"]
    if not rows:
        return {**block, "status": "not_computed", "reason": "no unemployment rate was known"}
    rates = {
        dt.date.fromisoformat(r["obs_date"]): Fraction(r["value"]) for r in rows if r.get("value") is not None
    }
    last = rows[-1]
    month = dt.date.fromisoformat(last["obs_date"])
    now = sahm_at(rates, month)
    first = dt.date.fromisoformat(rows[0]["obs_date"])
    span = [month_back(month, i) for i in range(15)]
    if first > span[-1]:
        raise ReportError(f"UNRATE.json starts on {first}; the rule for {month} needs {span[-1]} on")
    used = [r for r in rows if dt.date.fromisoformat(r["obs_date"]) in span]
    block["months_without_a_value"] = sorted(m.isoformat() for m in span if rates.get(m) is None)
    block["flags"] = flags_of(used)
    if now["indicator"] is None:
        reason = f"the three-month average for {month} is not known"
        if now["averages_known"] == 0:
            reason = "no three-month average of the previous 12 months is known"
        return {**block, "status": "not_computed", "month": month.isoformat(), "reason": reason}
    exact = now["indicator"]
    rounded = round(Decimal(exact.numerator) / Decimal(exact.denominator), 2)
    block |= {
        "status": "computed",
        "month": now["month"],
        "latest_rate": last["value"],
        **vintage(last),
        "average": text(now["average"]),
        "low": text(now["low"]),
        "low_month": now["low_month"],
        "averages_known": now["averages_known"],
        "indicator": text(exact),
        "lower_bound": now["averages_known"] < 12,
        "signal": exact >= SAHM_THRESHOLD,
        "signal_if_rounded_to_two_places": rounded >= Decimal("0.50"),
    }
    if block["lower_bound"] and not block["signal"]:
        block["would_signal_if"] = rate_that_would_signal(rates, month, now["average"])
    history = []
    for i in range(11, -1, -1):
        m = month_back(month, i)
        if month_back(m, 14) < first:
            continue  # its window starts before the read does
        h = sahm_at(rates, m)
        history.append({**{k: h[k] for k in ("month", "averages_known")}, "indicator": text(h["indicator"])})
    block["recent"] = history
    block["recent_note"] = "every month recomputed on the one vintage set of this read, not as first known"
    return block


def cross_check(path: Path, sahm: dict) -> dict:
    """FRED's SAHMREALTIME beside the skill's figure: live vendor data, asked for by the
    user, never a figure of the analysis (alpha-tango ADR 0003, decision 2)."""
    base = {"series": "SAHMREALTIME", "label": "live vendor data from FRED, not point in time"}
    if not path.is_file():
        command = "duk -S fred macro obs SAHMREALTIME --latest --json"
        return {**base, "status": "not_run", "command": command}
    doc = load_json(path)
    if doc["lineage"].get("stored") is not False:
        raise ReportError(f"{path.name}: expected a duk vendor-mode read (-S fred)")
    row = next((r for r in doc["rows"] if r["obs_date"] == sahm.get("month")), None)
    out = {**base, "status": "run", "month": sahm.get("month"), "vendor_value": row and row["value"]}
    if row and row["value"] is not None and sahm["status"] == "computed":
        out["difference"] = str(round(Decimal(sahm["indicator"]), 2) - Decimal(row["value"]))
    return out


# --------------------------------------------------------------------------- #
# Initial claims
# --------------------------------------------------------------------------- #
def four_week_average(values: dict[dt.date, Fraction], week: dt.date) -> Fraction | None:
    window = [values.get(week - dt.timedelta(weeks=i)) for i in range(4)]
    return None if any(v is None for v in window) else sum(window) / 4


def claims_block(doc: dict) -> dict:
    block: dict[str, Any] = {
        "series": "ICSA",
        "formula": "mean of the latest four weekly values, all of one vintage set",
    }
    rows = doc["rows"]
    if not rows:
        return {**block, "status": "not_computed", "reason": "no week of claims was known"}
    last = rows[-1]
    week = dt.date.fromisoformat(last["obs_date"])
    values = {
        dt.date.fromisoformat(r["obs_date"]): Fraction(r["value"]) for r in rows if r.get("value") is not None
    }
    average = four_week_average(values, week)
    block["flags"] = flags_of(rows[-4:])
    if average is None:
        gap = "strict_gap" in block["flags"]
        reason = (
            "only a lag rule dates the latest weeks" if gap else "one of the latest four weeks has no value"
        )
        return {**block, "status": "not_computed", "week": last["obs_date"], "reason": reason}
    year_ago = four_week_average(values, week - dt.timedelta(weeks=52))
    return block | {
        "status": "computed",
        "week": last["obs_date"],
        "latest": last["value"],
        **vintage(last),
        "average": text(average, 2),
        "average_week_earlier": text(four_week_average(values, week - dt.timedelta(weeks=1)), 2),
        "average_52_weeks_earlier": text(year_ago, 2),
        "change_52_weeks_pct": text(100 * (average / year_ago - 1), 2) if year_ago else None,
    }


# --------------------------------------------------------------------------- #
# The term spreads
# --------------------------------------------------------------------------- #
def inversion_runs(rows: list[dict]) -> list[dict]:
    """Runs of consecutive observations below zero. Zero is not inverted. A row with no
    value neither ends nor extends a run; a hole of more than a week in one is marked."""
    runs: list[dict] = []
    run: list[dict] = []
    for row in [r for r in rows if r.get("value") is not None] + [None]:
        if row is not None and Decimal(row["value"]) < 0:
            run.append(row)
            continue
        if run:
            dates = [dt.date.fromisoformat(r["obs_date"]) for r in run]
            low = min(run, key=lambda r: Decimal(r["value"]))
            holes = [(b - a).days for a, b in zip(dates, dates[1:], strict=False)]
            runs.append(
                {
                    "start": run[0]["obs_date"],
                    "end": run[-1]["obs_date"],
                    "observations": len(run),
                    "calendar_days": (dates[-1] - dates[0]).days + 1,
                    "lowest": low["value"],
                    "lowest_date": low["obs_date"],
                    "holds_a_hole": max(holes, default=0) > RUN_HOLE_DAYS,
                    "open": row is None,
                }
            )
        run = []
    return runs


def spread_block(code: str, doc: dict, spec: dict) -> dict:
    rows = doc["rows"]
    known = [r for r in rows if r.get("value") is not None]
    block = {
        "code": code,
        "title": spec.get("title"),
        "derivation": spec.get("derivation"),
        "rows_without_a_value": len(rows) - len(known),
        "flags": flags_of(rows),
    }
    if not known:
        return {**block, "status": "not_known"}
    last, runs = known[-1], inversion_runs(rows)
    value = Decimal(last["value"])
    return block | {
        "status": "known",
        "value": last["value"],
        "obs_date": last["obs_date"],
        **vintage(last),
        "derivation_version": last.get("derivation_version"),
        "condition": "inverted" if value < 0 else "zero" if value == 0 else "not inverted",
        "history_from": known[0]["obs_date"],
        "current_run": runs[-1] if runs and runs[-1]["open"] else None,
        "last_inverted_on": runs[-1]["end"] if runs else None,
        "inverted_observations": sum(r["observations"] for r in runs),
        "observations": len(known),
        "runs": runs,
    }


# --------------------------------------------------------------------------- #
# Stored series: composites, regime, labels, leads and lags
# --------------------------------------------------------------------------- #
def composites_block(doc: dict | None, missing: str | None, specs: dict) -> dict:
    if doc is None:
        return {"status": "not_available", "reason": missing or "no composites read was given", "series": []}
    out = []
    for code in doc["lineage"].get("series") or []:
        rows = [r for r in doc["rows"] if r["code"] == code]
        if not rows:
            out.append({"code": code, "status": "no_observation"})
            continue
        last, before = rows[-1], rows[-2] if len(rows) > 1 else {}
        gap = "excluded_lag_rule" if last.get("strict_gap") else "no_value"
        change = None
        if last.get("value") is not None and before.get("value") is not None:
            change = str(Decimal(last["value"]) - Decimal(before["value"]))
        held = [r for r in rows if r.get("value") is not None]
        previous = {"month": held[-1]["obs_date"], "value": held[-1]["value"]} if held else None
        out.append(
            {
                "code": code,
                "status": "known" if last.get("value") is not None else gap,
                "month": last["obs_date"],
                "value": last.get("value"),
                "change": change,
                "previous_value": None if last.get("value") is not None else previous,
                **vintage(last),
                "derivation": specs.get(code, {}).get("derivation"),
                "derivation_version": last.get("derivation_version"),
                "flags": flags_of([last]),
            }
        )
    return {"status": "read", "series": out, "withheld": doc["lineage"].get("withheld") or []}


def regime_block(doc: dict | None, missing: str | None, as_of: str | None) -> dict:
    """The last run known at the date, as stored. Only the filtered probability for the
    run's reference month exists here; nothing is projected from it."""
    if doc is None:
        return {"status": "not_available", "reason": missing or "no regime read was given"}
    lineage = doc["lineage"]
    if lineage.get("probability") != REGIME_LABEL or lineage.get("path") != "run":
        raise ReportError("regime.json: expected the filtered probabilities of one run (--path run)")
    rows = doc["rows"]
    if not rows or len({(r["run_id"], r["as_of"], r["reference_month"]) for r in rows}) != 1:
        raise ReportError("regime.json: expected the rows of exactly one run")
    if as_of and rows[0]["as_of"] > as_of:
        raise ReportError(f"regime.json: the run is as of {rows[0]['as_of']}, after {as_of}")
    model = lineage.get("model") or {}
    return {
        "status": "read",
        "label": REGIME_LABEL,
        "model": model,
        "run_id": rows[0]["run_id"],
        "run_type": rows[0]["run_type"],
        "run_as_of": rows[0]["as_of"],
        "reference_month": rows[0]["reference_month"],
        "probabilities": {r["state"]: r["probability"] for r in rows},
    }


def labels_block(doc: dict) -> dict:
    """USREC's recessions with fafnir's flags. No date here is the skill's own."""
    rows = doc["rows"]
    known = [r for r in rows if r.get("value") is not None]
    recessions: list[dict] = []
    previous = None
    for r in rows:
        inside = r.get("value") is not None and Decimal(r["value"]) == 1
        if inside:
            if not previous:
                recessions.append({"first_month": r["obs_date"], "months": 0, "label_basis": set()})
            run = recessions[-1]
            run["last_month"] = r["obs_date"]
            run["months"] += 1
            run["label_basis"].add(r.get("label_basis"))
            run["hindsight"] = run.get("hindsight", False) or bool(r.get("hindsight"))
        previous = inside
    for run in recessions:
        run["label_basis"] = sorted(str(b) for b in run["label_basis"])
    unknown = [r["obs_date"] for r in rows if r.get("value") is None]
    return {
        "series": "USREC",
        "from": rows[0]["obs_date"] if rows else None,
        "latest_month": known[-1]["obs_date"] if known else None,
        "latest_label": known[-1]["value"] if known else None,
        "latest_basis": known[-1].get("label_basis") if known else None,
        "recessions": recessions,
        "months_hindsight": sum(bool(r.get("hindsight")) for r in rows),
        "months_not_known": {"count": len(unknown), "from": min(unknown), "to": max(unknown)}
        if unknown
        else {"count": 0},
        "note": "NBER announces a turn months after it happens; a recession not yet announced shows as 0",
    }


def lead_lag_block(series: dict) -> dict:
    """The registry's empirical classification records, as stored (fafnir ADR 0031)."""
    panels = {r["code"]: r["panel"] for r in series["rows"]}
    titles = {r["code"]: r["title"] for r in series["rows"]}
    if "classification" not in series:
        raise ReportError("series.json has no classification records; read it with --json (or details=true)")
    out = []
    for record in series["classification"]:
        if record["basis"] != "empirical" or not record.get("evidence"):
            continue
        evidence = record["evidence"]
        evidence = json.loads(evidence) if isinstance(evidence, str) else evidence
        out.append(
            {
                "code": record["code"],
                "title": titles.get(record["code"]),
                "panel": panels.get(record["code"]),
                "method": record["method"],
                **{k: evidence.get(k) for k in ("peaks_median", "peaks_n", "troughs_median", "troughs_n")},
            }
        )
    order = {"leading": 0, "coincident": 1, "lagging": 2}
    out.sort(key=lambda r: (order.get(r["panel"], 3), r["code"]))
    return {
        "label": "measured on revised data: evidence for a classification, not a dating method",
        "units": "months from the NBER turn; negative is a lead",
        "registry": "as it is now",
        "indicators": out,
    }


# --------------------------------------------------------------------------- #
# The summary
# --------------------------------------------------------------------------- #
def limitations(s: dict) -> list[str]:
    out = []
    if s["basis"]["as_of"] == "latest":
        out.append(LATEST_LABEL)
    sahm = s["sahm_rule"]
    if sahm["status"] != "computed":
        out.append(f"the Sahm rule is not computed: {sahm['reason']}")
    else:
        out.append(sahm["threshold_note"])
        if sahm["lower_bound"]:
            out.append(
                f"the Sahm figure is a lower bound: {sahm['averages_known']} of the 12 earlier averages are "
                f"known (no unemployment rate for {', '.join(sahm['months_without_a_value'])})"
            )
        if sahm["signal"] != sahm["signal_if_rounded_to_two_places"]:
            out.append("the Sahm signal changes if the figure is first rounded to two places")
    if s["initial_claims"]["status"] != "computed":
        out.append(f"the four-week average of claims is not computed: {s['initial_claims']['reason']}")
    for name in ("sahm_rule", "initial_claims"):
        if "dated_by_rule" in s[name].get("flags", []):
            out.append(f"{s[name]['series']}: some values are dated by a lag rule; their values are revised")
    for sp in s["term_spreads"]:
        if sp["status"] != "known":
            out.append(f"{sp['code']} was not known")
        elif sp["rows_without_a_value"]:
            out.append(f"{sp['code']}: {sp['rows_without_a_value']} dates have no value and are in no run")
    comp = s["composites"]
    if comp["status"] != "read":
        out.append(f"composites not available: {comp['reason']}")
    for w in comp.get("withheld", []):
        via = f" (through {', '.join(w['third_party_inputs'])})" if w.get("third_party_inputs") else ""
        out.append(f"{w['code']} is withheld by its licence{via}, not missing")
    for e in comp["series"]:
        if e["status"] == "excluded_lag_rule":
            out.append(f"{e['code']} is left out: its computation read values only a lag rule dates")
        if e["status"] in ("no_value", "no_observation"):
            out.append(f"{e['code']} has no value for its latest month")
        if "dated_by_rule" in e.get("flags", []):
            out.append(f"{e['code']} was computed from values a lag rule dates")
    if s["regime"]["status"] != "read":
        out.append(f"regime probability not available: {s['regime']['reason']}")
    labels = s["recession_labels"]
    if labels["months_hindsight"]:
        out.append(f"USREC: {labels['months_hindsight']} months are flagged hindsight, not known at the date")
    if labels["months_not_known"]["count"]:
        gone = labels["months_not_known"]
        out.append(f"USREC: no label known for {gone['count']} months, {gone['from']} to {gone['to']}")
    out.append("the leads and lags are medians over few turns, measured on revised data")
    return out


def build(
    reads: Path, as_of: str | None, composites_missing: str | None = None, regime_missing: str | None = None
) -> dict:
    series = load_read(reads / "series.json", "indicator_series")
    specs = {r["code"]: r for r in series["rows"]}
    used = {"series.json": series}
    for code in ("UNRATE", "ICSA", *SPREADS, "USREC"):
        name = f"{code}.json"
        used[name] = load_values(reads / name, as_of, [code])
    optional: dict[str, dict | None] = {"composites.json": None, "regime.json": None}
    for name, reason in (("composites.json", composites_missing), ("regime.json", regime_missing)):
        if not (reads / name).is_file():
            continue
        if reason:
            raise ReportError(f"{name} was saved and a reason for its absence given; not both")
        if name == "composites.json":
            optional[name] = load_values(reads / name, as_of, None, "composites")
        else:
            optional[name] = load_read(reads / name, "regime_probabilities")
            check_when(optional[name], as_of, name)
        used[name] = optional[name]
    modes = {d["lineage"]["real_time"] for d in used.values() if d["lineage"]["read"] == "panel_indicators"}
    if len(modes) != 1:
        raise ReportError(f"the reads mix real-time modes: {sorted(map(str, modes))}")
    sahm = sahm_block(used["UNRATE.json"])
    summary: dict[str, Any] = {
        "schema": SCHEMA,
        "generator": {"skill": "recession-indicators", "version": SKILL_VERSION},
        "basis": {
            "as_of": as_of or "latest",
            "label": AS_OF_LABEL.format(as_of) if as_of else LATEST_LABEL,
            "real_time": modes.pop(),
            "next_session_rule": NEXT_SESSION_RULE if as_of else None,
        },
        "sahm_rule": sahm,
        "sahm_cross_check": cross_check(reads / "SAHMREALTIME.vendor.json", sahm),
        "initial_claims": claims_block(used["ICSA.json"]),
        "term_spreads": [spread_block(c, used[f"{c}.json"], specs.get(c, {})) for c in SPREADS],
        "composites": composites_block(optional["composites.json"], composites_missing, specs),
        "regime": regime_block(optional["regime.json"], regime_missing, as_of),
        "recession_labels": labels_block(used["USREC.json"]),
        "lead_lag": lead_lag_block(series),
        "forecast": None,
    }
    summary["limitations"] = limitations(summary)
    summary["lineage"] = {name: doc["lineage"] for name, doc in used.items()}
    return summary


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #
def number(value: Any, places: int | None = None, signed: bool = False) -> str:
    """Display only: rounded to ``places`` and thousands separated. The JSON is exact."""
    if value is None:
        return "—"
    out = Decimal(str(value))
    if places is not None:
        out = round(out, places)
    return f"{out:{'+' if signed and out else ''},f}"


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def sahm_table(s: dict) -> list[str]:
    sahm = s["sahm_rule"]
    out = ["**T-1 The real-time Sahm rule.**"]
    if sahm["status"] != "computed":
        return [*out, f"Not computed: {sahm['reason']}."]
    bound = "at least " if sahm["lower_bound"] else ""
    rows = [
        ["Month", sahm["month"]],
        ["Unemployment rate that month", f"{sahm['latest_rate']}% (available {sahm['available_on']})"],
        ["Three-month average", number(sahm["average"], 2)],
        ["Lowest of the previous 12 averages", f"{number(sahm['low'], 2)} ({sahm['low_month']})"],
        ["Averages known, of 12", sahm["averages_known"]],
        ["Indicator (percentage points)", bound + number(sahm["indicator"], 2, signed=True)],
        ["Threshold", sahm["threshold"]],
        ["At or above the threshold", "yes" if sahm["signal"] else "no"],
    ]
    if sahm.get("would_signal_if"):
        w = sahm["would_signal_if"]
        rows.append([f"Would be, had {w['month'][:7]}'s rate been", f"{w['rate_at_or_below']}% or lower"])
    check = s["sahm_cross_check"]
    if check["status"] == "run":
        note = f"{check['vendor_value']} ({check['label']})"
        rows.append(["Cross-check, FRED's SAHMREALTIME", note])
    return [*out, table(["Item", "Value"], rows)]


def tables(s: dict) -> str:
    basis = s["basis"]
    out = [f"**Basis:** {basis['label']}" + (f" ({basis['real_time']})." if basis["real_time"] else ".")]
    out += sahm_table(s)
    claims = s["initial_claims"]
    out.append("**T-2 Initial claims.**")
    if claims["status"] != "computed":
        out.append(f"Not computed: {claims['reason']}.")
    else:
        header = ["Week ending", "Claims", "Four-week average", "A week earlier", "52 weeks earlier"]
        row = [claims["week"], *(number(claims[k], 0) for k in ("latest", "average"))]
        row += [number(claims[k], 0) for k in ("average_week_earlier", "average_52_weeks_earlier")]
        change = claims["change_52_weeks_pct"]
        row += [number(change, 1, signed=True) + "%" if change else "—", claims["available_on"]]
        out.append(table([*header, "Change over 52 weeks", "Available"], [row]))
    out.append("**T-3 Term spreads** (percentage points).")
    rows = []
    for sp in s["term_spreads"]:
        if sp["status"] != "known":
            rows.append([f"`{sp['code']}`", "not known", *["—"] * 6])
            continue
        run = sp["current_run"]
        since = f"{run['start']} ({run['observations']} obs.)" if run else "—"
        rows.append(
            [
                f"`{sp['code']}`",
                number(sp["value"], 2),
                sp["obs_date"],
                sp["condition"],
                since,
                sp["last_inverted_on"] or "never",
                sp["available_on"],
                sp["history_from"],
            ]
        )
    header = ["Spread", "Value", "Observation", "Condition", "Inverted since", "Last inverted", "Available"]
    out.append(table([*header, "History from"], rows))
    out.append(f"**T-4 Runs of inversion** of at least {LISTED_RUN} daily observations.")
    rows = []
    for sp in s["term_spreads"]:
        runs = sp.get("runs", [])
        for r in runs:
            if r["observations"] >= LISTED_RUN:
                end = "open" if r["open"] else r["end"]
                low = f"{number(r['lowest'], 2)} ({r['lowest_date']})"
                obs = f"{r['observations']}{' *' if r['holds_a_hole'] else ''}"
                rows.append([f"`{sp['code']}`", r["start"], end, obs, r["calendar_days"], low])
        short = [r for r in runs if r["observations"] < LISTED_RUN]
        total = sum(r["observations"] for r in short)
        rows.append([f"`{sp['code']}`", f"{len(short)} shorter runs", "—", total, "—", "—"])
    out.append(table(["Spread", "First", "Last", "Observations", "Calendar days", "Lowest"], rows))
    out.append("**T-5 Composites and regime, as stored.**")
    rows = []
    comp = s["composites"]
    for e in comp["series"]:
        value = number(e.get("value"), 2) if e["status"] == "known" else e["status"].replace("_", " ")
        if e.get("previous_value"):
            value += f" ({number(e['previous_value']['value'], 2)} in {e['previous_value']['month']})"
        method = f"{e.get('derivation') or '—'} v{e.get('derivation_version')}"
        rows.append([f"`{e['code']}`", e.get("month") or "—", value, e.get("realtime_start") or "—", method])
    rows += [[f"`{w['code']}`", "—", "withheld by licence", "—", "—"] for w in comp.get("withheld", [])]
    if comp["status"] != "read":
        rows.append(["Composites", "—", f"not available: {comp['reason']}", "—", "—"])
    reg = s["regime"]
    if reg["status"] == "read":
        model = f"{reg['model'].get('name')}@{reg['model'].get('version')}, run {reg['run_id']}"
        for state, p in sorted(reg["probabilities"].items()):
            name = f"Regime: {state} (filtered)"
            rows.append([name, reg["reference_month"], number(p, 3), reg["run_as_of"], model])
    else:
        rows.append(["Regime probability", "—", f"not available: {reg['reason']}", "—", "—"])
    out.append(table(["Series", "Month", "Value", "Vintage or run date", "Method or model"], rows))
    labels = s["recession_labels"]
    out.append(
        f"**T-6 Recession labels** (`USREC`, from {labels['from']}; latest month known "
        f"{labels['latest_month'] or 'none'}, label {labels['latest_label'] or '—'})."
    )
    rows = [
        [r["first_month"], r["last_month"], r["months"], ", ".join(r["label_basis"])]
        + ["hindsight" if r["hindsight"] else "—"]
        for r in labels["recessions"]
    ]
    out.append(
        table(["First month", "Last month", "Months", "Label basis", "Flag"], rows)
        if rows
        else "No recession month is known in the range read."
    )
    out.append("**T-7 Measured leads and lags at NBER turns** (median months; negative leads; revised data).")
    rows = []
    for r in s["lead_lag"]["indicators"]:
        cells = [f"`{r['code']}`", r["panel"]]
        for turn in ("peaks", "troughs"):
            median = r[f"{turn}_median"]
            cells += [f"{median:+g}" if median is not None else "—", str(r[f"{turn}_n"] or 0)]
        rows.append([*cells, r["method"]])
    out.append(table(["Indicator", "Panel", "Peaks", "Turns", "Troughs", "Turns", "Method"], rows))
    return "\n\n".join(out) + "\n"


def iso_date(value: str) -> str:
    return dt.date.fromisoformat(value).isoformat()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    when = p.add_mutually_exclusive_group(required=True)
    when.add_argument("--as-of", type=iso_date, help="the as-of date every value read was made with")
    when.add_argument("--latest", action="store_true", help="latest (revised) reads, labelled as such")
    p.add_argument("--reads", type=Path, required=True, help="the directory of saved answers")
    p.add_argument("--composites-missing", help="why there is no composites read, in fafnir's words")
    p.add_argument("--regime-missing", help="why there is no regime read, in fafnir's words")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--tables", type=Path, help="also write the report's Markdown tables")
    a = p.parse_args(argv)
    try:
        summary = build(a.reads, None if a.latest else a.as_of, a.composites_missing, a.regime_missing)
    except ReportError as exc:
        print(f"recession_report: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if a.tables:
        a.tables.write_text(tables(summary), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
