#!/usr/bin/env python3
"""Inputs, checks and outputs for factor-performance-attribution (Section A of the skill).

The attribution itself is ``fu.analysis.performance_attribution`` (fu 0.7.0 or later):
each day's portfolio (or active) return split into the factors' contributions, the
specific return and an unattributed part, linked over the period by Carino's method
and reconciled to the compounded return. alpha-tango ADR 0002 decision 3 keeps that
math in fu, so a skill, a report and a manual analysis give the same numbers; this
script never weights, sums or links a return itself.

What it does is shape and check:

- reads the saved ``duk factor exposures``, ``specific``, ``returns`` and ``models``
  JSON (several exposures or specific files may be given, for a window read in
  chunks), refuses reads of different model versions, and joins each security-day's
  exposures to its total and specific return, refusing a pair from different runs;
- refuses an exposures read that skips a session the returns read holds (fu treats
  consecutive exposure dates as consecutive sessions) and a factor return missing on
  a session that is attributed;
- lists every held name with no return on a session, with its weight, and every held
  return that fafnir imputed (a delisting), without filling or dropping either;
- notes weight sums other than 1 without rescaling, records the runs' lineage when
  ``duk factor runs`` is given, and writes one JSON summary with every limitation.

Usage:

    python scripts/attribution_report.py --exposures exposures.json \
        --specific specific.json --returns returns.json --models models.json \
        --holdings holdings.csv [--benchmark benchmark.csv] [--runs runs.json] \
        --out attribution.json

Holdings and benchmark CSV: columns ``date``, ``security_id``, ``weight`` (decimal
weights held at the close of ``date``; they earn the next session's return).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA = "factor-performance-attribution-summary/1.0"
FU_MIN_VERSION = (0, 7, 0)
WEIGHT_SUM_TOLERANCE = 1e-6


class ReportError(ValueError):
    """The inputs cannot be attributed as given; the message says why."""


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
def load_read(path: Path, read: str) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or "provenance" not in doc or "rows" not in doc:
        raise ReportError(f"{path}: not a duk factor JSON answer (no provenance and rows)")
    if doc["provenance"].get("read") != read:
        raise ReportError(f"{path}: expected the {read} read, found {doc['provenance'].get('read')!r}")
    if read not in ("factor_models", "factor_runs") and not doc["provenance"].get("model"):
        raise ReportError(f"{path}: the provenance names no model version")
    return doc


def model_key(prov: dict) -> tuple:
    m = prov["model"]
    return (m["name"], m["version"], m["config_hash"])


def combine(docs: list[dict], read: str) -> dict:
    """Several answers of one read (a window read in chunks) as one: the same model
    version, rows concatenated, run ids and notes merged, the dates spanned."""
    keys = {model_key(d["provenance"]) for d in docs}
    if len(keys) != 1:
        raise ReportError(f"the {read} files name different model versions or config hashes: {sorted(keys)}")
    first = docs[0]["provenance"]
    notes: list[str] = []
    for d in docs:
        for n in d["provenance"].get("notes", []):
            if n not in notes:
                notes.append(n)
    starts = [d["provenance"].get("start_date") for d in docs if d["provenance"].get("start_date")]
    ends = [d["provenance"].get("end_date") for d in docs if d["provenance"].get("end_date")]
    prov = {
        **first,
        "run_ids": sorted({r for d in docs for r in d["provenance"].get("run_ids", [])}),
        "notes": notes,
        "start_date": min(starts) if starts else None,
        "end_date": max(ends) if ends else None,
    }
    return {"provenance": prov, "rows": [r for d in docs for r in d["rows"]]}


def load_weights(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        need = {"date", "security_id", "weight"}
        if not need <= set(reader.fieldnames or []):
            raise ReportError(f"{path}: needs the columns {sorted(need)}")
        rows = []
        for i, r in enumerate(reader, 2):
            try:
                rows.append(
                    {"date": r["date"], "security_id": int(r["security_id"]), "weight": float(r["weight"])}
                )
            except ValueError as exc:
                raise ReportError(f"{path}:{i}: {exc}") from exc
    if not rows:
        raise ReportError(f"{path}: no holdings")
    return rows


def model_spec(read: dict, models: dict) -> tuple[dict, dict]:
    """The read's model version, checked against the models read: styles and industry
    factor codes in position order, and each factor's first fully observed date."""
    m = read["provenance"]["model"]
    rows = [r for r in models["rows"] if r["model_name"] == m["name"] and r["model_version"] == m["version"]]
    if not rows:
        raise ReportError(f"the models read has no rows for {m['name']}@{m['version']}")
    if {r["config_hash"] for r in rows} != {m["config_hash"]}:
        raise ReportError(f"the models read gives {m['name']}@{m['version']} another config hash")
    ordered = sorted(rows, key=lambda r: r["position"])
    return m, {
        "factors": [r["factor_code"] for r in ordered],
        "styles": [r["factor_code"] for r in ordered if r["role"] == "style"],
        "industry_codes": [r["factor_code"] for r in ordered if r["role"] == "industry"],
        "first_observed": {
            r["factor_code"]: r["first_observed_date"]
            for r in ordered
            if r["first_observed_date"] is not None
        },
    }


