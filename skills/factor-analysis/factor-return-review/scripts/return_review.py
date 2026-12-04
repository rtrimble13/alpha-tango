#!/usr/bin/env python3
"""Summary statistics for factor-return-review (Section M of the skill).

Reads the JSON that ``duk factor returns --json`` and ``duk factor indices --json``
write, checks that both name the same model version, and computes descriptive
statistics only: compounded returns over the window and its last N sessions, the
daily standard deviation (and, labelled as such, its sqrt(252) scaling), the share of
sessions with a large t-statistic, the largest moves by t-statistic, and each
mimicking index's change over the window beside the compounded factor return.

It estimates nothing: factor returns, standard errors and t-statistics are fu's, read
through fafnir. That keeps it inside alpha-tango ADR 0002 decision 3 (a skill's
scripts shape data and summarize; the model's math is fu's).

Standard library only, no network. Usage:

    python scripts/return_review.py --returns returns.json [--indices indices.json] \
        [--models models.json] [--recent 21] [--t-threshold 2.0] [--top 10] \
        --out review.json
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

SCHEMA = "factor-return-review-summary/1.0"
TRADING_DAYS = 252


class ReviewError(ValueError):
    """The inputs cannot be summarized as given; the message says why."""


def load(path: Path, read: str) -> dict:
    """One ``duk factor`` JSON answer: ``{"provenance": ..., "rows": [...]}``."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or "provenance" not in doc or "rows" not in doc:
        raise ReviewError(f"{path}: not a duk factor JSON answer (no provenance and rows)")
    prov = doc["provenance"]
    if prov.get("read") != read:
        raise ReviewError(f"{path}: expected the {read} read, found {prov.get('read')!r}")
    if read != "factor_models" and not prov.get("model"):
        raise ReviewError(f"{path}: the provenance names no model version")
    return doc


def model_key(prov: dict) -> tuple:
    m = prov["model"]
    return (m["name"], m["version"], m["config_hash"])


def compound(returns: list[float]) -> float:
    level = 1.0
    for r in returns:
        level *= 1.0 + r
    return level - 1.0


def summarize_factor(rows: list[dict], recent: int, t_threshold: float) -> dict:
    """Descriptive statistics of one factor's daily returns, rows in date order."""
    rets = [r["factor_return"] for r in rows if r["factor_return"] is not None]
    tstats = [r["t_stat"] for r in rows if r["t_stat"] is not None]
    missing = len(rows) - len(rets)
    out: dict = {
        "factor_code": rows[0]["factor_code"],
        "role": rows[0].get("role"),
        "sessions": len(rows),
        "sessions_without_return": missing,
        "first_session": rows[0]["trade_date"],
        "last_session": rows[-1]["trade_date"],
        "compounded_return": compound(rets) if rets else None,
        "recent_sessions": min(recent, len(rets)),
        "recent_compounded_return": compound(rets[-recent:]) if rets else None,
        "mean_daily_return": statistics.fmean(rets) if rets else None,
        "daily_std": statistics.stdev(rets) if len(rets) >= 2 else None,
        "share_abs_t_over_threshold": (
            sum(1 for t in tstats if abs(t) > t_threshold) / len(tstats) if tstats else None
        ),
    }
    sd = out["daily_std"]
    out["annualized_std_sqrt252"] = sd * math.sqrt(TRADING_DAYS) if sd is not None else None
    return out


