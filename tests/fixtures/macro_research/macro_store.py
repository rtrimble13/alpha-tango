"""A small synthetic indicator store that answers like ``duk macro ... --json``.

It holds vintages, and applies fafnir's as-of rule to them (its ADR 0032): a read as of T
takes, for each observation, the last vintage whose ``available_on`` is before T; a value
only a lag rule dates is a gap in a strict read and flagged in a dated one. So a test can
add news that arrived after T and ask the same question again (EI-R3, EI-R10). Answers
have the shapes fafnir 3.84.0 returns. Every number is made up; none is a real reading.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

T = "2024-06-14"
PANELS = ("leading", "coincident", "lagging")


def month(start: str, n: int) -> str:
    year, m = int(start[:4]), int(start[5:7]) - 1 + n
    return f"{year + m // 12}-{m % 12 + 1:02d}-01"


def plus(day: str, days: int) -> str:
    return (dt.date.fromisoformat(day) + dt.timedelta(days=days)).isoformat()


def vintage(obs: str, value: str | None, available: str, source: str = "alfred", start: str | None = None):
    return {
        "obs_date": obs,
        "value": value,
        "available_on": available,
        "realtime_start": start or available,
        "vintage_source": source,
    }


def monthly(start: str, values: list, lag: int = 35) -> list[dict]:
    return [vintage(month(start, i), v, plus(month(start, i), lag)) for i, v in enumerate(values)]


def spec(title, units, frequency, panel, rows, evidence=None, **extra) -> dict:
    return {
        "title": title,
        "units": units,
        "frequency": frequency,
        "panel": panel,
        "vintages": rows,
        "evidence": evidence,
        "licence": "public",
        "derivation": None,
        "releases": None,
        **extra,
    }


def turns(peak, n_peaks, trough, n_troughs) -> dict:
    return {"peaks_median": peak, "peaks_n": n_peaks, "troughs_median": trough, "troughs_n": n_troughs}


#: The last fifteen months of UNRATE known at T, March 2023 to May 2024. The three-month
#: averages of May 2023 to April 2024 have their lowest in June and July 2023, 3.5,
#: and May 2024's is (3.9+4.0+4.1)/3 = 4.0, so the Sahm indicator is exactly 0.50.
UNRATE = [
    "3.6",
    "3.6",
    "3.5",
    "3.4",
    "3.6",
    "3.8",
    "3.8",
    "3.8",
    "3.7",
    "3.8",
    "3.7",
    "3.9",
    "3.9",
    "4.0",
    "4.1",
]


def base_store() -> dict:
    """The store as it stood just before T, all of it available by then."""
    unrate = monthly("2022-03-01", ["3.7"] * 12 + UNRATE)
    weeks = [plus("2024-06-01", -7 * i) for i in range(60)][::-1]
    claims = ["200000"] * 56 + ["210000", "220000", "230000", "240000"]
    icsa = [vintage(w, v, plus(w, 5)) for w, v in zip(weeks, claims, strict=True)]
    days = [plus("2024-05-01", i) for i in range(43)]
    days = [d for d in days if dt.date.fromisoformat(d).weekday() < 5]
    spread = ["0.10", "-0.05", "0.00"] + ["-0.20"] * (len(days) - 3)
    daily = [vintage(d, v, plus(d, 1), "derived") for d, v in zip(days, spread, strict=True)]
    flat = [vintage(d, "0.30", plus(d, 1), "derived") for d in days]
    usrec = [vintage(month("2019-12-01", i), "1" if i in (3, 4) else "0", "2021-07-20") for i in range(12)]
    usrec += monthly("2020-12-01", ["0"] * 42, 31)
    composite = [
        vintage(month("2023-04-01", i), str(Decimal("100") + i), "2024-06-12", "derived", "2024-06-13")
        for i in range(14)
    ]
    late = [
        vintage(month("2023-04-01", i), "50", month("2023-04-01", i + 2), "lag_rule", "2030-01-01")
        for i in range(12)
    ]
    return {
        "ICSA": spec("Initial Claims", "Number", "W", "leading", icsa, turns(-18.0, 7, -1.0, 7), releases=6),
        "T10Y3M": spec(
            "10-year less 3-month",
            "pct_points",
            "D",
            "leading",
            daily,
            turns(-8.0, 4, 9.0, 3),
            derivation="DGS10 - DGS3MO",
        ),
        "T10Y2Y": spec(
            "10-year less 2-year",
            "pct_points",
            "D",
            "leading",
            flat,
            turns(-11.0, 6, 10.0, 6),
            derivation="DGS10 - DGS2",
        ),
        "T10YFF": spec(
            "10-year less fed funds",
            "pct_points",
            "D",
            "leading",
            flat,
            turns(-5.5, 8, 13.0, 6),
            derivation="DGS10 - DFF",
        ),
        "NFCI": spec(
            "Financial conditions",
            "Index",
            "W",
            "leading",
            [vintage("2024-06-07", "1", "2024-06-12")],
            turns(-11.0, 5, -5.0, 6),
            licence="third_party",
        ),
        "UNRATE": spec(
            "Unemployment Rate", "Percent", "M", "coincident", unrate, turns(-6.0, 10, 3.0, 11), releases=21
        ),
        "PAYEMS": spec(
            "All Employees",
            "Thousands of Persons",
            "M",
            "coincident",
            monthly("2023-04-01", [str(1000 + 10 * i) for i in range(14)]),
            turns(-1.0, 11, 1.5, 10),
            releases=21,
            release_time_et="08:30:00",
        ),
        "CUSR0000SAS": spec(
            "CPI services", "Index 1982-1984=100", "M", "lagging", late, turns(5.0, 8, 9.0, 6)
        ),
        "BUSLOANS": spec(
            "C&I loans",
            "Billions of U.S. Dollars",
            "M",
            "lagging",
            monthly("2023-04-01", ["500"] * 12 + ["490", None]),
            turns(-7.0, 11, 5.5, 12),
        ),
        "USREC": spec("NBER recession", "+1 or 0", "M", "label", usrec),
        "EI_COINCIDENT": spec(
            "coincident composite", None, "M", "composites", composite, derivation="cb_style_v1"
        ),
    }


def with_later_news(store: dict, after: str = T) -> dict:
    """The same store after T: every series gains a new observation first published on T
    or later, and a revision of a past observation published on T. All extreme, so that
    any of them reaching an answer as of T would show."""
    out = copy.deepcopy(store)
    for row in out.values():
        store_rows = list(row["vintages"])
        last = max(v["obs_date"] for v in store_rows)
        row["vintages"].append(vintage(plus(last, 31)[:8] + "01", "99", plus(after, 7)))
        observed = sorted({v["obs_date"] for v in store_rows})
        for old in {last, observed[-min(5, len(observed))]}:
            row["vintages"].append(vintage(old, "77", after))
    return out


# --------------------------------------------------------------------------- #
# Answers
# --------------------------------------------------------------------------- #
def _known(rows: list[dict], as_of: str | None, dated: bool) -> list[dict]:
    """One row per observation, as fafnir serves it: the last vintage known then."""
    by: dict[str, list[dict]] = {}
    for v in rows:
        if as_of is None or v["available_on"] < as_of:
            by.setdefault(v["obs_date"], []).append(v)
    out = []
    for obs in sorted(by):
        v = max(by[obs], key=lambda x: x["available_on"])
        rule = as_of is not None and v["vintage_source"] == "lag_rule" and v["realtime_start"] >= as_of
        gap = rule and not dated
        out.append(
            {
                **v,
                "strict_gap": gap,
                "dated_by_rule": rule and dated,
                "value": None if gap else v["value"],
                "available_on": None if gap else v["available_on"],
            }
        )
    return out


def _change(row: dict, rows: list[dict], transform: str, points: bool) -> dict:
    out = {**row, "level": row["value"], "base_obs_date": None, "base_value": None}
    if transform == "level":
        return out
    earlier = [r for r in rows if r["obs_date"] < row["obs_date"]]
    if transform == "diff":
        base = earlier[-1] if earlier else None
    else:
        year = f"{int(row['obs_date'][:4]) - 1}{row['obs_date'][4:]}"
        near = [r for r in earlier if plus(year, -7) <= r["obs_date"] <= year]
        base = near[-1] if near else None
    out["value"] = None
    if base is None:
        return out
    out |= {"base_obs_date": base["obs_date"], "base_value": base["value"]}
    if base["value"] is None or row["value"] is None:
        return out
    now, then = Decimal(row["value"]), Decimal(base["value"])
    out["value"] = str(now - then if transform == "diff" or points else 100 * (now / then - 1))
    return out


def values(
    store: dict, as_of: str | None, *, panel=None, codes=(), transform="level", real_time="strict", start=None
) -> dict:
    """``duk macro panel`` or ``duk macro obs``."""
    named = [c for c, s in store.items() if c in codes or (panel and s["panel"] == panel)]
    served = sorted(c for c in named if store[c]["licence"] != "third_party")
    rows = []
    for code in served:
        s = store[code]
        points = str(s["units"]).lower().startswith("percent") or s["units"] == "pct_points"
        known = _known(s["vintages"], as_of, real_time == "dated")
        for row in known:
            if start and row["obs_date"] < start:
                continue
            out = _change(row, known, transform, points)
            label = s["panel"] == "label"
            rows.append(
                {
                    "code": code,
                    "grid_date": row["obs_date"],
                    "transform": transform,
                    "age_days": None,
                    "hindsight": label and as_of is None,
                    "derivation_version": 1 if s["derivation"] else None,
                    "label_basis": ("vintage" if as_of else "hindsight") if label else None,
                    **out,
                }
            )
    when = as_of or "latest"
    return {
        "lineage": {
            "read": "panel_indicators",
            "as_of": when,
            "requested": when,
            "read_basis": "as of" if as_of else "latest (revised)",
            "real_time": real_time if as_of else None,
            "series": served,
            "third_party": "withheld",
            "withheld": [
                {"code": c, "licence": "third_party", "third_party_inputs": []}
                for c in named
                if c not in served
            ],
            "inputs": {"ingestion_runs": [7], "dismal_versions": ["0.2.1"]},
            "read_at": "2024-06-14T12:00:00+00:00",
            "fafnir_version": "3.84.0",
            "args": {
                "as_of": as_of,
                "codes": list(codes),
                "panel": panel,
                "real_time": real_time if as_of else None,
                "grid": "native",
                "transform": transform,
                "start_date": start,
                "end_date": None,
            },
        },
        "rows": rows,
    }


def registry(store: dict) -> dict:
    """``duk macro series --json``."""
    keep = ("title", "units", "frequency", "panel", "licence", "derivation")
    rows = [
        {"code": c, "release_time_et": s.get("release_time_et"), **{k: s[k] for k in keep}}
        for c, s in store.items()
    ]
    records = [
        {
            "code": c,
            "basis": "empirical",
            "panel": None,
            "method": "tp-test",
            "evidence": json.dumps(s["evidence"]),
        }
        for c, s in store.items()
        if s["evidence"]
    ]
    records.append(
        {"code": "ICSA", "basis": "canonical", "panel": "leading", "method": None, "evidence": None}
    )
    return {
        "lineage": {"read": "indicator_series", "as_of": "now", "read_at": "2024-06-14T12:00:00+00:00"},
        "rows": rows,
        "classification": records,
        "lifecycle": [],
    }


def calendar(store: dict, start: str = T, end: str = "2024-10-12") -> dict:
    """``duk macro calendar``: a past release, one on T, and a later one per series."""
    rows = []
    for code, s in store.items():
        if s["releases"]:
            for day in (plus(T, -7), plus(T, s["releases"]), plus(T, s["releases"] + 28)):
                rows.append({"release_date": day, "release_name": s["title"], "codes": [code]})
    args = {"start_date": start, "end_date": end, "codes": []}
    lineage = {"read": "indicator_calendar", "as_of": "now", "args": args}
    return {"lineage": {**lineage, "read_at": "2024-06-14T12:00:00+00:00"}, "rows": rows}


def regime(as_of: str | None = T, run_as_of: str = "2024-06-13") -> dict:
    """``duk macro regime --path run``."""
    row = {
        "model_name": "ms2",
        "model_version": "1",
        "as_of": run_as_of,
        "reference_month": "2024-05-01",
        "run_type": "daily",
        "run_id": "00000000-0000-5000-8000-000000000009",
    }
    when = as_of or "latest"
    return {
        "lineage": {
            "read": "regime_probabilities",
            "as_of": when,
            "requested": when,
            "path": "run",
            "probability": "filtered probability; not a forecast",
            "read_at": "2024-06-14T12:00:00+00:00",
            "model": {"name": "ms2", "version": "1", "config_hash": "ab", "input_code": "EI_COINCIDENT"},
        },
        "rows": [
            {**row, "state": "contraction", "probability": "0.0625"},
            {**row, "state": "expansion", "probability": "0.9375"},
        ],
    }


def vendor_sahm(value: str = "0.50") -> dict:
    """``duk -S fred macro obs SAHMREALTIME --latest --json``."""
    return {
        "lineage": {"read": "fred_latest", "source": "fred", "stored": False, "requested": "latest"},
        "rows": [{"code": "SAHMREALTIME", "obs_date": "2024-05-01", "value": value}],
    }


# --------------------------------------------------------------------------- #
# The files each skill's script reads
# --------------------------------------------------------------------------- #
def save(directory: Path, docs: dict[str, dict]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for name, doc in docs.items():
        (directory / name).write_text(json.dumps(doc), encoding="utf-8")
    return directory


def dashboard_reads(store: dict, as_of: str | None = T, real_time: str = "strict") -> dict[str, dict]:
    docs = {"series.json": registry(store), "calendar.json": calendar(store)}
    for panel in PANELS:
        for t in ("level", "diff", "yoy"):
            docs[f"{panel}.{t}.json"] = values(store, as_of, panel=panel, transform=t, real_time=real_time)
    for t in ("level", "diff"):
        docs[f"composites.{t}.json"] = values(
            store, as_of, panel="composites", transform=t, real_time=real_time
        )
    return docs


def recession_reads(store: dict, as_of: str | None = T, real_time: str = "strict") -> dict[str, dict]:
    docs = {"series.json": registry(store), "regime.json": regime(as_of)}
    for code in ("UNRATE", "ICSA", "T10Y3M", "T10Y2Y", "T10YFF", "USREC"):
        docs[f"{code}.json"] = values(store, as_of, codes=(code,), real_time=real_time)
    docs["composites.json"] = values(store, as_of, panel="composites", real_time=real_time)
    return docs
