"""Tests for market-risk's risk_report.py.

`build` is checked on real pt and risky output for an invented household (tests/fixtures/
risk_management, make_risk_demo.py): every figure must be risky's, a figure that disagrees with
another must stop the report, and a chart that disagrees with its table must be left out. `prepare`
and `collect` are checked against stand-in executables: `risky` and `pt` answer from the same fixture.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import re
import stat
import sys
import tarfile
from decimal import Decimal as D
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "risk-management" / "market-risk"
ANALYTICS = REPO / "skills" / "portfolio-management" / "portfolio-analytics"
FIX = REPO / "tests" / "fixtures" / "risk_management"
IPS = FIX / "ips.json"
CALL = "NORA  260619C00240000"

_spec = importlib.util.spec_from_file_location("risk_report", SKILL / "scripts/risk_report.py")
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)
kit = sys.modules["report_kit"]


def _unpack(name: str, to: Path) -> Path:
    with tarfile.open(FIX / name) as tar:
        tar.extractall(to, filter="data")
    return to


@pytest.fixture
def run(tmp_path: Path) -> Path:
    return _unpack("risk-2025-12-31.tar.gz", tmp_path / "run")


@pytest.fixture
def options(tmp_path: Path) -> Path:
    return _unpack("risk-options-2025-12-31.tar.gz", tmp_path / "run")


def _raw(run: Path, name: str) -> dict:
    return json.loads((run / f"{name}.json").read_text(encoding="utf-8"))


def _rewrite(run: Path, name: str, change) -> None:
    doc = _raw(run, name)
    change(doc)
    (run / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")


def _build(run: Path, tmp_path: Path, *more: str) -> tuple[int, dict, str]:
    out_json, out_md = tmp_path / "report.json", tmp_path / "report.md"
    code = rr.main(["build", "--in", str(run), "--json", str(out_json), "--markdown", str(out_md), *more])
    md = out_md.read_text(encoding="utf-8") if out_md.exists() else ""
    return code, json.loads(out_json.read_text(encoding="utf-8")), md


def _check(s: dict, name: str) -> dict:
    return next(c for c in s["checks"] if c["check"] == name)


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #


def test_every_figure_is_riskys(run, tmp_path):
    code, s, md = _build(run, tmp_path)
    assert code == 0
    vol, var = _raw(run, "vol")["data"], _raw(run, "var")["data"]
    assert s["vol"]["volatility"] == vol["volatility"]
    assert s["var"]["measures"] == var["measures"]
    assert "| Volatility, a year | 8.66% | T-6 |" in md
    assert "| 95% | 0.75% | 6,647.85 | 0.92% | 8,201.06 | 25 |" in md
    assert "| NORA | 14.68% | 25.57% | 3.20% | 36.96% |" in md
    assert "| 95% | 250 | 12.5 | 8 | 0.16 | 0.47 | 0.29 | Not rejected |" in md
    assert "| covid 2020 | -21.03% | -186,461.86 | -21.41% | +0.38% | 0.00% |" in md
    assert "| Maximum drawdown | -36.33% |" in md
    assert "| UST-4-2033 | 61,020.00 |" in md


def test_the_sections_tables_and_figures_are_the_standards(run, tmp_path):
    _, _, md = _build(run, tmp_path)
    assert [int(n) for n in re.findall(r"^## (\d+)\. ", md, re.M)] == list(range(1, 14))
    placed = re.findall(r"^!\[[^\]]+\]\(run/charts/([^)]+)\.svg\)$", md, re.M)
    assert placed == [
        "exposure/asset-class",
        "exposure/holdings",
        "exposure/sector",
        "vol/risk-share",
        "vol/correlation",
        "var/losses",
        "backtest/backtest-95",
        "drawdown/underwater",
        "tail/tail",
        "stress/scenarios",
        "stress/stress-holdings",
        "factors/styles",
        "factor-risk/factor-risk",
        "duration/key-rates",
        "duration/curve-scenarios",
    ]
    assert [int(n) for n in re.findall(r"^\*\*F-(\d+) ", md, re.M)] == list(range(1, 16))
    # No option is held, so its two tables are not there; T-2 is a line without an IPS.
    tables = [int(n) for n in re.findall(r"^\*\*T-(\d+) ", md, re.M)]
    assert tables == [*range(1, 19), 21, 22, 23, 24]
    assert rr.COMMENTARY_MARKER in md
    assert "GIPS-compliant" not in md


def test_the_report_says_how_fafnir_was_read(run, tmp_path):
    # The fixture is portable 0.51.0's, which does not say: the report makes no claim.
    _, s, md = _build(run, tmp_path)
    assert s["fafnir_routes"] == {}
    assert "The model was read through" not in md and "fafnir was read one way" not in md

    _rewrite(run, "exposure", lambda d: d.update(fafnir_route=None))
    for name in ("factors", "factor-risk"):
        _rewrite(run, name, lambda d: d.update(fafnir_route="api"))
    _, s, md = _build(run, tmp_path)
    assert s["fafnir_routes"] == {"api": ["factor-risk", "factors"]}
    assert "The model was read through fafnir's HTTP API." in md
    assert _check(s, "fafnir was read one way")["status"] == "ok"

    _rewrite(run, "factors", lambda d: d.update(fafnir_route="database"))
    _, s, md = _build(run, tmp_path)
    assert "The model was read through fafnir's database connection." in md
    assert _check(s, "fafnir was read one way") == {
        "check": "fafnir was read one way",
        "status": "warn",
        "detail": "HTTP API: factor-risk; database connection: factors",
    }


def test_risk_by_class_sums_riskys_shares(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    shares = {a["asset"]: D(a["share"]) for a in _raw(run, "vol")["data"]["assets"]}
    rows = {r["asset_class"]: D(r["share"]) for r in s["risk_by_class"]}
    assert abs(rows["us_equity"] - sum(shares[x] for x in ("NORA", "PINE", "QUAY", "RUSK", "PIKE"))) < D(
        "1e-25"
    )
    assert abs(sum(rows.values()) - 1) < D("1e-25")
    assert "| us equity | 46.15% | 87.01% |" in md


def test_a_holding_split_between_classes_is_split_in_the_risk_too():
    vol = {
        "assets": [
            {"asset": "MIX", "riskless": False, "weight": "0.6", "share": "0.9"},
            {"asset": "NEW", "riskless": False, "weight": "0.1", "share": "0.1"},
            {"asset": "cash", "riskless": True, "weight": "0.3", "share": "0"},
        ]
    }
    classes = {
        "MIX": [{"asset_class": "stocks", "weight": "0.75"}, {"asset_class": "bonds", "weight": "0.25"}]
    }
    rows, without = rr.risk_by_class(vol, classes)
    found = {r["asset_class"]: (D(r["weight"]), D(r["share"])) for r in rows}
    assert found["stocks"] == (D("0.45"), D("0.675"))
    assert found["bonds"] == (D("0.15"), D("0.225"))
    assert found["Not recorded"] == (D("0.1"), D("0.1"))
    assert found["cash"] == (D("0.3"), 0)
    assert without == ["NEW"]


def test_a_scenario_that_cannot_be_run_is_named_and_the_others_are_kept(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    assert [x["name"] for x in s["stress"]["scenarios"]] == [
        "covid-2020",
        "rate-shock-2022",
        "stocks-down-20",
    ]
    [ref] = s["refusals"]
    assert ref["item"] == "Scenario financial-crisis-2008"
    assert ref["code"] == "PT-E-RISKY-UNSHOCKED"
    assert "**Scenario financial-crisis-2008: not run.**" in md
    assert "| Figures not measured | 1 | T-22 |" in md


def test_the_ips_limits_are_read_in_their_own_terms(run, tmp_path):
    code, s, md = _build(run, tmp_path, "--ips", str(IPS))
    assert code == 0
    by = [(r["measure"], r["result"]) for r in s["ips"]["limits"]]
    assert by == [
        ("volatility", "Within"),
        ("var", "Within"),
        ("cvar", "Breaches"),
        ("cvar", "Not measured here"),
        ("max_drawdown", "Not measured here"),
    ]
    default = _raw(run, "ips-volatility__vol")["data"]["volatility"]["annualized"]
    assert s["ips"]["limits"][0]["value"] == default != s["vol"]["volatility"]["annualized"]
    monthly = _raw(run, "ips-monthly-100__var")["data"]
    assert s["ips"]["limits"][2]["value"] == monthly["measures"][0]["cvar_amount"]
    assert "| expected shortfall | one month, 95%, 100 months | 60,000.00 | 72,655.27 | Breaches |" in md
    assert "The IPS's action on breach of its expected shortfall limit: Review the SAA." in md
    assert "The IPS is a draft" in md
    assert _check(s, "inside the IPS's risk limits")["status"] == "warn"


def test_an_ips_limit_risky_has_no_figure_for_is_not_measured(run, tmp_path):
    doc = json.loads(IPS.read_text(encoding="utf-8"))
    doc["risk"]["limits"][1]["periods"] = 750
    other = tmp_path / "ips.json"
    other.write_text(json.dumps(doc), encoding="utf-8")
    _, s, _ = _build(run, tmp_path, "--ips", str(other))
    assert s["ips"]["limits"][1]["result"] == "Not measured"
    assert s["ips"]["limits"][1]["value"] is None


def test_a_file_that_is_not_an_ips_stops_the_build(run, tmp_path, capsys):
    other = tmp_path / "ips.json"
    other.write_text('{"schema": "something/1.0"}', encoding="utf-8")
    out = ["--json", str(tmp_path / "r.json"), "--ips", str(other)]
    assert rr.main(["build", "--in", str(run), *out]) == 1
    assert "not a whole ips/1.x" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# build: what an option leaves unmeasured
# --------------------------------------------------------------------------- #


def test_with_an_option_what_risky_refuses_is_said_and_never_shown_as_zero(options, tmp_path):
    code, s, md = _build(options, tmp_path)
    assert code == 0
    for name in ("vol", "var", "backtest", "drawdown", "tail"):
        assert s[name] is None
    assert "| Volatility, a year | Not measured | T-6 |" in md
    assert "| Value at risk | Not measured | T-8 |" in md
    for title in ("Volatility", "Value at risk and expected shortfall", "Drawdown of today's weights"):
        assert f"**{title}: not measured.** Demonstration household holds {CALL}" in md
    assert "**T-6 " not in md and "**T-8 " not in md
    assert len(s["refusals"]) == 5


def test_with_an_option_the_stress_tests_and_the_greeks_still_cover_it(options, tmp_path):
    _, s, md = _build(options, tmp_path)
    assert len(s["stress"]["scenarios"]) == 4
    greeks = _raw(options, "greeks")["data"]
    held = next(h for h in greeks["underliers"][0]["holdings"] if h["option"])
    stated = s["stated"]["deltas"][CALL]
    assert stated == {"delta": held["option"]["per_share"]["delta"], "source": "risky greeks"}
    assert f"| {CALL} |" in md.split("**T-19 ")[1].split("**T-20 ")[0]
    assert "| Unlimited |" in md.split("**T-20 ")[1].split("## 10.")[0]
    assert "PIKE takes NORA's return" in md
    assert "greeks/surface-1.svg" in md


# --------------------------------------------------------------------------- #
# build: charts and checks
# --------------------------------------------------------------------------- #


def test_a_changed_chart_is_left_out_and_said_so(run, tmp_path):
    chart = run / "charts" / "vol" / "risk-share.svg"
    chart.write_text(chart.read_text(encoding="utf-8") + "<!-- touched -->", encoding="utf-8")
    code, s, md = _build(run, tmp_path)
    assert code == 0
    assert _check(s, "chart vol/risk-share")["status"] == "warn"
    assert "**F-4 Where the risk comes from**: not drawn: the file or its figures" in md


@pytest.mark.parametrize(
    "command, kind, change",
    [
        ("exposure", "asset-class", lambda d: d["rows"][0].update(net_weight="0.9")),
        ("exposure", "sector", lambda d: d["rows"][0].update(name="Tin")),
        ("exposure", "holdings", lambda d: d["rows"].clear()),
        ("vol", "risk-share", lambda d: d["rows"][0].update(share="0.5")),
        ("vol", "correlation", lambda d: d["matrix"][0].__setitem__(1, "0.99")),
        ("var", "losses", lambda d: d["lines"][0].update(cvar="0.5")),
        ("var", "losses", lambda d: d["bins"].pop(5)),
        ("backtest", "backtest-95", lambda d: d["points"][9].update(loss="0.5")),
        ("backtest", "backtest-95", lambda d: d["points"].pop()),
        ("drawdown", "underwater", lambda d: d["points"][9].update(depth="-0.99")),
        ("tail", "tail", lambda d: d["rows"][0].update(dependence="0.01")),
        ("stress", "scenarios", lambda d: d["rows"][0].update(change_weight="-0.01")),
        ("stress", "stress-holdings", lambda d: d["rows"][0]["contributions"].reverse()),
        ("stress", "stress-holdings", lambda d: d["book"].reverse()),
        ("factors", "styles", lambda d: d["rows"][0].update(covered_exposure="3")),
        ("factor-risk", "factor-risk", lambda d: d["rows"][0].update(share="0.2")),
        ("duration", "key-rates", lambda d: d["rows"][5].update(dv01="99.00")),
        ("duration", "curve-scenarios", lambda d: d["rows"][0].update(change="1.00")),
    ],
)
def test_a_chart_that_disagrees_with_its_table_is_left_out(run, tmp_path, command, kind, change):
    def edit(doc):
        change(next(c["data"] for c in doc["data"]["charts"] if c["kind"] == kind))

    _rewrite(run, command, edit)
    code, s, md = _build(run, tmp_path)
    assert code == 0
    assert _check(s, f"charts agree with risky {command}")["status"] == "fail"
    assert f"charts/{command}/{kind}.svg" not in md


def test_a_surface_that_disagrees_is_left_out(options, tmp_path):
    def edit(doc):
        doc["data"]["charts"][0]["data"]["changes"][0][0] = "1.00"

    _rewrite(options, "greeks", edit)
    _, s, md = _build(options, tmp_path)
    assert _check(s, "charts agree with risky greeks")["status"] == "fail"
    assert "surface-1.svg" not in md


@pytest.mark.parametrize(
    "name, change, check",
    [
        ("vol", lambda d: d.update({"$schema": "risky-vol-1.0.json"}), "schema vol"),
        ("var", lambda d: d.update({"$schema": "risky-var-2.0.json"}), "schema var"),
        ("ips-monthly-100__var", lambda d: d.update({"$schema": "x.json"}), "schema ips-monthly-100/var"),
        ("tail", lambda d: d.update(schema_version="2.0"), "envelope tail"),
        ("stress", lambda d: d.update(as_of="2025-12-30"), "as-of stress"),
        ("exposure", lambda d: d.update(portable_version="9.9.9"), "one portable version"),
        (
            "exposure",
            lambda d: d["data"]["book"].update(net_market_value="1.00"),
            "every answer is about one portfolio, at pt's value",
        ),
        (
            "var",
            lambda d: d["data"]["hashes"].update(book="0"),
            "every answer is about one portfolio, at pt's value",
        ),
        (
            "vol",
            lambda d: d["data"]["assets"][0].update(contribution="0.5"),
            "the contributions sum to the volatility",
        ),
        (
            "exposure",
            lambda d: d["data"]["breakdowns"][0]["buckets"].pop(),
            "each exposure table sums to the portfolio",
        ),
        (
            "stress",
            lambda d: d["data"]["scenarios"][0]["holdings"].pop(0),
            "each scenario's holdings sum to its change",
        ),
        (
            "var",
            lambda d: d["data"]["measures"][0].update(cvar="0.0001"),
            "value at risk rises with confidence, and shortfall is past it",
        ),
        (
            "vol",
            lambda d: d["data"]["stand_ins"][0].update(stand_in="TERN"),
            "every stand-in is one the owner named",
        ),
    ],
)
def test_figures_that_disagree_refuse_the_report(run, tmp_path, name, change, check, capsys):
    _rewrite(run, name, change)
    code, s, md = _build(run, tmp_path)
    assert code == 1
    assert s["status"] == "refused"
    assert md == ""
    assert f"refused: {check}" in capsys.readouterr().err


def test_what_is_out_of_date_is_warned_of(run, tmp_path):
    _rewrite(run, "holdings", lambda d: d["data"]["rows"][0].update(price_date="2025-12-29"))
    _rewrite(run, "factors", lambda d: d["data"]["model"].update(session="2025-12-30"))
    _rewrite(run, "duration", lambda d: d["data"]["curve"].update(date="2025-12-30"))
    code, s, _ = _build(run, tmp_path)
    assert code == 0
    for name in (
        "every price is the report date's",
        "the factor model is of the report date",
        "the yield curve is of the report date",
    ):
        assert _check(s, name)["status"] == "warn"


def test_a_rate_shock_that_leaves_a_fund_unchanged_is_warned_of(run, tmp_path):
    def edit(doc):
        scenario = doc["data"]["scenarios"][2]
        scenario["shocks"]["rates"] = [{"years": "10", "change": "0.02"}]

    _rewrite(run, "stress", edit)
    _, s, _ = _build(run, tmp_path)
    assert "ULMA" in _check(s, "funds under stocks-down-20")["detail"]


def test_a_folder_collect_did_not_finish_is_refused(tmp_path, capsys):
    (tmp_path / "run").mkdir()
    assert rr.main(["build", "--in", str(tmp_path / "run"), "--json", str(tmp_path / "r.json")]) == 1
    assert "holds no manifest.json" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# collect and prepare, against stand-in executables
# --------------------------------------------------------------------------- #

TOOL = """#!{python}
import json, pathlib, sys
here = pathlib.Path({here!r})
args = sys.argv[1:]
if args == ["--version"]:
    print({name!r}, (here / "version").read_text())
    sys.exit(0)