# --------------------------------------------------------------------------- #
# Checks (shaping only; no attribution arithmetic)
# --------------------------------------------------------------------------- #
def join_rows(exposures: dict, specific: dict) -> list[dict]:
    """Each security-day's exposure row with its total and specific return. A pair from
    two runs is refused; a return with no exposure row is kept as uncovered."""
    by_key: dict[tuple, dict] = {}
    for r in exposures["rows"]:
        key = (r["security_id"], r["date"])
        if key in by_key and by_key[key] != r:
            raise ReportError(f"two different exposure rows for security {key[0]} on {key[1]}")
        by_key[key] = dict(r)
    seen: dict[tuple, dict] = {}
    for s in specific["rows"]:
        key = (s["security_id"], s["date"])
        if key in seen:
            if seen[key] != s:
                raise ReportError(f"two different return rows for security {key[0]} on {key[1]}")
            continue
        seen[key] = s
        row = by_key.get(key)
        if row is None:
            row = {
                "security_id": s["security_id"],
                "date": s["date"],
                "covered": False,
                "run_id": s["run_id"],
            }
            by_key[key] = row
        elif row.get("run_id") != s["run_id"]:
            raise ReportError(
                f"security {key[0]} on {key[1]}: exposures from run {row.get('run_id')} and returns from "
                f"run {s['run_id']}; read both again"
            )
        for col in ("total_return", "return_imputed", "specific_return"):
            row[col] = s.get(col)
    out = list(by_key.values())
    return sorted(out, key=lambda r: (r["date"], r["security_id"]))


def session_checks(
    exposures: dict, rows: list[dict], returns: dict, factors: list[str], first_holding: str
) -> dict:
    """fu pairs each date of the rows it is given with the next one as (d, t). Refuse
    when the exposures read lacks a session the specific or returns read holds (it was
    skipped), and when an attributed session has no return for some factor."""
    exp_dates = sorted({r["date"] for r in exposures["rows"] if r["date"] >= first_holding})
    if len(exp_dates) < 2:
        raise ReportError("the exposures read needs the first holdings date and at least one later session")
    others = {r["date"] for r in rows} | {r["trade_date"] for r in returns["rows"]}
    skipped = sorted(x for x in others if exp_dates[0] < x < exp_dates[-1] and x not in exp_dates)
    if skipped:
        raise ReportError(f"the exposures read skips {', '.join(skipped)}: read every session of the window")
    have = {(r["trade_date"], r["factor_code"]) for r in returns["rows"] if r["factor_return"] is not None}
    for t in exp_dates[1:]:
        missing = [f for f in factors if (t, f) not in have]
        if missing:
            raise ReportError(
                f"no factor return on {t} for {', '.join(missing)}: that session cannot be attributed "
                "(narrow the window, or read the returns again)"
            )
    return {"sessions_attributed": exp_dates[1:], "first_exposure_date": exp_dates[0]}


def held_on(weights: list[dict], day: str) -> tuple[str | None, dict[int, float]]:
    """The latest holdings on or before ``day`` (fu's convention, Section A.2)."""
    dates = sorted({w["date"] for w in weights if w["date"] <= day})
    if not dates:
        return None, {}
    held = dates[-1]
    out: dict[int, float] = {}
    for w in weights:
        if w["date"] == held:
            out[w["security_id"]] = out.get(w["security_id"], 0.0) + w["weight"]
    return held, out