def review(
    returns_doc: dict,
    indices_doc: dict | None = None,
    models_doc: dict | None = None,
    *,
    recent: int = 21,
    t_threshold: float = 2.0,
    top: int = 10,
) -> dict:
    prov = returns_doc["provenance"]
    docs = {"factor_returns": returns_doc}
    if indices_doc is not None:
        docs["factor_indices"] = indices_doc
    keys = {name: model_key(d["provenance"]) for name, d in docs.items()}
    if len(set(keys.values())) != 1:
        raise ReviewError(f"the reads name different model versions: {keys}; they are different models")
    name, version, config_hash = model_key(prov)
    model_rows: list[dict] = []
    if models_doc is not None:
        # duk factor models names a model in its provenance only for NAME@VERSION,
        # so its rows are matched to the returns' model version instead.
        model_rows = [
            r for r in models_doc["rows"] if r["model_name"] == name and r["model_version"] == version
        ]
        if not model_rows:
            raise ReviewError(f"the models read has no rows for {name}@{version}")
        if {r["config_hash"] for r in model_rows} != {config_hash}:
            raise ReviewError(f"the models read gives {name}@{version} another config hash")
        docs["factor_models"] = models_doc

    rows = returns_doc["rows"]
    if not rows:
        raise ReviewError("the returns read holds no rows for the window")
    by_factor: dict[str, list[dict]] = {}
    for r in sorted(rows, key=lambda r: (r["position"], r["trade_date"])):
        by_factor.setdefault(r["factor_code"], []).append(r)
    factors = [summarize_factor(fr, recent, t_threshold) for fr in by_factor.values()]

    moves = [r for r in rows if r["t_stat"] is not None and r["factor_return"] is not None]
    moves.sort(key=lambda r: (-abs(r["t_stat"]), r["trade_date"], r["factor_code"]))
    notable = [
        {k: r[k] for k in ("trade_date", "factor_code", "factor_return", "std_error", "t_stat", "run_id")}
        for r in moves[:top]
    ]

    indices = []
    if indices_doc is not None:
        by_index: dict[str, list[dict]] = {}
        for r in sorted(indices_doc["rows"], key=lambda r: (r["position"], r["trade_date"])):
            by_index.setdefault(r["factor_code"], []).append(r)
        compounded = {f["factor_code"]: f["compounded_return"] for f in factors}
        for code, ir in by_index.items():
            first, last = ir[0], ir[-1]
            # The window's index change runs from the level before its first session's
            # return, so it matches the factor returns compounded over the same sessions.
            start_level = first["level"] / (1.0 + first["index_return"])
            change = last["level"] / start_level - 1.0
            factor_ret = compounded.get(code)
            indices.append(
                {
                    "factor_code": code,
                    "method": first["method"],
                    "base_date": first["base_date"],
                    "base_level": first["base_level"],
                    "start_level": start_level,
                    "end_level": last["level"],
                    "window_change": change,
                    "factor_compounded_return": factor_ret,
                    "difference": None if factor_ret is None else change - factor_ret,
                }
            )

    first_observed = {r["factor_code"]: r["first_observed_date"] for r in model_rows}

    notes: list[str] = []
    for d in docs.values():
        for n in d["provenance"].get("notes", []):
            if n not in notes:
                notes.append(n)
    run_ids = sorted({rid for d in docs.values() for rid in d["provenance"].get("run_ids", [])})
    model = prov["model"]
    return {
        "schema": SCHEMA,
        "model": model,
        "production": prov.get("production"),
        "window": {"start_date": prov.get("start_date"), "end_date": prov.get("end_date")},
        "run_ids": run_ids,
        "fafnir_version": prov.get("fafnir_version"),
        "parameters": {"recent_sessions": recent, "t_threshold": t_threshold, "top_moves": top},
        "factors": factors,
        "notable_moves": notable,
        "indices": indices,
        "first_observed_date": first_observed,
        "limitations": notes,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--returns", type=Path, required=True)
    p.add_argument("--indices", type=Path)
    p.add_argument("--models", type=Path)
    p.add_argument("--recent", type=int, default=21)
    p.add_argument("--t-threshold", type=float, default=2.0)
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        result = review(
            load(a.returns, "factor_returns"),
            load(a.indices, "factor_indices") if a.indices else None,
            load(a.models, "factor_models") if a.models else None,
            recent=a.recent,
            t_threshold=a.t_threshold,
            top=a.top,
        )
    except ReviewError as exc:
        print(f"return_review: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
