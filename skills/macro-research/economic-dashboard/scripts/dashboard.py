#!/usr/bin/env python3
"""Checks, counts and tables for economic-dashboard (Section D of the skill).

It reads the saved answers of ``duk macro ... --json`` (or of the fafnir MCP tools that
wrap the same reads) and writes one JSON summary and, on request, its Markdown tables.
Every value, change and year-on-year change is fafnir's, taken from the row it was
served in: fafnir computes them within one vintage set (its ADR 0033 section 3). What
this script does itself:

- refuses a read that is not the one asked for: another as-of date, latest standing in
  for as-of (or the reverse), a bare read, another real-time mode, a truncated answer,
  or a row that became available on or after the as-of date;
- takes each series' latest observation, never an older one in place of a gap;
- computes ``age_days`` (the as-of date less ``available_on``, fafnir's definition with
  the as-of date as the session) and each composite's change over twelve months, from two
  rows of one read;
- counts what rose and what fell, and what could not be read;
- carries the lineage blocks forward.

Usage:

    python scripts/dashboard.py --as-of 2026-12-24 --reads reads/ --out summary.json \
        [--tables tables.md]
    python scripts/dashboard.py --latest --reads reads/ --out summary.json

``--reads`` is a directory holding, by name: ``<panel>.<transform>.json`` for the panels
leading, coincident and lagging and the transforms level, diff and yoy;
``series.json``; ``calendar.json``; and, where they could be read,
``composites.level.json`` with ``composites.diff.json``, and ``dq.json``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

SCHEMA = "economic-dashboard/1.0"
SKILL_VERSION = "0.1.0"
PANELS = ("leading", "coincident", "lagging")
TRANSFORMS = ("level", "diff", "yoy")
COMPOSITES = ("EI_LEADING", "EI_COINCIDENT", "EI_LAGGING")
AS_OF_LABEL = "as known before the session of {}"
LATEST_LABEL = "LATEST (REVISED): today's knowledge of the whole history, not what was known on any past date"
NEXT_SESSION_RULE = "a value published on day d is used only for a session after d"


class ReportError(ValueError):
    """The reads cannot be reported as given; the message says why."""


# --------------------------------------------------------------------------- #
# Reads
# --------------------------------------------------------------------------- #
def load_read(path: Path, read: str) -> dict:
    if not path.is_file():
        raise ReportError(f"{path}: missing; save this read first (Section 2 of SKILL.md)")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReportError(f"{path}: not JSON ({exc}); the read failed or was cut short") from exc
    if not isinstance(doc, dict) or "lineage" not in doc or "rows" not in doc:
        raise ReportError(f"{path}: not a duk macro JSON answer (no lineage and rows)")
    if doc["lineage"].get("stored") is False:
        raise ReportError(f"{path}: live vendor data, not fafnir's; it is never a figure here")
    if doc["lineage"].get("read") != read:
        raise ReportError(f"{path}: expected the {read} read, found {doc['lineage'].get('read')!r}")
    if doc.get("truncated"):
        raise ReportError(f"{path}: the answer was truncated; narrow the range or raise the limit")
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


def load_values(path: Path, as_of: str | None, panel: str, transform: str) -> dict:
    doc = load_read(path, "panel_indicators")
    check_when(doc, as_of, path.name)
    args = doc["lineage"].get("args", {})
    for key, want in (("panel", panel), ("transform", transform), ("grid", "native")):
        if args.get(key) != want:
            raise ReportError(f"{path.name}: {key} is {args.get(key)!r}, not {want!r}")
    return doc


# --------------------------------------------------------------------------- #
# Values
# --------------------------------------------------------------------------- #
def latest_rows(doc: dict) -> dict[str, dict]:
    """Each series' row with the latest observation date, whether or not it has a value."""
    out: dict[str, dict] = {}
    for row in doc["rows"]:
        held = out.get(row["code"])
        if held is None or row["obs_date"] > held["obs_date"]:
            out[row["code"]] = row
    return out


def age_days(row: dict, on: str) -> int | None:
    if not row.get("available_on"):
        return None
    return (dt.date.fromisoformat(on) - dt.date.fromisoformat(row["available_on"])).days