with (here / "asked.txt").open("a") as log:
    log.write(json.dumps([{name!r}, *args]) + "\\n")
answer = None
for rule in json.loads((here / "rules.json").read_text()):
    if all(word in args for word in rule["words"]) and not any(w in args for w in rule.get("without", [])):
        answer = rule
        break
if answer is None:
    error = {{"code": "NO-RULE", "message": " ".join(args), "remedy": None}}
    print(json.dumps({{"data": None, "error": error}}))
    sys.exit(2)
text = answer.get("text") or (here / answer["file"]).read_text()
print(text)
sys.exit(answer.get("exit", 0))
"""


class Tools:
    """Stand-in pt, risky, bmk and duk that answer by rule and log what they were asked."""

    def __init__(self, here: Path, run: Path) -> None:
        self.here, self.run = here, run
        here.mkdir()
        self.version("0.51.0")
        for name in ("pt", "risky", "bmk", "duk"):
            path = here / name
            path.write_text(TOOL.format(python=sys.executable, here=str(here), name=name), encoding="utf-8")
            path.chmod(path.stat().st_mode | stat.S_IXUSR)
        self.rules: list[dict] = []

    def version(self, text: str) -> None:
        (self.here / "version").write_text(text, encoding="utf-8")

    def answer(self, *words: str, file: str | None = None, without: tuple = (), data=None, **more) -> None:
        rule = {"words": list(words), "without": list(without), **more}
        if file:
            rule["file"] = str(self.run / f"{file}.json")
        elif "text" not in rule:
            rule["text"] = json.dumps({"data": data})
        self.rules.append(rule)

    def refuse(self, *words: str, code: str = "PT-E-X", without: tuple = (), context=None) -> None:
        error = {"code": code, "message": "a reason", "remedy": "a remedy", "context": context or {}}
        self.answer(*words, without=without, text=json.dumps({"data": None, "error": error}), exit=4)

    def standard(self) -> None:
        self.answer("info", file="info")
        self.answer("holdings", file="holdings")
        self.answer("list", file="instruments", without=("security",))
        for n in range(1, 10):
            path = self.run / f"instrument__{n}.json"
            if path.exists():
                self.answer("show", _raw(self.run, f"instrument__{n}")["data"]["symbol"], file=path.stem)
        self.answer("var", "monthly", file="ips-monthly-100__var")
        if (self.run / "ips-volatility__vol.json").exists():
            self.answer("vol", without=("sample",), file="ips-volatility__vol")
        for name in rr.PINNED:
            if (self.run / f"{name}.json").exists():
                self.answer(name, file=name)

    def main(self, command: str, *args: str) -> int:
        (self.here / "rules.json").write_text(json.dumps(self.rules), encoding="utf-8")
        tools = ["--pt", str(self.here / "pt"), "--risky", str(self.here / "risky")]
        if command == "prepare":
            tools += ["--bmk", str(self.here / "bmk"), "--duk", str(self.here / "duk")]
        fixed = ["--port", "my.port", "--as-of", "2025-12-31"]
        return rr.main([command, *fixed, *tools, *args])

    def asked(self, name: str | None = None) -> list[list[str]]:
        lines = [json.loads(x) for x in (self.here / "asked.txt").read_text(encoding="utf-8").splitlines()]
        return [x for x in lines if name is None or x[0] == name]


@pytest.fixture
def tools(run, tmp_path) -> Tools:
    return Tools(tmp_path / "bin", run)


COLLECT = [
    "--history",
    "h.bmk",
    "--riskless-rate",
    "0.0365",
    "--stand-in",
    "UST-4-2033=ULMA",
    "--credit",
    "none",
    "--stock-class",
    "us_equity",
]


def _collect(tools: Tools, out: Path, *more: str) -> tuple[int, dict]:
    code = tools.main("collect", *COLLECT, "--out", str(out), *more)
    path = out / "manifest.json"
    return code, json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _one(tools: Tools, command: str) -> list[str]:
    """How the report's own run of a command was asked, and not one run for an IPS limit."""
    [argv] = [x for x in tools.asked("risky") if command in x and "--charts-dir" in x]
    return argv


