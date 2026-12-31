"""Tests for skills/wealth-planning/financial-plan/scripts/plan_tool.py.

The fixture (tests/fixtures/wealth_planning/plan/) is the invented household of the financial plan SOP,
with beans 1.4.0's own `economic npv --json` answer for it. The projection is checked against beans and
against the investment-policy skill's required return, both written separately. Each rule is checked by
breaking it once.
"""

from __future__ import annotations

import copy
import csv
import datetime as dt
import importlib.util
import io
import json
from decimal import Decimal
from pathlib import Path

import pytest
import tomllib

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "wealth-planning" / "financial-plan"
FIX = REPO / "tests" / "fixtures" / "wealth_planning" / "plan"
SAMPLE = FIX / "plan-sample.toml"
IPS = REPO / "skills" / "portfolio-management" / "investment-policy" / "scripts" / "ips_tool.py"
IPS_SAMPLE = REPO / "tests" / "fixtures" / "portfolio_management" / "ips" / "ips-sample.toml"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


plan = _load("plan_tool", SKILL / "scripts" / "plan_tool.py")
ips = _load("ips_tool_for_plan", IPS)


@pytest.fixture
def doc() -> dict:
    return plan.load(SAMPLE)[0]


@pytest.fixture(scope="module")
def results() -> dict:
    return plan.run(plan.load(SAMPLE)[0])


@pytest.fixture
def npv() -> dict:
    return json.loads((FIX / "ebs-npv.json").read_text(encoding="utf-8"))


def shown(d: dict) -> dict[str, str]:
    return plan.render(d, plan.run(d), "0" * 64, None)


def has(found: list[str], rule: str) -> bool:
    return any(p.startswith(rule + " ") for p in found)


def flat(monthly_in: str, monthly_out: str, balances: list[dict], years: int = 1) -> dict:
    """A small household at a zero return, to check by hand."""
    return {
        "document": {"as_of": dt.date(2026, 12, 31), "horizon_years": years},
        "rates": {"inflation": "0"},
        "dates": {"stop": dt.date(2040, 1, 1)},
        "balances": balances,
        "pay": [{"person": "A", "monthly": monthly_in, "growth": "0", "end": "stop"}],
        "spending": [{"name": "Living", "priority": "need", "monthly": monthly_out, "growth": "0"}],
    }


# ── the files ───────────────────────────────────────────────────────────────────────────────


def test_the_sample_is_valid(doc, results):
    assert plan.validate(doc) == []
    assert plan.need_problems(doc, results) == []


def test_the_template_has_the_right_shape():
    template = tomllib.loads((SKILL / "assets" / "plan-template.toml").read_text(encoding="utf-8"))
    found: list[str] = []
    plan.check_table(plan.SPEC, template, "", found)
    assert found == []


def test_an_unknown_field_is_refused(doc):
    doc["rates"]["expected_return"] = "0.07"
    assert plan.validate(doc)


# ── the projection, by hand ─────────────────────────────────────────────────────────────────


def test_a_flat_year_adds_up():
    d = flat("100", "60", [{"name": "Cash", "amount": "1000", "kind": "usable"}])
    p = plan.Case(d, plan.levels(d)[0]).project(Decimal(0))
    assert p["paid"] and p["end"] == Decimal(1000 + 12 * 40)
    assert p["low"] == Decimal(1040)


def test_money_that_is_locked_does_not_pay_for_a_month_before_it_opens():
    d = flat(
        "0",
        "100",
        [
            {"name": "Cash", "amount": "250", "kind": "usable"},
            {"name": "401(k)", "amount": "5000", "kind": "restricted", "from": dt.date(2027, 6, 30)},
        ],
    )
    p = plan.Case(d, plan.levels(d)[0]).project(Decimal(0))
    assert p["end"] == Decimal(5250 - 1200)  # the lifetime total is positive
    assert not p["paid"] and p["short"] == "2027-03"  # and the third month is short


def test_a_loan_at_no_interest_is_paid_in_equal_parts():
    row = {"balance": "1200", "nominal_rate": "0", "months": 12}
    assert plan.debt_payment(row) == Decimal(100)