def direction(change: str | None) -> str | None:
    if change is None:
        return None
    value = Decimal(change)
    return "rose" if value > 0 else "fell" if value < 0 else "unchanged"


def status_of(row: dict | None) -> str:
    """``known``; ``excluded_lag_rule`` (a strict gap: its first vintage came later and
    only a lag rule dates it); ``no_value`` (withdrawn, or never published); or
    ``no_observation``."""
    if row is None:
        return "no_observation"
    if row.get("strict_gap"):
        return "excluded_lag_rule"
    return "known" if row.get("value") is not None else "no_value"


def flags_of(row: dict | None) -> list[str]:
    row = row or {}
    return [k for k in ("strict_gap", "dated_by_rule", "hindsight") if row.get(k)]


def next_releases(calendar: dict, on: str) -> dict[str, dict]:
    """The first scheduled release on or after ``on`` of each series. One on ``on``
    itself counts as next: its value is usable from the session after."""
    out: dict[str, dict] = {}
    for row in sorted(calendar["rows"], key=lambda r: r["release_date"]):
        if row["release_date"] < on:
            continue
        for code in row.get("codes") or []:
            out.setdefault(code, {"date": row["release_date"], "release": row["release_name"]})
    return out


def previous_value(doc: dict, code: str, before: str) -> dict | None:
    """The last observation before ``before`` that has a value: shown beside a missing
    one as what it is, never in its place."""
    held = [
        r for r in doc["rows"] if r["code"] == code and r["obs_date"] < before and r.get("value") is not None
    ]
    if not held:
        return None
    row = max(held, key=lambda r: r["obs_date"])
    return {"obs_date": row["obs_date"], "value": row["value"], "available_on": row["available_on"]}


def series_entry(code: str, docs: dict[str, dict], spec: dict, releases: dict, on: str) -> dict:
    rows = {t: latest_rows(docs[t]).get(code) for t in docs}
    level = rows["level"]
    obs_date = level["obs_date"] if level else None

    def change(transform: str) -> dict:
        row = rows.get(transform)
        if row is None or row["obs_date"] != obs_date or row.get("value") is None:
            return {"value": None, "base_obs_date": None, "base_value": None}
        if row.get("level") != level.get("value"):
            raise ReportError(
                f"{code}: the {transform} read's level {row.get('level')} is not the level read's "
                f"{level.get('value')}; the reads saw different data, so read them again"
            )
        return {k: row.get(k) for k in ("value", "base_obs_date", "base_value")}

    status = status_of(level)
    entry = {
        "code": code,
        "title": spec.get("title"),
        "units": spec.get("units"),
        "frequency": spec.get("frequency"),
        "status": status,
        "obs_date": obs_date,
        "value": level.get("value") if level else None,
        "change": change("diff"),
        "available_on": level.get("available_on") if level else None,
        "release_time_et": spec.get("release_time_et"),
        "age_days": age_days(level, on) if level else None,
        "vintage_source": level.get("vintage_source") if level else None,
        "realtime_start": level.get("realtime_start") if level else None,
        "derivation_version": level.get("derivation_version") if level else None,
        "next_release": releases.get(code),
        "flags": flags_of(level),
    }
    if "yoy" in docs:
        entry["yoy"] = change("yoy")
    entry["direction"] = direction(entry["change"]["value"])
    if status in ("no_value", "excluded_lag_rule"):
        entry["previous_value"] = previous_value(docs["level"], code, obs_date)
    return entry


def yoy_is_points(units: str | None) -> bool:
    """fafnir's own rule for a year-on-year change: a difference for a series in percent
    or percentage points, a percent change for any other (its ADR 0033, EI-4)."""
    return bool(units) and (units.lower().startswith("percent") or units == "pct_points")


