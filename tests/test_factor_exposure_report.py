"""Light check of skills/factor-analysis/factor-exposure-report/scripts/exposure_report.py.

The security mode is checked end to end on synthetic duk factor answers
(tests/fixtures/factor_analysis). The portfolio mode's aggregation is fu's
(fu.analysis.portfolio_exposures, fu 0.6.0 or later) and is tested in fu. Here: the
script's own checks, its refusal without fu, what it hands fu (with a stand-in, needs
pandas), and, where fu 0.6.0 is importable, fu's real function on the fixture against
figures worked by hand. alpha-tango's CI has neither pandas nor fu, so those two skip
there.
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


def test_the_weight_checks_note_a_sum_other_than_one_and_never_rescale() -> None:
    holdings = er.load_weights(FIX / "holdings.csv")
    checks, notes = er.weight_checks("portfolio", holdings)
    assert checks["weight_sums"] == pytest.approx({"2020-06-01": 1.0, "2020-06-04": 0.9})
    assert notes == [
        "portfolio weights on 2020-06-04 sum to 0.900000, not 1; reported as given, not rescaled"
    ]


def test_the_models_read_gives_fu_its_styles_industries_and_first_observed_dates() -> None:
    model, spec = er.model_spec(_doc("exposures"), _doc("models"))
    assert model["config_hash"] == _doc("models")["rows"][0]["config_hash"]
    assert spec["styles"] == ["size", "momentum"]  # position order
    assert spec["industry_codes"] == ["ind_10"]  # the codes the rows' industry_code holds
    assert spec["first_observed"] == {"size": "1999-01-04", "momentum": "2020-06-02"}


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

    def fake(
        holdings, exposures, styles, industry_codes, *, benchmark=None, context=None, first_observed=None
    ):
        seen.update(
            holdings=holdings,
            exposures=exposures,
            styles=styles,
            industry_codes=industry_codes,
            benchmark=benchmark,
            context=context,
            first_observed=first_observed,
        )
        return {
            "context": context,
            "factors": [{"factor_code": "size"}],
            "coverage": [],
            "uncovered": [],
            "limitations": ["from fu"],
        }

    fake.fu_version = "0.6.0"
    report = er.portfolio_report(
        _doc("exposures"),
        _doc("models"),
        er.load_weights(FIX / "holdings.csv"),
        er.load_weights(FIX / "benchmark.csv"),
        fn=fake,
    )
    assert isinstance(seen["holdings"], pd.DataFrame) and len(seen["holdings"]) == 5
    assert str(seen["holdings"]["date"].dtype).startswith("datetime64")
    assert str(seen["exposures"]["date"].dtype).startswith("datetime64")
    assert seen["styles"] == ("size", "momentum") and seen["industry_codes"] == ("ind_10",)
    assert seen["first_observed"]["momentum"] == "2020-06-02"
    assert seen["context"]["config_hash"] == _doc("exposures")["provenance"]["model"]["config_hash"]
    assert seen["context"]["run_ids"] == ["00000000-0000-5000-8000-000000000001"]
    assert len(seen["benchmark"]) == 6
    assert report["fu_version"] == "0.6.0"
    assert report["factors"] == [{"factor_code": "size"}]
    assert "from fu" in report["limitations"]


def test_fus_real_function_on_the_fixture_matches_figures_worked_by_hand() -> None:
    pytest.importorskip("pandas")
    analysis = pytest.importorskip("fu.analysis")
    if not hasattr(analysis, "portfolio_exposures"):
        pytest.skip("fu older than 0.6.0")
    report = er.portfolio_report(
        _doc("exposures"),
        _doc("models"),
        er.load_weights(FIX / "holdings.csv"),
        er.load_weights(FIX / "benchmark.csv"),
    )
    f = {(r["date"], r["factor_code"]): r for r in report["factors"]}
    day = f[("2020-06-01", "size")]
    # Held 1: 0.5, 2: 0.3, 4: 0.2 (no exposure row). Sizes 1.2 and -0.3; not renormalised.
    assert day["portfolio"] == pytest.approx(0.5 * 1.2 + 0.3 * -0.3, abs=1e-12)
    assert day["portfolio_covered_basis"] == pytest.approx((0.5 * 1.2 + 0.3 * -0.3) / 0.8, abs=1e-12)
    # Benchmark 1: 0.25, 2: 0.25, 3: 0.5 (size 0.4).
    assert day["benchmark"] == pytest.approx(0.25 * 1.2 + 0.25 * -0.3 + 0.5 * 0.4, abs=1e-12)
    assert day["active"] == pytest.approx(day["portfolio"] - day["benchmark"], abs=1e-15)
    assert f[("2020-06-01", "market")]["portfolio"] == pytest.approx(0.8, abs=1e-12)  # covered weight
    assert f[("2020-06-01", "ind_10")]["portfolio"] == pytest.approx(0.8, abs=1e-12)
    cov = {(r["date"], r["side"]): r for r in report["coverage"]}
    assert cov[("2020-06-01", "portfolio")]["covered_weight"] == pytest.approx(0.8)
    assert cov[("2020-06-04", "portfolio")]["total_weight"] == pytest.approx(0.9)  # as given
    # Security 3's momentum is imputed: half the benchmark's weight on 2020-06-01.
    assert cov[("2020-06-01", "benchmark")]["imputed_weight"] == pytest.approx(0.5)
    assert [(r["date"], r["side"], r["security_id"]) for r in report["uncovered"]] == [
        ("2020-06-01", "portfolio", 4)
    ]
    assert any(
        "momentum is reported before its first fully observed date" in n for n in report["limitations"]
    )
    assert any("not rescaled" in n for n in report["limitations"])
    assert report["fu_context"]["model_name"] == "us_equity_v1"
