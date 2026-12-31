"""Tests for skills/portfolio-management/portfolio-analytics/scripts/performance_report.py.

`build` is checked on real pert output (tests/fixtures/portfolio_management): every figure it
reports must be pert's, shown as pert shows it. `collect` is checked against stand-in `pt` and
`pert` executables that answer from the same fixture, so CI needs no portable install.
"""

from __future__ import annotations

import importlib.util
import json
import os
import stat
import sys
import tarfile
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = (
    REPO / "skills" / "portfolio-management" / "portfolio-analytics" / "scripts" / "performance_report.py"
)
FIX = REPO / "tests" / "fixtures" / "portfolio_management"

_spec = importlib.util.spec_from_file_location("performance_report", SCRIPT)
pr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pr)
kit = sys.modules["report_kit"]  # the script puts its own folder on the path, and imports it

PROHIBITED = (
    "GIPS-compliant",
    "in compliance with the GIPS standards",
    "calculated in accordance with the GIPS standards",
    "GIPS-consistent",
    "consistent with the GIPS standards",
    "GIPS-verified",
)


def _unpack(archive: str, folder: Path) -> Path:
    with tarfile.open(FIX / archive) as tar:
        tar.extractall(folder, filter="data")
    return folder


@pytest.fixture
def run(tmp_path: Path) -> Path:
    """portable's sample as it is: no benchmark until 2025-01-03, so earlier days are Cash (0%)."""
    return _unpack("sample-2025-12-31.tar.gz", tmp_path / "run")


@pytest.fixture
def run_bm(tmp_path: Path) -> Path:
    """The sample with a benchmark beside every month, so pert gives the relative risk figures."""
    return _unpack("sample-bm-inception-2025-12-31.tar.gz", tmp_path / "run_bm")


def _raw(run: Path, name: str) -> dict:
    return json.loads((run / name).read_text(encoding="utf-8"))


def _build(run: Path, tmp_path: Path) -> tuple[int, dict, str]:
    out_json, out_md = tmp_path / "report.json", tmp_path / "report.md"
    code = pr.main(["build", "--in", str(run), "--json", str(out_json), "--markdown", str(out_md)])
    md = out_md.read_text(encoding="utf-8") if out_md.exists() else ""
    return code, json.loads(out_json.read_text(encoding="utf-8")), md


def _row(view: dict, label: str, key: str = "periods") -> dict:
    return next(r for r in view[key] if r["label"] == label)


# --------------------------------------------------------------------------- #
# Formatting and periods: pert's own rules
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "value, text",
    [
        ("0.0185", "1.85%"),
        ("-0.1285", "-12.85%"),
        ("0.0065699", "65.7 bps"),
        ("0.000125", "1.2 bps"),  # half-even, as pert rounds
        ("0", "0.00%"),
        (None, "—"),
    ],
)
def test_rates_render_as_pert_renders_them(value, text):
    assert pr.fmt_rate(value) == text


def test_money_and_ratios_render_as_pert_renders_them():
    assert pr.fmt_money("-18000") == "-18,000.00"
    assert pr.fmt_money("819681.505") == "819,681.50"
    assert pr.fmt_ratio("2.539272556") == "2.54"


@pytest.mark.parametrize(
    "after, through, longer",
    [
        ("2024-12-31", "2025-12-31", False),  # exactly a year: shown as the year's return
        ("2022-12-31", "2025-12-31", True),
        ("2024-12-31", "2025-06-30", False),
        ("2024-02-29", "2025-02-28", False),  # month end to month end
        ("2023-02-28", "2024-02-29", False),
        ("2023-02-28", "2024-03-01", True),
    ],
)
def test_longer_than_a_year_matches_portable(after, through, longer):
    assert kit.longer_than_a_year(after, through) is longer


# --------------------------------------------------------------------------- #
# build on real pert output
# --------------------------------------------------------------------------- #


def test_portfolio_returns_are_perts_figures(run, tmp_path):
    code, s, md = _build(run, tmp_path)
    assert code == 0
    raw = next(r for r in _raw(run, "portfolio__periods.json")["data"]["summary"] if r["label"] == "3 years")
    net = next(b for b in raw["returns"] if b["basis"] == "net_of_fees")
    row = _row(s["total_portfolio"], "3 years")
    assert row["return"]["value"] == net["annualized"]["value"]
    assert row["active"]["value"] == net["active_annualized"]["value"]
    assert row["benchmark"]["return"]["value"] == raw["benchmark"]["annualized"]["value"]
    assert (
        "| 3 years | 2023-01-01 | 2025-12-31 | 11.12% ann. | 4.58% ann. † | 6.54% ann. † | 819,681.51 | 3 |"
        in md
    )
    # Exactly one year is the year's return, not labelled annualized (ADR 0052, PORT-GIPS-B07).
    assert "| Year to date | 2025-01-01 | 2025-12-31 | 1.51% | 14.36% † | -12.85% † |" in md
    assert "| Quarter to date | 2025-10-01 | 2025-12-31 | 1.85% | 3.28% | -1.43% |" in md