def panel_block(panel: str, docs: dict[str, dict], specs: dict, releases: dict, on: str) -> dict:
    lineage = docs["level"]["lineage"]
    served = [tuple(d["lineage"].get("series") or []) for d in docs.values()]
    if len(set(served)) != 1:
        raise ReportError(f"{panel}: the reads served different series; read them again")
    entries = [series_entry(c, docs, specs.get(c, {}), releases, on) for c in served[0]]
    counts = {k: 0 for k in ("rose", "fell", "unchanged", "not_known")}
    for e in entries:
        counts[e["direction"] or "not_known"] += 1
    rows = docs["level"]["rows"]
    return {
        "panel": panel,
        "series": entries,
        "counts": counts,
        "withheld": lineage.get("withheld") or [],
        "lag_rule": {
            "mode": lineage.get("real_time"),
            "excluded_series": [e["code"] for e in entries if e["status"] == "excluded_lag_rule"],
            "excluded_rows": sum(bool(r.get("strict_gap")) for r in rows),
            "included_series": [e["code"] for e in entries if "dated_by_rule" in e["flags"]],
            "included_rows": sum(bool(r.get("dated_by_rule")) for r in rows),
            "rows_read": len(rows),
        },
    }


def composite_block(docs: dict[str, dict] | None, missing: str | None, specs: dict, on: str) -> dict:
    if docs is None:
        return {"status": "not_available", "reason": missing or "no composites read was given", "series": []}
    lineage = docs["level"]["lineage"]
    entries = []
    for code in lineage.get("series") or []:
        entry = series_entry(code, docs, specs.get(code, {}), {}, on)
        entry["change_12m_pct"] = twelve_month_change(docs["level"], entry)
        spec = specs.get(code, {})
        entry["derivation"] = spec.get("derivation")
        entries.append(entry)
    return {
        "status": "read",
        "series": entries,
        "withheld": lineage.get("withheld") or [],
        "note": "fafnir's composites in the Conference Board's style, never the Conference Board's indexes",
    }


def twelve_month_change(level: dict, entry: dict) -> dict | None:
    """100 * (level / level twelve months earlier - 1), both from the one level read.
    fafnir refuses a year-on-year read of a series with no units, which a composite is."""
    if entry["status"] != "known":
        return None
    last = dt.date.fromisoformat(entry["obs_date"])
    base_date = last.replace(year=last.year - 1).isoformat()
    base = next((r for r in level["rows"] if r["code"] == entry["code"] and r["obs_date"] == base_date), None)
    if base is None or base.get("value") is None:
        return None
    pct = 100 * (Decimal(entry["value"]) / Decimal(base["value"]) - 1)
    return {"value": str(round(pct, 4)), "base_obs_date": base_date, "base_value": base["value"]}


# --------------------------------------------------------------------------- #
# Lineage, flags and the summary
# --------------------------------------------------------------------------- #
def lineage_block(docs: dict[str, dict]) -> dict:
    """Each read's lineage block as served, by file name. ``sources``, ``state`` and
    ``read_at`` describe the warehouse when it was read; the rest depends only on what
    the rows read."""
    return {name: doc["lineage"] for name, doc in docs.items()}


def dq_block(path: Path, codes: set[str]) -> dict:
    """Open ``indicator_*`` flags that name a series shown, from a saved ``macro_dq``
    answer (the MCP ops profile); ``read`` is False where there is none."""
    if not path.is_file():
        return {"read": False, "flags": []}
    doc = json.loads(path.read_text(encoding="utf-8"))
    flags = []
    for row in doc.get("rows", []):
        key, detail = row.get("record_key") or {}, row.get("detail") or {}
        named = {
            v for part in (key, detail) if isinstance(part, dict) for v in part.values() if isinstance(v, str)
        }
        hit = sorted(named & codes)
        if hit:
            flags.append(
                {
                    "codes": hit,
                    "check": row.get("check_name"),
                    "severity": row.get("severity"),
                    "record_key": key,
                }
            )
    return {"read": True, "truncated": bool(doc.get("truncated")), "flags": flags}


