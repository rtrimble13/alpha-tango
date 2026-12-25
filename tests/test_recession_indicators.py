"""Checks of skills/macro-research/recession-indicators/scripts/recession_report.py: its
rules against values worked by hand, and on the synthetic store in
tests/fixtures/macro_research the light check, the leakage check (EI-R3, EI-R10) and the
latest-label check that ADR 0003 decision 9 asks for."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
DOMAIN = REPO / "skills" / "macro-research"


def _load(name: str, path: Path):
    module_spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


rr = _load("recession_report", DOMAIN / "recession-indicators" / "scripts" / "recession_report.py")
ms = _load("macro_store", REPO / "tests" / "fixtures" / "macro_research" / "macro_store.py")


def _build(tmp_path: Path, docs: dict, as_of: str | None = ms.T, **kwargs) -> dict:
    return rr.build(ms.save(tmp_path / "reads", docs), as_of, **kwargs)


def _rows(start: str, values: list[str | None]) -> dict:
    """An UNRATE answer of consecutive months."""
    rows = [
        {"code": "UNRATE", "obs_date": ms.month(start, i), "value": v, "available_on": "2020-01-01"}
        for i, v in enumerate(values)
    ]
    return {"rows": rows, "lineage": {}}


def _spread(values: list[tuple[str, str | None]]) -> list[dict]:
    return [{"code": "S", "obs_date": d, "value": v} for d, v in values]


# --------------------------------------------------------------------------- #
# The rules, against values worked by hand
# --------------------------------------------------------------------------- #
def test_the_sahm_rule_signals_at_exactly_half_a_point() -> None:
    # Averages: every one of the 12 before is 4.0; the last is (4.0 + 4.5 + 5.0) / 3 = 4.5.
    s = rr.sahm_block(_rows("2019-01-01", ["4.0"] * 13 + ["4.5", "5.0"]))
    # The earlier averages include (4.0 + 4.0 + 4.5) / 3, which is higher, so the low is 4.0.
    assert (s["average"], s["low"], s["indicator"]) == ("4.5000", "4.0000", "0.5000")
    assert s["signal"] is True and s["averages_known"] == 12 and s["lower_bound"] is False


def test_the_sahm_rule_is_judged_before_rounding() -> None:
    # (3.5 + 3.6 + 3.6) / 3 less (3.0 + 3.1 + 3.1) / 3 is 1.5 / 3 = 0.5 exactly, though
    # neither average is a round number. A tenth less in one month is 1.4 / 3 = 0.4667.
    low_then_high = ["3.9"] * 9 + ["3.0", "3.1", "3.1", "3.5", "3.6", "3.6"]
    s = rr.sahm_block(_rows("2019-01-01", low_then_high))
    assert s["indicator"] == "0.5000" and s["signal"] is True
    s = rr.sahm_block(_rows("2019-01-01", [*low_then_high[:-1], "3.5"]))
    assert s["indicator"] == "0.4667" and s["signal"] is False


def test_the_low_comes_from_the_twelve_months_before_and_not_the_current_one() -> None:
    s = rr.sahm_block(_rows("2019-01-01", ["4.0"] * 12 + ["3.9", "3.9", "3.9"]))
    # The current average is 3.9; the lowest earlier one is (4.0 + 3.9 + 3.9) / 3 = 3.9333.
    assert s["low"] == "3.9333" and s["indicator"] == "-0.0333"


def test_a_missing_month_makes_the_sahm_figure_a_lower_bound() -> None:
    rates = ["4.0", "4.0", None, "4.0", "4.0", *["4.1"] * 9, "4.2"]
    s = rr.sahm_block(_rows("2019-01-01", rates))
    # Without March 2019 its three averages are unknown (one of them, for March itself, is
    # the first of the twelve), so nine are known and the lowest of those is (4.0 + 4.0 + 4.1) / 3.
    assert s["averages_known"] == 9 and s["lower_bound"] is True
    assert s["low"] == "4.0333" and s["average"] == "4.1333" and s["indicator"] == "0.1000"
    assert s["months_without_a_value"] == ["2019-03-01"]
    # A signal needed an average of 4.1333 - 0.5 = 3.6333, a sum of 10.9: 10.9 - 8.0 = 2.9.
    assert s["would_signal_if"] == {"month": "2019-03-01", "rate_at_or_below": "2.90"}


def test_the_sahm_rule_is_not_computed_without_its_latest_three_months() -> None:
    s = rr.sahm_block(_rows("2019-01-01", ["4.0"] * 13 + [None, "4.0"]))
    assert s["status"] == "not_computed" and "2020-03-01" in s["reason"]
    with pytest.raises(rr.ReportError, match="needs 2019-01-01 on"):
        rr.sahm_block(_rows("2019-02-01", ["4.0"] * 14))


def test_the_four_week_average_needs_four_consecutive_weeks() -> None:
    weeks = {dt.date(2024, 1, 6) + dt.timedelta(weeks=i): Fraction(v) for i, v in enumerate((1, 2, 3, 6))}
    assert rr.four_week_average(weeks, dt.date(2024, 1, 27)) == 3
    del weeks[dt.date(2024, 1, 13)]
    assert rr.four_week_average(weeks, dt.date(2024, 1, 27)) is None


def test_runs_of_inversion_end_at_zero_and_skip_a_missing_value() -> None:
    days = [("2024-01-02", "-0.1"), ("2024-01-03", "0"), ("2024-01-04", "-0.2"), ("2024-01-05", None)]
    days += [("2024-01-08", "-0.4"), ("2024-01-22", "-0.3")]
    first, second = rr.inversion_runs(_spread(days))
    assert (first["start"], first["end"], first["observations"], first["open"]) == (
        "2024-01-02",
        "2024-01-02",
        1,
        False,
    )
    assert (second["start"], second["end"], second["observations"]) == ("2024-01-04", "2024-01-22", 3)
    assert (second["lowest"], second["lowest_date"]) == ("-0.4", "2024-01-08")
    assert second["calendar_days"] == 19 and second["open"] and second["holds_a_hole"]


# --------------------------------------------------------------------------- #
# On the synthetic store
# --------------------------------------------------------------------------- #
def test_light_check_the_script_writes_the_summary_and_every_table(tmp_path: Path) -> None:
    reads = ms.save(tmp_path / "reads", ms.recession_reads(ms.base_store()))
    out, tables = tmp_path / "summary.json", tmp_path / "tables.md"
    argv = ["--as-of", ms.T, "--reads", str(reads), "--out", str(out), "--tables", str(tables)]
    assert rr.main(argv) == 0
    s = json.loads(out.read_text(encoding="utf-8"))
    assert s["schema"] == "recession-indicators/1.0" and s["basis"]["as_of"] == ms.T
    # Worked by hand in macro_store.py: 4.0 less 3.5.
    assert s["sahm_rule"]["indicator"] == "0.5000" and s["sahm_rule"]["signal"] is True
    # (210 + 220 + 230 + 240) / 4 thousand, against 200 thousand a year earlier.
    assert s["initial_claims"]["average"] == "225000.00"
    assert s["initial_claims"]["average_week_earlier"] == "215000.00"
    assert s["initial_claims"]["change_52_weeks_pct"] == "12.50"
    inverted, flat, _ = s["term_spreads"]
    assert inverted["condition"] == "inverted" and inverted["current_run"]["start"] == "2024-05-06"
    assert [r["observations"] for r in inverted["runs"]] == [1, inverted["current_run"]["observations"]]
    assert flat["condition"] == "not inverted" and flat["runs"] == [] and flat["last_inverted_on"] is None
    assert s["composites"]["series"][0]["realtime_start"] == "2024-06-13"
    text = tables.read_text(encoding="utf-8")
    assert all(f"**T-{i} " in text for i in range(1, 8))
    first = out.read_text(encoding="utf-8")
    assert rr.main(argv) == 0 and out.read_text(encoding="utf-8") == first


def test_no_probability_of_a_future_recession_is_ever_written(tmp_path: Path) -> None:
    s = _build(tmp_path, ms.recession_reads(ms.base_store()))
    assert s["forecast"] is None
    regime = s["regime"]
    assert regime["label"] == "filtered probability; not a forecast"
    assert regime["probabilities"] == {"contraction": "0.0625", "expansion": "0.9375"}
    assert regime["reference_month"] == "2024-05-01" and regime["model"]["version"] == "1"
    docs = ms.recession_reads(ms.base_store())
    docs["regime.json"]["lineage"]["probability"] = "next-period probability"
    with pytest.raises(rr.ReportError, match="filtered probabilities of one run"):
        _build(tmp_path / "b", docs)


def test_composites_and_regime_that_cannot_be_read_are_not_yet_available(tmp_path: Path) -> None:
    docs = ms.recession_reads(ms.base_store())
    del docs["composites.json"], docs["regime.json"]
    s = _build(tmp_path, docs, regime_missing="this warehouse holds no regime run")
    assert s["composites"]["status"] == s["regime"]["status"] == "not_available"
    assert "regime probability not available: this warehouse holds no regime run" in s["limitations"]
    assert "not available: this warehouse holds no regime run" in rr.tables(s)


def test_labels_carry_fafnirs_flags(tmp_path: Path) -> None:
    labels = _build(tmp_path / "a", ms.recession_reads(ms.base_store()))["recession_labels"]
    (run,) = labels["recessions"]
    assert (run["first_month"], run["last_month"], run["months"]) == ("2020-03-01", "2020-04-01", 2)
    assert run["label_basis"] == ["vintage"] and run["hindsight"] is False
    latest = _build(tmp_path / "b", ms.recession_reads(ms.base_store(), None), None)
    assert latest["recession_labels"]["recessions"][0]["hindsight"] is True
    assert any("flagged hindsight" in n for n in latest["limitations"])


def test_the_lead_lag_table_is_the_registrys_and_labelled(tmp_path: Path) -> None:
    table = _build(tmp_path, ms.recession_reads(ms.base_store()))["lead_lag"]
    assert table["label"].startswith("measured on revised data")
    claims = next(r for r in table["indicators"] if r["code"] == "ICSA")
    assert (claims["peaks_median"], claims["peaks_n"], claims["method"]) == (-18.0, 7, "tp-test")
    assert {r["panel"] for r in table["indicators"]} == {"leading", "coincident", "lagging"}


def test_the_sahm_cross_check_is_live_vendor_data_and_only_on_request(tmp_path: Path) -> None:
    docs = ms.recession_reads(ms.base_store())
    check = _build(tmp_path / "a", docs)["sahm_cross_check"]
    assert check["status"] == "not_run" and check["command"].startswith("duk -S fred")
    s = _build(tmp_path / "b", {**docs, "SAHMREALTIME.vendor.json": ms.vendor_sahm("0.47")})
    assert s["sahm_cross_check"]["difference"] == "0.03"
    assert "not point in time" in s["sahm_cross_check"]["label"]
    assert s["sahm_rule"]["indicator"] == "0.5000"  # the vendor's value changes no figure


def test_leakage_news_after_the_as_of_date_changes_nothing(tmp_path: Path) -> None:
    store = ms.base_store()
    later = ms.with_later_news(store)
    before = _build(tmp_path / "a", ms.recession_reads(store))
    after = _build(tmp_path / "b", ms.recession_reads(later))
    assert after == before
    # The news is real: a latest read of the same two stores differs.
    latest = [
        _build(tmp_path / n, ms.recession_reads(s, None), None) for n, s in (("c", store), ("d", later))
    ]
    assert latest[0]["sahm_rule"] != latest[1]["sahm_rule"]


@pytest.mark.parametrize("name", ["UNRATE.json", "T10Y3M.json", "ICSA.json", "composites.json"])
def test_leakage_a_row_available_on_the_as_of_date_is_refused(tmp_path: Path, name: str) -> None:
    docs = ms.recession_reads(ms.base_store())
    docs[name]["rows"][-1]["available_on"] = ms.T
    with pytest.raises(rr.ReportError, match="not point in time"):
        _build(tmp_path, docs)


def test_leakage_a_regime_run_made_after_the_as_of_date_is_refused(tmp_path: Path) -> None:
    docs = {**ms.recession_reads(ms.base_store()), "regime.json": ms.regime(ms.T, "2024-06-17")}
    with pytest.raises(rr.ReportError, match="after 2024-06-14"):
        _build(tmp_path, docs)


def test_latest_reads_are_labelled_in_the_summary_the_tables_and_the_limitations(tmp_path: Path) -> None:
    s = _build(tmp_path, ms.recession_reads(ms.base_store(), None), None)
    assert s["basis"]["as_of"] == "latest" and s["basis"]["label"].startswith("LATEST (REVISED)")
    assert s["limitations"][0].startswith("LATEST (REVISED)")
    assert rr.tables(s).startswith("**Basis:** LATEST (REVISED)")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"as_of": "latest", "requested": "latest"}, "not '2024-06-14'"),
        ({"as_of": "latest", "requested": "none (latest by default)"}, "a bare read"),
        ({"stored": False}, "live vendor data"),
        ({"real_time": "dated"}, "mix real-time modes"),
    ],
)
def test_a_read_that_is_not_the_one_asked_for_is_refused(tmp_path: Path, change: dict, message: str) -> None:
    docs = ms.recession_reads(ms.base_store())
    docs["UNRATE.json"]["lineage"].update(change)
    with pytest.raises(rr.ReportError, match=message):
        _build(tmp_path, docs)


def test_the_shared_data_rules_are_the_same_text_in_both_skills() -> None:
    def shared(skill: str) -> str:
        text = (DOMAIN / skill / "references" / "02-macro-data-rules.md").read_text(encoding="utf-8")
        return text.split("<!-- shared-copy: begin", 1)[1].split("<!-- shared-copy: end -->", 1)[0]

    assert shared("economic-dashboard") == shared("recession-indicators")