def test_collect_asks_each_command_as_the_method_says(tools, tmp_path):
    tools.standard()
    code, manifest = _collect(tools, tmp_path / "out", "--ips", str(IPS), "--curve", "c.toml")
    assert code == 0
    ids = [c["id"] for c in manifest["commands"]]
    assert ids[:3] == ["info", "holdings", "instruments"]
    assert ids[-12:] == [
        "exposure",
        "vol",
        "var",
        "backtest",
        "stress",
        "drawdown",
        "tail",
        "factors",
        "factor-risk",
        "duration",
        "ips-monthly-100/var",
        "ips-volatility/vol",
    ]
    back = _one(tools, "backtest")
    assert back[back.index("--periods") + 1] == "250"
    assert "fafnir" in _one(tools, "factors") and "fafnir" not in _one(tools, "vol")
    # The bond takes a fund's returns where past prices are read, and is revalued under stress.
    assert "UST-4-2033=ULMA" in _one(tools, "vol") and "UST-4-2033=ULMA" in _one(tools, "drawdown")
    assert "UST-4-2033=ULMA" not in _one(tools, "stress")
    stress = _one(tools, "stress")
    assert [stress[i + 1] for i, w in enumerate(stress) if w == "--scenario"] == [
        *rr.SCENARIOS,
        "stocks-down-20",
    ]
    stated = Path(stress[stress.index("--scenarios") + 1]).read_text(encoding="utf-8")
    assert '"us_equity" = -0.20' in stated and 'others = "unchanged"' in stated