def weight_notes(name: str, weights: list[dict]) -> tuple[dict, list[str]]:
    sums: dict[str, float] = {}
    for w in weights:
        sums[w["date"]] = sums.get(w["date"], 0.0) + w["weight"]
    notes = [
        f"{name} weights on {d} sum to {total:.6f}, not 1; attributed as given, not rescaled"
        for d, total in sorted(sums.items())
        if abs(total - 1.0) > WEIGHT_SUM_TOLERANCE
    ]
    return sums, notes


def return_gaps(rows: list[dict], sessions: list[str], all_dates: list[str], sides: dict) -> dict:
    """Held names with no return on a session (they contribute nothing; fu counts them)
    and held returns fafnir imputed, each with its weight."""
    by_key = {(r["security_id"], r["date"]): r for r in rows}
    no_return, imputed = [], []
    for t in sessions:
        d = all_dates[all_dates.index(t) - 1]
        for side, weights in sides.items():
            _, held = held_on(weights, d)
            for sid, w in sorted(held.items()):
                r = by_key.get((sid, t))
                value = None if r is None else r.get("total_return")
                if value is None or (isinstance(value, float) and math.isnan(value)):
                    no_return.append({"date": t, "side": side, "security_id": sid, "weight": w})
                elif r.get("return_imputed"):
                    imputed.append({"date": t, "side": side, "security_id": sid, "weight": w})
    return {"no_return": no_return, "imputed_return": imputed}


def run_lineage(runs: dict | None, run_ids: list[str], model: dict) -> tuple[list[dict], list[str]]:
    if runs is None:
        return [], ["duk factor runs was not read: the runs' type and load dates are not reported"]
    by_id = {r["run_id"]: r for r in runs["rows"]}
    out, notes = [], []
    for rid in run_ids:
        r = by_id.get(rid)
        if r is None:
            notes.append(f"run {rid} is not in the runs read")
            continue
        if r.get("config_hash") != model["config_hash"]:
            raise ReportError(f"run {rid} has config hash {r.get('config_hash')}, not the model's")
        if r.get("status") != "promoted":
            notes.append(f"run {rid} is {r.get('status')}")
        if r.get("run_type") != "daily":
            notes.append(f"run {rid} is a {r.get('run_type')} run, loaded {r.get('loaded_at')}")
        out.append(
            {
                k: r.get(k)
                for k in ("run_id", "run_type", "date_from", "date_to", "status", "fu_version", "loaded_at")
            }
        )
    return out, notes


# --------------------------------------------------------------------------- #
# The call to fu
# --------------------------------------------------------------------------- #
def fu_function(name: str):
    """``fu.analysis.<name>``, or a clear refusal naming what is missing."""
    try:
        import fu
        from fu import analysis
    except ImportError as exc:
        raise ReportError("fu is not installed: this skill needs fu 0.7.0 or later") from exc
    version = tuple(int(p) for p in fu.__version__.split(".")[:3])
    fn = getattr(analysis, name, None)
    if version < FU_MIN_VERSION or fn is None:
        raise ReportError(
            f"fu {fu.__version__} is older than 0.7.0: this skill needs fu.analysis.{name} from 0.7.0"
        )
    return fn, fu.__version__


