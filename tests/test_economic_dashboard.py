"""Checks of skills/macro-research/economic-dashboard/scripts/dashboard.py on the
synthetic store in tests/fixtures/macro_research: the light check, the leakage check
(EI-R3, EI-R10) and the latest-label check that ADR 0003 decision 9 asks for."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "macro-research" / "economic-dashboard"


def _load(name: str, path: Path):
    module_spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


db = _load("dashboard", SKILL / "scripts" / "dashboard.py")
ms = _load("macro_store", REPO / "tests" / "fixtures" / "macro_research" / "macro_store.py")


def _build(tmp_path: Path, docs: dict, as_of: str | None = ms.T, **kwargs) -> dict:
    return db.build(ms.save(tmp_path / "reads", docs), as_of, **kwargs)


def _series(summary: dict) -> dict[str, dict]:
    blocks = [*summary["panels"], summary["composites"]]
    return {e["code"]: e for b in blocks for e in b["series"]}


def _without_warehouse_state(summary: dict) -> dict:
    """The summary less what describes the warehouse when it was read."""
    out = json.loads(json.dumps(summary))
    for block in out["lineage"].values():
        for key in ("read_at", "sources", "state"):
            block.pop(key, None)
    return out


def test_light_check_the_script_writes_the_summary_and_every_table(tmp_path: Path) -> None:
    reads = ms.save(tmp_path / "reads", ms.dashboard_reads(ms.base_store()))
    out, tables = tmp_path / "summary.json", tmp_path / "tables.md"
    argv = ["--as-of", ms.T, "--reads", str(reads), "--out", str(out), "--tables", str(tables)]
    assert db.main(argv) == 0
    summary = json.loads(out.read_text(encoding="utf-8"))
    assert summary["schema"] == "economic-dashboard/1.0"
    assert summary["basis"]["as_of"] == ms.T and summary["basis"]["real_time"] == "strict"
    assert summary["basis"]["next_session_rule"]
    assert [p["panel"] for p in summary["panels"]] == ["leading", "coincident", "lagging"]
    assert summary["lineage"]["leading.level.json"]["inputs"]["ingestion_runs"] == [7]
    text = tables.read_text(encoding="utf-8")
    assert all(f"**T-{i} " in text for i in range(1, 6))
    first = out.read_text(encoding="utf-8")
    assert db.main(argv) == 0 and out.read_text(encoding="utf-8") == first  # the same answer again


def test_a_row_shows_fafnirs_value_changes_age_vintage_and_next_release(tmp_path: Path) -> None:
    row = _series(_build(tmp_path, ms.dashboard_reads(ms.base_store())))["PAYEMS"]
    # The store's payrolls rise 10 a month from 1,000 in April 2023: 1,130 in May 2024.
    assert (row["value"], row["obs_date"]) == ("1130", "2024-05-01")
    assert row["change"] == {"value": "10", "base_obs_date": "2024-04-01", "base_value": "1120"}
    assert row["yoy"]["base_obs_date"] == "2023-05-01" and float(row["yoy"]["value"]) == pytest.approx(
        100 * (1130 / 1010 - 1)
    )
    assert row["available_on"] == "2024-06-05" and row["age_days"] == 9
    assert row["release_time_et"] == "08:30:00" and row["vintage_source"] == "alfred"
    assert row["next_release"]["date"] == "2024-07-05"  # the first on or after T, not the past one
    assert row["direction"] == "rose" and row["flags"] == []


def test_lag_rule_values_are_left_out_and_counted_unless_asked_for(tmp_path: Path) -> None:
    store = ms.base_store()
    strict = _build(tmp_path / "strict", ms.dashboard_reads(store))
    row = _series(strict)["CUSR0000SAS"]
    assert row["status"] == "excluded_lag_rule" and row["value"] is None and row["age_days"] is None
    lagging = strict["panels"][2]
    assert lagging["lag_rule"]["excluded_series"] == ["CUSR0000SAS"]
    assert lagging["lag_rule"]["excluded_rows"] == 12
    assert any("CUSR0000SAS is left out" in n for n in strict["limitations"])

    dated = _build(tmp_path / "dated", ms.dashboard_reads(store, real_time="dated"))
    row = _series(dated)["CUSR0000SAS"]
    assert row["value"] == "50" and row["flags"] == ["dated_by_rule"]
    assert dated["panels"][2]["lag_rule"]["included_series"] == ["CUSR0000SAS"]
    assert any("CUSR0000SAS is dated by a lag rule" in n for n in dated["limitations"])


def test_a_missing_latest_value_is_reported_and_never_replaced(tmp_path: Path) -> None:
    summary = _build(tmp_path, ms.dashboard_reads(ms.base_store()))
    row = _series(summary)["BUSLOANS"]
    assert row["status"] == "no_value" and row["value"] is None and row["direction"] is None
    assert row["previous_value"]["value"] == "490" and row["previous_value"]["obs_date"] == "2024-04-01"
    assert summary["panels"][2]["counts"] == {"rose": 0, "fell": 0, "unchanged": 0, "not_known": 2}


def test_a_withheld_series_is_named_not_missing(tmp_path: Path) -> None:
    summary = _build(tmp_path, ms.dashboard_reads(ms.base_store()))
    assert [w["code"] for w in summary["panels"][0]["withheld"]] == ["NFCI"]
    assert "leading: NFCI is withheld by its licence, not missing" in summary["limitations"]


def test_composites_are_shown_with_their_vintage(tmp_path: Path) -> None:
    row = _series(_build(tmp_path, ms.dashboard_reads(ms.base_store())))["EI_COINCIDENT"]
    # 100 in April 2023 and one more each month: 113 in May 2024 against 101 in May 2023.
    assert row["value"] == "113" and row["change"]["value"] == "1"
    assert row["change_12m_pct"] == {"value": "11.8812", "base_obs_date": "2023-05-01", "base_value": "101"}
    assert row["realtime_start"] == "2024-06-13" and row["available_on"] == "2024-06-12"
    assert row["derivation"] == "cb_style_v1" and row["derivation_version"] == 1


def test_composites_that_cannot_be_read_are_reported_as_not_available(tmp_path: Path) -> None:
    docs = {k: v for k, v in ms.dashboard_reads(ms.base_store()).items() if not k.startswith("composites")}
    summary = _build(tmp_path, docs, composites_missing="the composites panel has no active member")
    assert summary["composites"]["status"] == "not_available"
    assert "composites not available: the composites panel has no active member" in summary["limitations"]
    assert "Not available: the composites panel" in db.tables(summary)


def test_leakage_news_after_the_as_of_date_changes_nothing(tmp_path: Path) -> None:
    store = ms.base_store()
    later = ms.with_later_news(store)
    before = _build(tmp_path / "a", ms.dashboard_reads(store))
    after = _build(tmp_path / "b", ms.dashboard_reads(later))
    assert _without_warehouse_state(after) == _without_warehouse_state(before)
    # The news is real: a latest read of the same two stores differs.
    latest = [
        _build(tmp_path / n, ms.dashboard_reads(s, None), None) for n, s in (("c", store), ("d", later))
    ]
    assert _series(latest[0])["PAYEMS"]["value"] != _series(latest[1])["PAYEMS"]["value"]


def test_leakage_a_row_available_on_the_as_of_date_is_refused(tmp_path: Path) -> None:
    docs = ms.dashboard_reads(ms.base_store())
    docs["coincident.level.json"]["rows"][-1]["available_on"] = ms.T
    with pytest.raises(db.ReportError, match="not point in time"):
        _build(tmp_path, docs)


def test_latest_reads_are_labelled_in_the_summary_the_tables_and_the_limitations(tmp_path: Path) -> None:
    summary = _build(tmp_path, ms.dashboard_reads(ms.base_store(), None), None)
    assert summary["basis"]["as_of"] == "latest" and summary["basis"]["next_session_rule"] is None
    assert summary["basis"]["label"].startswith("LATEST (REVISED)")
    assert summary["limitations"][0].startswith("LATEST (REVISED)")
    assert db.tables(summary).startswith("**Basis:** LATEST (REVISED)")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"as_of": "latest", "requested": "latest"}, "not '2024-06-14'"),
        ({"as_of": "2024-06-13", "requested": "2024-06-13"}, "not '2024-06-14'"),
        ({"as_of": "latest", "requested": "none (latest by default)"}, "a bare read"),
        ({"stored": False}, "live vendor data"),
        ({"real_time": "dated"}, "mix real-time modes"),
        ({"series": ["UNRATE"]}, "served different series"),
    ],
)
def test_a_read_that_is_not_the_one_asked_for_is_refused(tmp_path: Path, change: dict, message: str) -> None:
    docs = ms.dashboard_reads(ms.base_store())
    docs["coincident.diff.json"]["lineage"].update(change)
    with pytest.raises(db.ReportError, match=message):
        _build(tmp_path, docs)


def test_an_as_of_read_never_stands_in_for_latest(tmp_path: Path) -> None:
    with pytest.raises(db.ReportError, match="not 'latest'"):
        _build(tmp_path, ms.dashboard_reads(ms.base_store()), None)


def test_a_truncated_mcp_answer_and_reads_of_different_data_are_refused(tmp_path: Path) -> None:
    docs = ms.dashboard_reads(ms.base_store())
    docs["leading.level.json"]["truncated"] = True
    with pytest.raises(db.ReportError, match="truncated"):
        _build(tmp_path / "a", docs)
    docs = ms.dashboard_reads(ms.base_store())
    for row in docs["coincident.diff.json"]["rows"]:
        row["level"] = "1"
    with pytest.raises(db.ReportError, match="saw different data"):
        _build(tmp_path / "b", docs)


def test_a_failed_read_stops_the_script_with_a_message(tmp_path: Path, capsys) -> None:
    reads = ms.save(tmp_path / "reads", ms.dashboard_reads(ms.base_store()))
    (reads / "lagging.yoy.json").write_text("", encoding="utf-8")
    assert db.main(["--as-of", ms.T, "--reads", str(reads), "--out", str(tmp_path / "o.json")]) == 2
    assert "the read failed or was cut short" in capsys.readouterr().err


def test_open_data_quality_flags_are_shown_where_they_were_read(tmp_path: Path) -> None:
    docs = ms.dashboard_reads(ms.base_store())
    assert not _build(tmp_path / "a", docs)["data_quality"]["read"]
    flag = {"check_name": "indicator_stale", "severity": "warn", "detail": {}}
    docs["dq.json"] = {
        "rows": [{**flag, "record_key": {"code": "UNRATE"}}, {**flag, "record_key": {"code": "X"}}]
    }
    quality = _build(tmp_path / "b", docs)["data_quality"]
    assert quality["read"] and [f["codes"] for f in quality["flags"]] == [["UNRATE"]]