def test_a_loan_payment_repays_the_loan():
    row = {"balance": "280000", "nominal_rate": "0.04", "months": 180}
    owed, payment = Decimal(280000), plan.debt_payment(row)
    for _ in range(180):
        owed = owed * (1 + Decimal("0.04") / 12) - payment
    assert abs(owed) < Decimal("0.01")


# ── the reference case, against two other tools ─────────────────────────────────────────────


def test_it_agrees_with_beans_within_one_percent_of_liabilities(doc, npv):
    r = plan.reconcile(doc, npv)
    assert r["agrees"] and abs(r["difference"]) < r["limit"] / 5


# beans economic npv, less the home, for a document at each goal level (alpha-tango#33)
BEANS = {
    "Base case": [1736304, 833374, 295756, 98558],
    "Lower income": [1218588, 315658, None, None],
    "Higher spending": [1525629, 552952, 19207, None],
    "Lower benefits": [1591933, 689003, 151385, None],
}


@pytest.fixture(scope="module")
def before_costs() -> dict:
    """The sample with no fee or fund costs, so that it runs at the rate beans uses."""
    d = plan.load(SAMPLE)[0]
    d["rates"] |= {"advisory_fee": "0", "fund_costs": "0"}
    return plan.run(d)


@pytest.mark.parametrize("scenario", BEANS)
def test_every_level_and_scenario_is_near_beans(before_costs, scenario):
    for level, want in zip(before_costs["levels"], BEANS[scenario], strict=True):
        got = level["base"] if scenario == "Base case" else level["scenarios"][scenario]
        if want is None:  # beans's own total is negative
            assert not got["paid"]
        else:
            assert got["paid"] and abs(got["end_today"] - want) < 9000


@pytest.mark.parametrize("number", [1, 2, 3, 4])
def test_the_ips_skill_finds_the_same_required_return(doc, results, number):
    given = tomllib.loads(plan.handover(doc, number, "test"))
    policy = copy.deepcopy(ips.load(IPS_SAMPLE)[0])
    policy["goals"] = given["goals"]
    policy["return_objective"]["derivation"] = given["return_objective"]["derivation"]
    policy["return_objective"]["basis"] = {"real": True, "after_tax": True, "net_of_fees": True}
    theirs = Decimal(ips.required_return(policy)["required"])
    assert abs(theirs - results["levels"][number - 1]["required"]["rate"]) < Decimal("0.0005")


# ── the plan with the IPS's mix ─────────────────────────────────────────────────────────────


@pytest.fixture
def mix(tmp_path):
    """An IPS of 50/50 for the sample plan, and rows shaped like `duk forecast cma --csv`."""
    cma = tmp_path / "cma.csv"
    head = "class_code,origin_date,horizon_years,exp_return_geo,inflation_assumption,model_name,model_version"
    rows = [
        f"{c},2026-11-30,{y},{g},0.02,placeholder,1,r1"
        for c, g in (("us_equity", "0.08"), ("ust_intermediate", "0.04"))
        for y in ("3", "10")
    ]
    cma.write_text("\n".join([head + ",run_id", *rows]) + "\n", encoding="utf-8")
    policy = {
        "document": {},
        "return_objective": {"derivation": {"as_of": dt.date(2026, 11, 30), "inflation": "0.02"}},
        "saa": [
            {"class": "us_equity", "target": "0.50"},
            {"class": "ust_intermediate", "target": "0.50"},
            {"class": "cash", "target": "0"},
        ],
        "risk": {"loss": {"worst_fall": "0.27"}},
    }
    return policy, cma


def test_the_mix_brings_its_own_return_and_fall(doc, mix):
    policy, cma = mix
    new = plan.with_mix(doc, "s", policy, cma)
    # 0.06 less 0.011 of costs, after 2% inflation.
    assert plan.planning_return(new) == Decimal("1.049") / Decimal("1.02") - 1
    assert new["scenarios"]["poor_start_fall"] == "0.30"  # never below the SOP's floor
    policy["risk"]["loss"]["worst_fall"] = "0.42"
    assert plan.with_mix(doc, "s", policy, cma)["scenarios"]["poor_start_fall"] == "0.42"
    assert doc == plan.load(SAMPLE)[0]  # the plan itself is untouched


