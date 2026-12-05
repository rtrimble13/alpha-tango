"""Light check of skills/factor-analysis/candidate-factor-evaluation/scripts/candidate_report.py.

The evaluation is fu's (fu.analysis.evaluate_candidate, fu 0.7.0 or later) and is
tested in fu. Here: the stated bar applied to fu's figures criterion by criterion,
the fu-output mode's checks, the reads mode's refusals and what it hands fu, and,
where fu is importable, fu's real function on a synthetic panel built in this file
(every number made up, seeded). alpha-tango's CI has neither pandas nor fu, so those
skip there.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import random
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = (
    REPO / "skills" / "factor-analysis" / "candidate-factor-evaluation" / "scripts" / "candidate_report.py"
)
FIX = REPO / "tests" / "fixtures" / "factor_analysis"

_spec = importlib.util.spec_from_file_location("candidate_report", SCRIPT)
cr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cr)

RUN = "00000000-0000-5000-8000-000000000001"


def _doc(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _evaluation(**over) -> dict:
    ev = {
        "context": {
            "model_name": "us_equity_v1",
            "model_version": "1",
            "config_hash": _doc("models")["rows"][0]["config_hash"],
            "run_ids": [RUN],
        },
        "dates_evaluated": 300,
        "estu_coverage_mean": 0.95,
        "ic_by_horizon": {
            "1": {
                "ic": {"mean": 0.02, "t_stat": 3.4, "n": 300, "std": 0.1},
                "rank_ic": {"mean": 0.025, "t_stat": 3.6, "n": 300, "std": 0.12},
            },
            "5": {
                "ic": {"mean": 0.01, "t_stat": 1.0, "n": 60, "std": 0.1},
                "rank_ic": {"mean": 0.012, "t_stat": 1.1, "n": 60, "std": 0.1},
            },
        },
        "quantile_spread": {"mean": 0.0004, "t_stat": 2.1, "n": 300},
        "return_net_of_model": {"mean": 0.0002, "t_stat": 3.2, "n": 300},
        "incremental_r2_mean": 0.001,
        "vif_mean": 1.8,
        "correlation_with_styles": {"size": 0.1, "momentum": -0.35},
        "exposure_autocorrelation_mean": 0.97,
        "top_quantile_turnover_mean": 0.04,
        "limitations": [],
    }
    ev.update(over)
    return ev


def test_the_bar_is_applied_to_fus_figures_criterion_by_criterion() -> None:
    judged = cr.apply_bar(_evaluation(), dict(cr.DEFAULT_BAR))
    assert judged["lead_horizon"] == "1"
    assert all(c["passed"] for c in judged["criteria"])
    assert judged["verdict"].startswith("meets the stated bar: refer to the owner")
    failing = cr.apply_bar(_evaluation(vif_mean=12.0), dict(cr.DEFAULT_BAR))
    assert failing["verdict"] == "does not meet the stated bar"
    assert [c["criterion"] for c in failing["criteria"] if c["passed"] is False] == ["vif_mean"]


def test_too_few_dates_or_a_missing_figure_is_inconclusive_never_a_pass() -> None:
    assert cr.apply_bar(_evaluation(dates_evaluated=100), dict(cr.DEFAULT_BAR))["verdict"] == "inconclusive"
    ev = _evaluation(return_net_of_model={"mean": None, "t_stat": None, "n": 0})
    assert cr.apply_bar(ev, dict(cr.DEFAULT_BAR))["verdict"] == "inconclusive"


def test_a_rank_ic_and_net_return_of_opposite_signs_fail() -> None:
    ev = _evaluation(return_net_of_model={"mean": -0.0002, "t_stat": -3.2, "n": 300})
    judged = cr.apply_bar(ev, dict(cr.DEFAULT_BAR))
    assert judged["verdict"] == "does not meet the stated bar"
    assert [c["criterion"] for c in judged["criteria"] if c["passed"] is False] == [
        "rank_ic_and_net_return_agree_in_sign"
    ]


def test_the_fu_output_mode_checks_the_model_and_the_run(tmp_path: Path) -> None:
    doc = {
        "command": "factor evaluate",
        "fu_version": "0.8.0",
        "status": "ok",
        "candidate": "research/x/candidate.parquet",
        "evaluation": _evaluation(),
        "report": None,
    }
    path = tmp_path / "fu.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "evaluation.json"
    code = cr.main(
        [
            "fu-output",
            "--fu-output",
            str(path),
            "--models",
            str(FIX / "models.json"),
            "--runs",
            str(FIX / "runs.json"),
            "--out",
            str(out),
        ]
    )
    assert code == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["schema"] == "candidate-factor-evaluation-summary/1.0"
    assert report["mode"] == "fu-output" and report["fu_version"] == "0.8.0"
    assert report["production"] is True and report["run_ids"] == [RUN]
    assert report["bar"] == cr.DEFAULT_BAR
    # A run fafnir does not serve is said; a failed fu run is refused.
    doc["evaluation"]["context"]["run_ids"] = ["research-run"]
    report = cr.from_fu_output(doc, _doc("models"), _doc("runs"), dict(cr.DEFAULT_BAR))
    assert any("not a run fafnir serves" in n for n in report["limitations"])
    with pytest.raises(cr.ReportError, match="failed"):
        cr.from_fu_output(
            {**doc, "status": "error", "error": {"message": "x"}}, _doc("models"), None, dict(cr.DEFAULT_BAR)
        )
    other = copy.deepcopy(doc)
    other["evaluation"]["context"]["config_hash"] = "f" * 64
    with pytest.raises(cr.ReportError, match="another config hash"):
        cr.from_fu_output(other, _doc("models"), None, dict(cr.DEFAULT_BAR))


def _panel(names: int = 30, sessions: int = 30) -> tuple[list[dict], dict, dict]:
    """A seeded synthetic panel in duk's shapes: candidate values at d that lean on the
    next session's specific return, so fu finds a positive IC."""
    rng = random.Random(7)
    exp, prov = _doc("exposures_daily"), None
    prov = exp["provenance"]
    days = [f"2020-07-{d:02d}" for d in range(1, sessions + 1)]
    exp_rows, spec_rows, cand = [], [], []
    for d in days:
        for sid in range(1, names + 1):
            size, mom = rng.gauss(0, 1), rng.gauss(0, 1)
            u = rng.gauss(0, 0.02)
            exp_rows.append(
                {
                    "security_id": sid,
                    "date": d,
                    "run_id": RUN,
                    "in_estu": True,
                    "covered": True,
                    "industry_code": "ind_10" if sid % 2 else "ind_20",
                    "industry_carried_back": False,
                    "market_cap": 1e9,
                    "imputed": 0,
                    "size": size,
                    "momentum": mom,
                }
            )
            spec_rows.append(
                {
                    "security_id": sid,
                    "date": d,
                    "run_id": RUN,
                    "covered": True,
                    "in_estu": True,
                    "total_return": u + 0.001,
                    "return_imputed": False,
                    "specific_return": u,
                    "specific_risk": 0.02,
                    "specific_risk_structural": False,
                    "regression_weight": 1.0 + sid / 100,
                }
            )
    nxt = {(r["security_id"], r["date"]): r["specific_return"] for r in spec_rows}
    for i, d in enumerate(days[:-1]):
        for sid in range(1, names + 1):
            cand.append(
                {"date": d, "security_id": sid, "value": nxt[(sid, days[i + 1])] + rng.gauss(0, 0.02)}
            )
    exposures = {"provenance": {**prov, "start_date": days[0], "end_date": days[-1]}, "rows": exp_rows}
    specific = {
        "provenance": {**prov, "read": "factor_specific", "start_date": days[0], "end_date": days[-1]},
        "rows": spec_rows,
    }
    return cand, exposures, specific


