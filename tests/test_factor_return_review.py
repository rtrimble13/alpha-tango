"""Light check of skills/factor-analysis/factor-return-review/scripts/return_review.py.

Runs it on synthetic duk factor answers (tests/fixtures/factor_analysis) and checks
that the summary carries the provenance and limitations the skill must report, and
that its statistics match figures worked by hand from the fixture's returns.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import math
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "factor-analysis" / "factor-return-review" / "scripts" / "return_review.py"
FIX = REPO / "tests" / "fixtures" / "factor_analysis"

_spec = importlib.util.spec_from_file_location("return_review", SCRIPT)
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)


def _doc(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def summary(tmp_path: Path) -> dict:
    out = tmp_path / "review.json"
    code = rr.main(
        [
            "--returns", str(FIX / "returns.json"),
            "--indices", str(FIX / "indices.json"),
            "--models", str(FIX / "models.json"),
            "--recent", "2", "--t-threshold", "2.0", "--top", "3",
            "--out", str(out),
        ]
    )  # fmt: skip
    assert code == 0
    return json.loads(out.read_text(encoding="utf-8"))


def test_the_summary_carries_the_provenance_and_the_limitations(summary: dict) -> None:
    assert summary["schema"] == "factor-return-review-summary/1.0"
    assert summary["model"]["name"] == "us_equity_v1" and summary["model"]["version"] == "1"
    assert summary["model"]["config_hash"] == _doc("returns")["provenance"]["model"]["config_hash"]
    assert summary["window"] == {"start_date": "2020-06-01", "end_date": "2020-06-04"}
    assert summary["run_ids"] == ["00000000-0000-5000-8000-000000000001"]
    # Every note of every read is carried, once.
    assert any(n.startswith("momentum: first fully observed") for n in summary["limitations"])
    assert any("first_observed_date is null" in n for n in summary["limitations"])
    assert summary["first_observed_date"]["momentum"] == "2020-06-02"
    assert {"factors", "notable_moves", "indices", "parameters"} <= set(summary)


def test_the_statistics_match_figures_worked_by_hand(summary: dict) -> None:
    market = next(f for f in summary["factors"] if f["factor_code"] == "market")
    # Returns 0.01, -0.02, 0.005, 0.0.
    assert market["compounded_return"] == pytest.approx(1.01 * 0.98 * 1.005 * 1.0 - 1, abs=1e-15)
    assert market["recent_compounded_return"] == pytest.approx(0.005, abs=1e-15)
    assert market["mean_daily_return"] == pytest.approx(-0.00125, abs=1e-15)
    # Deviations from the mean: 0.01125, -0.01875, 0.00625, 0.00125.
    sd = math.sqrt((0.01125**2 + 0.01875**2 + 0.00625**2 + 0.00125**2) / 3)
    assert market["daily_std"] == pytest.approx(sd, rel=1e-12)
    assert market["annualized_std_sqrt252"] == pytest.approx(sd * math.sqrt(252), rel=1e-12)
    assert market["share_abs_t_over_threshold"] == pytest.approx(0.5)  # 2.5 and -3.1 of four

    industry = next(f for f in summary["factors"] if f["factor_code"] == "ind_10")
    assert industry["sessions_without_return"] == 1  # counted, not filled
    assert industry["compounded_return"] == pytest.approx(1.003 * 0.999 * 1.002 - 1, abs=1e-15)

    moves = [(m["trade_date"], m["factor_code"], m["t_stat"]) for m in summary["notable_moves"]]
    assert moves == [
        ("2020-06-02", "market", -3.1),
        ("2020-06-04", "size", 2.9),
        ("2020-06-01", "market", 2.5),
    ]


def test_each_index_is_set_beside_its_factors_compounded_return(summary: dict) -> None:
    by_code = {i["factor_code"]: i for i in summary["indices"]}
    assert set(by_code) == {"market", "size", "momentum"}  # the industry has no index
    for item in by_code.values():
        assert item["start_level"] == pytest.approx(100.0, abs=1e-9)
        assert abs(item["difference"]) < 1e-12


def test_reads_of_different_model_versions_are_refused() -> None:
    indices = copy.deepcopy(_doc("indices"))
    indices["provenance"]["model"]["config_hash"] = "f" * 64
    with pytest.raises(rr.ReviewError, match="different model versions"):
        rr.review(_doc("returns"), indices)


def test_a_models_read_without_the_returns_model_version_is_refused() -> None:
    models = copy.deepcopy(_doc("models"))
    for row in models["rows"]:
        row["model_version"] = "2"
    with pytest.raises(rr.ReviewError, match="no rows for us_equity_v1@1"):
        rr.review(_doc("returns"), None, models)
