"""Tests for portfolio-analytics' attribution_report.py and report_kit.py.

`build` is checked on real pert output for an invented household (tests/fixtures/
portfolio_management, make_attribution_demo.py): every figure must be pert's, and a figure or a
chart that disagrees with another must stop the report or be left out. `collect` is checked against
stand-in `pt` and `pert` executables that answer from the same fixture.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import re
import stat
import sys
import tarfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "portfolio-management" / "portfolio-analytics"
FIX = REPO / "tests" / "fixtures" / "portfolio_management"

_spec = importlib.util.spec_from_file_location("attribution_report", SKILL / "scripts/attribution_report.py")
ar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ar)
kit = sys.modules["report_kit"]

HEAD = "portfolio__attribution__asset-class__year_to_date.json"
FACTORS = "portfolio__factor-attribution.json"


@pytest.fixture
def run(tmp_path: Path) -> Path:
    with tarfile.open(FIX / "attribution-2025-12-31.tar.gz") as tar:
        tar.extractall(tmp_path / "run", filter="data")
    return tmp_path / "run"


def _raw(run: Path, name: str) -> dict:
    return json.loads((run / name).read_text(encoding="utf-8"))


def _rewrite(run: Path, name: str, change) -> None:
    doc = _raw(run, name)
    change(doc)
    (run / name).write_text(json.dumps(doc), encoding="utf-8")


def _build(run: Path, tmp_path: Path) -> tuple[int, dict, str]:
    out_json, out_md = tmp_path / "report.json", tmp_path / "report.md"
    code = ar.main(["build", "--in", str(run), "--json", str(out_json), "--markdown", str(out_md)])
    md = out_md.read_text(encoding="utf-8") if out_md.exists() else ""
    return code, json.loads(out_json.read_text(encoding="utf-8")), md


def _check(s: dict, name: str) -> dict:
    return next(c for c in s["checks"] if c["check"] == name)


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #


def test_every_figure_is_perts(run, tmp_path):
    code, s, md = _build(run, tmp_path)
    assert code == 0
    raw = _raw(run, HEAD)["data"]
    head = s["by_asset_class"]
    assert head["active_return"] == raw["active_return"]["value"]
    assert head["effects"]["allocation"] == raw["effects"]["allocation"]
    assert [x["name"] for x in head["segments"]] == [x["name"] for x in raw["segments"]]
    assert "| us equity | 47.52% | 45.36% | 11.67% | 14.69% | 0.14% | -1.34% | -0.11% | — | -1.31% |" in md
    assert (
        "| **Total** |  |  | **9.92%** | **12.06%** | **-0.46%** | **-1.34%** | **-0.11%** | **-0.23%** "
        "| **-2.13%** |" in md
    )
    assert "| NORA | 4.18% | 19.14% | 26,577.00 | 0.00 | 9,702.00 | 16,875.00 | 0.00 |" in md
    assert "| **Brokerage** | **Total** | **10.60%** | — | **47,936.50** |  |" in md


def test_periods_are_cumulative_and_a_refused_one_keeps_its_row(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    assert (
        "| Since inception | 2024-01-02 | 2025-12-31 | 20.43% | 22.25% | -1.82% | -0.82% | -0.30% | -0.17% "
        "| -0.54% |  |" in md
    )
    assert "| 3 years | 2023-01-01 | 2025-12-31 |" + " — |" * 7 + " PT-E-PERIOD-OUTSIDE-RECORD |" in md
    assert "| 2024 | 2024-01-02 | 2024-12-31 | 9.55% | 9.10% | 0.46% |" in md
    assert " ann." not in md
    assert sum(r["code"] == "PT-E-PERIOD-OUTSIDE-RECORD" for r in s["refusals"]) == 3


def test_every_chart_is_beside_its_table(run, tmp_path):
    _, _, md = _build(run, tmp_path)
    placed = re.findall(r"^!\[[^\]]+\]\(run/charts/([^)]+)\.svg\)$", md, re.M)
    assert placed == [
        "asset-class/active",
        "asset-class/effects",
        "asset-class/weights",
        "asset-class/returns",
        "sector/effects",
        "sector/weights",
        "sector/returns",
        "asset-class/path",
        "since-inception/path",
        "contribution/contributors",
        "contribution/gain",
        "factors/factor-sources",
        "factors/factor-path",
        "factors/factor-styles",
        "factors/factor-stocks",
    ]
    assert [int(n) for n in re.findall(r"^\*\*F-(\d+) ", md, re.M)] == list(range(1, 16))
    assert re.findall(r"^\*\*T-(\d+) ", md, re.M) == [str(n) for n in range(1, 19)]
    assert ar.COMMENTARY_MARKER in md


def test_a_changed_chart_is_left_out_and_said_so(run, tmp_path):
    chart = run / "charts" / "asset-class" / "effects.svg"
    chart.write_text(chart.read_text(encoding="utf-8") + "<!-- touched -->", encoding="utf-8")
    code, s, md = _build(run, tmp_path)
    assert code == 0
    assert _check(s, "chart asset-class/effects")["status"] == "warn"
    assert "**F-2 Attribution effects by asset class**: not drawn: the file or its figures" in md


@pytest.mark.parametrize(
    "file, kind, change",
    [
        (HEAD, "active", lambda d: d.update(selection="-0.02")),
        (HEAD, "effects", lambda d: d["rows"][0].update(allocation="0.5")),
        (HEAD, "weights", lambda d: d["rows"].pop()),
        (HEAD, "returns", lambda d: d["rows"][0].update(benchmark=None)),
        (HEAD, "path", lambda d: d["points"][3].update(costs="0.1")),
        ("portfolio__contribution.json", "contributors", lambda d: d["rows"].reverse()),
        ("portfolio__contribution.json", "gain", lambda d: d.update(income="1.00")),
        (FACTORS, "factor-sources", lambda d: d.update(styles="0.02")),
        (FACTORS, "factor-styles", lambda d: d["rows"][1].update(standard_error="0")),
        (FACTORS, "factor-styles", lambda d: d["rows"].pop()),
        (FACTORS, "factor-stocks", lambda d: d["rows"][0].update(beyond_market="0.5")),
        (FACTORS, "factor-path", lambda d: d["points"][4].update(specific="0.1")),
    ],
)
def test_a_chart_that_disagrees_with_its_table_is_left_out(run, tmp_path, file, kind, change):
    def edit(doc):
        change(next(c["data"] for c in doc["data"]["charts"] if c["kind"] == kind))

    _rewrite(run, file, edit)
    code, s, md = _build(run, tmp_path)
    assert code == 0
    group, name = {
        HEAD: ("asset-class", "by asset class"),
        "portfolio__contribution.json": ("contribution", "contribution"),
        FACTORS: ("factors", "by factor"),
    }[file]
    assert s["charts"][group][kind]["path"] is None
    assert _check(s, f"charts agree with the tables, {name}")["status"] == "fail"
    assert f"charts/{group}/{kind}.svg" not in md


@pytest.mark.parametrize(
    "file, change, check",
    [
        (
            HEAD,
            lambda d: d["portfolio_return"].update(value="0.2"),
            "attribution's returns are pert periods'",
        ),
        (HEAD, lambda d: d["effects"].update(total="0.1"), "the effects sum to the active return"),
        (
            "portfolio__attribution__sector__year_to_date.json",
            lambda d: (
                d["active_return"].update(value="0.1"),
                d["effects"].update(total="0.1"),
                d["path"][-1].update(active_return="0.1"),
            ),
            "both segmentations explain one active return",
        ),
        (
            "portfolio__contribution.json",
            lambda d: d["return"].update(value="0.1"),
            "the contributions sum to the portfolio's return",
        ),
        *(
            (FACTORS, change, "the parts by factor sum to the portfolio's return")
            for change in (
                lambda d: d["return"].update(value="0.1"),
                lambda d: d["stocks_effects"].update(market="0.1"),
                lambda d: d["stocks"][0]["effects"].update(specific="0.1"),
                lambda d: d["factors"][1].update(contribution="0.1"),
                lambda d: d["not_measured"].pop(),
            )
        ),
    ],
)
def test_figures_that_disagree_refuse_the_report(run, tmp_path, capsys, file, change, check):
    _rewrite(run, file, lambda doc: change(doc["data"]))
    code, s, md = _build(run, tmp_path)
    assert code == 1 and md == ""
    assert s["status"] == "refused"
    assert f"refused: {check}" in capsys.readouterr().err


def test_another_schema_or_date_refuses_the_report(run, tmp_path):
    _rewrite(run, HEAD, lambda d: d.update({"$schema": "attribution-2.0.json"}))
    assert _build(run, tmp_path)[0] == 1
    _rewrite(run, HEAD, lambda d: d.update({"$schema": "attribution-1.1.json", "as_of": "2025-12-30"}))
    code, s, _ = _build(run, tmp_path)
    assert code == 1
    assert "2025-12-30 is not 2025-12-31" in s["checks"][0]["detail"]


def test_cash_as_the_benchmark_is_marked(run, tmp_path):
    def cash(doc):
        doc["data"].update(cash_default=True, benchmark="Cash (0%) then Example balanced blend")

    _rewrite(run, HEAD, cash)
    _, s, md = _build(run, tmp_path)
    assert "9.92% / 12.06% † / -2.13% †" in md
    assert kit.CASH_LEGEND in md
    assert _check(s, "a benchmark on every day")["status"] == "warn"


def test_without_a_sector_section_4_says_so(run, tmp_path):
    def bare(doc):
        for segment in doc["data"]["segments"]:
            if segment["kind"] == "declared":
                segment["kind"] = "not_recorded"

    _rewrite(run, "portfolio__attribution__sector__year_to_date.json", bare)
    _, _, md = _build(run, tmp_path)
    assert "Not presented: no holding or constituent has a sector recorded" in md
    assert "**T-5 " not in md and "(run/charts/sector" not in md


def test_a_long_path_is_shown_by_quarter(run):
    point = _raw(run, HEAD)["data"]["path"][0]
    dates = [f"{y}-{m:02d}-28" for y in (2023, 2024, 2025) for m in range(1, 13)][:-1]
    lines, every = ar._path_table({"path": [{**point, "date": d} for d in dates], "cash": False})
    assert every == "calendar quarter"
    assert [ln.split("|")[1].strip() for ln in lines[-2:]] == ["2025-09-28", "2025-11-28"]


def _refuse_factors(run: Path, code: str, message: str) -> None:
    error = {"code": code, "message": message, "remedy": None, "exit_code": 5}
    (run / FACTORS).write_text(json.dumps({"data": None, "warnings": [], "error": error}), encoding="utf-8")


def test_the_stocks_by_factor_are_perts_and_set_beside_the_us_market(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    raw = _raw(run, FACTORS)["data"]
    assert s["factors"]["stocks_effects"] == raw["stocks_effects"]
    assert s["factors"]["standard_errors"] == raw["standard_errors"]
    section = md.split("\n## 7. ")[1].split("\n## 8. ")[0]
    assert section.startswith("The stocks held directly, by factor: year to date\n")
    assert "not with the portfolio's benchmark" in section
    assert "| US market | — | 5.66% | 0.27% |" in section
    assert "| **Stocks measured** | **40.38%** | **6.24%** | — |" in section
    assert "| Of it, beyond the US market | — | 0.57% | — |" in section
    assert "| **Total: net-of-fees return** | — | **9.92%** | — |" in section
    assert "| Momentum | 0.38 | -0.29% | 0.15% | no |" in section
    assert "| Software | 52.42% | -0.67% | 0.21% | yes |" in section
    assert "| NORA | 21.17% | 2.95% | -0.67% | -1.16% | 3.06% | 0.00% | 4.18% |" in section
    assert "| SOLE | Not covered by the model | 7.14% | -0.80% |" in section
    assert "| 6.24% / 0.57% (standard error 0.27%) |" in md


def test_with_no_stock_the_model_covers_the_section_is_left_out(run, tmp_path):
    _refuse_factors(run, "PT-E-FACTOR-NOT-COVERED", "no stock was held directly")
    code, s, md = _build(run, tmp_path)
    assert code == 0
    assert "by factor: year to date" not in md and "beyond the US market" not in md
    assert "- The report has no section by factor: no stock was held directly" in md
    assert [int(n) for n in re.findall(r"^## (\d+)\. ", md, re.M)] == list(range(1, 12))
    assert "## 7. Accounts" in md
    assert not any(r["source"] == "factor-attribution" for r in s["refusals"])


def test_a_split_that_could_not_be_made_says_why_and_the_report_stands(run, tmp_path):
    _refuse_factors(run, "PT-E-FACTOR-WINDOW", "the model has no session on 2025-12-31.")
    code, s, md = _build(run, tmp_path)
    assert code == 0
    assert "Not presented: the model has no session on 2025-12-31.\n" in md and "**T-9 " not in md
    assert [r["code"] for r in s["refusals"] if r["source"] == "factor-attribution"] == ["PT-E-FACTOR-WINDOW"]


def test_dividends_that_look_missing_are_warned_of(run, tmp_path):
    def lose(doc):
        d = doc["data"]
        for effects in (d["stocks_effects"], d["path"][-1]["stocks"], d["stocks"][0]["effects"]):
            effects["trading"] = str(ar.dec(effects["trading"]) - ar.dec("0.004"))
            effects["specific"] = str(ar.dec(effects["specific"]) + ar.dec("0.004"))

    before = _build(run, tmp_path)[1]["checks"]
    assert "the stocks' dividends are recorded" not in {c["check"] for c in before}
    _rewrite(run, FACTORS, lose)
    assert _check(_build(run, tmp_path)[1], "the stocks' dividends are recorded")["status"] == "warn"


# --------------------------------------------------------------------------- #
# collect, against stand-in executables
# --------------------------------------------------------------------------- #

FAKE = """#!{python}
import json, shutil, sys
from pathlib import Path
FIX = Path({fix!r})
argv = sys.argv[1:]
if argv == ["--version"]:
    print("{version}"); sys.exit(0)