def test_the_owners_own_scenarios_are_all_run(tools, tmp_path):
    # risky runs a file's scenario only when it is named, so each is.
    own = tmp_path / "mine.toml"
    own.write_text('[[scenario]]\nname = "slump"\n\n[[scenario]]\nname = "rates-up"\n', encoding="utf-8")
    tools.standard()
    code, _ = _collect(tools, tmp_path / "out", "--scenarios", str(own))
    stress = _one(tools, "stress")
    picked = [stress[i + 1] for i, w in enumerate(stress) if w == "--scenario"]
    assert code == 0 and picked == [*rr.SCENARIOS, "stocks-down-20", "slump", "rates-up"]
    held = Path(stress[stress.index("--scenarios") + 1]).read_text(encoding="utf-8")
    assert all(n in held for n in ("stocks-down-20", "slump", "rates-up"))


def test_a_scenario_file_that_names_none_stops_the_run(tools, tmp_path, capsys):
    own = tmp_path / "mine.toml"
    own.write_text("# nothing yet\n", encoding="utf-8")
    tools.standard()
    assert _collect(tools, tmp_path / "out", "--scenarios", str(own))[0] == 1
    assert "names no scenario" in capsys.readouterr().err


def test_collect_only_reads_the_portfolio(tools, tmp_path):
    tools.standard()
    _collect(tools, tmp_path / "out")
    verbs = {
        tuple(w for w in x[1:] if w in ("info", "holdings", "instrument", "list", "show"))
        for x in tools.asked("pt")
    }
    assert verbs == {("info",), ("holdings",), ("instrument", "list"), ("instrument", "show")}
    assert not tools.asked("bmk")


