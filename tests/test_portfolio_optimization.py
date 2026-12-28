"""Tests for skills/portfolio-management/portfolio-optimization/scripts/optimization_run.py.

`build` is checked on real po output (tests/fixtures/portfolio_management/demo-2025-12-31.tar.gz):
every figure it reports must be po's, and an answer worse than not trading must be withheld. The
plan's refusals are checked one by one. `collect` is checked against stand-in `po` and `pt`
executables that answer from the same fixture, so CI needs no portable install.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import sys
import tarfile
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = (
    REPO / "skills" / "portfolio-management" / "portfolio-optimization" / "scripts" / "optimization_run.py"
)
FIX = REPO / "tests" / "fixtures" / "portfolio_management"

_spec = importlib.util.spec_from_file_location("optimization_run", SCRIPT)
po = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(po)

PROHIBITED = (
    "GIPS-compliant",
    "in compliance with the GIPS standards",
    "calculated in accordance with the GIPS standards",
    "GIPS-consistent",
    "consistent with the GIPS standards",
    "GIPS-verified",
)


@pytest.fixture
def run(tmp_path: Path) -> Path:
    """A collect run on a two-account demo book, as of 2025-12-31, with portable 0.30.1."""
    folder = tmp_path / "run"
    with tarfile.open(FIX / "demo-2025-12-31.tar.gz") as tar:
        tar.extractall(folder, filter="data")
    return folder


def _raw(run: Path, name: str) -> dict:
    return json.loads((run / name).read_text(encoding="utf-8"))


def _rewrite(run: Path, name: str, change) -> None:
    doc = _raw(run, name)
    change(doc)
    (run / name).write_text(json.dumps(doc), encoding="utf-8")


def _build(run: Path, tmp_path: Path) -> tuple[int, dict, str]:
    out_json, out_md = tmp_path / "report.json", tmp_path / "report.md"
    code = po.main(["build", "--in", str(run), "--json", str(out_json), "--markdown", str(out_md)])
    return code, json.loads(out_json.read_text(encoding="utf-8")), out_md.read_text(encoding="utf-8")


def _view(summary: dict, rid: str) -> dict:
    return next(v for v in summary["runs"] if v["id"] == rid)


def _section(md: str, rid: str) -> str:
    """The Markdown of one run's section, up to the next section."""
    start = md.index(f"Run `{rid}`")
    end = md.find("\n## ", start)
    return md[start : end if end != -1 else len(md)]


# --------------------------------------------------------------------------- #
# Formatting: po's own rules
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "value, text",
    [
        ("0.0185", "1.85%"),
        ("-0.1285", "-12.85%"),
        ("0.0065699", "65.7 bps"),
        ("0.000125", "1.2 bps"),  # half-even
        ("0", "0.00%"),
        (None, "—"),
    ],
)
def test_rates_render_as_po_renders_them(value, text):
    assert po.fmt_rate(value) == text


def test_weights_always_render_as_percentages_so_a_column_lines_up():
    assert po.fmt_weight("0.0042") == "0.42%"
    assert po.fmt_weight("0.35") == "35.00%"
    assert po.fmt_money("-86.555") == "-86.56"
    assert po.fmt_money("140159") == "140,159.00"


# --------------------------------------------------------------------------- #
# The plan: every refusal names what to change
# --------------------------------------------------------------------------- #


def _plan(**runs_change) -> dict:
    return {
        "plan": po.PLAN_SCHEMA,
        "as_of": "2025-12-31",
        "book": {"port": "demo.port"},
        "ips": {"source": "the owner", "risk_tolerance": "average", "taxes": "taxable"},
        "limits": {"max_weight": "0.40"},
        "runs": [
            {
                "id": "target",
                "command": "optimize",
                "purpose": "the target",
                "rationale": "the owner's risk aversion",
                "ips_refs": ["risk_tolerance", "max_weight"],
                "args": {"objective": "mean_variance", "expected": "historical", "risk-aversion": "4"},
                "write_target": {"into": "model.bmk", "reason": "strategic target"},
            },
            {
                "id": "trades",
                "command": "propose",
                "purpose": "the trades",
                "rationale": "tax-aware, the account is taxable",
                "ips_refs": ["taxes"],
                "args": {"target": "@target", "tax-aware": True, "tax-per-dollar-moved": "0.05"},
            },
        ],
        **runs_change,
    }


def _read(tmp_path: Path, plan: dict) -> dict:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    return po.read_plan(path)


def test_a_sound_plan_is_accepted(tmp_path):
    assert [r["id"] for r in _read(tmp_path, _plan())["runs"]] == ["target", "trades"]


def test_the_fixtures_plan_and_the_template_are_accepted(run, tmp_path):
    assert po.read_plan(run / "plan.json")["as_of"] == "2025-12-31"
    template = (
        REPO / "skills" / "portfolio-management" / "portfolio-optimization" / "assets" / "plan-template.json"
    )
    assert po.read_plan(template)["plan"] == po.PLAN_SCHEMA