def limitations(summary: dict) -> list[str]:
    out = []
    if summary["basis"]["as_of"] == "latest":
        out.append(LATEST_LABEL)
    blocks = [*summary["panels"], summary["composites"]]
    for block in blocks:
        name = block.get("panel", "composites")
        for w in block.get("withheld", []):
            via = f" (through {', '.join(w['third_party_inputs'])})" if w.get("third_party_inputs") else ""
            out.append(f"{name}: {w['code']} is withheld by its licence{via}, not missing")
        for e in block["series"]:
            if e["status"] == "excluded_lag_rule":
                out.append(
                    f"{name}: {e['code']} is left out: only a lag rule dates its {e['obs_date']} value, "
                    "so what was published then is not known"
                )
            elif e["status"] in ("no_value", "no_observation"):
                out.append(f"{name}: {e['code']} has no value for its latest observation ({e['obs_date']})")
            if "dated_by_rule" in e["flags"]:
                out.append(
                    f"{name}: {e['code']} is dated by a lag rule: its timing is right, its value revised"
                )
    if summary["composites"]["status"] == "not_available":
        out.append(f"composites not available: {summary['composites']['reason']}")
    unscheduled = [
        e["code"] for p in summary["panels"] for e in p["series"] if not e["next_release"] and e["obs_date"]
    ]
    if unscheduled:
        out.append(f"no next release date is held for {', '.join(unscheduled)}")
    if not summary["data_quality"]["read"]:
        out.append("open data-quality flags were not read")
    return out