def test_the_reads_mode_hands_fu_the_joined_rows_and_states_dropped_values() -> None:
    pytest.importorskip("pandas")
    cand, exposures, specific = _panel(names=3, sessions=4)
    cand.append({"date": "2021-01-04", "security_id": 1, "value": 0.5})  # outside the sessions read
    seen = {}

    def fake(candidate, exposures, styles, **kw):
        seen.update(candidate=candidate, exposures=exposures, styles=styles, **kw)
        return _evaluation(dates_evaluated=3)

    fake.fu_version = "0.8.0"
    report = cr.from_reads(cand, exposures, specific, _doc("models"), dict(cr.DEFAULT_BAR), fn=fake)
    assert seen["styles"] == ("size", "momentum") and seen["horizons"] == (1, 5, 21)
    assert {"regression_weight", "specific_return", "in_estu", "industry_code"} <= set(
        seen["exposures"].columns
    )
    assert len(seen["candidate"]) == 9  # three names on the three sessions before the last
    assert any("outside the sessions read" in n for n in report["limitations"])
    assert report["judgement"]["verdict"] == "inconclusive"  # 3 dates < 252


def test_fus_real_evaluation_on_a_synthetic_panel_finds_the_planted_signal() -> None:
    pytest.importorskip("pandas")
    analysis = pytest.importorskip("fu.analysis")
    if not hasattr(analysis, "evaluate_candidate"):
        pytest.skip("fu without evaluate_candidate")
    models = _doc("models")
    extra = copy.deepcopy(models["rows"][1])
    extra.update(position=5, factor_code="ind_20", factor_name="Industry 20")
    models["rows"].append(extra)
    cand, exposures, specific = _panel()
    report = cr.from_reads(cand, exposures, specific, models, dict(cr.DEFAULT_BAR), horizons=(1,))
    ev = report["evaluation"]
    assert ev["dates_evaluated"] == 29
    assert ev["ic_by_horizon"]["1"]["rank_ic"]["mean"] > 0.3  # the planted lean
    assert ev["context"]["run_ids"] == [RUN]
    assert report["judgement"]["verdict"] == "inconclusive"  # 29 dates < 252: never a pass
    assert report["fu_version"].startswith("0.")
