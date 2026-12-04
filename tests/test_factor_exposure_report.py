"""Light check of skills/factor-analysis/factor-exposure-report/scripts/exposure_report.py.

The security mode is checked end to end on synthetic duk factor answers
(tests/fixtures/factor_analysis). The portfolio mode's aggregation is fu's
(fu.analysis.portfolio_exposures, fu 0.6.0 or later) and is tested in fu; here only
the script's own checks, its refusal without fu, and how it hands data to fu and
records the result are checked.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "factor-analysis" / "factor-exposure-report" / "scripts" / "exposure_report.py"
FIX = REPO / "tests" / "fixtures" / "factor_analysis"

_spec = importlib.util.spec_from_file_location("exposure_report", SCRIPT)
er = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(er)


def _doc(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def test_the_security_mode_reports_the_rows_with_provenance_and_limitations(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    code = er.main(
        ["security", "--exposures", str(FIX / "exposures.json"), "--models", str(FIX / "models.json"),
         "--security-id", "3", "--out", str(out)]
    )  # fmt: skip
    assert code == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["schema"] == "factor-exposure-report-summary/1.0"
    assert report["mode"] == "security"
    assert report["model"]["name"] == "us_equity_v1" and report["model"]["version"] == "1"
    assert report["run_ids"] == ["00000000-0000-5000-8000-000000000001"]
    assert report["styles"] == ["size", "momentum"]  # styles only, in position order
    assert [p["date"] for p in report["series"]] == ["2020-06-01", "2020-06-04"]
    # The exposures are the rows' own: size 0.4 then 0.5.
    assert report["change"]["size"]["first"] == pytest.approx(0.4)
    assert report["change"]["size"]["change"] == pytest.approx(0.1)
    # Security 3's momentum is imputed on both sessions: flagged, and said.
    assert report["imputed_share"]["momentum"] == pytest.approx(1.0)
    assert any(n.startswith("momentum: imputed on 100%") for n in report["limitations"])


def test_a_security_with_no_rows_is_reported_as_uncovered_not_zero() -> None:
    report = er.security_report(_doc("exposures"), _doc("models"), 99)
    assert report["series"] == []
    assert all(v is None for v in report["change"].values())
    assert any("no exposure row" in n for n in report["limitations"])


def test_the_weight_checks_list_uncovered_holdings_and_never_rescale() -> None:
    holdings = er.load_weights(FIX / "holdings.csv")
    checks, notes = er.weight_checks("portfolio", holdings, _doc("exposures"))
    assert checks["weight_sums"] == pytest.approx({"2020-06-01": 1.0, "2020-06-04": 0.9})
    assert checks["uncovered"] == {"2020-06-01": [4]}
    assert any("sum to 0.900000" in n and "not rescaled" in n for n in notes)
    assert any("2020-06-01: 1 holding(s) with no exposure row (weight 0.2000): 4" in n for n in notes)


def test_reads_of_different_model_versions_are_refused() -> None:
    models = copy.deepcopy(_doc("models"))
    for row in models["rows"]:
        row["config_hash"] = "f" * 64
    with pytest.raises(er.ReportError, match="another config hash"):
        er.security_report(_doc("exposures"), models, 1)


def test_the_portfolio_mode_refuses_without_fu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "fu", None)  # an import of fu fails
    holdings = er.load_weights(FIX / "holdings.csv")
    with pytest.raises(er.ReportError, match="fu 0.6.0 or later"):
        er.portfolio_report(_doc("exposures"), _doc("models"), holdings, None)


def test_the_portfolio_mode_hands_the_reads_to_fu_and_records_its_result() -> None:
    pd = pytest.importorskip("pandas")
    seen = {}

    def fake(holdings, exposures, *, benchmark=None):
        seen.update(holdings=holdings, exposures=exposures, benchmark=benchmark)
        return {"context": {"from": "fu"}, "limitations": ["fu could not price x"]}

    fake.fu_version = "0.6.0"
    report = er.portfolio_report(
        _doc("exposures"),
        _doc("models"),
        er.load_weights(FIX / "holdings.csv"),
        er.load_weights(FIX / "benchmark.csv"),
        fn=fake,
    )
    assert isinstance(seen["holdings"], pd.DataFrame) and len(seen["holdings"]) == 5
    assert len(seen["exposures"]) == len(_doc("exposures")["rows"])
    assert len(seen["benchmark"]) == 6
    assert report["fu_version"] == "0.6.0"
    assert report["fu_result"]["context"] == {"from": "fu"}
    assert "fu could not price x" in report["limitations"]
    assert report["checks"]["portfolio"]["uncovered"] == {"2020-06-01": [4]}
    assert report["checks"]["benchmark"]["uncovered"] == {}