def test_one_scenario_refused_does_not_lose_the_others(tools, tmp_path):
    tools.refuse("stress", "financial-crisis-2008", code="PT-E-RISKY-UNSHOCKED")
    tools.standard()
    code, manifest = _collect(tools, tmp_path / "out")
    assert code == 0
    assert list(manifest["scenarios_refused"]) == ["financial-crisis-2008"]
    ids = {c["id"]: c["exit_code"] for c in manifest["commands"]}
    assert ids["stress-first"] == 4 and ids["stress"] == 0
    last = tools.asked("risky")[-1]
    assert "covid-2020" in last and "financial-crisis-2008" not in last and "--charts-dir" in last


def test_a_young_portfolio_is_backtested_over_fewer_sessions_and_the_report_says_so(tools, run, tmp_path):
    tools.refuse("backtest", "250")
    tools.standard()
    _, manifest = _collect(tools, tmp_path / "out")
    assert manifest["asked_again"]["backtest"]["message"] == "a reason"
    kept = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    kept["asked_again"] = manifest["asked_again"]
    (run / "manifest.json").write_text(json.dumps(kept), encoding="utf-8")
    _, s, md = _build(run, tmp_path)
    assert "| Value-at-risk backtest | PT-E-X | a reason | Measured over 100 sessions |" in md
    assert "| Figures not measured | 1 |" in md  # the scenario, and not the backtest