def test_the_mix_is_refused_when_it_is_not_this_plans(doc, mix):
    policy, cma = mix
    for change in (
        lambda p: p["document"].update(plan={"sha256": "other"}),
        lambda p: p["return_objective"]["derivation"].update(as_of=dt.date(2026, 10, 31)),
        lambda p: p["return_objective"]["derivation"].update(inflation="0.03"),
        lambda p: p["saa"][1].update({"class": "us_bonds"}),
        lambda p: p["risk"].pop("loss"),
    ):
        bad = copy.deepcopy(policy)
        change(bad)
        with pytest.raises(plan.PlanError):
            plan.with_mix(doc, "s", bad, cma)


def test_a_second_date_in_the_assumptions_is_refused(doc, mix):
    policy, cma = mix
    row = "cash,2026-10-31,10,0.03,0.02,placeholder,1,r1\n"
    cma.write_text(cma.read_text(encoding="utf-8") + row, encoding="utf-8")
    with pytest.raises(plan.PlanError, match="origin_date"):
        plan.with_mix(doc, "s", policy, cma)


def test_a_worse_level_is_marked(doc, results):
    poor = copy.deepcopy(doc)
    poor["scenarios"]["poor_start_fall"] = "0.95"
    rows = plan.compare_levels(results, plan.run(poor))
    assert rows[0]["plan"] == "Secure" and rows[0]["worse"] is (rows[0]["with_mix"] != "Secure")
    assert any(r["worse"] for r in rows)
    assert not any(r["worse"] for r in plan.compare_levels(results, results))