def build(reads: Path, as_of: str | None, composites_missing: str | None = None) -> dict:
    series = load_read(reads / "series.json", "indicator_series")
    calendar = load_read(reads / "calendar.json", "indicator_calendar")
    specs = {r["code"]: r for r in series["rows"]}
    used = {"series.json": series, "calendar.json": calendar}
    panels = {}
    for panel in PANELS:
        panels[panel] = {}
        for transform in TRANSFORMS:
            name = f"{panel}.{transform}.json"
            panels[panel][transform] = used[name] = load_values(reads / name, as_of, panel, transform)
    composites = None
    if (reads / "composites.level.json").is_file():
        if composites_missing:
            raise ReportError("a composites read was saved and a reason for its absence given; not both")
        composites = {}
        for transform in ("level", "diff"):
            name = f"composites.{transform}.json"
            composites[transform] = used[name] = load_values(reads / name, as_of, "composites", transform)
    modes = {
        d["lineage"].get("real_time") for d in used.values() if d["lineage"]["read"] == "panel_indicators"
    }
    if len(modes) != 1:
        raise ReportError(f"the reads mix real-time modes: {sorted(map(str, modes))}")
    read_on = max(d["lineage"]["read_at"] for d in used.values())[:10]
    on = as_of or read_on
    args = calendar["lineage"].get("args", {})
    if not (args.get("start_date") and args["start_date"] <= on <= args.get("end_date", "")):
        raise ReportError(
            f"calendar.json covers {args.get('start_date')} to {args.get('end_date')}, not {on}"
        )
    releases = next_releases(calendar, on)
    summary: dict[str, Any] = {
        "schema": SCHEMA,
        "generator": {"skill": "economic-dashboard", "version": SKILL_VERSION},
        "basis": {
            "as_of": as_of or "latest",
            "label": AS_OF_LABEL.format(as_of) if as_of else LATEST_LABEL,
            "real_time": modes.pop(),
            "next_session_rule": NEXT_SESSION_RULE if as_of else None,
            "age_measured_on": on,
            "calendar": "the release calendar as fafnir holds it now",
        },
        "panels": [panel_block(p, panels[p], specs, releases, on) for p in PANELS],
        "composites": composite_block(composites, composites_missing, specs, on),
    }
    shown = {e["code"] for b in [*summary["panels"], summary["composites"]] for e in b["series"]}
    summary["data_quality"] = dq_block(reads / "dq.json", shown)
    summary["limitations"] = limitations(summary)
    summary["lineage"] = lineage_block(used)
    return summary


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #
def number(text: str | None, places: int | None = None, signed: bool = False) -> str:
    """Display only: trailing zeros dropped, thousands separated. The JSON is exact."""
    if text is None:
        return "—"
    value = Decimal(text)
    if places is not None:
        value = round(value, places)
    out = f"{value:{'+' if signed and value else ''},f}"
    return out.rstrip("0").rstrip(".") if "." in out else out


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def tables(summary: dict) -> str:
    basis = summary["basis"]
    out = [f"**Basis:** {basis['label']}" + (f" ({basis['real_time']})." if basis["real_time"] else ".")]
    for i, p in enumerate(summary["panels"], 1):
        rows = []
        for e in p["series"]:
            points = " pts" if yoy_is_points(e["units"]) else "%"
            yoy = number(e["yoy"]["value"], 2, signed=True)
            nxt = e["next_release"]
            available = e["available_on"] or "—"
            if e["release_time_et"]:
                available += f" {e['release_time_et'][:5]} ET"
            rows.append(
                [
                    f"`{e['code']}` {e['title'] or ''}".strip(),
                    e["units"] or "—",
                    number(e["value"], 4),
                    e["obs_date"] or "—",
                    number(e["change"]["value"], 4, signed=True),
                    yoy + points if e["yoy"]["value"] is not None else "—",
                    "—" if e["age_days"] is None else str(e["age_days"]),
                    available,
                    e["vintage_source"] or "—",
                    nxt["date"] if nxt else "not held",
                    ", ".join(e["flags"]) or ("no value" if e["status"] == "no_value" else "—"),
                ]
            )
        header = ["Series", "Units", "Value", "Observation", "Change", "Year on year", "`age_days`"]
        header += ["Available", "Vintage source", "Next release", "Flags"]
        c = p["counts"]
        out.append(
            f"**T-{i} {p['panel'].capitalize()} panel.** {c['rose']} rose, {c['fell']} fell, "
            f"{c['unchanged']} unchanged, {c['not_known']} not known, "
            f"{len(p['withheld'])} withheld by licence."
        )
        out.append(table(header, rows))
    comp = summary["composites"]
    out.append("**T-4 Composites** (fafnir's, in the Conference Board's style; not its indexes).")
    if comp["status"] != "read":
        out.append(f"Not available: {comp['reason']}.")
    else:
        rows = []
        for e in comp["series"]:
            yearly = e["change_12m_pct"]
            rows.append(
                [
                    f"`{e['code']}`",
                    number(e["value"], 2),
                    e["obs_date"] or "—",
                    number(e["change"]["value"], 2, signed=True),
                    number(yearly["value"], 2, signed=True) + "%" if yearly else "—",
                    e["realtime_start"] or "—",
                    e["available_on"] or "—",
                    f"{e['derivation'] or '—'} v{e['derivation_version']}",
                    ", ".join(e["flags"]) or "—",
                ]
            )
        rows += [[f"`{w['code']}`", "withheld by licence", *["—"] * 7] for w in comp["withheld"]]
        header = ["Composite", "Level", "Month", "Change", "Over 12 months", "Vintage", "Available"]
        out.append(table([*header, "Method", "Flags"], rows))
    rows = [
        [
            p["panel"],
            str(len(p["series"])),
            str(len(p["lag_rule"]["excluded_series"])),
            f"{p['lag_rule']['excluded_rows']} of {p['lag_rule']['rows_read']}",
            str(p["lag_rule"]["included_rows"]),
        ]
        for p in summary["panels"]
    ]
    out.append("**T-5 Values dated by a lag rule.**")
    header = ["Panel", "Series served", "Latest value left out", "Rows left out", "Rows included"]
    out.append(table(header, rows))
    return "\n\n".join(out) + "\n"


def iso_date(text: str) -> str:
    return dt.date.fromisoformat(text).isoformat()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    when = p.add_mutually_exclusive_group(required=True)
    when.add_argument("--as-of", type=iso_date, help="the as-of date every value read was made with")
    when.add_argument("--latest", action="store_true", help="latest (revised) reads, labelled as such")
    p.add_argument("--reads", type=Path, required=True, help="the directory of saved answers")
    p.add_argument("--composites-missing", help="why there is no composites read, in fafnir's words")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--tables", type=Path, help="also write the report's Markdown tables")
    a = p.parse_args(argv)
    try:
        summary = build(a.reads, None if a.latest else a.as_of, a.composites_missing)
    except ReportError as exc:
        print(f"dashboard: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if a.tables:
        a.tables.write_text(tables(summary), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