def _vols(manifest: dict) -> dict[str, list[str]]:
    """Each run of risky vol, and what was said about the covariance and the months."""
    said = ("--covariance", "sample", "--ragged", "common")
    return {
        c["id"]: [w for w in c["argv"] if w in said]
        for c in manifest["commands"]
        if c["id"].split("/")[-1][:3] == "vol"
    }


def test_volatility_is_the_holdings_own_and_an_ips_limit_riskys_default(tools, tmp_path):
    # The default estimate is shrunk, and shows a bond fund near twice its own volatility.
    tools.standard()
    _, manifest = _collect(tools, tmp_path / "out", "--ips", str(IPS))
    assert _vols(manifest) == {"vol": ["--covariance", "sample"], "ips-volatility/vol": []}
    _, manifest = _collect(tools, tmp_path / "no-ips")
    assert _vols(manifest) == {"vol": ["--covariance", "sample"]}


def test_histories_of_different_lengths_are_cut_to_the_months_all_have(tools, tmp_path):
    tools.refuse("vol", without=("common",), context={"short": ["PIKE"], "window": 60})
    tools.standard()
    _, manifest = _collect(tools, tmp_path / "out", "--ips", str(IPS))
    assert manifest["asked_again"]["vol"]["how"] == "over the months every holding shares"
    vols = _vols(manifest)
    assert vols["vol"] == ["--covariance", "sample", "--ragged", "common"]
    assert vols["ips-volatility/vol"] == ["--ragged", "common"]
    names = {c["file"] for c in manifest["commands"]}
    assert {"ips-volatility__vol.json", "ips-volatility__vol-first.json", "vol-first.json"} <= names
    assert all((tmp_path / "out" / n).exists() for n in names)