def test_project_with_an_ips(tmp_path, mix, capsys):
    _, cma = mix
    policy = tmp_path / "ips.toml"
    policy.write_text(
        """[document]
[return_objective.derivation]
as_of = 2026-11-30
[risk.loss]
worst_fall = "0.27"
[[saa]]
class = "us_equity"
target = "1"
""",
        encoding="utf-8",
    )
    assert plan.main(["project", str(SAMPLE), "--ips", str(policy), "--cma", str(cma)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mix"]["classes"] == [{"class": "us_equity", "weight": "1", "exp_return_geo": "0.08"}]
    assert len(out["compared"]) == len(out["levels"])
    assert plan.main(["project", str(SAMPLE), "--ips", str(policy)]) == plan.EXIT_VALIDATION


def test_the_handover_carries_inflation_and_cites_the_plan(doc, tmp_path):
    out = tmp_path / "goals.toml"
    assert plan.main(["handover", str(SAMPLE), "--level", "2", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert tomllib.loads(text)["return_objective"]["derivation"]["inflation"] == "0.02"
    assert ips.sha256_of(SAMPLE) in text and 'plan = { file = "plan-sample.toml"' in text
    del doc["rates"]["planning"]
    doc["rates"]["inflation"] = "0.023"
    assert plan.plan_inflation(doc) == Decimal("0.023")


def test_reconcile_refuses_another_date_rate_or_horizon(doc, npv):
    for key, value in (("as_of", "2026-10-31"), ("discount_rate_pct", 3.0), ("live_months", 600)):
        with pytest.raises(plan.PlanError):
            plan.reconcile(doc, {**npv, key: value})


def test_reconcile_sees_a_row_counted_twice(doc, npv):
    doc["spending"].append(copy.deepcopy(doc["spending"][0]))
    assert not plan.reconcile(doc, npv)["agrees"]


# ── results ─────────────────────────────────────────────────────────────────────────────────


def test_the_reference_results(results):
    assert [lv["result"] for lv in results["levels"]] == ["Secure", "Secure", "Conditional", "Conditional"]
    assert "Lower income" in results["levels"][2]["why"]
    assert results["levels"][3]["scenarios"]["Poor start"]["short"] == "2074-12"


def test_secure_is_tested_after_the_fee_and_fund_costs(results, before_costs):
    assert results["cautious"] == Decimal("0.018") and before_costs["cautious"] == Decimal("0.025")
    assert before_costs["levels"][3]["base"]["paid"] and not results["levels"][3]["base"]["paid"]
    assert "more than the cautious return" in results["levels"][3]["why"]


def test_without_assumptions_nothing_is_secure_and_the_poor_start_is_not_run(doc):
    del doc["rates"]["planning"]
    assert plan.validate(doc) == []
    r = plan.run(doc)
    assert r["planning"] is None and r["not_run"] == ["Poor start"]
    assert [lv["result"] for lv in r["levels"]] == ["Conditional"] * 3 + ["Not funded"]
    text = plan.render(doc, r, "0" * 64, None)["plan.md"]
    assert "**One test is missing:** Poor start" in text and "**Not every need is Secure:**" not in text
    assert plan.need_problems(doc, r) == []  # no gap was found, so none has to be closed


def test_a_missing_test_does_not_hide_a_need_that_fails_another(doc):
    del doc["rates"]["planning"]
    doc["spending"][1]["monthly"] = "14000"
    r = plan.run(doc)
    assert r["levels"][0]["base"]["paid"] and "fails" in r["levels"][0]["why"]
    assert has(plan.need_problems(doc, r), "V14")
    assert "**Not every need is Secure:**" in plan.render(doc, r, "0" * 64, None)["plan.md"]


def test_a_goal_only_the_planning_return_pays_for_is_conditional(doc):
    doc["goals"][-1].update(amount="800000", date=dt.date(2060, 6, 1))
    last = plan.run(doc)["levels"][-1]
    assert not last["base"]["paid"] and last["base_at_planning"]["paid"]
    assert last["result"] == "Conditional" and "more than the cautious return" in last["why"]


def test_a_goal_neither_return_pays_for_is_not_funded(doc):
    doc["goals"][-1]["amount"] = "3000000"
    assert plan.run(doc)["levels"][-1]["result"] == "Not funded"


def test_a_goal_without_an_amount_has_no_result(doc):
    del doc["goals"][-1]["amount"], doc["goals"][-1]["date"]
    r = plan.run(doc)
    assert len(r["levels"]) == 3
    assert next(g for g in r["goals"] if g["name"] == "A cabin")["result"] == "Not yet priced"


def test_the_planning_return_uses_the_mix_and_every_deduction(doc):
    # 60% at 8% and 40% at 4.675% is 6.67%; less 1.1% is 5.57%; after 2% inflation, 3.5%
    assert plan.planning_return(doc) == Decimal("1.0557") / Decimal("1.02") - 1


def test_the_planning_return_has_a_range(doc):
    # Volatility 0.6 x 16% + 0.4 x 5% = 11.6%; 1.645 x 11.6% / sqrt(10) = 0.060343 either side, in logs.
    low, high = plan.planning_range(doc, Decimal("0.035"))
    assert (round(low, 5), round(high, 5)) == (Decimal("-0.02561"), Decimal("0.09938"))
    assert "Its range over ten years, nine times in ten" in plan._planning_range(plan.run(doc))[0][0]
    del doc["rates"]["planning"]["classes"][0]["volatility"]
    assert has(plan.validate(doc), "V5")
    del doc["rates"]["planning"]["classes"][1]["volatility"]
    assert plan.validate(doc) == [] and plan.planning_range(doc, Decimal("0.035")) is None


def test_cover_counts_only_usable_money(results):
    higher, lower = results["protection"]
    assert 27_000 < higher["death_needs"]["needed"] < 28_500
    assert 918_000 < higher["death_wants"]["needed"] < 921_000
    assert higher["death_wants"]["gap"] == higher["death_wants"]["needed"] - 250_000
    assert lower["death_needs"]["needed"] == 0
    assert higher["disability_wants"]["gap"] is None  # the policy was not received


# ── the size of the fall ────────────────────────────────────────────────────────────────────


def _prices(tmp_path: Path, name: str, values: list[str], start: tuple[int, int] = (2007, 9)) -> Path:
    rows, (y, m) = ["date,close"], start
    for v in values:
        rows.append(f"{y}-{m:02d}-28,{v}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    path = tmp_path / name
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_the_worst_fall_is_from_the_highest_month_end(tmp_path):
    a = plan.read_prices(_prices(tmp_path, "a.csv", ["100", "120", "90", "60", "110", "100"]))
    b = plan.read_prices(_prices(tmp_path, "b.csv", ["50"] * 6))
    alone = plan.worst_fall([(a, Decimal(1))])
    assert alone["worst_fall"] == Decimal("0.5") and (alone["from"], alone["to"]) == ("2007-10", "2007-12")
    # half in each, rebalanced: falls of 12.5% and then 16.67% compound to 27.08%, so 30% is used
    half = plan.worst_fall([(a, Decimal("0.5")), (b, Decimal("0.5"))])
    assert abs(half["worst_fall"] - (1 - Decimal("0.875") * Decimal(5) / 6)) < Decimal("1e-20")
    assert half["poor_start_fall"] == Decimal("0.300")


def test_a_history_that_misses_2007_or_a_month_is_refused(tmp_path):
    late = plan.read_prices(_prices(tmp_path, "late.csv", ["1", "2"], (2010, 1)))
    with pytest.raises(plan.PlanError, match="starts after"):
        plan.worst_fall([(late, Decimal(1))])
    gap = plan.read_prices(_prices(tmp_path, "gap.csv", ["1", "2", "3", "4"]))
    del gap["2007-10"]
    with pytest.raises(plan.PlanError, match="missing"):
        plan.worst_fall([(gap, Decimal(1))])
    with pytest.raises(plan.PlanError, match="sum to exactly 1"):
        plan.worst_fall([(gap, Decimal("0.9"))])


# ── the rules ───────────────────────────────────────────────────────────────────────────────


def _final(d: dict) -> None:
    d["document"].update(
        status="final",
        ebs_confirmed_on=dt.date(2026, 12, 10),
        reviewed_by="Operator",
        reviewed_on=dt.date(2026, 12, 23),
        summary="A summary.",
    )


BREAKS = {
    "V2": lambda d: d["spending"][0].update(end="retirement"),
    "V3": lambda d: d["goals"][-1].pop("order"),
    "V4": lambda d: d["balances"][1].pop("from"),
    "V5": lambda d: d["rates"]["planning"]["classes"][0].update(weight="0.70"),
    "V6": lambda d: d["scenarios"].update(poor_start_fall="0.20"),
    "V7": lambda d: d["loss"].pop(),
    "V8": _final,
    "V9": lambda d: d["recommendations"][0].update(alternatives=[]),
    "V10": lambda d: d["recommendations"][0].update(benefits_firm=True),
    "V11": lambda d: d["recommendations"][0].update(decision="accepted"),
    "V12": lambda d: d["goals"][0].update(words="There is an 85% chance of that."),
    "V13": _final,
    "V15": lambda d: (d.update(schema="plan/1.1"), _final(d)),
}


@pytest.mark.parametrize("rule", BREAKS)
def test_each_rule_refuses(doc, rule):
    BREAKS[rule](doc)
    assert has(plan.validate(doc), rule)


@pytest.mark.parametrize("key", ["advisory_fee", "fund_costs", "tax_drag"])
def test_every_deduction_is_stated(doc, key):
    del doc["rates"][key]
    assert has(plan.validate(doc), "V5" if key == "tax_drag" else "V1")


def test_v5_old_assumptions_are_refused(doc):
    # The plan is as of 30 November: a set of July is good to the last day of November, one of June is not.
    doc["rates"]["planning"]["origin"] = dt.date(2026, 7, 31)
    assert plan.validate(doc) == []
    for origin in (dt.date(2026, 6, 30), dt.date(2026, 12, 31)):
        doc["rates"]["planning"]["origin"] = origin
        assert has(plan.validate(doc), "V5")
    assert plan.in_use_until(dt.date(2026, 9, 30)) == dt.date(2027, 1, 31)


def test_v6_a_scenario_is_never_dropped_in_silence(doc):
    del doc["scenarios"]["income_cut"]
    assert has(plan.validate(doc), "V6")
    doc["scenarios"]["not_applicable"] = {"income_cut": "Nobody is working."}
    assert plan.validate(doc) == []


def test_v14_a_need_that_is_not_secure_needs_two_ways_to_close_the_gap(doc):
    doc["spending"][1]["monthly"] = "14000"
    r = plan.run(doc)
    assert r["levels"][0]["result"] != "Secure"
    assert has(plan.need_problems(doc, r), "V14")
    doc["recommendations"] = [
        {**doc["recommendations"][0], "what": w, "protects_need": True} for w in ("Spend less", "Work longer")
    ]
    assert plan.need_problems(doc, r) == []
    assert "**Not every need is Secure:**" in plan.render(doc, r, "0" * 64, None)["plan.md"]


# ── the commands ────────────────────────────────────────────────────────────────────────────


def test_render_writes_the_plan_and_its_worksheet(tmp_path):
    assert plan.main(["render", str(SAMPLE), "--out", str(tmp_path), "--previous", str(SAMPLE)]) == 0
    text = (tmp_path / "plan-2026-11-30.md").read_text(encoding="utf-8")
    assert [ln[3:4] for ln in text.splitlines() if ln.startswith("## ")] == list("12345678")
    assert "> **Draft.**" in text and "No goal's result changed." in text
    assert plan.PROBABILITY.search(text) is None
    assert "No recommendation has been accepted" in (tmp_path / "plan-2026-11-30-actions.md").read_text(
        "utf-8"
    )
    sheet = (tmp_path / "plan-2026-11-30-worksheet.csv").read_text(encoding="utf-8")
    assert len(list(csv.reader(io.StringIO(sheet)))) > 4 * 7 * 52


# ── what the balance sheet leaves out, M.4, and what the pilot household found ───────────────


@pytest.fixture
def beside(doc):
    """The sample with a yearly cost that its balance sheet does not count."""
    doc["schema"] = "plan/1.1"
    doc["spending"].append(
        {"name": "Tax on interest", "priority": "need", "monthly": "500", "growth": "0", "in_ebs": False}
    )
    return doc


def test_a_cost_beside_the_balance_sheet_counts_everywhere_but_in_reconcile(beside, npv):
    before = plan.load(SAMPLE)[0]
    assert plan.validate(beside) == []
    old, new = plan.reconcile(before, npv), plan.reconcile(beside, npv)
    assert new["agrees"] and new["plan"] == old["plan"] and new["not_compared"] == ["Tax on interest"]
    counted = [{**r, "in_ebs": True} for r in beside["spending"]]
    assert not plan.reconcile({**beside, "spending": counted}, npv)["agrees"]
    first, second = plan.run(before)["levels"][1], plan.run(beside)["levels"][1]
    assert second["base"]["end"] < first["base"]["end"]
    assert second["required"]["rate"] > first["required"]["rate"]
    assert plan.capacity(beside, 2)["base"]["amount"] < plan.capacity(before, 2)["base"]["amount"]
    assert plan.capacity(beside, 2)["counted_beside_ebs"] == ["Tax on interest"]
    assert 'Counted, and not in the balance sheet: "Tax on interest"' in plan.handover(beside, 2, "x")


def test_a_need_beside_the_balance_sheet_is_not_compared(doc, npv):
    need = {"name": "Roof", "words": "x", "priority": "need", "in_ebs": False}
    doc["goals"].append({**need, "amount": "90000", "date": dt.date(2030, 6, 1)})
    out = plan.reconcile(doc, npv)
    assert out["agrees"] and out["not_compared"] == ["Roof"]


def test_what_is_not_counted_is_said_wherever_the_plan_is_cited(doc, tmp_path):
    before = plan.capacity(doc, 2)
    doc["left_out"] = [{"name": "Care in old age", "amount": "150000", "why": "They will decide next year."}]
    assert plan.validate(doc) == []
    after = plan.capacity(doc, 2)
    assert after["left_out"][0]["name"] == "Care in old age" and after["base"] == before["base"]
    assert '# NOT counted here: "Care in old age", $150,000' in plan.handover(doc, 2, "x")
    text = shown(doc)["plan.md"]
    assert "| Care in old age | **No** | $150,000 | They will decide next year. |" in text
    doc["document"]["nothing_left_out"] = "Checked."
    assert has(plan.validate(doc), "V15")


def test_v15_binds_a_final_plan_of_the_new_schema_only(doc):
    _final(doc)
    assert not has(plan.validate(doc), "V15")
    doc["schema"] = "plan/1.1"
    assert has(plan.validate(doc), "V15")
    doc["document"]["nothing_left_out"] = "The notes list nothing."
    assert not has(plan.validate(doc), "V15")


def test_the_client_reads_which_conditional_it_is(doc):
    doc["rates"].pop("planning")
    doc["debts"][0]["name"] = "Home loan"
    text = shown(doc)["plan.md"]
    row = next(ln for ln in text.splitlines() if ln.startswith("| Loan payments: Home loan"))
    assert "**Conditional: passes every test so far**" in row
    assert "in the EBS" not in text and "| Home loan | $" in text
    cabin = next(ln for ln in text.splitlines() if ln.startswith("| A cabin"))
    assert "passes" not in cabin


def test_a_shortfall_shows_the_month_of_the_goal_that_causes_it(results):
    cabin = results["levels"][3]["scenarios"][plan.SCENARIOS["income_cut"]]
    assert cabin["short"] == "2036-06"  # bought on 1 June


def test_a_changed_recommendation_says_what_was_agreed(doc):
    doc["schema"] = "plan/1.1"
    rec = doc["recommendations"][0]
    rec.update(decision="changed", decided_on=dt.date(2026, 12, 23))
    assert has(plan.validate(doc), "V11")
    rec["as_decided"] = "Do half of it, in March."
    assert not has(plan.validate(doc), "V11")
    assert "Do half of it, in March." in shown(doc)["actions.md"]
    assert "Agreed instead: Do half of it, in March." in shown(doc)["plan.md"]


def test_two_savers_fill_two_accounts():
    d = flat(
        "1000",
        "0",
        [
            {"name": "Old", "amount": "0", "kind": "restricted", "from": dt.date(2070, 1, 1)},
            {"name": "Young", "amount": "0", "kind": "restricted", "from": dt.date(2080, 1, 1)},
        ],
    )
    d["saving"] = [
        {"into": "Old", "monthly": "300", "end": dt.date(2090, 1, 1)},
        {"into": "Young", "monthly": "900", "end": dt.date(2090, 1, 1), "person": "A"},
    ]
    case = plan.Case(d, plan.levels(d)[0])
    held = case.project(Decimal(0))
    assert held["end"] == 12000  # 300 and the 700 that is left, each month
    assert [line[1] for line in case.saving] == [300, 900]
    gone = plan.Case(d, plan.levels(d)[0], lost_person="A")
    assert [line[1] for line in gone.saving] == [300, 0]


def test_lost_health_cover_adds_to_the_need_and_lower_spending_takes_off(doc):
    rate = plan.cautious_return(doc)
    loss = doc["loss"][0]
    before = plan._protect(doc, loss, rate)
    cover = plan._protect(doc, {**loss, "health_cover": "1500"}, rate)
    less = plan._protect(doc, {**loss, "disability_spending_share": "0.90"}, rate)
    for part in ("death_wants", "disability_wants"):
        assert cover[part]["needed"] > before[part]["needed"]
    assert less["disability_wants"]["needed"] < before["disability_wants"]["needed"]
    assert less["death_wants"] == before["death_wants"]


# ── capacity for loss, M.11 ─────────────────────────────────────────────────────────────────


def test_capacity_by_hand():
    """10,000 a month out and 5,000 in for a year needs 60,000; 100,000 can lose 40,000."""
    small = flat("5000", "10000", [{"name": "Cash", "kind": "usable", "amount": "100000"}])
    small["rates"] |= {"discount": "0", "advisory_fee": "0", "fund_costs": "0"}
    small["scenarios"] = {"spending_rise": "0.10"}
    got = plan.capacity(small, 1)
    assert got["base"]["amount"] == 40000
    assert got["hardest"] == {"scenario": "Higher spending", **got["cases"]["Higher spending"]}
    assert got["hardest"]["amount"] == 28000  # 12,000 more spent
    small["balances"][0]["amount"] = "50000"
    assert plan.capacity(small, 1)["base"] == {"amount": 0, "share": 0, "paid": False}


def test_capacity_is_the_edge_of_the_projection(doc):
    got = plan.capacity(doc)
    assert got["rate"] == Decimal("0.018")  # after the fee and fund costs
    assert (got["base"]["amount"], got["hardest"]["amount"]) == (636000, 129000)
    assert got["hardest"]["scenario"] == "Early stop"
    assert "Poor start" not in got["cases"]
    for extra, paid in ((0, True), (1000, False)):
        keep = 1 - (got["base"]["amount"] + extra) / got["invested"]
        cut = copy.deepcopy(doc)
        for b in cut["balances"]:
            if b["kind"] != "kept":
                b["amount"] = str(Decimal(b["amount"]) * keep)
        assert plan.Case(cut, plan.levels(cut)[1]).project(got["rate"])["paid"] is paid


def test_the_loss_limit_counts_the_extra_years_of_work(doc):
    """The sample is limited by lower pay. One more year of work helps, and a second adds nothing."""
    limits = [plan.capacity(doc, 2, n)["limit"] for n in range(3)]
    assert [x["amount"] for x in limits] == [184000, 273000, 273000]
    assert {x["set_by"] for x in limits} == {"Lower income"}
    assert limits[0]["amount"] == plan.capacity(doc)["cases"]["Lower income"]["amount"]
    # A person who cannot work cannot work longer: the forced stop is shown apart, and never moves.
    assert {x["forced_stop"]["amount"] for x in limits} == {129000}
    assert all("Early stop" not in x["cases"] for x in limits)
    with pytest.raises(plan.PlanError, match="extra-years"):
        plan.capacity(doc, 2, 3)


def test_the_earliest_stop_after_a_fall_is_the_edge_of_the_projection(doc):
    row = plan.capacity(doc, 2, None, (Decimal("0.27"),))["falls"][0]
    assert row["amount"] == Decimal("259200.00")
    stop = row["earliest_stop"]["Base case"]
    assert stop == dt.date(2043, 12, 1)
    for later, paid in ((stop, True), (dt.date(2042, 12, 1), False)):
        moved = copy.deepcopy(doc)
        moved["dates"]["stop"] = later
        assert (plan.capacity(moved)["base"]["amount"] >= 259000) is paid
    deep = plan.capacity(doc, 2, None, (Decimal("0.32"),))["falls"][0]["earliest_stop"]
    assert deep["Lower income"] is None  # not paid for at any date
    with pytest.raises(plan.PlanError, match="--fall"):
        plan.capacity(doc, 2, None, (Decimal("27"),))


def test_a_household_that_has_stopped_has_no_years_to_add():
    small = flat("5000", "10000", [{"name": "Cash", "kind": "usable", "amount": "100000"}])
    small["rates"] |= {"discount": "0", "advisory_fee": "0", "fund_costs": "0"}
    small["scenarios"] = {"spending_rise": "0.10"}
    small["pay"], small["dates"] = [], {}
    small["spending"][0]["monthly"] = "5000"  # the same net 5,000 a month
    small["spending"][0].pop("end", None)
    got = plan.capacity(small, 1, 0, (Decimal("0.1"),))
    assert got["limit"]["amount"] == 34000 and "forced_stop" not in got["limit"]
    assert got["falls"][0]["earliest_stop"] is None
    with pytest.raises(plan.PlanError, match="use 0"):
        plan.capacity(small, 1, 1)


def test_capacity_refuses_a_level_that_does_not_exist(doc):
    with pytest.raises(plan.PlanError, match="level"):
        plan.capacity(doc, 9)


def test_the_commands_answer_and_refuse(tmp_path, capsys):
    assert plan.main(["validate", str(SAMPLE)]) == 0
    assert plan.main(["reconcile", str(SAMPLE), "--npv", str(FIX / "ebs-npv.json")]) == 0
    assert plan.main(["handover", str(SAMPLE), "--level", "2", "--out", str(tmp_path / "g.toml")]) == 0
    capsys.readouterr()
    assert plan.main(["project", str(SAMPLE)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "plan-results/1.0"
    assert plan.main(["capacity", str(SAMPLE)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "plan-capacity/1.2" and not {"limit", "falls"} & set(out)
    assert plan.main(["capacity", str(SAMPLE), "--extra-years", "2", "--fall", "0.27"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["limit"]["amount"] == "273000.00"
    assert out["falls"][0]["earliest_stop"]["Base case"] == "2043-12-01"
    bad = tmp_path / "bad.toml"
    bad.write_text(SAMPLE.read_text(encoding="utf-8").replace('"0.025"', '"0.075"'), encoding="utf-8")
    assert plan.main(["validate", str(bad)]) == plan.EXIT_VALIDATION
    assert "V5" in capsys.readouterr().err
