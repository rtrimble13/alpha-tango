#!/usr/bin/env python3
"""Inputs, checks and outputs for factor-risk-decomposition (Section D of the skill).

The decomposition itself is ``fu.analysis.risk_decomposition`` (fu 0.7.0 or later):
total (or active) variance at one close split into a factor part ``x'Fx`` and a
specific part ``sum a_i^2 s_i^2``, each factor's and each security's contribution,
and each factor's marginal contribution to risk. alpha-tango ADR 0002 decision 3 keeps
that math in fu; this script never multiplies a covariance matrix itself.

What it does is shape and check:

- reads the saved ``duk factor exposures``, ``specific``, ``covariance`` and ``models``
  JSON, refuses reads of different model versions, a correlation matrix in place of a
  covariance, a covariance dated after the analysis date, and a matrix whose labels
  are not the model's factors; it orders the matrix as fu expects (market, industries,
  styles) by its labels, never by position;
- joins each security's exposures on the analysis date to its specific risk, refusing
  a pair from different runs;
- takes the holdings in force on the analysis date (the latest on or before it), notes
  weight sums other than 1 without rescaling, lists every held name with no exposure
  or no specific risk with its weight, and the weight on imputed exposures;
- holds fu's result to the reconciliation ADR 0002 decision 7 asks for: factor plus
  specific contributions, and the securities' contributions, each sum to the total
  variance within ``RECONCILIATION_TOLERANCE`` of it; a miss is refused, never
  reported.

Usage:

    python scripts/risk_report.py --exposures exposures.json --specific specific.json \
        --covariance covariance.json --models models.json --holdings holdings.csv \
        [--benchmark benchmark.csv] [--date YYYY-MM-DD] [--top 10] --out risk.json
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA = "factor-risk-decomposition-summary/1.0"
FU_MIN_VERSION = (0, 7, 0)
WEIGHT_SUM_TOLERANCE = 1e-6
ANNUALIZATION = 252
#: Contributions must sum to the total variance within this share of it (plus 1e-15).
RECONCILIATION_TOLERANCE = 1e-9


class ReportError(ValueError):
    """The inputs cannot be decomposed as given; the message says why."""


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
def load_read(path: Path, read: str) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or "provenance" not in doc or "rows" not in doc:
        raise ReportError(f"{path}: not a duk factor JSON answer (no provenance and rows)")
    if doc["provenance"].get("read") != read:
        raise ReportError(f"{path}: expected the {read} read, found {doc['provenance'].get('read')!r}")
    if read != "factor_models" and not doc["provenance"].get("model"):
        raise ReportError(f"{path}: the provenance names no model version")
    return doc


def model_key(prov: dict) -> tuple:
    m = prov["model"]
    return (m["name"], m["version"], m["config_hash"])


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
    m = read["provenance"]["model"]
    rows = [r for r in models["rows"] if r["model_name"] == m["name"] and r["model_version"] == m["version"]]
    if not rows:
        raise ReportError(f"the models read has no rows for {m['name']}@{m['version']}")
    if {r["config_hash"] for r in rows} != {m["config_hash"]}:
        raise ReportError(f"the models read gives {m['name']}@{m['version']} another config hash")
    ordered = sorted(rows, key=lambda r: r["position"])
    styles = [r["factor_code"] for r in ordered if r["role"] == "style"]
    industries = [r["factor_code"] for r in ordered if r["role"] == "industry"]
    markets = [r["factor_code"] for r in ordered if r["role"] == "market"]
    if markets != ["market"]:
        raise ReportError(
            f"the model's market factors are {markets}; fu's decomposition expects one, 'market'"
        )
    return m, {"styles": styles, "industry_codes": industries, "fu_order": ["market", *industries, *styles]}


# --------------------------------------------------------------------------- #
# Checks (shaping only)
# --------------------------------------------------------------------------- #
def covariance_matrix(cov: dict, order: list[str], day: str) -> tuple[list[list[float]], str]:
    prov = cov["provenance"]
    if prov.get("matrix", "covariance") != "covariance":
        raise ReportError("the covariance read is a correlation matrix: read it again without --correlation")
    as_of = prov.get("as_of")
    if as_of is None or as_of > day:
        raise ReportError(f"the covariance is as of {as_of}, not on or before the analysis date {day}")
    rows = {r["factor"]: r for r in cov["rows"]}
    if set(rows) != set(order):
        raise ReportError(
            "the covariance's factors are not the model's: "
            f"missing {sorted(set(order) - set(rows))}, extra {sorted(set(rows) - set(order))}"
        )
    matrix = []
    for a in order:
        line = []
        for b in order:
            v = rows[a].get(b)
            if v is None or not math.isfinite(float(v)):
                raise ReportError(f"the covariance has no value for ({a}, {b})")
            line.append(float(v))
        matrix.append(line)
    return matrix, as_of


def held_on(weights: list[dict], day: str) -> tuple[str | None, dict[int, float]]:
    dates = sorted({w["date"] for w in weights if w["date"] <= day})
    if not dates:
        return None, {}
    held = dates[-1]
    out: dict[int, float] = {}
    for w in weights:
        if w["date"] == held:
            out[w["security_id"]] = out.get(w["security_id"], 0.0) + w["weight"]
    return held, out


def rows_on(exposures: dict, specific: dict, day: str) -> list[dict]:
    spec = {}
    for s in specific["rows"]:
        if s["date"] == day:
            spec[s["security_id"]] = s
    out = []
    for r in exposures["rows"]:
        if r["date"] != day:
            continue
        row = dict(r)
        s = spec.get(r["security_id"])
        if s is not None:
            if s["run_id"] != r["run_id"]:
                raise ReportError(
                    f"security {r['security_id']} on {day}: exposures from run {r['run_id']} and specific "
                    f"risk from run {s['run_id']}; read both again"
                )
            row["specific_risk"] = s.get("specific_risk")
            row["specific_risk_structural"] = s.get("specific_risk_structural")
        else:
            row["specific_risk"] = None
            row["specific_risk_structural"] = None
        out.append(row)
    return out


def coverage(rows: list[dict], sides: dict[str, dict[int, float]], styles: list[str]) -> dict:
    by_id = {r["security_id"]: r for r in rows}
    unusable, imputed = [], {}
    for side, held in sides.items():
        imputed[side] = 0.0
        for sid, w in sorted(held.items()):
            r = by_id.get(sid)
            if r is None or not r.get("covered"):
                unusable.append({"side": side, "security_id": sid, "weight": w, "reason": "no exposure"})
            elif r.get("specific_risk") is None:
                unusable.append({"side": side, "security_id": sid, "weight": w, "reason": "no specific risk"})
            elif r.get("industry_code") is None or any(r.get(s) is None for s in styles):
                unusable.append(
                    {"side": side, "security_id": sid, "weight": w, "reason": "incomplete exposures"}
                )
            elif r.get("imputed"):
                imputed[side] += w
    return {"left_out": unusable, "imputed_weight": imputed}


# --------------------------------------------------------------------------- #
# The call to fu
# --------------------------------------------------------------------------- #
def fu_function(name: str):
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
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def reconcile(computed: dict) -> dict:
    total = computed.get("total_variance")
    rec = computed.get("reconciliation", {})
    bound = RECONCILIATION_TOLERANCE * abs(total or 0.0) + 1e-15
    for key in ("factor_sum_error", "security_sum_error"):
        err = rec.get(key)
        if err is None or not math.isfinite(err) or abs(err) > bound:
            raise ReportError(
                f"fu's contributions do not reconcile ({key} = {err}, bound {bound:.3e}): the inputs do not "
                "belong together; nothing is reported"
            )
    return {**rec, "bound": bound}


def decompose(
    exposures: dict,
    specific: dict,
    covariance: dict,
    models: dict,
    holdings: list[dict],
    benchmark: list[dict] | None,
    day: str | None = None,
    top: int = 10,
    fn=None,
) -> dict:
    keys = {model_key(x["provenance"]) for x in (exposures, specific, covariance)}
    if len(keys) != 1:
        raise ReportError(f"the reads name different model versions or config hashes: {sorted(keys)}")
    model, spec = model_spec(exposures, models)
    if day is None:
        dates = sorted({r["date"] for r in exposures["rows"]})
        if not dates:
            raise ReportError("the exposures read holds no rows")
        day = dates[-1]
    matrix, as_of = covariance_matrix(covariance, spec["fu_order"], day)
    rows = rows_on(exposures, specific, day)
    if not rows:
        raise ReportError(f"the exposures read has no rows on {day}")

    limitations: list[str] = []
    for doc in (exposures, specific, covariance):
        for n in doc["provenance"].get("notes", []):
            if n not in limitations:
                limitations.append(n)
    sides: dict[str, dict[int, float]] = {}
    held_dates: dict[str, str | None] = {}
    for name, weights in (("portfolio", holdings), ("benchmark", benchmark)):
        if weights is None:
            continue
        held_dates[name], sides[name] = held_on(weights, day)
        if held_dates[name] is None:
            raise ReportError(f"no {name} holdings on or before {day}")
        if held_dates[name] != day:
            limitations.append(f"{name} holdings of {held_dates[name]} are the latest on or before {day}")
        total = sum(sides[name].values())
        if abs(total - 1.0) > WEIGHT_SUM_TOLERANCE:
            limitations.append(f"{name} weights sum to {total:.6f}, not 1; decomposed as given, not rescaled")
    cover = coverage(rows, sides, spec["styles"])
    for gap in cover["left_out"]:
        limitations.append(
            f"{gap['side']} holding {gap['security_id']} (weight {gap['weight']:.4g}) "
            f"is left out: {gap['reason']}"
        )
    for side, w in cover["imputed_weight"].items():
        if w:
            limitations.append(f"{side} weight {w:.4g} is on names with an imputed exposure")

    if fn is None:
        fn, fu_version = fu_function("risk_decomposition")
    else:
        fu_version = getattr(fn, "fu_version", None)
    import numpy as np
    import pandas as pd

    run_ids = sorted({r["run_id"] for r in rows} | set(covariance["provenance"].get("run_ids", [])))
    context = {
        "model_name": model["name"],
        "model_version": model["version"],
        "config_hash": model["config_hash"],
        "run_ids": run_ids,
        "date": day,
        "covariance_as_of": as_of,
    }
    frame = pd.DataFrame(rows)
    for col in ("specific_risk", *spec["styles"]):
        frame[col] = frame[col].astype(float)
    result = fn(
        pd.Series(sides["portfolio"], dtype=float),
        frame,
        np.array(matrix, dtype=float),
        tuple(spec["styles"]),
        tuple(spec["industry_codes"]),
        benchmark=None if benchmark is None else pd.Series(sides["benchmark"], dtype=float),
        annualization=ANNUALIZATION,
        top=top,
        context=context,
    )
    computed = result.as_dict() if hasattr(result, "as_dict") else dict(result)
    reconciliation = reconcile(computed)
    for note in computed.get("limitations", []):
        if note not in limitations:
            limitations.append(note)

    def records(items: list[dict]) -> list[dict]:
        return [{k: _plain(v) for k, v in r.items()} for r in items]

    return {
        "schema": SCHEMA,
        "mode": "active" if benchmark is not None else "total",
        "model": model,
        "production": exposures["provenance"].get("production"),
        "date": day,
        "holdings_dates": held_dates,
        "covariance": {
            "as_of": as_of,
            "half_life_sessions": covariance["provenance"].get("half_life_sessions"),
        },
        "annualization": ANNUALIZATION,
        "run_ids": run_ids,
        "fafnir_version": exposures["provenance"].get("fafnir_version"),
        "fu_version": fu_version,
        "styles": spec["styles"],
        "industry_codes": spec["industry_codes"],
        "checks": cover,
        "total_risk": _plain(computed.get("total_risk")),
        "total_variance": _plain(computed.get("total_variance")),
        "factor_variance": _plain(computed.get("factor_variance")),
        "specific_variance": _plain(computed.get("specific_variance")),
        "factors": records(computed.get("factors", [])),
        "top_securities": records(computed.get("top_securities", [])),
        "reconciliation": reconciliation,
        "fu_context": computed.get("context", {}),
        "limitations": limitations,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--exposures", type=Path, required=True)
    p.add_argument("--specific", type=Path, required=True)
    p.add_argument("--covariance", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--holdings", type=Path, required=True)
    p.add_argument("--benchmark", type=Path)
    p.add_argument("--date", help="the analysis date (default: the latest date in the exposures read)")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        result = decompose(
            load_read(a.exposures, "factor_exposures"),
            load_read(a.specific, "factor_specific"),
            load_read(a.covariance, "factor_covariance"),
            load_read(a.models, "factor_models"),
            load_weights(a.holdings),
            load_weights(a.benchmark) if a.benchmark else None,
            day=a.date,
            top=a.top,
        )
    except ReportError as exc:
        print(f"risk_report: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
