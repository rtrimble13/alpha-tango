#!/usr/bin/env python3
"""Inputs, checks and summary for factor-model-health (Section H of the skill).

Reads what fafnir stored about a model's runs, never recomputing it: the diagnostics
fu computed and judged against its own thresholds (``duk factor diagnostics``), the
runs fafnir promoted (``duk factor runs``), the model registry (``duk factor models``)
and, when the reader has fafnir's MCP ops profile, the factor data-quality flags
(``dq_queue`` with ``check_name="factor_*"``). alpha-tango ADR 0002 decision 3: the
diagnostics are fu's and the thresholds fu's configuration; this script adds no
threshold and judges nothing fu did not judge. It sorts, groups and counts.

It refuses reads of different model versions, and a run of the model whose config
hash is not the model's. A diagnostic with no value is listed as undefined, never as
zero. A flag file that is missing is said to be missing, never read as a clean queue.

Standard library only, no network. Usage:

    python scripts/health_review.py --diagnostics diagnostics.json \
        [--diagnostics whole_run.json] --runs runs.json --models models.json \
        [--dq dq_flags.json] --out health.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "factor-model-health-summary/1.0"

#: Diagnostic names grouped for the report (fu's catalogue, ``fu.diagnostics.factor``).
COVERAGE_NAMES = (
    "covered_count",
    "estu_count",
    "estu_count_change",
    "thin_industries",
    "estu_cap_share_carried_back",
    "estu_cap_share_estimated",
    "imputed_share",
)


class HealthError(ValueError):
    """The inputs cannot be reviewed as given; the message says why."""


def load_read(path: Path, read: str) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or "provenance" not in doc or "rows" not in doc:
        raise HealthError(f"{path}: not a duk factor JSON answer (no provenance and rows)")
    if doc["provenance"].get("read") != read:
        raise HealthError(f"{path}: expected the {read} read, found {doc['provenance'].get('read')!r}")
    if read == "factor_diagnostics" and not doc["provenance"].get("model"):
        raise HealthError(f"{path}: the provenance names no model version")
    return doc


def load_dq(path: Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or "rows" not in doc:
        raise HealthError(f"{path}: not a dq_queue answer (no rows)")
    return doc


def model_key(prov: dict) -> tuple:
    m = prov["model"]
    return (m["name"], m["version"], m["config_hash"])


def model_rows(model: dict, models: dict) -> list[dict]:
    rows = [
        r
        for r in models["rows"]
        if r["model_name"] == model["name"] and r["model_version"] == model["version"]
    ]
    if not rows:
        raise HealthError(f"the models read has no rows for {model['name']}@{model['version']}")
    if {r["config_hash"] for r in rows} != {model["config_hash"]}:
        raise HealthError(f"the models read gives {model['name']}@{model['version']} another config hash")
    return sorted(rows, key=lambda r: r["position"])


def run_summary(runs: dict, model: dict) -> tuple[dict, list[str]]:
    mine = [
        r
        for r in runs["rows"]
        if r.get("model_name") == model["name"] and r.get("model_version") == model["version"]
    ]
    findings: list[str] = []
    for r in mine:
        if r.get("config_hash") != model["config_hash"]:
            raise HealthError(
                f"run {r['run_id']} of the model has config hash {r.get('config_hash')}, not the model's"
            )
    promoted = [r for r in mine if r.get("status") == "promoted"]
    superseded = [r for r in mine if r.get("status") == "superseded"]
    latest = max(promoted, key=lambda r: (r.get("date_to") or "", r.get("loaded_at") or ""), default=None)
    if latest is None:
        findings.append("no promoted run of the model is in the runs read")
    by_type: dict[str, int] = {}
    for r in promoted:
        by_type[r.get("run_type") or "unknown"] = by_type.get(r.get("run_type") or "unknown", 0) + 1
    fu_versions = sorted({r.get("fu_version") for r in promoted if r.get("fu_version")})
    if len(fu_versions) > 1:
        findings.append(f"promoted runs were computed by more than one fu version: {', '.join(fu_versions)}")
    keep = ("run_id", "run_type", "date_from", "date_to", "status", "fu_version", "fu_git_sha", "loaded_at")
    return {
        "runs_read": len(mine),
        "promoted": len(promoted),
        "superseded": len(superseded),
        "promoted_by_type": by_type,
        "fu_versions": fu_versions,
        "latest": None if latest is None else {k: latest.get(k) for k in keep},
    }, findings


def diagnostics_summary(rows: list[dict]) -> dict:
    breaches = [r for r in rows if r.get("breached")]
    undefined = [r for r in rows if r.get("value") is None]
    dated = sorted({r["trade_date"] for r in rows if r.get("trade_date")})
    latest = dated[-1] if dated else None

    def key(r: dict) -> tuple:
        return (
            r.get("scope") or "",
            r.get("name") or "",
            r.get("factor_code") or "",
            r.get("trade_date") or "",
        )

    def plain(r: dict) -> dict:
        return {
            k: r.get(k)
            for k in ("trade_date", "scope", "name", "factor_code", "value", "threshold", "breached")
        }

    on_latest = [plain(r) for r in sorted(rows, key=key) if r.get("trade_date") == latest]
    whole_run = [plain(r) for r in sorted(rows, key=key) if not r.get("trade_date")]
    coverage = [r for r in on_latest if r["name"] in COVERAGE_NAMES]
    bias = [r for r in whole_run if r["name"].startswith("bias_")]
    counts: dict[str, int] = {}
    for r in breaches:
        counts[r.get("scope") or "unknown"] = counts.get(r.get("scope") or "unknown", 0) + 1
    return {
        "latest_date": latest,
        "dates": dated,
        "rows": len(rows),
        "breaches": [plain(r) for r in sorted(breaches, key=key)],
        "breaches_by_scope": counts,
        "undefined": [plain(r) for r in sorted(undefined, key=key)],
        "latest_date_rows": on_latest,
        "whole_run_rows": whole_run,
        "coverage": coverage,
        "bias": bias,
    }


def dq_summary(dq: dict | None) -> tuple[dict | None, list[str]]:
    if dq is None:
        return None, [
            "data-quality flags were not read (fafnir's MCP ops profile, dq_queue with check_name "
            "factor_*); their absence here is not a clean queue"
        ]
    rows = [r for r in dq["rows"] if str(r.get("check_name", "")).startswith("factor_")]
    notes = []
    if dq.get("truncated"):
        notes.append("the data-quality read was truncated: more flags exist than were read")
    counts: dict[str, dict[str, int]] = {}
    for r in rows:
        c = counts.setdefault(r["check_name"], {})
        c[r.get("severity") or "unknown"] = c.get(r.get("severity") or "unknown", 0) + 1
    keep = ("dq_flag_id", "check_name", "severity", "record_key", "detected_at", "resolved_at")
    return {
        "state": dq.get("state"),
        "flags": len(rows),
        "by_check": counts,
        "rows": [{k: r.get(k) for k in keep} for r in rows],
        "truncated": bool(dq.get("truncated")),
    }, notes


def review(diagnostics: list[dict], runs: dict, models: dict, dq: dict | None = None) -> dict:
    keys = {model_key(d["provenance"]) for d in diagnostics}
    if len(keys) != 1:
        raise HealthError(
            f"the diagnostics files name different model versions or config hashes: {sorted(keys)}"
        )
    model = diagnostics[0]["provenance"]["model"]
    rows_model = model_rows(model, models)
    limitations: list[str] = []
    for d in [*diagnostics, runs]:
        for n in d["provenance"].get("notes", []):
            if n not in limitations:
                limitations.append(n)
    seen: set[tuple] = set()
    rows: list[dict] = []
    for d in diagnostics:
        for r in d["rows"]:
            k = (r["run_id"], r.get("trade_date"), r["scope"], r["name"], r.get("factor_code"))
            if k not in seen:
                seen.add(k)
                rows.append(r)
    runs_part, findings = run_summary(runs, model)
    diag = diagnostics_summary(rows)
    if not rows:
        findings.append("the diagnostics read holds no rows")
    if diag["undefined"]:
        limitations.append(f"{len(diag['undefined'])} diagnostics have no value (undefined, not zero)")
    if not diag["whole_run_rows"]:
        limitations.append(
            "no whole-run statistics were read: read the diagnostics of the run as well (--run)"
        )
    latest = runs_part["latest"]
    if latest and diag["latest_date"] and latest["date_to"] and latest["date_to"] > diag["latest_date"]:
        findings.append(
            f"the latest promoted run reaches {latest['date_to']}, later than the diagnostics read "
            f"({diag['latest_date']}): read the diagnostics of {latest['date_to']}"
        )
    dq_part, dq_notes = dq_summary(dq)
    limitations.extend(dq_notes)
    unmeasured = [
        r["factor_code"] for r in rows_model if r["role"] == "style" and r["first_observed_date"] is None
    ]
    return {
        "schema": SCHEMA,
        "model": model,
        "production": diagnostics[0]["provenance"].get("production"),
        "model_status": rows_model[0].get("model_status"),
        "factors": [r["factor_code"] for r in rows_model],
        "first_observed_unmeasured": unmeasured,
        "run_ids": sorted({r for d in diagnostics for r in d["provenance"].get("run_ids", [])}),
        "fafnir_version": diagnostics[0]["provenance"].get("fafnir_version"),
        "runs": runs_part,
        "diagnostics": diag,
        "data_quality": dq_part,
        "findings": findings,
        "limitations": limitations,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--diagnostics", type=Path, action="append", required=True)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--dq", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        result = review(
            [load_read(x, "factor_diagnostics") for x in a.diagnostics],
            load_read(a.runs, "factor_runs"),
            load_read(a.models, "factor_models"),
            load_dq(a.dq) if a.dq else None,
        )
    except HealthError as exc:
        print(f"health_review: {exc}", file=sys.stderr)
        return 2
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