def asked(args):
    args = args[args.index("--format") + 2:]
    drop = {{i + n for i, a in enumerate(args) if a in ("--charts-dir", "--index") for n in (0, 1)}}
    return [a for i, a in enumerate(args) if i not in drop]

if {refuse!r} and {refuse!r} in argv:
    print(json.dumps({{"data": None, "warnings": [], "error": {{"code": "PT-E-ATTRIBUTION-INDEX",
        "message": "no index file was given", "remedy": "Pass --index FILE.", "exit_code": 5}}}}))
    sys.exit(5)
for c in json.loads((FIX / "manifest.json").read_text())["commands"]:
    if asked(c["argv"][1:]) == asked(argv):
        if "--charts-dir" in argv:
            out = Path(argv[argv.index("--charts-dir") + 1])
            shutil.copytree(FIX / "charts" / out.name, out, dirs_exist_ok=True)
        print((FIX / c["file"]).read_text()); sys.exit(0)
sys.exit("not in the fixture: " + " ".join(argv))
"""


def _collect(tmp_path: Path, run: Path, *extra: str, version: str = "0.58.0", refuse: str = "") -> int:
    tools = []
    for name in ("pt", "pert"):
        path = tmp_path / f"fake-{name}"
        text = FAKE.format(python=sys.executable, fix=str(run), version=version, refuse=refuse)
        path.write_text(text, encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        tools += [f"--{name}", str(path)]
    index = tmp_path / "balanced.bmk"
    index.write_bytes(b"an index")
    out = ["--out", str(tmp_path / "out"), "--index", str(index)]
    return ar.main(["collect", "--port", "h.port", "--as-of", "2025-12-31", *out, *tools, *extra])


def test_collect_runs_each_distinct_period_once_and_builds(run, tmp_path):
    assert _collect(tmp_path, run) == 0
    manifest = _raw(tmp_path / "out", "manifest.json")
    ids = [c["id"] for c in manifest["commands"]]
    assert ids == [c["id"] for c in _raw(run, "manifest.json")["commands"]]
    # One year and fiscal 2025 are the year to date's days; 3, 5 and 10 years are pert's refusals.
    assert [i.rsplit("/", 1)[1] for i in ids if "asset-class" in i] == [
        "year_to_date",
        "quarter_to_date",
        "since_inception",
        "fy_2024",
    ]
    assert all(c["exit_code"] == 0 for c in manifest["commands"])
    code, s, _ = _build(tmp_path / "out", tmp_path)
    assert code == 0
    year = next(x for x in s["periods"] if x["id"] == "trailing_1y")
    assert year["attribution"]["active_return"] == s["by_asset_class"]["active_return"]


@pytest.mark.parametrize(
    "extra, version, why",
    [
        ((), "0.57.0", "it needs portable 0.58.0 or later"),
        (("--no-factors",), "0.58.0", "it was not asked for"),
    ],
)
def test_without_the_split_the_rest_of_the_report_is_made(run, tmp_path, extra, version, why):
    assert _collect(tmp_path, run, *extra, version=version) == 0
    ids = [c["id"] for c in _raw(tmp_path / "out", "manifest.json")["commands"]]
    assert "portfolio/factor-attribution" not in ids and "portfolio/contribution" in ids
    code, _, md = _build(tmp_path / "out", tmp_path)
    assert code == 0 and f"Not presented: {why}" in md


def test_a_refused_headline_stops_with_perts_remedy(run, tmp_path, capsys):
    assert _collect(tmp_path, run, refuse="attribution") == 1
    err = capsys.readouterr().err
    assert "PT-E-ATTRIBUTION-INDEX" in err and "remedy: Pass --index FILE." in err
    assert not (tmp_path / "out" / "manifest.json").exists()


def test_collect_refuses_an_older_portable_and_a_missing_index(run, tmp_path, capsys):
    assert _collect(tmp_path, run, version="0.49.0") == 2
    assert "older than portable 0.50.0" in capsys.readouterr().err
    assert _collect(tmp_path, run, "--index", str(tmp_path / "none.bmk")) == 2
    assert _collect(tmp_path, run, "--account", "Nobody") == 2


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #


def test_render_waits_for_the_commentary_and_embeds_the_charts_unchanged(run, tmp_path, capsys):
    _, _, md = _build(run, tmp_path)
    source, page = tmp_path / "report.md", tmp_path / "report.html"
    args = ["render", "--in", str(source), "--html", str(page)]
    assert ar.main(args) == 2 and not page.exists()
    assert "commentary placeholder" in capsys.readouterr().err
    commentary = "The portfolio **trailed** by 2.13% <since> (T-1):\n\n- cash, -2.10% (T-4)\n- selection"
    source.write_text(md.replace(ar.COMMENTARY_MARKER, commentary), encoding="utf-8")
    assert ar.main(args) == 0
    html = page.read_text(encoding="utf-8")
    assert "<strong>trailed</strong> by 2.13% &lt;since&gt; (T-1)" in html
    assert "<ul><li>cash, -2.10% (T-4)</li><li>selection</li></ul>" in html
    assert html.count("<table") == 18 and html.count("<caption>") == 18
    charts = re.findall(r'src="data:image/svg\+xml;base64,([^"]+)"', html)
    assert len(charts) == 15
    drawn = (run / "charts" / "asset-class" / "active.svg").read_bytes()
    assert base64.b64decode(charts[0]) == drawn
    # Nothing is fetched when the page is opened.
    assert not re.search(r'(?:src|href)="(?!data:|#)', html)


def test_render_refuses_a_missing_chart(run, tmp_path, capsys):
    _build(run, tmp_path)
    (run / "charts" / "sector" / "effects.svg").unlink()
    page = str(tmp_path / "r.html")
    assert ar.main(["render", "--draft", "--in", str(tmp_path / "report.md"), "--html", page]) == 1
    assert "cannot read the chart" in capsys.readouterr().err


def test_a_page_reads_escaped_cells_code_and_links(tmp_path):
    md = "# A\n\n| a | b |\n| :--- | ---: |\n| x \\| y | `<c>` |\n\n"
    md += "[site](https://example.com/?a=1) 3 * 4 * 5\n"
    html = kit.to_html(md, tmp_path)
    assert '<td class="l">x | y</td><td class="r"><code>&lt;c&gt;</code></td>' in html
    assert '<a href="https://example.com/?a=1">site</a> 3 * 4 * 5' in html


@pytest.mark.skipif(kit.find_pdf_engine()[0] == "", reason="no WeasyPrint, Chrome or Chromium here")
def test_a_pdf_is_printed(tmp_path):
    (tmp_path / "r.html").write_text(kit.to_html("# A report\n\nText.\n", tmp_path), encoding="utf-8")
    try:
        kit.write_pdf(tmp_path / "r.html", tmp_path / "r.pdf")
    except kit.RenderError as failure:
        pytest.skip(f"the browser here cannot print: {failure}")
    assert (tmp_path / "r.pdf").read_bytes().startswith(b"%PDF")


def test_no_prohibited_claim(run, tmp_path):
    _, _, md = _build(run, tmp_path)
    for phrase in ("GIPS-compliant", "in compliance with the GIPS standards", "GIPS-verified"):
        assert phrase not in md
    assert "SUPPLEMENTAL INFORMATION" in md