def _refused(tmp_path: Path, plan: dict, words: str) -> None:
    with pytest.raises(po.PlanError) as exc:
        _read(tmp_path, plan)
    assert words in str(exc.value)


@pytest.mark.parametrize("flag", ["write-to", "yes", "dry-run", "precision"])
def test_a_plan_may_not_write_or_confirm_for_itself(tmp_path, flag):
    plan = _plan()
    plan["runs"][0]["args"][flag] = "x.bmk"
    _refused(tmp_path, plan, f"--{flag} is the script's, never a plan's")


def test_a_flag_po_does_not_take_is_refused(tmp_path):
    plan = _plan()
    plan["runs"][0]["args"]["tax-aware"] = True
    _refused(tmp_path, plan, "po optimize takes no --tax-aware")


def test_a_float_is_refused_so_a_rate_stays_exact(tmp_path):
    plan = _plan()
    plan["runs"][0]["args"]["risk-aversion"] = 4.5
    _refused(tmp_path, plan, "--risk-aversion is a float")
    plan = _plan(limits={"max_weight": 0.4})
    _refused(tmp_path, plan, "limits are strings")


def test_every_run_says_why_and_which_ips_element_chose_it(tmp_path):
    plan = _plan()
    plan["runs"][0]["rationale"] = " "
    _refused(tmp_path, plan, "rationale is required")
    plan = _plan()
    plan["runs"][0]["ips_refs"] = ["liquidity"]
    _refused(tmp_path, plan, "names 'liquidity', which the plan's ips and limits do not state")


def test_a_target_must_be_written_by_an_earlier_run(tmp_path):
    plan = _plan()
    plan["runs"][1]["args"]["target"] = "@robust"
    _refused(tmp_path, plan, "--target @robust names no earlier run with a write_target")
    plan = _plan()
    del plan["runs"][0]["write_target"]
    _refused(tmp_path, plan, "names no earlier run with a write_target")


def test_a_tax_aware_run_states_the_owners_trade_off(tmp_path):
    plan = _plan()
    del plan["runs"][1]["args"]["tax-per-dollar-moved"]
    _refused(tmp_path, plan, "--tax-per-dollar-moved has no default")


def test_nothing_po_leaves_without_a_default_is_defaulted(tmp_path):
    plan = _plan()
    del plan["runs"][0]["args"]["objective"]
    _refused(tmp_path, plan, "--objective has no default in po")
    plan = _plan(as_of="")
    _refused(tmp_path, plan, '"as_of" must be a date')


def test_trades_need_a_port(tmp_path):
    plan = _plan(book={"bmk": "model.bmk"})
    _refused(tmp_path, plan, "po propose trades a .port's accounts")


def test_check_prints_each_command_and_names_missing_files(tmp_path, capsys):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(_plan()), encoding="utf-8")
    assert po.main(["check", "--plan", str(path)]) == 3
    out, err = capsys.readouterr()
    assert "optimize --objective mean_variance --expected historical --risk-aversion 4" in out
    assert "--target '<run>/targets/target.bmk' --tax-aware --tax-per-dollar-moved 0.05" in out
    assert "missing file:" in err and "demo.port" in err and "model.bmk" in err


# --------------------------------------------------------------------------- #
# build on real po output
# --------------------------------------------------------------------------- #


def test_the_only_failure_is_the_solvers_answer_worse_than_not_trading(run, tmp_path):
    code, s, _ = _build(run, tmp_path)
    assert code == 1
    fails = [(c["check"], c["run"]) for c in s["checks"] if c["status"] == "fail"]
    assert fails == [("no worse than not trading", "trades")]
    assert s["schema"] == po.REPORT_SCHEMA


def test_d3_prices_both_sides_with_pos_own_objective(run, tmp_path):
    _, s, _ = _build(run, tmp_path)
    nt = _view(s, "trades")["result"]["no_trade"]
    # 0.05 x 244,896.26 - 86.56 = 12,158.2530 against 0.05 x 129,429.39 = 6,471.4695.
    assert nt == {
        "status": "fail",
        "tax_per_dollar_moved": "0.05",
        "distance_before": "129429.39",
        "distance_after": "244896.26",
        "tax": "-86.56",
        "traded": "140159.00",
        "objective_trading": "12158.2530",
        "objective_not_trading": "6471.4695",
        "excess": "5686.7835",
        "detail": "costs 5,686.78 more, in po's own objective, than not trading: not an optimum",
    }
    rebalance = _view(s, "rebalance")["result"]["no_trade"]
    assert rebalance["status"] == "pass" and rebalance["excess"] == "-11459.260"


