"""Light check of skills/factor-analysis/factor-risk-decomposition/scripts/risk_report.py.

The decomposition is fu's (fu.analysis.risk_decomposition, fu 0.7.0 or later) and is
tested in fu. Here: the script's checks and refusals on synthetic duk factor answers
(tests/fixtures/factor_analysis), its reconciliation gate, and, where fu is
importable, fu's real function on the fixture: contributions that sum to the total
variance (alpha-tango ADR 0002 decision 7) and a specific variance worked by hand.
alpha-tango's CI has neither pandas nor fu, so those skip there.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "factor-analysis" / "factor-risk-decomposition" / "scripts" / "risk_report.py"
FIX = REPO / "tests" / "fixtures" / "factor_analysis"

_spec = importlib.util.spec_from_file_location("risk_report", SCRIPT)
rk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rk)


def _doc(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _args(**kw) -> tuple:
    return (
        kw.get("exposures", _doc("exposures_daily")),
        _doc("specific"),
        kw.get("covariance", _doc("covariance")),
        _doc("models"),
        rk.load_weights(FIX / "holdings.csv"),
        kw.get("benchmark", rk.load_weights(FIX / "benchmark.csv")),
    )


def test_the_matrix_is_ordered_by_its_labels_for_fu() -> None:
    cov = _doc("covariance")
    cov["rows"] = list(reversed(cov["rows"]))  # stored order does not matter
    matrix, as_of = rk.covariance_matrix(cov, ["market", "ind_10", "size", "momentum"], "2020-06-04")
    assert as_of == "2020-06-03"
    assert matrix[0][0] == pytest.approx(0.01**2)
    assert matrix[2][3] == pytest.approx(-0.3 * 0.004 * 0.005)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda c: c["provenance"].update(matrix="correlation"), "correlation matrix"),
        (lambda c: c["provenance"].update(as_of="2020-06-05"), "not on or before"),
        (lambda c: c["rows"].pop(), "not the model's"),
    ],
)
def test_a_covariance_that_cannot_be_used_is_refused(change, message: str) -> None:
    cov = copy.deepcopy(_doc("covariance"))
    change(cov)
    with pytest.raises(rk.ReportError, match=message):
        rk.decompose(*_args(covariance=cov), fn=lambda *a, **k: None)


def test_reads_of_different_model_versions_are_refused() -> None:
    cov = copy.deepcopy(_doc("covariance"))
    cov["provenance"]["model"]["version"] = "2"
    with pytest.raises(rk.ReportError, match="different model versions"):
        rk.decompose(*_args(covariance=cov), fn=lambda *a, **k: None)


def test_a_result_that_does_not_reconcile_is_refused() -> None:
    with pytest.raises(rk.ReportError, match="do not reconcile"):
        rk.reconcile(
            {"total_variance": 0.02, "reconciliation": {"factor_sum_error": 1e-6, "security_sum_error": 0.0}}
        )
    ok = rk.reconcile(
        {"total_variance": 0.02, "reconciliation": {"factor_sum_error": 1e-14, "security_sum_error": 0.0}}
    )
    assert ok["bound"] == pytest.approx(2e-11 + 1e-15)


def test_the_script_refuses_without_fu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "fu", None)
    with pytest.raises(rk.ReportError, match="fu 0.7.0 or later"):
        rk.decompose(*_args())


def test_a_held_name_with_no_exposure_is_listed_with_its_weight() -> None:
    pytest.importorskip("pandas")
    pytest.importorskip("numpy")
    seen = {}

    def fake(holdings, exposures, covariance, styles, industry_codes, **kw):
        seen.update(holdings=holdings, covariance=covariance, **kw)

        class R:
            def as_dict(self) -> dict:
                return {
                    "total_variance": 0.01,
                    "reconciliation": {"factor_sum_error": 0.0, "security_sum_error": 0.0},
                }

        return R()

    fake.fu_version = "0.8.0"
    # On 2020-06-03 the holdings of 2020-06-01 apply: security 4 (20%) has no exposure.
    report = rk.decompose(*_args(benchmark=None), day="2020-06-03", fn=fake)
    assert report["mode"] == "total" and report["holdings_dates"] == {"portfolio": "2020-06-01"}
    assert report["checks"]["left_out"] == [
        {"side": "portfolio", "security_id": 4, "weight": 0.2, "reason": "no exposure"}
    ]
    assert dict(seen["holdings"]) == {1: 0.5, 2: 0.3, 4: 0.2}  # as given, not rescaled
    assert seen["annualization"] == 252 and seen["covariance"].shape == (4, 4)
    assert any("left out: no exposure" in n for n in report["limitations"])


def test_fus_real_decomposition_reconciles_and_matches_the_specific_variance_by_hand() -> None:
    pytest.importorskip("pandas")
    analysis = pytest.importorskip("fu.analysis")
    if not hasattr(analysis, "risk_decomposition"):
        pytest.skip("fu without risk_decomposition")
    report = rk.decompose(*_args())
    # Active weights on 2020-06-04: 1: 0.6 - 0.25, 2: 0.3 - 0.25, 3: -0.5.
    spec = (0.35**2 * 0.015**2 + 0.05**2 * 0.02**2 + 0.5**2 * 0.012**2) * 252
    assert report["specific_variance"] == pytest.approx(spec, rel=1e-12)
    assert report["total_variance"] == pytest.approx(report["factor_variance"] + spec, rel=1e-12)
    factors = {f["factor_code"]: f for f in report["factors"]}
    assert factors["market"]["exposure"] == pytest.approx(-0.1)  # the net active weight
    assert sum(f["contribution_to_variance"] for f in report["factors"]) + spec == pytest.approx(
        report["total_variance"], rel=1e-12
    )
    assert report["total_risk"] == pytest.approx(report["total_variance"] ** 0.5)
    assert report["covariance"]["as_of"] == "2020-06-03"
    assert any("2020-06-03, is shown" in n for n in report["limitations"])
    assert any("imputed exposure" in n for n in report["limitations"])
