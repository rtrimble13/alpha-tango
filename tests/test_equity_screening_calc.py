"""Tests for skills/equity-research/equity-screening/scripts/screen_calc.py.

Every expected number is worked by hand here, from the definitions in the
skill's references/03-screen-method.md (S.4 to S.6), not read back from the
script.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import math
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "equity-research" / "equity-screening" / "scripts" / "screen_calc.py"

_spec = importlib.util.spec_from_file_location("screen_calc", SCRIPT)
sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sc)


def _row(sid, sector, **factors):
    return {"security_id": sid, "symbol": f"S{sid}", "sector_name": sector, "industry_name": "I", **factors}


# -- values ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected",
    [
        (0.12, 0.12),
        (3, 3.0),
        ("1000.50", 1000.5),  # MCP sends money as decimal strings
        ("", None),  # a CSV NULL
        (None, None),
        (float("nan"), None),
        ("n.m.", None),
        (True, None),
    ],
)
def test_number(value, expected):
    assert sc.number(value) == expected


def test_quantile_is_type_7():
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert sc.quantile(xs, 0.0) == 1.0
    assert sc.quantile(xs, 1.0) == 5.0
    assert sc.quantile(xs, 0.5) == 3.0
    # h = 4 x 0.1 = 0.4: 1 + 0.4 x (2 - 1)
    assert sc.quantile(xs, 0.1) == pytest.approx(1.4)
    assert sc.quantile([7.0], 0.99) == 7.0


def test_winsorize_clips_at_the_universe_quantiles():
    values = [1.0, 2.0, 3.0, 4.0, 100.0, None]
    bounds = sc.winsor_bounds(values, 0.0, 0.75)
    # The 0.75 quantile of 1..4, 100: h = 3, so 4.0.
    assert bounds == (1.0, 4.0)
    assert [sc.clip(v, bounds) for v in values] == [1.0, 2.0, 3.0, 4.0, 4.0, None]
    assert sc.winsor_bounds([None, None], 0.01, 0.99) is None


def test_zscores_are_within_the_group_with_a_sample_sd():
    values = [1.0, 2.0, 3.0, 10.0, 20.0, 30.0, 5.0]
    groups = [("A",), ("A",), ("A",), ("B",), ("B",), ("B",), ("C",)]
    z = sc.zscores(values, groups, min_group=3)
    # Group A: mean 2, sample sd 1. Group B: mean 20, sample sd 10.
    assert z[:6] == [-1.0, 0.0, 1.0, -1.0, 0.0, 1.0]
    # Group C has one member: below the minimum, no z-score.
    assert z[6] is None


def test_zscores_leave_out_missing_values_and_groups():
    z = sc.zscores([1.0, None, 3.0, 2.0, 9.0], [("A",), ("A",), ("A",), ("A",), None], min_group=3)
    # A's present values are 1, 3, 2: mean 2, sd 1.
    assert z == [-1.0, None, 1.0, 0.0, None]


def test_a_group_with_no_dispersion_scores_zero():
    assert sc.zscores([4.0, 4.0, 4.0], [("A",)] * 3, min_group=3) == [0.0, 0.0, 0.0]


def test_composite_reweights_over_the_scores_present():
    weights = {"a": 2.0, "b": 1.0, "c": 1.0}
    value, share = sc.composite({"a": 1.0, "b": -1.0, "c": None}, weights, 0.5)
    # (2 x 1 + 1 x -1) / 3; a and b carry 3 of 4.
    assert value == pytest.approx(1 / 3)
    assert share == 0.75
    value, share = sc.composite({"a": None, "b": 1.0, "c": None}, weights, 0.5)
    assert (value, share) == (None, 0.25)


def test_deciles_put_the_highest_in_ten_and_break_ties_by_id():
    values = [float(v) for v in range(1, 21)]
    ids = list(range(1, 21))
    d = sc.deciles(values, ids)
    assert d[:2] == [1, 1] and d[-2:] == [10, 10]
    assert sorted(set(d)) == list(range(1, 11))
    # Ties: equal values ordered by security_id.
    tied = sc.deciles([1.0, 1.0, None, 2.0], [9, 3, 5, 1])
    # Ascending: id 3 (r1), id 9 (r2), id 1 (r3); n = 3.
    assert tied == [math.ceil(20 / 3), math.ceil(10 / 3), None, 10]


# -- the screen -----------------------------------------------------------------


SPEC = {
    "group": "sector",
    "winsorize": None,
    "factors": [
        {"column": "earnings_yield", "direction": "higher", "weight": 1},
        {"column": "debt_to_equity", "direction": "lower", "weight": 1},
    ],
    "shortlist": 2,
}


def _rows():
    return [
        # Values exact in binary, so the z-scores are exact and the tie below is
        # a real tie, not one that rounding breaks.
        _row(1, "Tech", earnings_yield=1.0, debt_to_equity=2.0),
        _row(2, "Tech", earnings_yield=2.0, debt_to_equity=1.0),
        _row(3, "Tech", earnings_yield=3.0, debt_to_equity=0.0),
        _row(4, "Energy", earnings_yield=10.0, debt_to_equity=3.0),
        _row(5, "Energy", earnings_yield=20.0, debt_to_equity=2.0),
        _row(6, "Energy", earnings_yield=30.0, debt_to_equity=None),
        _row(7, None, earnings_yield=50.0, debt_to_equity=0.1),
    ]


def test_score_end_to_end():
    scored, summary = sc.score(_rows(), sc.load_spec(json.loads(json.dumps(SPEC))))
    by_id = {s["security_id"]: s for s in scored}
    # Tech EY: mean 2, sd 1 -> -1, 0, 1. Tech D/E (lower is better): mean 1,
    # sd 1 -> 1, 0, -1 negated to -1, 0, 1. Composite: -1, 0, 1.
    assert by_id[3]["composite"] == pytest.approx(1.0)
    assert by_id[1]["composite"] == pytest.approx(-1.0)
    # Energy D/E has two values: under the minimum of three, so no z. EY alone
    # carries half the weight: enough at the default 0.5.
    assert by_id[6]["z_debt_to_equity"] is None
    assert by_id[6]["composite"] == pytest.approx(1.0)
    assert by_id[6]["weight_share"] == 0.5
    # No sector: no group to score within.
    assert by_id[7]["composite"] is None and by_id[7]["rank"] is None
    # Best first; ties at 1.0 (ids 3 and 6) by security_id.
    assert [s["security_id"] for s in scored][:2] == [3, 6]
    assert [s["security_id"] for s in scored if s["shortlisted"]] == [3, 6]
    assert summary["scored"] == 6 and summary["unscored"] == 1
    ey = summary["factors"][0]
    assert (ey["present"], ey["scored"], ey["coverage"]) == (7, 6, 1.0)
    assert summary["groups"] == {"(none)": 1, "Energy": 3, "Tech": 3}


def test_max_per_group_caps_the_shortlist():
    spec = sc.load_spec({**json.loads(json.dumps(SPEC)), "shortlist": 3, "max_per_group": 1})
    scored, _ = sc.score(_rows(), spec)
    picked = [s["security_id"] for s in scored if s["shortlisted"]]
    # One from Tech (3) and one from Energy (6); no third group has a score.
    assert picked == [3, 6]


def test_winsorizing_changes_an_outlier_not_the_order():
    rows = [_row(i, "Tech", roic=v) for i, v in enumerate([0.1, 0.2, 0.3, 0.4, 9.0], start=1)]
    spec = sc.load_spec({"factors": [{"column": "roic", "direction": "higher"}], "winsorize": [0.0, 0.75]})
    scored, summary = sc.score(rows, spec)
    assert summary["factors"][0]["winsor_bounds"] == [0.1, 0.4]
    # Clipped to 0.1, 0.2, 0.3, 0.4, 0.4: the outlier ties the next one.
    by_id = {s["security_id"]: s for s in scored}
    assert by_id[5]["z_roic"] == pytest.approx(by_id[4]["z_roic"])
    assert by_id[5]["roic"] == 9.0  # the raw value is reported, unclipped


@pytest.mark.parametrize(
    "bad, message",
    [
        ({"factors": []}, "names no factors"),
        ({"factors": [{"column": "roe", "direction": "up"}]}, "direction"),
        ({"factors": [{"column": "roe", "direction": "higher", "weight": 0}]}, "weight"),
        ({"factors": [{"column": "roe", "direction": "higher"}] * 2}, "repeated"),
        ({"factors": [{"column": "roe", "direction": "higher"}], "group": "country"}, "group"),
        ({"factors": [{"column": "roe", "direction": "higher"}], "winsorize": [0.9, 0.1]}, "winsorize"),
        ({"factors": [{"column": "roe", "direction": "higher"}], "shortlist": 0}, "shortlist"),
    ],
)
def test_a_bad_spec_is_refused(bad, message):
    with pytest.raises(sc.SpecError, match=message):
        sc.load_spec(bad)


def test_a_missing_factor_column_names_the_fix():
    spec = sc.load_spec({"factors": [{"column": "roic", "direction": "higher"}]})
    with pytest.raises(sc.SpecError, match="add it to the screen with --columns"):
        sc.score([_row(1, "Tech", roe=0.1)], spec)


# -- the command line -----------------------------------------------------------


def test_cli_reads_duk_json_and_writes_csv_and_summary(tmp_path):
    screen = {
        "as_of_date": "2015-06-30",
        "source": "mart.fundamental_panel",
        "matched": 7,
        "funnel": [],
        "rows": _rows(),
    }
    (tmp_path / "screen.json").write_text(json.dumps(screen))
    (tmp_path / "spec.json").write_text(json.dumps(SPEC))
    code = sc.main(
        [
            "--input",
            str(tmp_path / "screen.json"),
            "--spec",
            str(tmp_path / "spec.json"),
            "--out",
            str(tmp_path / "scored.csv"),
            "--summary",
            str(tmp_path / "summary.json"),
        ]
    )
    assert code == 0
    rows = list(csv.DictReader((tmp_path / "scored.csv").open()))
    assert rows[0]["security_id"] == "3" and rows[0]["shortlisted"] == "True"
    assert rows[-1]["composite"] == ""  # the unscored row, last
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert summary["input"]["as_of_date"] == "2015-06-30"
    assert [s["security_id"] for s in summary["shortlist"]] == [3, 6]


def test_cli_reads_csv(tmp_path):
    path = tmp_path / "screen.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(_rows()[0]))
        writer.writeheader()
        for r in _rows():
            writer.writerow({k: "" if v is None else v for k, v in r.items()})
    (tmp_path / "spec.json").write_text(json.dumps(SPEC))
    code = sc.main(
        ["--input", str(path), "--spec", str(tmp_path / "spec.json"), "--out", str(tmp_path / "o.csv")]
    )
    assert code == 0
    assert next(csv.DictReader((tmp_path / "o.csv").open()))["security_id"] == "3"


def test_cli_refuses_a_truncated_result(tmp_path, capsys):
    # A factor_screen envelope that hit its row cap: z-scores would describe the
    # head of the cross-section, not the universe.
    (tmp_path / "screen.json").write_text(json.dumps({"rows": _rows(), "truncated": True, "matched": 812}))
    (tmp_path / "spec.json").write_text(json.dumps(SPEC))
    code = sc.main(
        [
            "--input",
            str(tmp_path / "screen.json"),
            "--spec",
            str(tmp_path / "spec.json"),
            "--out",
            str(tmp_path / "o.csv"),
        ]
    )
    assert code == 2
    assert "truncated" in capsys.readouterr().err
    assert not (tmp_path / "o.csv").exists()
