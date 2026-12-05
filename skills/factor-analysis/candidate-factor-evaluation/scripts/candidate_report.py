#!/usr/bin/env python3
"""Inputs, checks, the stated bar and outputs for candidate-factor-evaluation (Section C).

The evaluation is ``fu.analysis.evaluate_candidate`` (fu 0.7.0 or later): the
candidate residualized against the model's industries and styles, then its IC and
rank IC by horizon, quantile spread, return net of the model, incremental R-squared,
variance inflation, correlation with each style and turnover. alpha-tango ADR 0002
decision 3 keeps that math in fu. fu makes no promotion decision; this script applies
the bar the user set (or the stated defaults, Section C.4) to fu's figures, criterion
by criterion, and never computes a statistic of its own.

Two modes:

- ``reads``: the candidate's values (CSV: ``date``, ``security_id``, ``value``, known
  at that close) and saved ``duk factor exposures`` and ``specific`` reads of the same
  sessions (several files each, for a window read in chunks), joined per security and
  session and handed to fu's function;
- ``fu-output``: the JSON that ``fu --format json factor evaluate`` printed (fu ran
  it against a run artifact it was given), checked against ``duk factor models`` and,
  when given, ``duk factor runs``.

Usage:

    python scripts/candidate_report.py reads --candidate candidate.csv \
        --exposures exposures.json --specific specific.json --models models.json \
        [--horizons 1,5,21] [--quantiles 5] [bar options] --out evaluation.json
    python scripts/candidate_report.py fu-output --fu-output fu_evaluate.json \
        --models models.json [--runs runs.json] [bar options] --out evaluation.json

Bar options (Section C.4): --min-dates, --t-min, --vif-max, --corr-max, --coverage-min.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA = "candidate-factor-evaluation-summary/1.0"
FU_MIN_VERSION = (0, 7, 0)

#: The stated default bar (Section C.4). Each is a parameter the user may set.
DEFAULT_BAR = {
    "min_dates": 252,
    "t_min": 3.0,
    "vif_max": 10.0,
    "corr_max": 0.7,
    "coverage_min": 0.8,
}


class ReportError(ValueError):
    """The inputs cannot be evaluated as given; the message says why."""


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
    keys = {model_key(d["provenance"]) for d in docs}
    if len(keys) != 1:
        raise ReportError(f"the {read} files name different model versions or config hashes: {sorted(keys)}")
    notes: list[str] = []
    for d in docs:
        for n in d["provenance"].get("notes", []):
            if n not in notes:
                notes.append(n)
    starts = [d["provenance"].get("start_date") or d["provenance"].get("date") for d in docs]
    ends = [d["provenance"].get("end_date") or d["provenance"].get("date") for d in docs]
    starts = [s for s in starts if s]
    ends = [e for e in ends if e]
    return {
        "provenance": {
            **docs[0]["provenance"],
            "run_ids": sorted({r for d in docs for r in d["provenance"].get("run_ids", [])}),
            "notes": notes,
            "start_date": min(starts) if starts else None,
            "end_date": max(ends) if ends else None,
        },
        "rows": [r for d in docs for r in d["rows"]],
    }


def load_candidate(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        need = {"date", "security_id", "value"}
        if not need <= set(reader.fieldnames or []):
            raise ReportError(f"{path}: needs the columns {sorted(need)}")
        rows, seen = [], set()
        for i, r in enumerate(reader, 2):
            try:
                key = (r["date"], int(r["security_id"]))
                value = float(r["value"]) if r["value"].strip() else None
            except ValueError as exc:
                raise ReportError(f"{path}:{i}: {exc}") from exc
            if key in seen:
                raise ReportError(f"{path}:{i}: security {key[1]} appears twice on {key[0]}")
            seen.add(key)
            if value is not None and not math.isfinite(value):
                raise ReportError(f"{path}:{i}: the value is not finite")
            rows.append({"date": key[0], "security_id": key[1], "value": value})
    if not rows:
        raise ReportError(f"{path}: no candidate values")
    return rows


def model_spec(model: dict, models: dict) -> dict:
    rows = [
        r
        for r in models["rows"]
        if r["model_name"] == model["name"] and r["model_version"] == model["version"]
    ]
    if not rows:
        raise ReportError(f"the models read has no rows for {model['name']}@{model['version']}")
    if {r["config_hash"] for r in rows} != {model["config_hash"]}:
        raise ReportError(f"the models read gives {model['name']}@{model['version']} another config hash")
    ordered = sorted(rows, key=lambda r: r["position"])
    return {
        "styles": [r["factor_code"] for r in ordered if r["role"] == "style"],
        "status": ordered[0].get("model_status"),
    }


def join_rows(exposures: dict, specific: dict, styles: list[str]) -> list[dict]:
    spec: dict[tuple, dict] = {}
    for s in specific["rows"]:
        key = (s["security_id"], s["date"])
        if key in spec and spec[key] != s:
            raise ReportError(f"two different return rows for security {key[0]} on {key[1]}")
        spec[key] = s
    out: dict[tuple, dict] = {}
    for r in exposures["rows"]:
        key = (r["security_id"], r["date"])
        if key in out:
            continue
        s = spec.get(key)
        row = {k: r.get(k) for k in ("security_id", "date", "run_id", "in_estu", "industry_code", *styles)}
        if s is not None:
            if s["run_id"] != r["run_id"]:
                raise ReportError(
                    f"security {key[0]} on {key[1]}: exposures from run {r['run_id']} and returns from run "
                    f"{s['run_id']}; read both again"
                )
            row.update({k: s.get(k) for k in ("regression_weight", "total_return", "specific_return")})
        else:
            row.update({"regression_weight": None, "total_return": None, "specific_return": None})
        out[key] = row
    return sorted(out.values(), key=lambda r: (r["date"], r["security_id"]))


# --------------------------------------------------------------------------- #
# The bar: fu's figures against stated thresholds, nothing computed
# --------------------------------------------------------------------------- #
def _abs(v: Any) -> float | None:
    return None if v is None else abs(float(v))


def apply_bar(evaluation: dict, bar: dict) -> dict:
    """Each criterion of Section C.4, judged on fu's figures as returned. A figure fu
    could not compute leaves its criterion undecided and the verdict inconclusive."""
    ic = evaluation.get("ic_by_horizon") or {}
    if not ic:
        raise ReportError("fu's evaluation has no IC by horizon")
    lead = "1" if "1" in ic else min(ic, key=lambda h: int(h))
    rank_ic = ic[lead]["rank_ic"]
    net = evaluation.get("return_net_of_model") or {}
    corr = evaluation.get("correlation_with_styles") or {}
    corr_values = [abs(v) for v in corr.values() if v is not None]
    max_corr = max(corr_values) if corr_values else None
    sign_ic = None if rank_ic.get("mean") is None else math.copysign(1, rank_ic["mean"])
    sign_net = None if net.get("mean") is None else math.copysign(1, net["mean"])
    criteria = [
        ("dates_evaluated", evaluation.get("dates_evaluated"), ">=", bar["min_dates"]),
        (f"rank_ic_t_abs_h{lead}", _abs(rank_ic.get("t_stat")), ">=", bar["t_min"]),
        ("return_net_of_model_t_abs", _abs(net.get("t_stat")), ">=", bar["t_min"]),
        ("vif_mean", evaluation.get("vif_mean"), "<=", bar["vif_max"]),
        ("max_abs_correlation_with_styles", max_corr, "<=", bar["corr_max"]),
        ("estu_coverage_mean", evaluation.get("estu_coverage_mean"), ">=", bar["coverage_min"]),
    ]
    judged = []
    for name, value, op, threshold in criteria:
        if value is None or (isinstance(value, float) and not math.isfinite(value)):
            passed = None
        else:
            passed = value >= threshold if op == ">=" else value <= threshold
        judged.append(
            {"criterion": name, "value": value, "test": op, "threshold": threshold, "passed": passed}
        )
    sign = None if sign_ic is None or sign_net is None else sign_ic == sign_net
    judged.append(
        {
            "criterion": "rank_ic_and_net_return_agree_in_sign",
            "value": sign,
            "test": "==",
            "threshold": True,
            "passed": sign,
        }
    )
    if any(j["passed"] is None for j in judged) or judged[0]["passed"] is False:
        verdict = "inconclusive"
    elif all(j["passed"] for j in judged):
        verdict = "meets the stated bar: refer to the owner for a decision on a new model version"
    else:
        verdict = "does not meet the stated bar"
    return {"lead_horizon": lead, "criteria": judged, "verdict": verdict}


# --------------------------------------------------------------------------- #
# The two modes
# --------------------------------------------------------------------------- #
def fu_function(name: str):
    try:
        import fu
        from fu import analysis
    except ImportError as exc:
        raise ReportError("fu is not installed: the reads mode needs fu 0.7.0 or later") from exc
    version = tuple(int(p) for p in fu.__version__.split(".")[:3])
    fn = getattr(analysis, name, None)
    if version < FU_MIN_VERSION or fn is None:
        raise ReportError(f"fu {fu.__version__} is older than 0.7.0: the reads mode needs fu.analysis.{name}")
    return fn, fu.__version__


def from_reads(
    candidate: list[dict],
    exposures: dict,
    specific: dict,
    models: dict,
    bar: dict,
    horizons: tuple[int, ...] = (1, 5, 21),
    quantiles: int = 5,
    fn=None,
) -> dict:
    keys = {model_key(x["provenance"]) for x in (exposures, specific)}
    if len(keys) != 1:
        raise ReportError(f"the reads name different model versions or config hashes: {sorted(keys)}")
    model = exposures["provenance"]["model"]
    spec = model_spec(model, models)
    rows = join_rows(exposures, specific, spec["styles"])
    if not rows:
        raise ReportError("the exposures read holds no rows")
    sessions = sorted({r["date"] for r in rows})
    inside = [c for c in candidate if sessions[0] <= c["date"] < sessions[-1] and c["value"] is not None]
    limitations: list[str] = []
    for doc in (exposures, specific):
        for n in doc["provenance"].get("notes", []):
            if n not in limitations:
                limitations.append(n)
    outside = len([c for c in candidate if c["value"] is not None]) - len(inside)
    if outside:
        limitations.append(
            f"{outside} candidate values are dated outside the sessions read (or on the last, which has no "
            "next session) and are not evaluated"
        )
    blank = len([c for c in candidate if c["value"] is None])
    if blank:
        limitations.append(f"{blank} candidate rows have no value; they are missing, not zero")
    if not inside:
        raise ReportError("no candidate value falls on a session read before the last one")
    if fn is None:
        fn, fu_version = fu_function("evaluate_candidate")
    else:
        fu_version = getattr(fn, "fu_version", None)
    import pandas as pd

    def frame(records: list[dict]) -> Any:
        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["date"])
        return df

    exp_frame = frame(rows)
    for col in ("regression_weight", "total_return", "specific_return", *spec["styles"]):
        exp_frame[col] = exp_frame[col].astype(float)
    run_ids = sorted(
        set(exposures["provenance"].get("run_ids", [])) | set(specific["provenance"].get("run_ids", []))
    )
    context = {
        "model_name": model["name"],
        "model_version": model["version"],
        "config_hash": model["config_hash"],
        "run_ids": run_ids,
        "date_from": sessions[0],
        "date_to": sessions[-1],
    }
    evaluation = fn(
        frame(inside),
        exp_frame,
        tuple(spec["styles"]),
        horizons=tuple(horizons),
        quantiles=quantiles,
        context=context,
    )
    return finish(
        "reads",
        model,
        exposures["provenance"].get("production"),
        run_ids,
        fu_version,
        evaluation,
        bar,
        limitations,
        exposures["provenance"].get("fafnir_version"),
        {"horizons": list(horizons), "quantiles": quantiles},
    )


def from_fu_output(doc: dict, models: dict, runs: dict | None, bar: dict) -> dict:
    if doc.get("command") != "factor evaluate":
        raise ReportError(f"not the output of fu factor evaluate (command {doc.get('command')!r})")
    if doc.get("status") != "ok":
        message = (doc.get("error") or {}).get("message")
        raise ReportError(f"fu factor evaluate failed: {message}; nothing to report")
    evaluation = doc.get("evaluation") or {}
    ctx = evaluation.get("context") or {}
    for k in ("model_name", "model_version", "config_hash"):
        if not ctx.get(k):
            raise ReportError(f"fu's evaluation names no {k}: the run it was evaluated against is unknown")
    model = {"name": ctx["model_name"], "version": ctx["model_version"], "config_hash": ctx["config_hash"]}
    spec = model_spec(model, models)
    limitations: list[str] = []
    run_ids = list(ctx.get("run_ids") or [])
    if runs is None:
        limitations.append(
            "duk factor runs was not read: whether fafnir serves the run fu evaluated against is not checked"
        )
    else:
        by_id = {r["run_id"]: r for r in runs["rows"]}
        for rid in run_ids:
            r = by_id.get(rid)
            if r is None:
                limitations.append(
                    f"run {rid}, which fu evaluated against, is not a run fafnir serves (a research run, "
                    "or one "
                    "not loaded): its figures cannot be checked against fafnir's"
                )
            elif r.get("config_hash") != model["config_hash"]:
                raise ReportError(f"run {rid} has config hash {r.get('config_hash')}, not the model's")
            elif r.get("status") != "promoted":
                limitations.append(f"run {rid} is {r.get('status')} in fafnir")
    production = spec["status"] == "production"
    return finish(
        "fu-output",
        model,
        production,
        run_ids,
        doc.get("fu_version"),
        evaluation,
        bar,
        limitations,
        None,
        {"candidate": doc.get("candidate")},
    )


def finish(
    mode: str,
    model: dict,
    production: Any,
    run_ids: list[str],
    fu_version: Any,
    evaluation: dict,
    bar: dict,
    limitations: list[str],
    fafnir_version: Any,
    parameters: dict,
) -> dict:
    version = tuple(int(p) for p in str(fu_version or "0.0.0").split(".")[:3])
    if fu_version is not None and version < FU_MIN_VERSION:
        raise ReportError(f"the evaluation was computed by fu {fu_version}; this skill needs 0.7.0 or later")
    for note in evaluation.get("limitations", []):
        if note not in limitations:
            limitations.append(note)
    judged = apply_bar(evaluation, bar)
    return {
        "schema": SCHEMA,
        "mode": mode,
        "model": {k: model.get(k) for k in ("name", "version", "status", "config_hash")},
        "production": production,
        "run_ids": run_ids,
        "fafnir_version": fafnir_version,
        "fu_version": fu_version,
        "parameters": parameters,
        "bar": bar,
        "evaluation": evaluation,
        "judgement": judged,
        "limitations": limitations,
    }


def _bar_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--min-dates", type=int, default=DEFAULT_BAR["min_dates"])
    p.add_argument("--t-min", type=float, default=DEFAULT_BAR["t_min"])
    p.add_argument("--vif-max", type=float, default=DEFAULT_BAR["vif_max"])
    p.add_argument("--corr-max", type=float, default=DEFAULT_BAR["corr_max"])
    p.add_argument("--coverage-min", type=float, default=DEFAULT_BAR["coverage_min"])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("reads")
    r.add_argument("--candidate", type=Path, required=True)
    r.add_argument("--exposures", type=Path, action="append", required=True)
    r.add_argument("--specific", type=Path, action="append", required=True)
    r.add_argument("--models", type=Path, required=True)
    r.add_argument("--horizons", default="1,5,21")
    r.add_argument("--quantiles", type=int, default=5)
    r.add_argument("--out", type=Path, required=True)
    _bar_args(r)
    f = sub.add_parser("fu-output")
    f.add_argument("--fu-output", type=Path, required=True)
    f.add_argument("--models", type=Path, required=True)
    f.add_argument("--runs", type=Path)
    f.add_argument("--out", type=Path, required=True)
    _bar_args(f)
    a = p.parse_args(argv)
    bar = {
        "min_dates": a.min_dates,
        "t_min": a.t_min,
        "vif_max": a.vif_max,
        "corr_max": a.corr_max,
        "coverage_min": a.coverage_min,
    }
    try:
        if a.mode == "reads":
            try:
                horizons = tuple(int(h) for h in a.horizons.split(","))
            except ValueError as exc:
                raise ReportError(f"--horizons {a.horizons!r}: expected integers like 1,5,21") from exc
            result = from_reads(
                load_candidate(a.candidate),
                combine([load_read(x, "factor_exposures") for x in a.exposures], "factor_exposures"),
                combine([load_read(x, "factor_specific") for x in a.specific], "factor_specific"),
                load_read(a.models, "factor_models"),
                bar,
                horizons=horizons,
                quantiles=a.quantiles,
            )
        else:
            result = from_fu_output(
                json.loads(a.fu_output.read_text(encoding="utf-8")),
                load_read(a.models, "factor_models"),
                load_read(a.runs, "factor_runs") if a.runs else None,
                bar,
            )
    except ReportError as exc:
        print(f"candidate_report: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