def test_more_holdings_than_months_take_riskys_default_estimate(tools, run, tmp_path):
    tools.refuse("vol", "sample", context={"assets": 70, "observations": 60})
    tools.standard()
    _, manifest = _collect(tools, tmp_path / "out")
    assert _vols(manifest) == {"vol-first": ["--covariance", "sample"], "vol": []}
    kept = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    kept["asked_again"] = manifest["asked_again"]
    for c in kept["commands"]:
        if c["id"] == "vol":
            c["argv"] = [w for w in c["argv"] if w not in ("--covariance", "sample")]
    (run / "manifest.json").write_text(json.dumps(kept), encoding="utf-8")
    _, _, md = _build(run, tmp_path)
    assert "| Volatility | PT-E-X | a reason | Measured on risky's default estimate |" in md
    assert "own volatility is overstated in T-6" in md


def test_short_histories_of_many_holdings_need_both(tools, tmp_path):
    tools.refuse("vol", without=("common",), context={"short": ["PIKE"], "window": 60})
    tools.refuse("vol", "sample", "common", context={"assets": 40, "observations": 30})
    tools.standard()
    _, manifest = _collect(tools, tmp_path / "out")
    assert _vols(manifest) == {"vol-first": ["--covariance", "sample"], "vol": ["--ragged", "common"]}
    assert manifest["asked_again"]["vol"]["how"].endswith("on risky's default estimate")
    assert not manifest["refused_again"]


def test_an_option_is_not_asked_again(tools, tmp_path):
    tools.refuse("backtest", code="PT-E-RISKY-UNSUPPORTED-INSTRUMENT")
    tools.standard()
    _, manifest = _collect(tools, tmp_path / "out")
    assert [c["id"] for c in manifest["commands"] if "backtest" in c["id"]] == ["backtest"]


def test_exposure_reads_options_at_riskys_own_deltas(options, tmp_path):
    tools = Tools(tmp_path / "bin", options)
    tools.standard()
    _collect(tools, tmp_path / "out", "--dividend-yield", "NORA=0")
    exposure = _one(tools, "exposure")
    delta = _raw(options, "greeks")["data"]["underliers"][0]["holdings"][1]["option"]["per_share"]["delta"]
    assert exposure[exposure.index("--delta") + 1] == f"{CALL}={delta}"


def test_quick_runs_the_short_reports_commands(tools, run, tmp_path):
    tools.standard()
    _, manifest = _collect(tools, tmp_path / "out", "--quick")
    ids = {c["id"] for c in manifest["commands"] if "/" not in c["id"]}
    assert ids == {"info", "holdings", "instruments", *rr.QUICK}
    kept = json.loads((run / "manifest.json").read_text(encoding="utf-8")) | {"quick": True}
    (run / "manifest.json").write_text(json.dumps(kept), encoding="utf-8")
    _, _, md = _build(run, tmp_path)
    assert [int(n) for n in re.findall(r"^## (\d+)\. ", md, re.M)] == [1, 3, 4, 6, 10, 11, 12, 13]


@pytest.mark.parametrize("text", ["5", "4.32", "abc"])
def test_a_rate_that_reads_as_a_percentage_is_refused(tools, tmp_path, text):
    with pytest.raises(SystemExit):
        tools.main("collect", "--history", "h.bmk", "--out", str(tmp_path / "out"), "--riskless-rate", text)


def test_collect_stops_on_an_older_portable_a_used_folder_and_an_unpriced_holding(tools, tmp_path, capsys):
    tools.version("0.50.0")
    tools.standard()
    assert _collect(tools, tmp_path / "a")[0] == 1
    assert "older than portable 0.51.0" in capsys.readouterr().err
    tools.version("0.51.0")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "x").write_text("mine", encoding="utf-8")
    assert _collect(tools, tmp_path / "b")[0] == 1
    assert "is not empty" in capsys.readouterr().err
    unpriced = {**_raw(tools.run, "holdings")["data"], "unvalued": [{"symbol": "PIKE"}]}
    tools.rules = []
    tools.answer("holdings", data=unpriced)
    tools.standard()
    assert _collect(tools, tmp_path / "c")[0] == 1
    assert "PIKE" in capsys.readouterr().err


CURVE = [
    {"tenor": "month1", "par_rate": 4.1},
    {"tenor": "month3", "par_rate": 3.65},
    {"tenor": "year10", "par_rate": 4.12},
]


