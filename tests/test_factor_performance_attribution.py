"""Light check of skills/factor-analysis/factor-performance-attribution/scripts/attribution_report.py.

The attribution is fu's (fu.analysis.performance_attribution, fu 0.7.0 or later) and
is tested in fu. Here: the script's own checks and refusals on synthetic duk factor
answers (tests/fixtures/factor_analysis), what it hands fu (with a stand-in, needs
pandas), and, where fu is importable, fu's real function on the fixture: the
reconciliation alpha-tango ADR 0002 decision 7 asks for (factor, specific and
unattributed parts add up to the return, daily and linked) and the portfolio return
worked by hand. alpha-tango's CI has neither pandas nor fu, so those skip there.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = (
    REPO
    / "skills"
    / "factor-analysis"
    / "factor-performance-attribution"
    / "scripts"
    / "attribution_report.py"
)
FIX = REPO / "tests" / "fixtures" / "factor_analysis"

_spec = importlib.util.spec_from_file_location("attribution_report", SCRIPT)
ar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ar)


def _doc(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _args(**kw) -> tuple:
    return (
        kw.get("exposures", _doc("exposures_daily")),
        kw.get("specific", _doc("specific")),
        kw.get("returns", _doc("returns_daily")),
        _doc("models"),
        ar.load_weights(FIX / "holdings.csv"),
        kw.get("benchmark", ar.load_weights(FIX / "benchmark.csv")),
    )


def test_an_exposures_read_that_skips_a_session_is_refused() -> None:
    exposures = _doc("exposures_daily")
    exposures["rows"] = [r for r in exposures["rows"] if r["date"] != "2020-06-02"]
    with pytest.raises(ar.ReportError, match="skips 2020-06-02"):
        ar.attribute(*_args(exposures=exposures), fn=lambda *a, **k: None)


def test_a_missing_factor_return_on_an_attributed_session_is_refused() -> None:
    # returns.json has no ind_10 return on 2020-06-02.
    with pytest.raises(ar.ReportError, match="no factor return on 2020-06-02 for ind_10"):
        ar.attribute(*_args(returns=_doc("returns")), fn=lambda *a, **k: None)


def test_exposures_and_returns_from_different_runs_are_refused() -> None:
    specific = _doc("specific")
    specific["rows"][4]["run_id"] = "00000000-0000-5000-8000-0000000000ff"
    with pytest.raises(ar.ReportError, match="different|from run"):
        ar.attribute(*_args(specific=specific), fn=lambda *a, **k: None)


def test_reads_of_different_model_versions_are_refused() -> None:
    returns = copy.deepcopy(_doc("returns_daily"))
    returns["provenance"]["model"]["config_hash"] = "f" * 64
    with pytest.raises(ar.ReportError, match="different model versions"):
        ar.attribute(*_args(returns=returns), fn=lambda *a, **k: None)


def test_chunked_reads_combine_and_a_conflict_is_refused() -> None:
    exposures = _doc("exposures_daily")
    a, b = copy.deepcopy(exposures), copy.deepcopy(exposures)
    a["rows"] = [r for r in exposures["rows"] if r["date"] <= "2020-06-02"]
    b["rows"] = [r for r in exposures["rows"] if r["date"] >= "2020-06-02"]
    combined = ar.combine([a, b], "factor_exposures")
    assert len(ar.join_rows(combined, _doc("specific"))) == 12  # the shared day is not doubled
    b["rows"][0] = {**b["rows"][0], "size": 9.9}
    with pytest.raises(ar.ReportError, match="two different exposure rows"):
        ar.join_rows(ar.combine([a, b], "factor_exposures"), _doc("specific"))


def test_the_script_refuses_without_fu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "fu", None)
    with pytest.raises(ar.ReportError, match="fu 0.7.0 or later"):
        ar.attribute(*_args())


def test_the_script_hands_the_reads_to_fu_and_lists_names_without_a_return() -> None:
    pd = pytest.importorskip("pandas")
    seen = {}

    class Result:
        daily = None

        def as_dict(self) -> dict:
            return {"total_return": 0.01, "contributions": {}, "groups": {}, "limitations": ["from fu"]}

    def fake(holdings, exposures, factor_returns, styles, industry_codes, **kw):
        seen.update(
            holdings=holdings,
            exposures=exposures,
            factor_returns=factor_returns,
            styles=styles,
            industry_codes=industry_codes,
            **kw,
        )
        return Result()

    fake.fu_version = "0.8.0"
    report = ar.attribute(*_args(), runs=_doc("runs"), fn=fake)
    assert seen["styles"] == ("size", "momentum") and seen["industry_codes"] == ("ind_10",)
    assert isinstance(seen["exposures"], pd.DataFrame)
    assert {"total_return", "specific_return", "covered", "imputed"} <= set(seen["exposures"].columns)
    assert str(seen["factor_returns"]["date"].dtype).startswith("datetime64")
    assert seen["context"]["config_hash"] == _doc("models")["rows"][0]["config_hash"]
    assert len(seen["benchmark"]) == 6
    assert report["mode"] == "active" and report["fu_version"] == "0.8.0"
    # Security 4 is held at 20% and has no row: listed with its weight on each session, not zero.
    assert [(g["date"], g["security_id"], g["weight"]) for g in report["checks"]["no_return"]] == [
        ("2020-06-02", 4, 0.2),
        ("2020-06-03", 4, 0.2),
        ("2020-06-04", 4, 0.2),
    ]
    # Security 2's 2020-06-04 return is an imputed delisting return, on both sides.
    assert {(g["side"], g["security_id"]) for g in report["checks"]["imputed_return"]} == {
        ("portfolio", 2),
        ("benchmark", 2),
    }
    assert report["runs"][0]["run_type"] == "backfill"
    assert any("backfill run" in n for n in report["limitations"])
    assert "from fu" in report["limitations"]


def test_fus_real_attribution_reconciles_and_matches_the_return_worked_by_hand() -> None:
    pytest.importorskip("pandas")
    analysis = pytest.importorskip("fu.analysis")
    if not hasattr(analysis, "performance_attribution"):
        pytest.skip("fu without performance_attribution")
    report = ar.attribute(*_args())
    # Held 1: 0.5, 2: 0.3 (4: 0.2 has no return) from 2020-06-01 through the window.
    days = [0.5 * -0.012 + 0.3 * -0.018, 0.5 * 0.006 + 0.3 * -0.001, 0.5 * 0.009 + 0.3 * -0.25]
    level = 1.0
    for r in days:
        level *= 1.0 + r
    assert report["portfolio_return"] == pytest.approx(level - 1.0, abs=1e-12)
    # Benchmark 0.25 / 0.25 / 0.5 (security 3).
    bdays = [
        0.25 * -0.012 + 0.25 * -0.018 + 0.5 * -0.010,
        0.25 * 0.006 + 0.25 * -0.001 + 0.5 * 0.002,
        0.25 * 0.009 + 0.25 * -0.25 + 0.5 * 0.001,
    ]
    blevel = 1.0
    for r in bdays:
        blevel *= 1.0 + r
    assert report["benchmark_return"] == pytest.approx(blevel - 1.0, abs=1e-12)
    # Linked parts add up to the active return (ADR 0002 decision 7).
    assert report["total_return"] == pytest.approx(
        report["portfolio_return"] - report["benchmark_return"], abs=1e-12
    )
    assert sum(report["groups"].values()) == pytest.approx(report["total_return"], abs=1e-10)
    assert abs(report["reconciliation"]["linking_error"]) <= report["reconciliation"]["tolerance"]
    for day in report["daily"]:
        parts = (
            sum(day[c] for c in ("market", "ind_10", "size", "momentum"))
            + day["specific"]
            + day["unattributed"]
        )
        assert parts == pytest.approx(day["total"], abs=1e-12)
    assert [d["date"] for d in report["daily"]] == ["2020-06-02", "2020-06-03", "2020-06-04"]
    assert any("carried forward" in n for n in report["limitations"])