def test_a_withheld_proposal_shows_no_trade_only_the_comparison(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    assert _view(s, "trades")["result"]["withheld"] is True
    section = _section(md, "trades")
    assert "**Withheld.**" in section
    assert "**T-16 Against not trading (D3): `trades`**" in section
    for table_id in ("T-12", "T-13", "T-14", "T-15"):
        assert f"**{table_id} " not in section
    # The answer stays in the JSON summary, for the report to portable.
    assert _view(s, "trades")["result"]["trades"]


def test_a_sound_proposal_shows_its_trades_accounts_classes_and_tax(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    r = _view(s, "rebalance")["result"]
    assert r["withheld"] is False
    section = _section(md, "rebalance")
    for table_id in ("T-12", "T-13", "T-14", "T-15", "T-16"):
        assert f"**{table_id} " in section
    raw = _raw(run, "runs/rebalance.json")["data"]
    assert r["trades"] == raw["rows"]
    for t in raw["rows"]:
        assert f"| {t['account']} | {t['side']} | {t['symbol']} | {t['quantity']} |" in section
    assert f"Estimated tax in all (D4): {po.fmt_money(r['tax'])}." in section


def test_optimize_figures_are_pos_strings(run, tmp_path):
    _, s, _ = _build(run, tmp_path)
    raw = _raw(run, "runs/target.json")["data"]
    r = _view(s, "target")["result"]
    assert r["rows"] == raw["rows"]
    assert r["target"] == raw["target"] and r["current"] == raw["current"]
    assert r["diagnostics"]["status"] == raw["diagnostics"]["status"] == "optimal"


def test_each_ips_limit_is_set_against_the_runs_own_figure_d2(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    raw = _raw(run, "runs/target.json")["data"]
    limits = {x["limit"]: x for x in _view(s, "target")["result"]["limits"]}
    assert limits["max_volatility"]["value"] == raw["target"]["volatility"]
    assert limits["max_turnover"]["value"] == raw["turnover"]["one_way"]
    # 0.30000000004 against 0.30: within the solver's tolerance, not a breach.
    assert limits["max_turnover"]["status"] == "pass"
    assert limits["max_tax"]["status"] == "not measured"
    assert "**T-10 Against the IPS limits (D2): `target`**" in md


def test_d2_allows_the_solvers_tolerance_and_nothing_on_tax():
    plan = {"limits": {"max_weight": "0.40", "min_cash": "0.02", "max_tax": "1000"}}
    out = po._limits_view(plan, {"max_weight": "0.40000001", "min_cash": "0.01999999", "max_tax": "1000.01"})
    assert [x["status"] for x in out] == ["pass", "pass", "fail"]
    out = po._limits_view(plan, {"max_weight": "0.4000002", "min_cash": None, "max_tax": "1000"})
    assert [x["status"] for x in out] == ["fail", "not measured", "pass"]


def test_targets_are_labelled_theoretical_and_written_only_into_a_copy(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    assert any(c["check"] == "write-back" and c["status"] == "pass" for c in s["checks"])
    assert "Written into a copy, `target.bmk`" in md and "The owner's own file is unchanged." in md
    manifest = _raw(run, "manifest.json")
    assert manifest["targets"] == {"target": "targets/target.bmk"}
    write = next(c for c in manifest["commands"] if c["id"] == "target")["argv"]
    assert write[write.index("--write-to") + 1].endswith("target.bmk")
    owner = next(i for i in manifest["inputs"] if i["key"] == "target:write_target")
    assert owner["sha256_before"] == owner["sha256_after"]


def test_short_histories_and_the_solvers_mark_are_warned(run, tmp_path):
    _, s, _ = _build(run, tmp_path)
    warns = {(c["check"], c["run"]) for c in s["checks"] if c["status"] == "warn"}
    assert ("estimation window", "target") in warns
    assert ("solver status", "trades") in warns


def test_the_report_carries_the_disclaimers_and_no_compliance_claim(run, tmp_path):
    _, s, md = _build(run, tmp_path)
    disclaimer = _raw(run, "runs/rebalance.json")["disclaimer"]
    assert f"- {disclaimer}" in md
    assert "Wash sales not detected: " in md
    assert "not investment, tax or legal advice" in md
    assert "ADR 0061 §7" in md
    for phrase in PROHIBITED:
        assert phrase.lower() not in md.lower()


def test_tables_keep_their_ids_whatever_runs_the_plan_has(run, tmp_path):
    _, _, md = _build(run, tmp_path)
    for table_id in ("T-1", "T-2", "T-3", "T-4", "T-5", "T-11", "T-17", "T-18", "T-19", "T-20"):
        assert f"**{table_id} " in md
    assert po.COMMENTARY_MARKER in md


# --------------------------------------------------------------------------- #
# D3 on its own
# --------------------------------------------------------------------------- #


def _rebalance(**parameters) -> dict:
    return {
        "parameters": {"tax_per_dollar_moved": "0.5", "cost_bps": "0", **parameters},
        "portfolio": {"distance_before": "1000", "distance_after": "0"},
        "accounts": [{"replayed_tax": "400"}],
        "rows": [{"gross_amount": "1000"}],
    }


def test_d3_passes_when_the_tax_buys_more_distance_than_it_costs():
    nt = po.no_trade_check("rebalance", _rebalance())
    assert nt["status"] == "pass" and nt["excess"] == "-100.0"


def test_d3_counts_the_cost_of_every_dollar_traded():
    # 400 tax + 20 bps of 1,000 = 2 on the trading side; 0.5 x 1,000 = 500 not trading: still a pass.
    nt = po.no_trade_check("rebalance", _rebalance(cost_bps="20"))
    assert Decimal(nt["objective_trading"]) == Decimal("402")
    x = _rebalance()
    x["accounts"] = [{"replayed_tax": "501.01"}]
    assert po.no_trade_check("rebalance", x)["status"] == "fail"


def test_d3_tolerates_a_dollar_of_rounding_and_no_more():
    x = _rebalance()
    x["accounts"] = [{"replayed_tax": "501.00"}]
    assert po.no_trade_check("rebalance", x)["status"] == "pass"


def test_d3_does_not_apply_where_not_trading_is_not_open_to_the_solve():
    assert (
        po.no_trade_check("rebalance", _rebalance(raises=[{"account": "IRA"}]))["status"] == "not applicable"
    )
    assert po.no_trade_check("rebalance", _rebalance(location_years="3"))["status"] == "not evaluated"
    x = _rebalance()
    x["limits"] = {"max_holdings": 3, "holdings": [{"account": "IRA", "before": 4, "after": 3}]}
    assert po.no_trade_check("rebalance", x)["status"] == "not applicable"
    x["limits"]["holdings"][0]["before"] = 3
    assert po.no_trade_check("rebalance", x)["status"] == "pass"


def test_d3_sums_proposes_distances_over_accounts_and_skips_pro_rata():
    x = {
        "parameters": {"tax_aware": {"tax_per_dollar_moved": "0.1", "cost_bps": "0"}},
        "accounts": [
            {"distance_before": "500", "distance_after": "100", "replayed_tax": "10"},
            {"distance_before": "500", "distance_after": "100", "replayed_tax": None},
        ],
        "rows": [],
    }
    nt = po.no_trade_check("propose", x)
    assert nt["distance_before"] == "1000" and nt["objective_trading"] == "30.0"
    assert nt["status"] == "pass"
    assert po.no_trade_check("propose", {"parameters": {}})["status"] == "not applicable"


# --------------------------------------------------------------------------- #
# Contracts and refusals
# --------------------------------------------------------------------------- #


def test_a_new_major_schema_is_refused(run, tmp_path):
    _rewrite(run, "runs/target.json", lambda d: d.update({"$schema": "po-optimize-2.0.json"}))
    code, s, md = _build(run, tmp_path)
    assert code == 1
    assert any(
        c["check"] == "schema" and c["status"] == "fail" and "po-optimize-2.0.json" in c["detail"]
        for c in s["checks"]
    )
    assert _view(s, "target")["result"] is None
    assert "Not read: its schema is not one this skill reads" in _section(md, "target")


def test_an_older_minor_schema_is_refused_and_a_newer_one_warned(run, tmp_path):
    _rewrite(run, "runs/frontier.json", lambda d: d.update({"$schema": "po-frontier-1.2.json"}))
    _rewrite(run, "runs/robust.json", lambda d: d.update({"$schema": "po-optimize-1.6.json"}))
    _, s, _ = _build(run, tmp_path)
    status = {(c["run"], c["status"]) for c in s["checks"] if c["check"] == "schema"}
    assert ("frontier", "fail") in status and ("robust", "warn") in status


def test_a_target_without_its_theoretical_label_fails(run, tmp_path):
    _rewrite(run, "runs/target.json", lambda d: d["data"]["theoretical"].update({"is_supplemental": False}))
    _, s, _ = _build(run, tmp_path)
    assert any(c["check"] == "theoretical label" and c["status"] == "fail" for c in s["checks"])


def test_a_proposal_without_its_tax_disclaimer_fails(run, tmp_path):
    _rewrite(run, "runs/rebalance.json", lambda d: d.update({"disclaimer": None}))
    _, s, _ = _build(run, tmp_path)
    assert ("tax disclaimer", "rebalance") in {
        (c["check"], c["run"]) for c in s["checks"] if c["status"] == "fail"
    }


def test_a_solve_that_is_not_optimal_fails(run, tmp_path):
    _rewrite(
        run, "runs/target.json", lambda d: d["data"]["diagnostics"].update({"status": "optimal_inaccurate"})
    )
    _, s, _ = _build(run, tmp_path)
    assert any(c["check"] == "solver status" and c["status"] == "fail" for c in s["checks"])


def test_a_refusal_is_reported_with_pos_reason_never_as_figures(run, tmp_path):
    error = {
        "$schema": "po-optimize-1.5.json",
        "schema_version": "1.0",
        "as_of": "2025-12-31",
        "data": None,
        "error": {
            "code": "PT-E-OPTIMIZE-INFEASIBLE",
            "message": "the constraints admit no portfolio",
            "remedy": "loosen a bound",
            "exit_code": 4,
            "context": {},
        },
    }
    (run / "runs" / "robust.json").write_text(json.dumps(error), encoding="utf-8")
    _, s, md = _build(run, tmp_path)
    refused = next(r for r in s["refusals"] if r["run"] == "robust")
    assert refused["code"] == "PT-E-OPTIMIZE-INFEASIBLE" and refused["remedy"] == "loosen a bound"
    assert refused["exit_code"] == 4
    section = _section(md, "robust")
    assert "Refused by po (PT-E-OPTIMIZE-INFEASIBLE, exit 4)" in section and "**T-5 " not in section


def test_inputs_changed_while_collecting_fail_the_build(run, tmp_path):
    def change(m: dict) -> None:
        m["inputs"][0]["sha256_after"] = "0" * 64

    _rewrite(run, "manifest.json", change)
    _, s, _ = _build(run, tmp_path)
    assert any(c["check"] == "inputs unchanged" and c["status"] == "fail" for c in s["checks"])


def test_an_answer_as_of_another_date_fails(run, tmp_path):
    _rewrite(run, "runs/frontier.json", lambda d: d.update({"as_of": "2025-11-30"}))
    _, s, _ = _build(run, tmp_path)
    assert any(c["check"] == "as-of" and c["run"] == "frontier" for c in s["checks"])


# --------------------------------------------------------------------------- #
# collect, against stand-in executables
# --------------------------------------------------------------------------- #

FAKE = """#!{python}
import json, sys
from decimal import Decimal
from pathlib import Path
FIX = Path({fix!r})
argv = sys.argv[1:]
if argv == ["--version"]:
    print("{version}"); sys.exit(0)
rest = argv[argv.index("--format") + 2:]
pt = {{"info": "info.json", "account": "accounts.json", "holdings": "holdings.json"}}
pt["allocation"] = "drift.json"
if rest[0] in pt:
    print((FIX / pt[rest[0]]).read_text()); sys.exit(0)
if rest[0] == "optimize":
    rid = {{"mean_variance": "target", "robust_mean_variance": "robust"}}[rest[rest.index("--objective") + 1]]
else:
    rid = {{"frontier": "frontier", "propose": "trades", "rebalance": "rebalance"}}[rest[0]]
if "--write-to" in rest:
    # po writes the target into the file it is given; the stand-in only marks it.
    with open(rest[rest.index("--write-to") + 1], "ab") as f:
        f.write(b"written")
print((FIX / "runs" / f"{{rid}}.json").read_text())
"""


def _fake_tools(tmp_path: Path, run: Path, version: str = "0.30.1") -> tuple[str, str]:
    paths = []
    for name in ("po", "pt"):
        path = tmp_path / f"fake-{name}"
        path.write_text(FAKE.format(python=sys.executable, fix=str(run), version=version), encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        paths.append(str(path))
    return paths[0], paths[1]


def _plan_folder(run: Path, tmp_path: Path) -> Path:
    """The fixture's plan beside stand-ins for the files it names."""
    folder = tmp_path / "owner"
    folder.mkdir()
    shutil.copyfile(run / "plan.json", folder / "plan.json")
    shutil.copyfile(run / "inputs" / "target__constraints.toml", folder / "constraints.toml")
    for name in ("demo.port", "history.bmk", "model.bmk"):
        (folder / name).write_bytes(f"stand-in {name}".encode())
    return folder


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_runs_the_plan_and_writes_only_into_a_copy(run, tmp_path):
    fake_po, fake_pt = _fake_tools(tmp_path, run)
    folder = _plan_folder(run, tmp_path)
    out = tmp_path / "collected"
    args = [
        "collect",
        "--plan",
        str(folder / "plan.json"),
        "--out",
        str(out),
        "--po",
        fake_po,
        "--pt",
        fake_pt,
    ]
    assert po.main(args) == 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert [c["id"] for c in manifest["commands"]] == [
        "info", "accounts", "holdings", "drift", "frontier", "target", "robust", "trades", "rebalance"
    ]  # fmt: skip
    assert manifest["versions"] == {"po": "0.30.1", "pt": "0.30.1"}
    assert set(manifest["environment"]) >= {"cpu", "avx512", "openblas_coretype"}
    target = next(c for c in manifest["commands"] if c["id"] == "target")["argv"]
    assert target[target.index("--write-to") + 1] == str(out / "targets" / "target.bmk")
    trades = next(c for c in manifest["commands"] if c["id"] == "trades")["argv"]
    assert trades[trades.index("--target") + 1] == str(out / "targets" / "target.bmk")
    # The owner's model is untouched; the copy took the write.
    assert (folder / "model.bmk").read_bytes() == b"stand-in model.bmk"
    assert (out / "targets" / "target.bmk").read_bytes().endswith(b"written")
    assert (out / "inputs" / "target__constraints.toml").exists() and (out / "plan.json").exists()
    code = po.main(
        ["build", "--in", str(out), "--json", str(tmp_path / "r.json"), "--markdown", str(tmp_path / "r.md")]
    )
    assert code == 1  # the fixture's withheld proposal, as before


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_refuses_portable_older_than_0_28(run, tmp_path):
    fake_po, fake_pt = _fake_tools(tmp_path, run, version="0.27.4")
    folder = _plan_folder(run, tmp_path)
    args = ["collect", "--plan", str(folder / "plan.json"), "--out", str(tmp_path / "o"), "--po", fake_po]
    assert po.main([*args, "--pt", fake_pt]) == 2


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_runs_nothing_when_an_input_is_missing(run, tmp_path):
    fake_po, fake_pt = _fake_tools(tmp_path, run)
    folder = _plan_folder(run, tmp_path)
    (folder / "history.bmk").unlink()
    out = tmp_path / "o"
    args = [
        "collect",
        "--plan",
        str(folder / "plan.json"),
        "--out",
        str(out),
        "--po",
        fake_po,
        "--pt",
        fake_pt,
    ]
    assert po.main(args) == 3
    assert not (out / "manifest.json").exists()


# --------------------------------------------------------------------------- #
# ips_file: the plan reads the IPS investment-policy wrote (0.2.0)
# --------------------------------------------------------------------------- #

IPS_TOOL = REPO / "skills" / "portfolio-management" / "investment-policy" / "scripts" / "ips_tool.py"
IPS_SAMPLE = FIX / "ips" / "ips-sample.toml"


def _derived_sample(tmp_path: Path) -> Path:
    """The optimization-ips.json investment-policy derives from its sample IPS."""
    import subprocess

    out = tmp_path / "derived"
    subprocess.run(
        [
            sys.executable,
            str(IPS_TOOL),
            "derive",
            str(IPS_SAMPLE),
            "--out",
            str(out),
            "--through",
            "2025-12-31",
        ],
        check=True,
        capture_output=True,
    )
    return out / "optimization-ips.json"


def _ips_plan(ips_file: Path, **change) -> dict:
    plan = _plan(**change)
    del plan["ips"]
    plan["limits"] = {"max_tax": "2500"}
    plan["ips_file"] = str(ips_file)
    # The sample's vehicles are exempt from its single-security cap, so it states no max_weight.
    plan["runs"][0]["ips_refs"] = ["risk_tolerance", "max_volatility"]
    plan["runs"][1]["args"] = {"target": "@target", "tax-aware": True}
    return plan


def test_the_sample_ips_fills_the_plans_elements_limits_and_parameters(tmp_path):
    ips_file = _derived_sample(tmp_path)
    plan = _read(tmp_path, _ips_plan(ips_file))
    assert plan["ips"]["source"].startswith("IPS 1.0.0 (draft), effective 2026-01-01: ips-sample.toml")
    assert "Required 6.12% a year" in plan["ips"]["return_objective"]
    assert set(plan["ips"]) == {"source", *po.IPS_KEYS}
    assert plan["limits"] == {
        "max_volatility": "0.12", "max_cvar": "0.06", "max_turnover": "0.15",
        "min_cash": "0.00", "max_cash": "0.10", "max_tax": "2500",
    }  # fmt: skip
    record = plan["ips_record"]
    assert record["limit_sources"]["max_volatility"] == "IPS risk.limits[0]"
    assert record["limit_sources"]["max_tax"] == "plan"
    assert record["required_return"]["value"] == "0.0612"
    # The owner's trade-off, holding period and holds go into the tax-aware run.
    trades = plan["runs"][1]["args"]
    assert trades["tax-per-dollar-moved"] == "0.03" and trades["long-term-window"] == "30"
    assert trades["hold"] == ["LGCY"]
    assert {(f["run"], f["flag"]) for f in record["filled"]} == {
        ("trades", "tax-per-dollar-moved"), ("trades", "long-term-window"), ("trades", "hold"),
    }  # fmt: skip


def test_a_plan_may_tighten_an_ips_limit_but_never_loosen_it(tmp_path):
    ips_file = _derived_sample(tmp_path)
    tight = _ips_plan(ips_file)
    tight["limits"].update({"max_volatility": "0.10", "min_cash": "0.02"})
    plan = _read(tmp_path, tight)
    assert plan["limits"]["max_volatility"] == "0.10"
    assert plan["ips_record"]["limit_sources"]["max_volatility"].startswith(
        "plan, tighter than the IPS's 0.12"
    )
    loose = _ips_plan(ips_file)
    loose["limits"]["max_turnover"] = "0.25"
    _refused(tmp_path, loose, "max_turnover 0.25 is looser than the IPS's 0.15")
    floor = _ips_plan(ips_file)
    floor["limits"]["min_cash"] = "-0.01"
    _refused(tmp_path, floor, "min_cash -0.01 is looser")


def test_a_run_that_contradicts_the_owners_parameters_is_refused(tmp_path):
    plan = _ips_plan(_derived_sample(tmp_path))
    plan["runs"][1]["args"]["tax-per-dollar-moved"] = "0.05"
    _refused(tmp_path, plan, "--tax-per-dollar-moved 0.05 contradicts the IPS's 0.03")


def _ladder(tmp_path: Path) -> dict:
    """A rebalance at the IPS's own trade-off, and one at another, for comparison."""
    plan = _ips_plan(_derived_sample(tmp_path))
    base = {
        "id": "trades",
        "command": "rebalance",
        "purpose": "back to policy",
        "rationale": "a class is outside its corridor",
        "ips_refs": ["taxes"],
        "args": {"to": "policy"},
    }
    more = {**base, "id": "more", "args": {"to": "policy", "tax-per-dollar-moved": "0.20"}}
    plan["runs"][1:] = [base, {**more, "comparison": True}]
    return plan


def test_a_comparison_may_use_another_tax_per_dollar_moved_and_nothing_else(tmp_path):
    runs = _read(tmp_path, _ladder(tmp_path))["runs"]
    assert [r["args"]["tax-per-dollar-moved"] for r in runs[1:]] == ["0.03", "0.20"]
    assert runs[2]["args"]["vehicle"] == runs[1]["args"]["vehicle"]
    window = _ladder(tmp_path / "a")
    window["runs"][2]["args"]["long-term-window"] = "5"
    _refused(tmp_path, window, "--long-term-window 5 contradicts the IPS's 30")


def test_a_comparison_needs_its_own_setting_a_run_to_compare_with_and_a_trade(tmp_path):
    alone = _ladder(tmp_path / "a")
    del alone["runs"][1]
    _refused(tmp_path, alone, "every proposal is a comparison")
    unstated = _ladder(tmp_path / "b")
    del unstated["runs"][2]["args"]["tax-per-dollar-moved"]
    _refused(tmp_path, unstated, "a comparison states its own --tax-per-dollar-moved")
    target = _ladder(tmp_path / "c")
    target["runs"][0]["comparison"] = True
    _refused(tmp_path, target, "only a tax-aware propose or rebalance")
    old = _ladder(tmp_path / "d")
    old["plan"] = "portfolio-optimization-plan/1.1"
    _refused(tmp_path, old, '"comparison" needs "plan": "portfolio-optimization-plan/1.2"')


def test_rebalancing_to_policy_buys_through_the_ips_vehicles(tmp_path):
    plan = _ips_plan(_derived_sample(tmp_path))
    plan["runs"][1] = {
        "id": "trades",
        "command": "rebalance",
        "purpose": "back to policy",
        "rationale": "a class is outside its corridor",
        "ips_refs": ["taxes", "max_turnover"],
        "args": {"to": "policy"},
    }
    args = _read(tmp_path, plan)["runs"][1]["args"]
    assert args["vehicle"] == ["us_bonds=BNDF", "us_equity=EQTF"]  # po refuses one for cash
    assert args["tax-per-dollar-moved"] == "0.03"


def test_an_ips_file_is_the_ips_and_only_a_file_this_skill_reads(tmp_path):
    ips_file = _derived_sample(tmp_path)
    both = _ips_plan(ips_file)
    both["ips"] = {"source": "the owner"}
    _refused(tmp_path, both, "not both: the file is the IPS")
    old = _ips_plan(ips_file)
    old["plan"] = "portfolio-optimization-plan/1.0"
    _refused(tmp_path, old, '"ips_file" needs "plan": "portfolio-optimization-plan/1.2"')
    doc = json.loads(ips_file.read_text(encoding="utf-8"))
    for fmt, words in (("optimization-ips/2.0", "regenerate it"), (None, "regenerate it")):
        changed = dict(doc)
        if fmt:
            changed["format"] = fmt
        else:
            changed.pop("format")
        ips_file.write_text(json.dumps(changed), encoding="utf-8")
        _refused(tmp_path, _ips_plan(ips_file), words)
    ips_file.write_text(json.dumps({**doc, "ips": {**doc["ips"], "schema": "ips/2.0"}}), encoding="utf-8")
    _refused(tmp_path, _ips_plan(ips_file), "this skill reads ips/1.x")
    forged = _ips_plan(_derived_sample(tmp_path / "again"))
    forged["ips_record"] = {}
    _refused(tmp_path, forged, '"ips_record" is written by the script')


def _demo_ips(tmp_path: Path, status: str = "draft") -> Path:
    """An IPS file for the demo household, with no parameters, so the fixture's runs stand."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "demo-ips.json"
    doc = {
        "format": "optimization-ips/1.0",
        "ips": {
            "file": "demo-ips.toml",
            "sha256": "0" * 64,
            "version": "1.2.0",
            "schema": "ips/1.0",
            "status": status,
            "effective_from": "2025-01-01",
        },
        "elements": {"risk_tolerance": "Below average", "taxes": "One taxable account, one IRA"},
        "required_return": {"value": "0.045", "basis": {"compounding": "geometric"}},
        "limits": {"max_volatility": "0.06", "max_weight": "0.40", "max_turnover": "0.30"},
        "limit_sources": {
            "max_volatility": "risk.limits[0]",
            "max_weight": "guidelines.max_single_security",
            "max_turnover": "rebalancing.max_turnover",
        },
        "parameters": {},
        "hold": [],
        "vehicles": {},
    }
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _resolve_fixture_plan(run: Path, tmp_path: Path, status: str = "draft") -> None:
    plan = _raw(run, "plan.json")
    plan["plan"] = po.PLAN_SCHEMA
    plan.pop("ips")
    plan.pop("ips_record", None)
    plan["ips_file"] = str(_demo_ips(tmp_path, status))
    plan["limits"] = {"max_volatility": "0.05", "max_tax": "1000"}
    for r in plan["runs"]:
        r["ips_refs"] = [x for x in r["ips_refs"] if x in ("risk_tolerance", "taxes") or x in po.LIMIT_KEYS]
        r["ips_refs"] = r["ips_refs"] or ["risk_tolerance"]
    resolved = _read(tmp_path, plan)
    (run / "plan.json").write_text(json.dumps(resolved), encoding="utf-8")


def test_the_report_says_where_each_limit_came_from(run, tmp_path):
    _resolve_fixture_plan(run, tmp_path)
    _, summary, md = _build(run, tmp_path)
    assert summary["schema"] == "portfolio-optimization-report/1.2"
    assert summary["ips_file"]["ips"]["version"] == "1.2.0"
    assert summary["limits"]["max_volatility"] == "0.05"
    t2 = md[md.index("**T-2") : md.index("**T-3")]
    assert "| Limit | Measured as | Bound | From |" in t2
    assert "plan, tighter than the IPS's 0.06 (risk.limits[0])" in t2
    assert "IPS rebalancing.max_turnover" in t2
    assert "4.50% a year, is geometric" in t2
    # The limits D2 checks are the merged ones.
    target = _view(summary, "target")["result"]["limits"]
    assert {lim["limit"] for lim in target} >= {"max_volatility", "max_weight", "max_turnover"}


def test_a_draft_ips_is_warned_and_a_final_one_passes(run, tmp_path):
    _resolve_fixture_plan(run, tmp_path)
    _, summary, _ = _build(run, tmp_path)
    check = next(c for c in summary["checks"] if c["check"] == "IPS approved")
    assert check["status"] == "warn" and "proposals until the owner approves it" in check["detail"]
    _resolve_fixture_plan(run, tmp_path / "final", status="final")
    _, summary, _ = _build(run, tmp_path / "final")
    assert next(c for c in summary["checks"] if c["check"] == "IPS approved")["status"] == "pass"


@pytest.mark.skipif(os.name == "nt", reason="stand-in executables are POSIX scripts")
def test_collect_hashes_the_ips_file_and_keeps_the_plan_as_written_and_as_read(run, tmp_path):
    fake_po, fake_pt = _fake_tools(tmp_path, run)
    folder = _plan_folder(run, tmp_path)
    plan = _raw(folder, "plan.json")
    plan["plan"] = po.PLAN_SCHEMA
    del plan["ips"]
    plan["ips_file"] = _demo_ips(folder).name
    plan["limits"] = {"max_tax": "1000"}
    for r in plan["runs"]:
        r["ips_refs"] = ["risk_tolerance"]
    (folder / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    out = tmp_path / "collected"
    args = ["collect", "--plan", str(folder / "plan.json"), "--out", str(out), "--po", fake_po]
    assert po.main([*args, "--pt", fake_pt]) == 0
    manifest = _raw(out, "manifest.json")
    entry = next(i for i in manifest["inputs"] if i["key"] == "ips_file")
    assert entry["sha256_before"] == entry["sha256_after"] == po.sha256(folder / "demo-ips.json")
    assert (out / "inputs" / "ips_file.json").exists()
    assert "ips_file" in _raw(out, "plan-source.json") and "ips_record" not in _raw(out, "plan-source.json")
    assert _raw(out, "plan.json")["ips_record"]["sha256"] == entry["sha256_before"]


def test_on_the_class_proxies_only_the_portfolio_wide_risk_limits_apply(tmp_path):
    ips_file = _derived_sample(tmp_path)
    plan = _ips_plan(ips_file, book={"bmk": "policy.bmk"})
    plan["ips_scope"] = "saa"
    plan["runs"] = plan["runs"][:1]
    plan["runs"][0]["ips_refs"] = ["risk_tolerance", "max_volatility"]
    read = _read(tmp_path, plan)
    assert read["limits"] == {"max_volatility": "0.12", "max_cvar": "0.06", "max_tax": "2500"}
    assert read["ips_record"]["scope"] == "saa"
    on_port = _ips_plan(ips_file)
    on_port["ips_scope"] = "saa"
    _refused(tmp_path, on_port, "chooses the SAA on a .bmk of the class proxies")
    stray = _plan(ips_scope="book")
    _refused(tmp_path, stray, '"ips_scope" applies to an "ips_file"')
    odd = _ips_plan(ips_file)
    odd["ips_scope"] = "accounts"
    _refused(tmp_path, odd, '"ips_scope" must be one of book, saa')