def _plain(value: Any) -> Any:
    if hasattr(value, "isoformat"):
        return str(value)[:10]
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def attribute(
    exposures: dict,
    specific: dict,
    returns: dict,
    models: dict,
    holdings: list[dict],
    benchmark: list[dict] | None,
    runs: dict | None = None,
    fn=None,
) -> dict:
    keys = {model_key(x["provenance"]) for x in (exposures, specific, returns)}
    if len(keys) != 1:
        raise ReportError(f"the reads name different model versions or config hashes: {sorted(keys)}")
    model, spec = model_spec(exposures, models)
    limitations: list[str] = []
    for doc in (exposures, specific, returns):
        for n in doc["provenance"].get("notes", []):
            if n not in limitations:
                limitations.append(n)
    weights: dict[str, Any] = {}
    sides = {"portfolio": holdings}
    if benchmark is not None:
        sides["benchmark"] = benchmark
    for name, w in sides.items():
        weights[name], notes = weight_notes(name, w)
        limitations.extend(notes)

    rows = join_rows(exposures, specific)
    first_holding = min(w["date"] for w in holdings)
    sessions = session_checks(exposures, rows, returns, spec["factors"], first_holding)
    all_dates = [sessions["first_exposure_date"], *sessions["sessions_attributed"]]
    gaps = return_gaps(rows, sessions["sessions_attributed"], all_dates, sides)
    if gaps["no_return"]:
        limitations.append(
            f"{len(gaps['no_return'])} held name-sessions have no return; they contribute nothing and are "
            "listed with their weights (no_return), not filled with zero"
        )
    if gaps["imputed_return"]:
        limitations.append(
            f"{len(gaps['imputed_return'])} held name-sessions earn a return fafnir imputed (a delisting "
            "return from the recorded reason, not observed)"
        )
    run_ids = sorted(
        set().union(*(x["provenance"].get("run_ids", []) for x in (exposures, specific, returns)))
    )
    lineage, notes = run_lineage(runs, run_ids, model)
    limitations.extend(notes)

    if fn is None:
        fn, fu_version = fu_function("performance_attribution")
    else:
        fu_version = getattr(fn, "fu_version", None)
    import pandas as pd

    def frame(records: list[dict], date_col: str = "date") -> Any:
        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df[date_col])
        return df

    factor_returns = frame(
        [
            {"date": r["trade_date"], "factor_code": r["factor_code"], "factor_return": r["factor_return"]}
            for r in returns["rows"]
        ]
    )
    exp_frame = frame(rows)
    for col in ("total_return", "specific_return"):
        if col not in exp_frame:
            exp_frame[col] = float("nan")
        exp_frame[col] = exp_frame[col].astype(float)
    context = {
        "model_name": model["name"],
        "model_version": model["version"],
        "config_hash": model["config_hash"],
        "run_ids": run_ids,
        "start_date": exposures["provenance"].get("start_date"),
        "end_date": exposures["provenance"].get("end_date"),
    }
    try:
        result = fn(
            frame(holdings),
            exp_frame,
            factor_returns,
            tuple(spec["styles"]),
            tuple(spec["industry_codes"]),
            benchmark=None if benchmark is None else frame(benchmark),
            context=context,
            first_observed=spec["first_observed"],
        )
    except ValueError as exc:  # fu's ReconciliationError is a ValueError
        raise ReportError(f"fu refused the attribution: {exc}") from exc
    computed = result.as_dict() if hasattr(result, "as_dict") else dict(result)
    daily = getattr(result, "daily", None)
    daily_rows = []
    if daily is not None:
        keep = [
            "date",
            "portfolio",
            "benchmark",
            "total",
            *spec["factors"],
            "specific",
            "unattributed",
            "error",
        ]
        daily_rows = [
            {k: _plain(v) for k, v in rec.items() if k in keep} for rec in daily.to_dict(orient="records")
        ]
    for note in computed.get("limitations", []):
        if note not in limitations:
            limitations.append(note)
    return {
        "schema": SCHEMA,
        "mode": "active" if benchmark is not None else "portfolio",
        "model": model,
        "production": exposures["provenance"].get("production"),
        "window": {
            "start_date": exposures["provenance"].get("start_date"),
            "end_date": exposures["provenance"].get("end_date"),
        },
        "run_ids": run_ids,
        "runs": lineage,
        "fafnir_version": exposures["provenance"].get("fafnir_version"),
        "fu_version": fu_version,
        "styles": spec["styles"],
        "industry_codes": spec["industry_codes"],
        "checks": {"weight_sums": weights, **sessions, **gaps},
        "total_return": computed.get("total_return"),
        "portfolio_return": computed.get("portfolio_return"),
        "benchmark_return": computed.get("benchmark_return"),
        "contributions": computed.get("contributions", {}),
        "groups": computed.get("groups", {}),
        "reconciliation": computed.get("reconciliation", {}),
        "daily": daily_rows,
        "fu_context": computed.get("context", {}),
        "limitations": limitations,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--exposures", type=Path, action="append", required=True)
    p.add_argument("--specific", type=Path, action="append", required=True)
    p.add_argument("--returns", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--holdings", type=Path, required=True)
    p.add_argument("--benchmark", type=Path)
    p.add_argument("--runs", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        result = attribute(
            combine([load_read(x, "factor_exposures") for x in a.exposures], "factor_exposures"),
            combine([load_read(x, "factor_specific") for x in a.specific], "factor_specific"),
            load_read(a.returns, "factor_returns"),
            load_read(a.models, "factor_models"),
            load_weights(a.holdings),
            load_weights(a.benchmark) if a.benchmark else None,
            runs=load_read(a.runs, "factor_runs") if a.runs else None,
        )
    except ReportError as exc:
        print(f"attribution_report: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
