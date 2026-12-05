"""Light check of skills/factor-analysis/factor-model-health/scripts/health_review.py.

Runs it on synthetic duk factor answers (tests/fixtures/factor_analysis) and checks
that it reports fu's breaches as stored, adds no threshold of its own, lists an
undefined diagnostic as undefined rather than zero, and says a data-quality read that
did not happen did not happen.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "factor-analysis" / "factor-model-health" / "scripts" / "health_review.py"
FIX = REPO / "tests" / "fixtures" / "factor_analysis"

_spec = importlib.util.spec_from_file_location("health_review", SCRIPT)
hr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hr)


def _doc(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def test_the_review_reports_fus_breaches_runs_and_gaps(tmp_path: Path) -> None:
    out = tmp_path / "health.json"
    code = hr.main(
        [
            "--diagnostics",
            str(FIX / "diagnostics.json"),
            "--runs",
            str(FIX / "runs.json"),
            "--models",
            str(FIX / "models.json"),
            "--out",
            str(out),
        ]
    )
    assert code == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["schema"] == "factor-model-health-summary/1.0"
    assert report["model"]["name"] == "us_equity_v1"
    diag = report["diagnostics"]
    # Exactly the rows fu marked breached, nothing judged here.
    assert [(b["name"], b["factor_code"]) for b in diag["breaches"]] == [
        ("imputed_share", "momentum"),
        ("share_high_cooks", None),
    ]
    assert diag["breaches_by_scope"] == {"exposure": 1, "return": 1}
    assert diag["latest_date"] == "2020-06-04"
    # max_vif has no value: undefined, not zero.
    assert [u["name"] for u in diag["undefined"]] == ["max_vif"]
    assert any("undefined, not zero" in n for n in report["limitations"])
    assert {r["name"] for r in diag["coverage"]} >= {"covered_count", "estu_count", "imputed_share"}
    assert {r["name"] for r in diag["bias"]} == {"bias_statistic", "bias_observations"}
    runs = report["runs"]
    assert runs["promoted"] == 1 and runs["superseded"] == 1
    assert runs["latest"]["run_id"] == "00000000-0000-5000-8000-000000000001"
    assert report["first_observed_unmeasured"] == []
    assert report["data_quality"] is None
    assert any("not a clean queue" in n for n in report["limitations"])


def test_a_dq_read_is_summarized_and_a_truncated_one_is_said() -> None:
    dq = {
        "rows": [
            {
                "dq_flag_id": 7,
                "check_name": "factor_imputation_rate",
                "severity": "warn",
                "record_key": "k",
                "detected_at": "2020-06-05",
                "resolved_at": None,
            },
            {
                "dq_flag_id": 8,
                "check_name": "price_gap",
                "severity": "warn",
                "record_key": "p",
                "detected_at": "2020-06-05",
                "resolved_at": None,
            },
        ],
        "row_count": 2,
        "truncated": True,
        "state": "open",
    }
    report = hr.review([_doc("diagnostics")], _doc("runs"), _doc("models"), dq)
    assert report["data_quality"]["flags"] == 1  # factor_* only
    assert report["data_quality"]["by_check"] == {"factor_imputation_rate": {"warn": 1}}
    assert any("truncated" in n for n in report["limitations"])


def test_a_run_with_another_config_hash_is_refused() -> None:
    runs = copy.deepcopy(_doc("runs"))
    runs["rows"][1]["config_hash"] = "f" * 64
    with pytest.raises(hr.HealthError, match="config hash"):
        hr.review([_doc("diagnostics")], runs, _doc("models"))


def test_a_later_run_than_the_diagnostics_read_is_a_finding() -> None:
    runs = copy.deepcopy(_doc("runs"))
    runs["rows"][1]["date_to"] = "2020-06-05"
    report = hr.review([_doc("diagnostics")], runs, _doc("models"))
    assert any("later than the diagnostics read" in f for f in report["findings"])
