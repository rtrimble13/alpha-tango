#!/usr/bin/env python3
"""Inputs, checks and outputs for factor-exposure-report (Section E of the skill).

Two modes:

- ``security``: one security's exposures over a window, tabulated from the rows of
  ``duk factor exposures --json`` as they are, with each style's first and last value.
- ``portfolio``: a portfolio's exposures, and its active exposures against a benchmark,
  per date. The aggregation is ``fu.analysis.portfolio_exposures`` (fu 0.6.0 or later),
  never done here: alpha-tango ADR 0002 decision 3 keeps the factor math in fu, so a
  skill, a report and a manual analysis give the same numbers.

What this script does itself is shape and check: it reads the saved JSON and CSV
files, refuses reads of different model versions, takes the model's styles (in
position order), industry factor codes and first fully observed dates from the
``duk factor models`` rows, notes each date's weight sum without rescaling it, and
writes one JSON summary carrying the reads' provenance and every limitation. Coverage,
uncovered names and the covered-basis figure are fu's (``PortfolioExposures``).

Usage:

    python scripts/exposure_report.py security --exposures exposures.json \
        --models models.json --security-id 2 --out report.json
    python scripts/exposure_report.py portfolio --exposures exposures.json \
        --models models.json --holdings holdings.csv [--benchmark benchmark.csv] \
        --out report.json

Holdings and benchmark CSV: columns ``date``, ``security_id``, ``weight`` (decimal
weights held at the close of ``date``).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "factor-exposure-report-summary/1.0"
FU_MIN_VERSION = (0, 6, 0)
WEIGHT_SUM_TOLERANCE = 1e-6


class ReportError(ValueError):
    """The inputs cannot be reported as given; the message says why."""


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
def load_read(path: Path, read: str) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or "provenance" not in doc or "rows" not in doc:
        raise ReportError(f"{path}: not a duk factor JSON answer (no provenance and rows)")
    if doc["provenance"].get("read") != read:
        raise ReportError(f"{path}: expected the {read} read, found {doc['provenance'].get('read')!r}")
    return doc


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


def model_of(exposures: dict, models: dict) -> tuple[dict, list[str]]:
    """The exposures read's model version, checked against the models read, and its
    styles in position order."""
    model, spec = model_spec(exposures, models)
    return model, spec["styles"]


def model_spec(exposures: dict, models: dict) -> tuple[dict, dict]:
    """The exposures read's model version, checked against the models read, and what
    fu needs of it: the styles in position order, the industry factor codes in
    position order (each exposure row's ``industry_code`` is one of them), and each
    factor's first fully observed date."""
    m = exposures["provenance"].get("model")
    if not m:
        raise ReportError("the exposures read names no model version")
    rows = [r for r in models["rows"] if r["model_name"] == m["name"] and r["model_version"] == m["version"]]
    if not rows:
        raise ReportError(f"the models read has no rows for {m['name']}@{m['version']}")
    if {r["config_hash"] for r in rows} != {m["config_hash"]}:
        raise ReportError(f"the models read gives {m['name']}@{m['version']} another config hash")
    ordered = sorted(rows, key=lambda r: r["position"])
    return m, {
        "styles": [r["factor_code"] for r in ordered if r["role"] == "style"],
        "industry_codes": [r["factor_code"] for r in ordered if r["role"] == "industry"],
        "first_observed": {
            r["factor_code"]: r["first_observed_date"]
            for r in ordered
            if r["first_observed_date"] is not None
        },
    }


def provenance_block(exposures: dict, model: dict) -> dict:
    prov = exposures["provenance"]
    return {
        "model": model,
        "production": prov.get("production"),
        "window": {"start_date": prov.get("start_date"), "end_date": prov.get("end_date")},
        "run_ids": sorted(prov.get("run_ids", [])),
        "fafnir_version": prov.get("fafnir_version"),
    }


# --------------------------------------------------------------------------- #
# Security mode: the rows as they are
# --------------------------------------------------------------------------- #
def security_report(exposures: dict, models: dict, security_id: int) -> dict:
    model, styles = model_of(exposures, models)
    rows = sorted((r for r in exposures["rows"] if r["security_id"] == security_id), key=lambda r: r["date"])
    limitations = list(exposures["provenance"].get("notes", []))
    if not rows:
        limitations.append(
            f"security {security_id} has no exposure row in the window: it is outside the model's "
            "coverage (a fund, ETF, ADR, secondary share class, or no statements) or the window "
            "is outside the model's history"
        )
    series = []
    for r in rows:
        series.append(
            {
                "date": r["date"],
                "run_id": r["run_id"],
                "in_estu": r["in_estu"],
                "covered": r["covered"],
                "industry_code": r["industry_code"],
                "industry_carried_back": r["industry_carried_back"],
                "exposures": {s: r.get(s) for s in styles},
                "imputed": {s: bool(r.get(f"{s}__imputed")) for s in styles},
            }
        )
    change = {}
    for s in styles:
        observed = [p["exposures"][s] for p in series if p["exposures"][s] is not None]
        change[s] = (
            {"first": observed[0], "last": observed[-1], "change": observed[-1] - observed[0]}
            if observed
            else None
        )
    imputed_share = {
        s: (sum(p["imputed"][s] for p in series) / len(series) if series else None) for s in styles
    }
    for s, share in imputed_share.items():
        if share:
            limitations.append(f"{s}: imputed on {share:.0%} of the sessions shown")
    industries = sorted({p["industry_code"] for p in series if p["industry_code"] is not None})
    if len(industries) > 1:
        limitations.append(f"industry changed within the window: {', '.join(industries)}")
    if any(p["industry_carried_back"] for p in series):
        limitations.append("the industry code is carried back from a later filing on some sessions")
    return {
        "schema": SCHEMA,
        "mode": "security",
        **provenance_block(exposures, model),
        "security_id": security_id,
        "styles": styles,
        "series": series,
        "change": change,
        "imputed_share": imputed_share,
        "limitations": limitations,
    }


# --------------------------------------------------------------------------- #
# Portfolio mode: checks here, aggregation in fu
# --------------------------------------------------------------------------- #
def weight_checks(name: str, weights: list[dict]) -> tuple[dict, list[str]]:
    """Each date's weight sum, noted when it is not 1 and never rescaled. Which holdings
    have no exposure is fu's to say (``PortfolioExposures.uncovered``)."""
    sums: dict[str, float] = {}
    for w in weights:
        sums[w["date"]] = sums.get(w["date"], 0.0) + w["weight"]
    notes = [
        f"{name} weights on {d} sum to {total:.6f}, not 1; reported as given, not rescaled"
        for d, total in sorted(sums.items())
        if abs(total - 1.0) > WEIGHT_SUM_TOLERANCE
    ]
    return {"weight_sums": sums}, notes


def fu_portfolio_exposures():
    """``fu.analysis.portfolio_exposures``, or a clear refusal naming what is missing."""
    try:
        import fu
        from fu import analysis
    except ImportError as exc:
        raise ReportError("fu is not installed: the portfolio mode needs fu 0.6.0 or later") from exc
    version = tuple(int(p) for p in fu.__version__.split(".")[:3])
    fn = getattr(analysis, "portfolio_exposures", None)
    if version < FU_MIN_VERSION or fn is None:
        raise ReportError(
            f"fu {fu.__version__} has no fu.analysis.portfolio_exposures: the portfolio mode needs "
            "fu 0.6.0 or later"
        )
    return fn, fu.__version__


def portfolio_report(
    exposures: dict, models: dict, holdings: list[dict], benchmark: list[dict] | None, fn=None
) -> dict:
    model, spec = model_spec(exposures, models)
    prov = exposures["provenance"]
    limitations = list(prov.get("notes", []))
    checks: dict[str, Any] = {}
    for name, weights in (("portfolio", holdings), ("benchmark", benchmark)):
        if weights is None:
            continue
        checks[name], notes = weight_checks(name, weights)
        limitations.extend(notes)

    if fn is None:
        fn, fu_version = fu_portfolio_exposures()
    else:
        fu_version = getattr(fn, "fu_version", None)
    import pandas as pd

    def frame(rows: list[dict]) -> Any:
        # duk's JSON and the CSVs carry dates as YYYY-MM-DD text; fu compares and
        # orders them, so both sides are parsed the same way.
        df = pd.DataFrame(rows)
        df["date"] = pd.to_datetime(df["date"])
        return df

    context = {
        "model_name": model["name"],
        "model_version": model["version"],
        "config_hash": model["config_hash"],
        "run_ids": sorted(prov.get("run_ids", [])),
        "start_date": prov.get("start_date"),
        "end_date": prov.get("end_date"),
    }
    result = fn(
        frame(holdings),
        frame(exposures["rows"]),
        tuple(spec["styles"]),
        tuple(spec["industry_codes"]),
        benchmark=None if benchmark is None else frame(benchmark),
        context=context,
        first_observed=spec["first_observed"],
    )
    computed = result.as_dict() if hasattr(result, "as_dict") else dict(result)
    for note in computed.get("limitations", []):
        if note not in limitations:
            limitations.append(note)
    return {
        "schema": SCHEMA,
        "mode": "portfolio",
        **provenance_block(exposures, model),
        "fu_version": fu_version,
        "styles": spec["styles"],
        "industry_codes": spec["industry_codes"],
        "checks": checks,
        "factors": computed.get("factors", []),
        "coverage": computed.get("coverage", []),
        "uncovered": computed.get("uncovered", []),
        "fu_context": computed.get("context", {}),
        "limitations": limitations,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="mode", required=True)
    for mode in ("security", "portfolio"):
        s = sub.add_parser(mode)
        s.add_argument("--exposures", type=Path, required=True)
        s.add_argument("--models", type=Path, required=True)
        s.add_argument("--out", type=Path, required=True)
        if mode == "security":
            s.add_argument("--security-id", type=int, required=True)
        else:
            s.add_argument("--holdings", type=Path, required=True)
            s.add_argument("--benchmark", type=Path)
    a = p.parse_args(argv)
    try:
        exposures = load_read(a.exposures, "factor_exposures")
        models = load_read(a.models, "factor_models")
        if a.mode == "security":
            result = security_report(exposures, models, a.security_id)
        else:
            result = portfolio_report(
                exposures,
                models,
                load_weights(a.holdings),
                load_weights(a.benchmark) if a.benchmark else None,
            )
    except ReportError as exc:
        print(f"exposure_report: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