def _history(tools: Tools, name: str, members: tuple[str, ...]) -> None:
    tools.answer("init", data={})
    shown = {"index_name": name, "base_date": "2007-09-28", "members": [{"symbol": m} for m in members]}
    tools.answer("--bmk", "show", data=shown)
    tools.answer("security", "list", data={"rows": [{"symbol": m} for m in members]})
    for verb in (("security", "add"), ("methodology",), ("reconstitute",), ("refresh",)):
        tools.answer(*verb, data={})


def test_prepare_makes_a_history_of_what_needs_one_and_lists_what_to_state(tools, tmp_path, capsys):
    tools.refuse("security", "add", "PIKE")
    _history(tools, rr.HISTORY_NAME, ())
    tools.answer("yc", text=json.dumps(CURVE))
    tools.standard()
    out = tmp_path / "in"
    code = tools.main(
        "prepare", "--history", str(tmp_path / "h.bmk"), "--out", str(out), "--stand-in", "UST-4-2033=ULMA"
    )
    assert code == 0
    inputs = json.loads((out / "inputs.json").read_text(encoding="utf-8"))
    # A bond's own prices are never asked for, and what fafnir does not know is said.
    assert inputs["history"]["needed"] == ["NORA", "PIKE", "PINE", "QUAY", "RUSK", "TERN", "ULMA"]
    assert inputs["history"]["unknown"] == {"PIKE": "a reason"}
    [members] = [x for x in tools.asked("bmk") if "reconstitute" in x]
    assert "PIKE" not in members and "--corrects" not in members
    curve = (out / "curve.toml").read_text(encoding="utf-8")
    assert '"0.25" = 0.0365' in curve and "date = 2025-12-31" in curve and "month1" not in curve
    said = capsys.readouterr().out
    assert "--stand-in PIKE=OTHER" in said and "3-month Treasury yield of 2025-12-31 is 0.0365" in said
    assert "--credit" in said and "--stand-in UST-4-2033" not in said


def test_prepare_adds_to_its_own_history_and_never_to_another(tools, tmp_path, capsys):
    path = tmp_path / "h.bmk"
    path.write_text("an index", encoding="utf-8")
    _history(tools, rr.HISTORY_NAME, ("NORA", "ULMA"))
    tools.answer("yc", text="[]")
    tools.standard()
    assert tools.main("prepare", "--history", str(path), "--out", str(tmp_path / "in")) == 0
    [members] = [x for x in tools.asked("bmk") if "reconstitute" in x]
    assert "--corrects" in members and {"NORA", "ULMA", "TERN"} <= set(members)
    tools.rules = []
    _history(tools, "My benchmark", ("NORA",))
    tools.standard()
    before = len(tools.asked("bmk"))
    assert tools.main("prepare", "--history", str(path), "--out", str(tmp_path / "in")) == 1
    assert "'My benchmark', an index of yours" in capsys.readouterr().err
    assert len(tools.asked("bmk")) == before + 1  # it was read, and nothing was written


# --------------------------------------------------------------------------- #
# render, and the shared kit
# --------------------------------------------------------------------------- #


def test_the_page_holds_every_chart_unchanged(run, tmp_path):
    _build(run, tmp_path)
    source, page = tmp_path / "report.md", tmp_path / "report.html"
    argv = ["render", "--in", str(source), "--html", str(page)]
    assert rr.main(argv) == 2  # the commentary is not written
    text = source.read_text(encoding="utf-8").replace(
        rr.COMMENTARY_MARKER, "- Most of the risk is in stocks (T-7)."
    )
    source.write_text(text, encoding="utf-8")
    assert rr.main(argv) == 0
    html = page.read_text(encoding="utf-8")
    found = [base64.b64decode(x) for x in re.findall(r"data:image/svg\+xml;base64,([^\"]+)", html)]
    assert len(found) == 15
    assert found[0] == (run / "charts/exposure/asset-class.svg").read_bytes()


def test_the_kit_is_portfolio_analytics_own(run, tmp_path):
    assert (SKILL / "scripts/report_kit.py").read_bytes() == (
        ANALYTICS / "scripts/report_kit.py"
    ).read_bytes()
    shared = (ANALYTICS / "assets/report.css").read_text(encoding="utf-8")
    own = (SKILL / "assets/report.css").read_text(encoding="utf-8")
    assert own.startswith(shared)
    # What is added names charts by their titles, so each title must be one risky writes.
    _, s, _ = _build(run, tmp_path)
    titles = {c["title"] for charts in s["charts"].values() for c in charts.values()}
    assert set(re.findall(r'\[alt="([^"]+)"\]', own.removeprefix(shared))) <= titles