def test_a_refused_period_is_empty_with_its_reason_never_zero(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    row = _row(s["total_portfolio"], "5 years")
    assert row["refusal"]["code"] == "PT-E-PERIOD-OUTSIDE-RECORD"
    assert "return" not in row
    assert "| 5 years | 2021-01-01 | 2025-12-31 | — | — | — | — | — | PT-E-PERIOD-OUTSIDE-RECORD |" in md
    assert any(r["code"] == "PT-E-PERIOD-OUTSIDE-RECORD" for r in s["refusals"])


def test_change_in_value_is_d1_and_a_window_before_the_record_is_refused(run, tmp_path):
    _, s, _ = _build(run, tmp_path)
    changes = {c["window"]: c for c in s["total_portfolio"]["change_in_value"]}
    raw = _raw(run, "portfolio__mwr__trailing_3y.json")["data"]
    beginning, ending = Decimal(raw["beginning_value"]), Decimal(raw["ending_value"])
    paid = Decimal(raw["flows"]["net_paid_in"])
    assert Decimal(changes["trailing_3y"]["investment_result"]) == ending - beginning - paid
    assert changes["trailing_3y"]["mwr"]["value"] == raw["returns"][0]["mwr"]["value"] or any(
        r["mwr"]["value"] == changes["trailing_3y"]["mwr"]["value"] for r in raw["returns"]
    )
    # pert mwr starts a 5-year window at the record's first day; the report refuses it, as periods does.
    assert changes["trailing_5y"]["refusal"]["message"].startswith("the window from 2021-01-01")
    assert "investment_result" not in changes["trailing_5y"]
    assert changes["since_inception"]["from"] == "2021-01-04"


def test_accounts_are_absolute_only(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    (roth,) = s["accounts"]
    assert roth["account"] == "Roth IRA" and roth["level"] == "account"
    assert all(not (r.get("benchmark") or {}).get("return") for r in roth["periods"])
    assert all("relative" not in r and "benchmark" not in r for r in roth["risk"]["rows"])
    t9 = md.split("**T-11")[1].split("**T-12")[0]
    assert "Benchmark" not in t9 and "Active" not in t9


def test_account_share_is_d2(run, tmp_path):
    _, s, _ = _build(run, tmp_path)
    (roth,) = s["accounts"]
    total = Decimal(_row(s["total_portfolio"], "Since inception")["ending_value"])
    with localcontext(pr.CTX):  # portable's 34-digit, half-even context, as the script divides
        assert Decimal(roth["share_of_total"]) == Decimal(roth["ending_value"]) / total
    # One account of three: no sum check is possible, so none is claimed.
    assert not any(c["check"] == "accounts sum to the portfolio" for c in s["checks"])


def test_equal_gross_and_net_of_external_costs_are_shown_once_d4(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    assert s["gross_equals_net_of_external_costs_only"] is True
    assert (
        "| Period | Gross of fees = net of external costs only | Net of fees | "
        "Net of all costs (supplemental) |" in md
    )


def test_supplemental_is_labelled_and_after_tax_sits_beside_the_same_rows_return(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    assert "**SUPPLEMENTAL INFORMATION** (PORT-GIPS-H08)" in md
    after = {r["label"]: r for r in s["total_portfolio"]["after_tax"]["rows"]}
    assert after["3 years"]["before_tax"] == _row(s["total_portfolio"], "3 years")["return"]
    assert after["3 years"]["after_tax"]["supplemental"] is True
    assert "Roth IRA" in md.split("Sheltered accounts")[1].split("\n")[0]


def test_disclaimer_is_perts_and_no_compliance_claim_is_made(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    disclaimer = _raw(run, "portfolio__periods.json")["disclaimer"]
    assert s["disclaimer"] == disclaimer
    assert f"> {disclaimer}" in md
    body = md.replace(disclaimer, "")
    for phrase in PROHIBITED:
        assert phrase not in body


def test_the_commentary_placeholder_is_left_for_the_analyst(run, tmp_path):
    _, _, md = _build(run, tmp_path)
    assert pr.COMMENTARY_MARKER in md


def test_the_summary_names_its_generator_and_schema(run, tmp_path):
    _, s, _ = _build(run, tmp_path)
    assert s["schema"] == "portfolio-performance-report/1.2"
    assert s["generator"]["skill"] == "portfolio-analytics"
    assert s["generator"]["version"] == pr.skill_version() != "unknown"


# --------------------------------------------------------------------------- #
# build: Cash (0%), drawdowns and relative risk
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "label, share",
    [
        ("Cash (0%)", "whole"),
        ("Cash (0%) then Example cap-weighted five, quarterly", "part"),
        ("Example cap-weighted five, quarterly", None),
        (None, None),
    ],
)
def test_default_share_reads_perts_benchmark_label(label, share):
    assert pr.default_share(label) == share


def test_drawdown_cells_use_perts_words():
    assert pr._drawdown_cells(None) == ["—"] * 4
    assert pr._drawdown_cells({"depth": "0", "peak": None, "trough": None, "recovery": None}) == [
        "0.00%",
        "—",
        "—",
        "no fall from a peak",
    ]
    assert pr._drawdown_cells(
        {"depth": "-0.0969", "peak": "2024-12-31", "trough": "2025-06-30", "recovery": None}
    ) == ["-9.69%", "2024-12-31", "2025-06-30", "not recovered"]


def test_benchmark_figures_over_cash_days_are_marked(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    p = s["total_portfolio"]
    assert _row(p, "Year to date")["benchmark"]["default"] == "part"
    assert _row(p, "Quarter to date")["benchmark"]["default"] is None
    assert _row(p, "2021", "fiscal_years")["benchmark"]["default"] == "whole"
    assert "| Quarter to date | 2025-10-01 | 2025-12-31 | 1.85% | 3.28% | -1.43% |" in md
    assert "| 2021 | 2021-01-04 | 2021-12-31 | 15.41% | 0.00% † | 15.41% † |" in md
    assert "| partial; benchmark: Cash (0%) |" in md
    assert "| Year to date: TWR net of fees / benchmark / active | 1.51% / 14.36% † / -12.85% † |" in md
    assert pr.CASH_LEGEND in md
    # Risk: pert's refusal of the relative figures counts the months set beside Cash (0%).
    raw = next(r for r in _raw(run, "portfolio__risk.json")["data"]["rows"] if r["label"] == "2025")
    row = next(r for r in p["risk"]["rows"] if r["label"] == "2025")
    assert (
        row["benchmark_default"]["months"] == raw["relative"]["tracking_error_refusal"]["context"]["months"]
    )
    t6 = md.split("**T-6")[1].split("**T-7")[0]
    assert "| 2025 | 2025-12-31 | 36 | Portfolio | 2.36% | 1.24% | 2.54 | 4.66 | -2.97% | 3.75 |  |" in t6
    assert (
        "| 2025 | 2025-12-31 | 36 | Benchmark | 2.28% † | 1.21% † | -0.14 † | -0.27 † | 0.00% † | — | "
        "benchmark: 25 of 36 months Cash (0%); PT-E-RISK-CALMAR-UNDEFINED |" in t6
    )
    assert pr.CASH_LEGEND in t6
    # Every figure that compares the portfolio with the benchmark is refused over Cash (0%) months.
    t7 = md.split("**T-7")[1].split("**T-8")[0]
    assert (
        "| 2025 | 2025-12-31 | — | — | — | — | — | — | — | — | — | "
        "benchmark: 25 of 36 months Cash (0%); PT-E-RISK-BENCHMARK-DEFAULT |" in t7
    )
    assert pr.ARITHMETIC_NOTE in t7
    # The refused relative figures are in the refusals, by name (R.5).
    assert any(
        r["item"]
        == "2025: tracking error, information ratio, up capture, down capture, beta, "
        "Jensen's alpha, Treynor, M²"
        and r["code"] == "PT-E-RISK-BENCHMARK-DEFAULT"
        for r in s["refusals"]
    )


def test_drawdowns_carry_peak_trough_and_recovery(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    raw = _raw(run, "portfolio__risk.json")["data"]["since_inception"]["portfolio"]
    since = s["total_portfolio"]["risk"]["since_inception"]
    assert {k: since["portfolio"][k] for k in ("depth", "peak", "trough", "recovery")} == {
        k: raw[k] for k in ("depth", "peak", "trough", "recovery")
    }
    t7 = md.split("**T-8")[1].split("## 6.")[0]
    assert "read at month-end closes" in t7.split("\n")[0]
    assert (
        "| Since inception | 2021-01-04 | 2025-12-31 | Portfolio | -12.36% | "
        "2021-12-31 | 2022-12-31 | 2023-11-30 |" in t7
    )
    assert (
        "| Since inception | 2021-01-04 | 2025-12-31 | Benchmark | 0.00% † | — | — | no fall from a peak |"
        in t7
    )
    t15 = md.split("**T-15")[1].split("## 11.")[0]
    assert (
        "| Roth IRA | 3 yr to 2025-12-31 | 2023-01-01 | 2025-12-31 | -9.69% | "
        "2024-12-31 | 2025-06-30 | not recovered |" in t15
    )
    assert "Benchmark" not in t15


def test_accounts_get_sortino_and_calmar_and_no_figure_against_a_benchmark(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    (roth,) = s["accounts"]
    raw = next(r for r in _raw(run, "account-3__risk.json")["data"]["rows"] if r["label"] == "2025")
    row = next(r for r in roth["risk"]["rows"] if r["label"] == "2025")
    for key in ("downside_deviation", "sortino", "calmar", "annualized_return"):
        assert row["portfolio"][key] == raw["portfolio"][key]
    # pert refuses an account's beta and alpha by design (rule 5): not reported, not a refusal to explain.
    assert raw["relative"]["beta_refusal"]["code"] == "PT-E-BENCHMARK-PORTFOLIO-ONLY"
    assert "relative" not in row
    assert not any(r["code"] == "PT-E-BENCHMARK-PORTFOLIO-ONLY" for r in s["refusals"])
    t14 = md.split("**T-14")[1].split("**T-15")[0]
    assert (
        "| Roth IRA | 2025 | Gross of fees | 4.83% | 3.20% | 1.40 | 2.09 | -9.69% | 1.24 | -15.07% |  |"
        in t14
    )
    assert "Beta" not in t14 and "Benchmark" not in t14


def test_relative_risk_figures_are_perts_when_a_benchmark_stands_beside_every_month(run_bm, tmp_path):
    code, s, md = _build(run_bm, tmp_path)
    assert code == 0
    raw = {r["label"]: r for r in _raw(run_bm, "portfolio__risk.json")["data"]["rows"]}
    rows = {r["label"]: r for r in s["total_portfolio"]["risk"]["rows"]}
    relative = (*pr.RELATIVE_FIGURES, "benchmark_m_squared", "up_months", "down_months", "flat_months")
    for label in ("2024", "2025"):
        for key in relative:
            assert rows[label]["relative"][key] == raw[label]["relative"][key]
        for who in ("portfolio", "benchmark"):
            for key in (*pr.SIDE_FIGURES, "annualized_return"):
                if key != "drawdown":
                    assert rows[label][who][key] == raw[label][who][key]
        assert rows[label]["benchmark_default"] is None
    assert rows["2025"]["relative"]["tracking_error"] is not None
    assert rows["2025"]["relative"]["beta"] is not None
    t6 = md.split("**T-6")[1].split("**T-7")[0]
    assert "| 2025 | 2025-12-31 | 36 | Portfolio | 2.36% | 1.24% | 2.54 | 4.66 | -2.97% | 3.75 |  |" in t6
    assert "| 2025 | 2025-12-31 | 36 | Benchmark | 1.75% | 8.1 bps | 1.75 | 39.27 | 0.00% | — |" in t6
    t7 = md.split("**T-7")[1].split("**T-8")[0]
    assert (
        "| 2025 | 2025-12-31 | 3.75% | 0.75 | 1.34 | — | -0.82 | 8.42% | — | 9.48% | 8.03% | "
        "PT-E-RISK-NO-DOWN-MONTHS; PT-E-RISK-TREYNOR-UNDEFINED |" in t7
    )
    assert "| Relative at 2025: tracking error / information ratio / beta / Jensen's alpha | " in md
    assert "3.75% / 0.75 / -0.82 / 8.42% |" in md
    # A figure pert refuses for its own reason is empty, named in the refusals, and never marked.
    assert "| 2024 | 2024-12-31 | 36 | Benchmark | 42.8 bps | 0.00% | — | — | 0.00% | — |" in t6
    items = {(r["item"], r["code"]) for r in s["refusals"] if r["source"] == "risk"}
    assert ("2024: benchmark Sharpe", "PT-E-RISK-SHARPE-UNDEFINED") in items
    assert ("2024: beta, Jensen's alpha, Treynor", "PT-E-RISK-BETA-UNDEFINED") in items
    assert ("2025: down capture", "PT-E-RISK-NO-DOWN-MONTHS") in items
    assert ("2025: Treynor", "PT-E-RISK-TREYNOR-UNDEFINED") in items
    assert pr.CASH_MARK not in md
    # Collected with --no-after-tax: the after-tax section is absent, not empty figures.
    assert s["total_portfolio"]["after_tax"] is None


# --------------------------------------------------------------------------- #
# build: contracts and refusals
# --------------------------------------------------------------------------- #


def _rewrite(run: Path, name: str, change) -> None:
    doc = _raw(run, name)
    change(doc)
    (run / name).write_text(json.dumps(doc), encoding="utf-8")


def test_a_new_major_schema_is_refused(run, tmp_path):
    _rewrite(run, "portfolio__periods.json", lambda d: d.update({"$schema": "periods-3.0.json"}))
    code, s, md = _build(run, tmp_path)
    assert code == 1 and s["status"] == "refused" and md == ""
    assert any("periods-3.0.json" in c["detail"] for c in s["checks"] if c["status"] == "fail")


def test_a_newer_minor_schema_builds_with_a_warning(run, tmp_path):
    _rewrite(run, "portfolio__risk.json", lambda d: d.update({"$schema": "risk-1.3.json"}))
    code, s, _ = _build(run, tmp_path)
    assert code == 0
    assert any(c["status"] == "warn" and "risk-1.3.json" in c["detail"] for c in s["checks"])


def test_an_older_minor_schema_is_refused(run, tmp_path):
    # risk-1.1 has no Sortino, Calmar, beta or alpha: the report would lose columns silently.
    _rewrite(run, "portfolio__risk.json", lambda d: d.update({"$schema": "risk-1.1.json"}))
    code, _, _ = _build(run, tmp_path)
    assert code != 0


def test_a_result_without_its_disclaimer_is_refused(run, tmp_path):
    _rewrite(run, "portfolio__risk.json", lambda d: d.update({"disclaimer": None}))
    code, s, _ = _build(run, tmp_path)
    assert code == 1
    assert any(c["check"].startswith("disclaimer") for c in s["checks"])


def test_an_error_document_is_a_refusal_not_a_broken_contract(run, tmp_path):
    (run / "portfolio__mwr__quarter_to_date.json").write_text(
        (FIX / "mwr-refused.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    code, s, md = _build(run, tmp_path)
    assert code == 0
    qtd = next(c for c in s["total_portfolio"]["change_in_value"] if c["window"] == "quarter_to_date")
    assert qtd["refusal"]["code"] == "PT-E-SNAPSHOT-MISSING"
    assert "| Quarter to date | — | — | — | — | — | — | — | — |" in md
    assert any(r["code"] == "PT-E-SNAPSHOT-MISSING" for r in s["refusals"])


def test_a_report_dated_after_the_last_valuation_is_flagged(run, tmp_path):
    _rewrite(run, "info.json", lambda d: d["data"].update({"last_valuation": "2025-11-30"}))
    _, s, _ = _build(run, tmp_path)
    assert any(c["check"] == "valued through the report date" and c["status"] == "warn" for c in s["checks"])


def test_outputs_as_of_another_date_are_refused(run, tmp_path):
    _rewrite(run, "portfolio__risk.json", lambda d: d.update({"as_of": "2025-11-30"}))
    code, _, _ = _build(run, tmp_path)
    assert code == 1


# --------------------------------------------------------------------------- #
# build: pert's charts
# --------------------------------------------------------------------------- #


def test_every_chart_is_embedded_beside_its_table(run, tmp_path):
    code, s, md = _build(run, tmp_path)
    assert code == 0
    kinds = [c["kind"] for c in s["total_portfolio"]["charts"]["charts"]]
    assert kinds == ["growth", "drawdown", "trailing", "calendar", "monthly", "allocation"]
    assert [c["kind"] for c in s["accounts"][0]["charts"]["charts"]] == ["growth", "drawdown"]
    links = [line for line in md.splitlines() if line.startswith("![")]
    assert len(links) == 8
    for line in links:
        href = line[line.index("](") + 2 : -1]
        assert (tmp_path / href).is_file(), href
    # Each sits after the table it draws: growth and trailing after T-2, drawdown after T-8.
    assert md.index("**T-2 ") < md.index("**F-1 Growth of 100**") < md.index("**T-3 ")
    assert md.index("**T-8 ") < md.index("**F-5 Drawdown from peak**") < md.index("## 6.")
    assert "**F-7 Growth of 100, Roth IRA**" in md
    ok = [c for c in s["checks"] if c["check"].startswith("charts agree")]
    assert [c["status"] for c in ok] == ["ok", "ok"]


def test_a_chart_changed_since_collect_is_not_embedded(run, tmp_path):
    svg = run / "charts" / "portfolio" / "growth.svg"
    svg.write_text(svg.read_text(encoding="utf-8").replace("Growth of 100", "Growth"), encoding="utf-8")
    _, s, md = _build(run, tmp_path)
    assert any(c["check"] == "chart portfolio/growth" and c["status"] == "warn" for c in s["checks"])
    assert "**F-1 Growth of 100**: not drawn" in md
    assert "charts/portfolio/growth.svg" not in md


def test_a_chart_that_disagrees_with_its_table_is_not_embedded(run, tmp_path):
    def wrong(doc: dict) -> None:
        trailing = next(c for c in doc["data"]["charts"] if c["kind"] == "trailing")
        group = next(g for g in trailing["data"]["groups"] if g["label"] == "Since inception")
        group["portfolio"] = "0.07"

    _rewrite(run, "portfolio__chart.json", wrong)
    _, s, md = _build(run, tmp_path)
    check = next(c for c in s["checks"] if c["check"] == "charts agree with the tables, portfolio")
    assert check["status"] == "fail" and "Since inception: 0.07" in check["detail"]
    assert "charts/portfolio/trailing.svg" not in md
    assert "charts/portfolio/growth.svg" in md


def test_a_refused_chart_keeps_its_place_with_perts_reason(run, tmp_path):
    reason = {"code": "PT-E-ALLOCATION-NO-POLICY", "message": "no allocation policy is in force"}

    def refuse(doc: dict) -> None:
        chart = next(c for c in doc["data"]["charts"] if c["kind"] == "allocation")
        chart.update(file=None, sha256=None, bytes=None, data=None, refusal=reason)

    _rewrite(run, "portfolio__chart.json", refuse)
    _, s, md = _build(run, tmp_path)
    assert "**F-6 Allocation against policy**: not drawn: no allocation policy is in force." in md
    assert any(r["source"] == "chart" and r["code"] == reason["code"] for r in s["refusals"])


def test_a_run_without_charts_builds_as_before(run, tmp_path):
    _rewrite(run, "manifest.json", lambda d: d.update({"charts": False}))
    code, s, md = _build(run, tmp_path)
    assert code == 0 and s["total_portfolio"]["charts"] is None
    assert "**F-" not in md


# --------------------------------------------------------------------------- #
# collect, against stand-in executables
# --------------------------------------------------------------------------- #

FAKE = """#!{python}
import json, sys
from pathlib import Path
FIX = Path({fix!r})
argv = sys.argv[1:]
if argv == ["--version"]:
    print("{version}"); sys.exit(0)
rest = argv[argv.index("--format") + 2:]
account = rest[rest.index("--account") + 1] if "--account" in rest else None
level = "portfolio" if account is None else "account-3"
sub = rest[0]
if sub == "info":
    name = "info.json"
elif sub == "account":
    name = "accounts.json"
elif sub == "chart":
    # pert chart writes its SVGs to --out-dir; the stand-in copies the fixture's.
    import shutil
    target = Path(rest[rest.index("--out-dir") + 1])
    shutil.copytree(FIX / "charts" / level, target, dirs_exist_ok=True)
    name = f"{{level}}__chart.json"
elif sub == "mwr":
    start = rest[rest.index("--from") + 1] if "--from" in rest else None
    windows = {{w["from"]: w["id"] for w in json.loads((FIX / "manifest.json").read_text())["windows"]}}
    name = f"{{level}}__mwr__{{windows.get(start, 'missing')}}.json"
else:
    name = f"{{level}}__{{sub}}.json"
path = FIX / name
if not path.exists():
    print((FIX.parent / "mwr-refused.json").read_text()); sys.exit(5)
print(path.read_text())
"""


def _fake_tools(tmp_path: Path, run: Path, version: str = "0.30.0") -> tuple[str, str]:
    (run.parent / "mwr-refused.json").write_text((FIX / "mwr-refused.json").read_text(encoding="utf-8"))
    paths = []
    for name in ("pt", "pert"):
        path = tmp_path / f"fake-{name}"
        path.write_text(FAKE.format(python=sys.executable, fix=str(run), version=version), encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        paths.append(str(path))
    return paths[0], paths[1]


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_runs_every_command_and_records_it(run, tmp_path):
    pt, pert = _fake_tools(tmp_path, run)
    out = tmp_path / "collected"
    code = pr.main(
        [
            "collect",
            "--port",
            "sample.port",
            "--as-of",
            "2025-12-31",
            "--out",
            str(out),
            "--account",
            "Roth IRA",
            "--pt",
            pt,
            "--pert",
            pert,
        ]
    )
    assert code == 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    ids = {c["id"] for c in manifest["commands"]}
    assert {"info", "accounts", "portfolio/summary", "portfolio/periods", "account-3/risk"} <= ids
    assert [w["id"] for w in manifest["windows"]] == [
        "quarter_to_date",
        "year_to_date",
        "trailing_3y",
        "trailing_5y",
        "since_inception",
    ]
    # The fixture has no year-to-date mwr answer: the stand-in refuses it, and collect records the exit.
    ytd = next(c for c in manifest["commands"] if c["id"] == "portfolio/mwr/year_to_date")
    assert ytd["exit_code"] == 5
    assert ytd["argv"][-4:] == ["--from", "2025-01-01", "--to", "2025-12-31"]
    assert manifest["skill_version"] == pr.skill_version()
    assert manifest["charts"] is True
    account_chart = next(c for c in manifest["commands"] if c["id"] == "account-3/chart")
    assert account_chart["argv"][-6:] == [
        "--chart", "growth", "--chart", "drawdown", "--out-dir", str(out / "charts" / "account-3")
    ]  # fmt: skip
    assert (out / "charts" / "portfolio" / "growth.svg").exists()
    code = pr.main(
        ["build", "--in", str(out), "--json", str(tmp_path / "r.json"), "--markdown", str(tmp_path / "r.md")]
    )
    assert code == 0
    assert "![Growth of 100](collected/charts/portfolio/growth.svg)" in (tmp_path / "r.md").read_text()


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_draws_no_chart_under_estimate(run, tmp_path):
    """pert chart draws measured figures only: beside estimated tables it would disagree."""
    pt, pert = _fake_tools(tmp_path, run)
    out = tmp_path / "collected"
    args = ["collect", "--port", "x.port", "--as-of", "2025-12-31", "--out", str(out), "--pt", pt]
    assert pr.main([*args, "--pert", pert, "--account", "Roth IRA", "--estimate", "0.05"]) == 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["charts"] is False
    assert not any(c["id"].endswith("/chart") for c in manifest["commands"])


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_refuses_portable_older_than_0_30(run, tmp_path):
    pt, pert = _fake_tools(tmp_path, run, version="0.29.0")
    code = pr.main(
        [
            "collect",
            "--port",
            "x.port",
            "--as-of",
            "2025-12-31",
            "--out",
            str(tmp_path / "o"),
            "--pt",
            pt,
            "--pert",
            pert,
        ]
    )
    assert code == 2


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_refuses_an_unknown_account(run, tmp_path):
    pt, pert = _fake_tools(tmp_path, run)
    code = pr.main(
        [
            "collect",
            "--port",
            "x.port",
            "--as-of",
            "2025-12-31",
            "--out",
            str(tmp_path / "o"),
            "--account",
            "Nope",
            "--pt",
            pt,
            "--pert",
            pert,
        ]
    )
    assert code == 2


# --------------------------------------------------------------------------- #
# build --ips: the portfolio against its investment policy statement (§12)
# --------------------------------------------------------------------------- #

IPS_TOOL = REPO / "skills" / "portfolio-management" / "investment-policy" / "scripts" / "ips_tool.py"


def _sample_ips(tmp_path: Path) -> dict:
    """investment-policy's sample IPS, as its validate writes ips.json."""
    import subprocess

    out = tmp_path / "ips.json"
    subprocess.run(
        [
            sys.executable,
            str(IPS_TOOL),
            "validate",
            str(FIX / "ips" / "ips-sample.toml"),
            "--json-out",
            str(out),
        ],
        check=True,
        capture_output=True,
    )
    return json.loads(out.read_text(encoding="utf-8"))


def _ips_for_sample_port(tmp_path: Path) -> Path:
    """The sample IPS fitted to the sample .port's classes and benchmark, with a few results to see."""
    ips = _sample_ips(tmp_path)
    ips["saa"] = [
        {
            **ips["saa"][0],
            "class": "us_equity",
            "target": "0.55",
            "range": ["0.45", "0.65"],
            "corridor": "0.05",
        },
        {
            **ips["saa"][1],
            "class": "us_treasury",
            "target": "0.15",
            "range": ["0.10", "0.25"],
            "corridor": "0.05",
        },
        {**ips["saa"][2], "class": "cash", "target": "0.30", "range": ["0.20", "0.33"], "corridor": "0.03"},
    ]
    ips["benchmark"]["name"] = "Example cap-weighted five, quarterly"
    ips["risk"]["limits"] += [
        {"measure": "volatility", "view": "ex_post", "tool": "pert", "annualized": True, "months": 36,
         "value": "0.02", "action": "Review"},
        {"measure": "tracking_error", "view": "ex_post", "tool": "pert", "annualized": True, "months": 36,
         "value": "0.05", "action": "Review"},
    ]  # fmt: skip
    path = tmp_path / "fitted-ips.json"
    path.write_text(json.dumps(ips), encoding="utf-8")
    return path


def _build_ips(run: Path, tmp_path: Path, ips: Path) -> tuple[int, dict, str]:
    out_json, out_md = tmp_path / "report.json", tmp_path / "report.md"
    code = pr.main(
        ["build", "--in", str(run), "--json", str(out_json), "--markdown", str(out_md), "--ips", str(ips)]
    )
    return code, json.loads(out_json.read_text(encoding="utf-8")), out_md.read_text(encoding="utf-8")


def test_without_an_ips_section_12_says_so_and_the_summary_holds_null(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    assert s["ips"] is None
    assert "## 12. Against the investment policy statement\n\nNot presented: no IPS was given" in md
    assert "## 16. Disclaimer" in md


def test_the_benchmark_and_allocation_are_set_against_the_ips(run_bm, tmp_path):
    code, s, md = _build_ips(run_bm, tmp_path, _ips_for_sample_port(tmp_path))
    assert code == 0
    v = s["ips"]
    assert v["schema"] == "ips/1.0" and v["version"] == "1.0.0" and len(v["sha256"]) == 64
    assert v["benchmark"] == {
        "ips": "Example cap-weighted five, quarterly",
        "assigned": "Example cap-weighted five, quarterly",
        "result": "Same",
    }
    rows = {r["class"]: r for r in v["allocation"]["rows"]}
    # pert's weights and the .port's stored policy, beside the IPS's: compared, never recomputed.
    assert rows["us_equity"]["weight"] == "0.5524895273043306783875117544130037"
    assert rows["us_equity"]["weight_in_range"] == "Inside" and rows["us_equity"]["target"] == "The SAA"
    assert rows["cash"]["weight_in_range"] == "Outside"  # 38.67% against a range to 33%
    assert rows["cash"]["target"] == "Outside the range"  # the .port stores 35% against an IPS of 30%
    assert rows["cash"]["band_is_corridor"] is True
    assert rows["us_treasury"]["target"] == "A tilt inside the range"  # 10% stored, 15% SAA
    t23 = md[md.index("**T-23") : md.index("**T-24")]
    assert "| us_treasury | 15.00% | 10.00% to 25.00% |" in t23


def test_ex_post_limits_use_perts_figures_and_ex_ante_ones_are_left_to_po_and_risky(run_bm, tmp_path):
    _, s, md = _build_ips(run_bm, tmp_path, _ips_for_sample_port(tmp_path))
    rows = {(r["measure"], r["view"]): r for r in s["ips"]["limits"]["rows"]}
    vol = rows[("volatility", "ex_post")]
    assert vol["value"] == "0.02364217614539573308205497883498307" and vol["result"] == "Breaches"
    te = rows[("tracking_error", "ex_post")]
    assert te["value"] == "0.03749299287977592284233348280382805" and te["result"] == "Within"
    dd = rows[("max_drawdown", "ex_post")]
    assert dd["value"] == "-0.1235638707839162210800664742262923" and dd["result"] == "Within"
    assert rows[("volatility", "ex_ante")]["result"] == "Not measured here"
    assert "ex ante: measured on the book by po" in rows[("volatility", "ex_ante")]["reason"]
    assert "**T-24" in md


def test_a_drawdown_limit_in_dollars_is_never_set_beside_perts_fraction(run_bm, tmp_path):
    path = _ips_for_sample_port(tmp_path)
    ips = json.loads(path.read_text(encoding="utf-8"))
    limit = next(x for x in ips["risk"]["limits"] if x["measure"] == "max_drawdown")
    del limit["value"]
    limit["amount"] = "300000"
    path.write_text(json.dumps(ips), encoding="utf-8")
    _, s, md = _build_ips(run_bm, tmp_path, path)
    row = next(r for r in s["ips"]["limits"]["rows"] if r["measure"] == "max_drawdown")
    assert row["result"] == "Not measured" and "ips_tool.py check" in row["reason"]
    assert "$300,000.00" in md


def test_returns_earned_are_set_beside_the_required_return_only_when_annualized(run_bm, tmp_path):
    _, s, md = _build_ips(run_bm, tmp_path, _ips_for_sample_port(tmp_path))
    ret = s["ips"]["return"]
    assert ret["required"] == "0.0612" and ret["comparable"] is True
    assert [r["period"] for r in ret["rows"]] == ["3 years", "Since inception"]
    assert [r["relation"] for r in ret["rows"]] == ["Above", "Above"]
    assert "not a test of the IPS" in md
    # A real required return is not set beside pert's nominal one.
    ips = json.loads(_ips_for_sample_port(tmp_path).read_text(encoding="utf-8"))
    ips["return_objective"]["basis"]["real"] = True
    real = tmp_path / "real.json"
    real.write_text(json.dumps(ips), encoding="utf-8")
    (tmp_path / "r").mkdir()
    _, s, md = _build_ips(run_bm, tmp_path / "r", real)
    assert s["ips"]["return"]["comparable"] is False
    assert "Not compared: the IPS's required return is real" in md


def test_the_unfitted_sample_ips_shows_what_does_not_match(run_bm, tmp_path):
    path = tmp_path / "ips.json"
    path.write_text(json.dumps(_sample_ips(tmp_path)), encoding="utf-8")
    _, s, _ = _build_ips(run_bm, tmp_path, path)
    v = s["ips"]
    assert v["benchmark"]["result"] == "Differs"
    rows = {r["class"]: r for r in v["allocation"]["rows"]}
    assert rows["us_bonds"]["weight_in_range"] == "Not measured"
    assert rows["us_bonds"]["target"] == "Not in the .port's policy"
    assert v["allocation"]["classes_not_in_ips"] == ["us_treasury"]
    warn = {c["check"]: c for c in s["checks"]}
    assert warn["IPS approved"]["status"] == "warn"


def test_an_ips_of_another_major_or_not_an_ips_is_refused(run_bm, tmp_path, capsys):
    ips = _sample_ips(tmp_path)
    for doc, words in (
        ({**ips, "schema": "ips/2.0"}, "not ips/1.x"),
        ({"schema": "ips/1.0"}, "not a whole IPS"),
    ):
        path = tmp_path / "bad.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        out = tmp_path / "x.json"
        assert pr.main(["build", "--in", str(run_bm), "--json", str(out), "--ips", str(path)]) == 2
        assert words in capsys.readouterr().err
