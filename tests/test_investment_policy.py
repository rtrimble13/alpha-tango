"""Tests for skills/portfolio-management/investment-policy/scripts/ips_tool.py.

The fixture (tests/fixtures/portfolio_management/ips/) is a synthetic IPS whose SAA evidence is real
portable 0.34.0 output: `po frontier`, `risky vol` and `risky var` on a policy .bmk that `bmk` built
from fictional funds (make_ips_fixture.py). Each cross-field rule is checked by breaking it once.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import subprocess
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest
import tomllib

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "portfolio-management" / "investment-policy"
SCRIPT = SKILL / "scripts" / "ips_tool.py"
FIX = REPO / "tests" / "fixtures" / "portfolio_management" / "ips"
SAMPLE = FIX / "ips-sample.toml"

_spec = importlib.util.spec_from_file_location("ips_tool", SCRIPT)
ips = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ips)


@pytest.fixture
def doc() -> dict:
    return ips.load(SAMPLE)[0]


def problems(doc: dict) -> list[str]:
    return ips.validate(doc, FIX)


def has(found: list[str], rule: str) -> bool:
    return any(p.startswith(rule + " ") for p in found)


# ── the fixture and the schema ──────────────────────────────────────────────────────────────


def test_the_sample_is_valid(doc):
    assert problems(doc) == []


def test_the_published_schema_is_the_scripts_own():
    published = json.loads((SKILL / "assets" / "ips-1.3.schema.json").read_text(encoding="utf-8"))
    assert published == ips.json_schema()


def test_the_template_parses_and_is_structurally_complete():
    template = tomllib.loads((SKILL / "assets" / "ips-template.toml").read_text(encoding="utf-8"))
    found: list[str] = []
    ips.check_table(ips.SPEC, template, "", found)
    assert found == []


def test_validate_writes_canonical_json_with_the_files_hash(tmp_path):
    out = tmp_path / "ips.json"
    assert ips.main(["validate", str(SAMPLE), "--json-out", str(out)]) == 0
    body = json.loads(out.read_text(encoding="utf-8"))
    assert body["schema"] == "ips/1.0"
    assert body["source"]["sha256"] == ips.sha256_of(SAMPLE)
    # Every number stays a string, so 0.05 is never read as a float.
    assert body["saa"][0]["target"] == "0.60"
    first = out.read_bytes()
    ips.main(["validate", str(SAMPLE), "--json-out", str(out)])
    assert out.read_bytes() == first


def test_an_unknown_key_is_refused_not_ignored(doc):
    doc["risk"]["limits"][0]["vaule"] = "0.10"
    assert any("vaule: not a key" in p for p in problems(doc))


def test_an_invalid_file_exits_4(tmp_path, capsys):
    bad = tmp_path / "ips.toml"
    bad.write_text(SAMPLE.read_text(encoding="utf-8").replace('target = "0.60"', 'target = "0.61"'))
    shutil.copytree(FIX / "evidence", tmp_path / "evidence")
    shutil.copy(FIX / "cma.csv", tmp_path / "cma.csv")
    assert ips.main(["validate", str(bad)]) == ips.EXIT_VALIDATION
    assert "V2" in capsys.readouterr().err


# ── the cross-field rules ───────────────────────────────────────────────────────────────────


def test_v1_cash_must_have_a_row(doc):
    doc["saa"] = [r for r in doc["saa"] if r["class"] != "cash"]
    doc["saa"][0]["target"] = "0.65"
    doc["saa"][0]["range"] = ["0.50", "0.75"]
    assert has(problems(doc), "V1")


def test_v2_targets_sum_to_exactly_one(doc):
    doc["saa"][0]["target"] = "0.6000001"
    assert has(problems(doc), "V2")


def test_v3_a_target_outside_its_range(doc):
    doc["saa"][1]["range"] = ["0.36", "0.45"]
    assert has(problems(doc), "V3")


def test_v4_a_corridor_that_leaves_the_range(doc):
    doc["saa"][0]["corridor"] = "0.11"
    assert has(problems(doc), "V4")


def test_v5_every_class_is_permitted(doc):
    doc["guidelines"]["permitted"] = ["us_equity", "cash"]
    assert has(problems(doc), "V5")


def test_v6_an_excluded_proxy(doc):
    doc["constraints"]["unique"]["exclusions"] = ["EQTF"]
    assert has(problems(doc), "V6")


def test_v7_the_lower_of_ability_and_willingness_governs(doc):
    doc["risk"]["overall"] = "above_average"
    assert has(problems(doc), "V7")
    doc["risk"]["overall"] = "average"
    del doc["risk"]["gap_note"]
    assert any("gap_note" in p for p in problems(doc))


@pytest.mark.parametrize(
    "change, expect",
    [
        (lambda lim: lim.pop("confidence"), "confidence: required"),
        (lambda lim: lim.update(horizon="1D"), "horizon: must be '1M'"),
        (lambda lim: lim.update(tool="pert"), "not a measurement portable makes"),
        (lambda lim: (lim.pop("value"), lim.update(amount="5000")), "only risky's VaR and CVaR"),
        (lambda lim: lim.update(periods=500), "takes no periods"),
    ],
)
def test_v8_a_limit_states_its_measurement(doc, change, expect):
    change(doc["risk"]["limits"][1])  # cvar, ex ante, by po: monthly at a stated confidence
    found = problems(doc)
    assert any(p.startswith("V8") and expect in p for p in found), found


def test_v9_a_stale_required_return_is_refused(doc):
    doc["return_objective"]["required"] = "0.0600"
    assert has(problems(doc), "V9")


def test_v10_a_yearly_goal_needs_an_end(doc):
    del doc["goals"][0]["end"]
    assert has(problems(doc), "V10")


def test_v11_a_price_only_benchmark_is_refused(doc):
    doc["benchmark"]["total_return"] = False
    assert has(problems(doc), "V11")


def test_v13_a_final_ips_holds_only_the_owners_decisions(doc):
    doc["document"]["status"] = "final"
    found = problems(doc)
    assert any("approved_on" in p for p in found)
    assert any("provenance.benchmark: still proposed" in p for p in found)


def test_v14_no_compliance_claim(doc):
    doc["monitoring"]["performance"] = "Returns calculated GIPS-compliant, quarterly"  # gips-lint: allow
    assert has(problems(doc), "V14")


def test_v15_evidence_changed_since_it_was_recorded(doc):
    doc["allocation"]["evidence"][0]["sha256"] = "0" * 64
    assert has(problems(doc), "V15")


def test_v16_an_optimized_saa_cites_its_run(doc):
    doc["allocation"]["method"] = "mean_variance"
    doc["allocation"]["evidence"] = [e for e in doc["allocation"]["evidence"] if e["kind"] != "po_frontier"]
    assert has(problems(doc), "V16")


def _losses(doc: dict, **change) -> dict:
    """The SAA once fell 27% of 1,000,000: 270,000."""
    doc["schema"] = "ips/1.1"
    doc["risk"]["loss"] = {
        "accepted": "300000",
        "accepted_on": ips.dt.date(2025, 12, 1),
        "capacity_base": "600000",
        "capacity_hardest": "280000",
        "hardest_case": "Early stop",
        "capacity_source": "plan_tool.py capacity",
        "worst_fall": "0.27",
        "fall_period": "2007-10 to 2009-02",
        "fall_source": "three fictional funds",
        **change,
    }
    return doc


# National10 and eleven letters: 21 + 20 + 20 + 0 + 20 + 20 + 20 + 20 + 10 + 10 + 20 + 10 = 191 of 360.
ANSWERS = "7 C C A C C C C B B C B"


def _scored(doc: dict, answers: str = ANSWERS, taken_on: tuple = (2025, 12, 1), **change) -> dict:
    doc["schema"] = "ips/1.1"
    doc["risk"]["questionnaires"] = [
        {
            "person": "Owner A",
            "version": "1.0",
            "taken_on": ips.dt.date(*taken_on),
            "investments": "960000",
            "answers": answers,
            **change,
        }
    ]
    return doc


@pytest.fixture(scope="module")
def form() -> dict:
    return ips.load_questionnaire(ips.QUESTIONNAIRE)


def test_the_questionnaire_file_adds_up(form):
    ids = [x["id"] for x in form["questions"]]
    assert len(ids) == len(set(ids)) == 12
    for x in form["questions"]:
        if "scale" in x:
            assert (x["scale"]["to"] - x["scale"]["from"]) * x["scale"]["points_each"] == 30
        else:
            assert [o["points"] for o in x["options"]] == [0, 10, 20, 30]
    assert form["score"]["max_points"] == 30 * len(ids)
    edges = [(b["name"], b["from"], b["to"]) for b in form["score"]["bands"]]
    assert edges == [("below_average", 0, 39), ("average", 40, 60), ("above_average", 61, 100)]
    assert tuple(e[0] for e in edges) == ips.RISK_LEVELS
    assert len(form["compare"]["percent_lower"]) == 11
    for when in (w for f in form["flags"] for w in f["when"]):
        assert set(when) <= {"answers", "score", "bolder"} and set(when.get("answers", {})) <= set(ids)


@pytest.mark.parametrize(
    "answers, score, band",
    [
        ("0" + " A" * 11, 0, "below_average"),
        ("10" + " D" * 11, 100, "above_average"),
        ("5" + " B" * 11, 35, "below_average"),  # 125 of 360 is 34.7
        ("5" + " C" * 11, 65, "above_average"),  # 235 of 360 is 65.3
        ("3" + " A" * 11, 3, "below_average"),  # 9 of 360 is 2.5, which rounds up
        ("7,c,c,a,c,c,c,c,b,b,c,b", 53, "average"),
    ],
)
def test_the_score_by_hand(form, answers, score, band):
    got = ips.score_questionnaire(form, answers)
    assert (got["score"], got["band"]) == (score, band)


def test_the_answers_to_discuss(form):
    def discuss(answers: str) -> list[str]:
        return ips.score_questionnaire(form, answers)["discuss"]

    assert discuss(ANSWERS) == ["Would sell everything after a fall, but the score is not low."]
    assert discuss("5" + " B" * 11) == []
    assert any("first two answers disagree" in x for x in discuss("9 A" + " C" * 10))
    assert any("Bolder about gains" in x for x in discuss("5 B D B D D D D B B B D"))
    assert any("Calmer about losses" in x for x in discuss("5 B A D A A A A D D D A"))


@pytest.mark.parametrize("answers", ["7 C C", "11" + " A" * 11, "7" + " E" * 11, "x" + " A" * 11])
def test_answers_that_cannot_be_read_get_no_score(form, answers):
    with pytest.raises(ValueError):
        ips.score_questionnaire(form, answers)


def test_the_dollars_follow_the_clients_investments():
    assert ips.question_text("{0.25} or {1:3}", Decimal(960_000)) == "$240,000 or $960,000"
    assert ips.question_text("{0.25} or {1:3}", Decimal(2_543_000)) == "$640,000 or $2,540,000"
    assert ips.question_text("{0.004:3}", Decimal(1000)) == "$4"


def test_v21_the_answers_are_readable_recent_and_discussed(doc):
    calm = "5" + " B" * 6 + " C" * 5  # 175 of 360 is 49, average, with nothing to discuss
    assert problems(_scored(doc, calm)) == []
    assert has(problems(_scored(doc, "5 B B")), "V21")
    assert has(problems(_scored(doc, calm, version="9.9")), "V21")
    assert has(problems(_scored(doc, calm, version="../1.0")), "V21")
    assert has(problems(_scored(doc, calm, investments="0")), "V21")
    assert has(problems(_scored(doc, calm, (2024, 6, 1))), "V21")
    assert has(problems(_scored(doc, calm, (2026, 1, 1))), "V21")
    assert any("Owner A: Would sell" in p for p in problems(_scored(doc)))
    assert any("The score, 100, is above average" in p for p in problems(_scored(doc, "10" + " D" * 11)))
    doc["risk"]["questionnaire_note"] = "Sold in 2020; past behaviour weighs more."
    assert problems(doc) == []


def test_the_questionnaire_and_score_commands(tmp_path, capsys):
    assert ips.main(["questionnaire", "--investments", "960,000", "--out", str(tmp_path)]) == 0
    text = (tmp_path / "risk-questionnaire.md").read_text(encoding="utf-8")
    assert "your investments lose $240,000" in text and "12: ____" in text
    assert "points" not in text and "{" not in text  # the client sees no scoring
    capsys.readouterr()
    assert ips.main(["score", "--answers", ANSWERS]) == 0
    assert json.loads(capsys.readouterr().out)["score"] == 53
    assert ips.main(["score", "--answers", "7 C"]) != 0


def test_v22_the_three_losses(doc):
    assert problems(_losses(doc)) == []
    assert problems(_losses(doc, accepted="270000")) == []  # equal is within
    assert any("accepted" in p for p in problems(_losses(doc, accepted="269999")))
    over = problems(_losses(doc, capacity_base="269999", capacity_hardest="0", decision="Goes ahead"))
    assert any("core goals can absorb" in p for p in over)  # no decision allows this one
    assert any("Early stop" in p for p in problems(_losses(doc, capacity_hardest="100000")))
    assert problems(_losses(doc, capacity_hardest="100000", decision="Accepted on 2025-12-10")) == []
    assert any("more than capacity_base" in p for p in problems(_losses(doc, capacity_hardest="700000")))


def _limit(doc: dict, **change) -> dict:
    """ips/1.3: the SAA, 60% in stocks, once fell 27% of 1,000,000, against a calculated limit."""
    _losses(doc)["schema"] = "ips/1.3"
    del doc["risk"]["loss"]["accepted"], doc["risk"]["loss"]["accepted_on"]
    doc["risk"]["loss"] |= {
        "limit": "300000",
        "limit_case": "Lower income",
        "extra_years": 2,
        "answered_on": ips.dt.date(2025, 12, 1),
        "stock_classes": ["us_equity"],
        "highest_stocks": "0.65",
        "sold_in_fall": False,
        "past_falls": "Held in 2008, 2020 and 2022, by their statements.",
        **change,
    }
    return doc


def _exception(**change) -> dict:
    return {
        "amount": "270000",
        "reason": "We would sell the cabin first.",
        "signed_on": ips.dt.date(2025, 12, 5),
        "approved_by": "The CCO",
        "approved_on": ips.dt.date(2025, 12, 6),
        **change,
    }


def test_v22_the_calculated_limit(doc):
    assert problems(_limit(doc)) == []
    assert problems(_limit(doc, limit="270000", highest_stocks="0.60")) == []  # equal is within
    assert any("limit of" in p for p in problems(_limit(doc, limit="269999")))
    # A past sale takes one step of 5 points off: 60% is still allowed from 65%, and not from 60%.
    assert problems(_limit(doc, sold_in_fall=True)) == []
    found = problems(_limit(doc, sold_in_fall=True, highest_stocks="0.60"))
    assert len(found) == 1 and "more than the 55.0% allowed after the step" in found[0]
    assert any("has no row in saa" in p for p in problems(_limit(doc, stock_classes=["tulips"])))


def test_v22_an_exception_is_signed_approved_and_bounded(doc):
    over = {"limit": "244000", "highest_stocks": "0.45"}
    assert len(problems(_limit(doc, **over))) == 2
    assert problems(_limit(doc, **over, exception=_exception())) == []
    assert any("no exception is needed" in p for p in problems(_limit(doc, exception=_exception())))
    small = _exception(amount="269999")
    assert any("exception.amount" in p for p in problems(_limit(doc, **over, exception=small)))
    large = _exception(amount="600001")
    assert any("above capacity_base" in p for p in problems(_limit(doc, **over, exception=large)))
    early = _exception(approved_on=ips.dt.date(2025, 12, 4))
    assert any("before the client signed" in p for p in problems(_limit(doc, **over, exception=early)))
    _limit(doc, **over, exception=_exception(approved_by="AB"))["document"]["prepared_by"] = "AB"
    assert any("cannot be the person who prepared" in p for p in problems(doc))
    unsigned = {k: v for k, v in _exception().items() if k in ("amount", "reason")}
    found = ips.final_problems(_limit(doc, **over, exception=unsigned))
    assert sum("risk.loss.exception" in p for p in found) == 3


def test_v22_each_schema_has_its_own_limit(doc):
    stated = _losses(doc)
    stated["schema"] = "ips/1.3"  # a stated loss is no longer enough
    assert any("risk.loss.limit: required" in p for p in problems(stated))
    assert any("risk.loss.accepted: not used" in p for p in problems(stated))
    _limit(doc)["schema"] = "ips/1.2"
    assert any("risk.loss.limit: not used" in p for p in problems(doc))


def test_t4_shows_where_the_limit_came_from(doc):
    rows = {r[0]: r for r in ips.risk_rows(_limit(doc, sold_in_fall=True, exception=_exception()))}
    assert rows["Loss limit, calculated from the plan"][1] == ips.money("300000")
    assert "Lower income" in rows["Loss limit, calculated from the plan"][2]
    assert rows["Most in stocks allowed"][1] == "60.0%"
    assert "approved by The CCO" in rows["Exception above the limit"][2]
    assert "Largest loss the client accepts" not in rows


def test_the_new_risk_fields_need_schema_1_1(doc):
    assert doc["schema"] == "ips/1.0"  # a file from an earlier version still reads
    _losses(doc)["schema"] = "ips/1.0"
    assert has(problems(doc), "V21")


def test_t4_shows_the_score_and_the_losses(doc):
    rows = {r[0]: r for r in ips.risk_rows(_losses(_scored(doc)))}
    assert rows["Questionnaire: Owner A"][1] == "53 of 100, average"
    assert rows["Worst past fall of the strategic allocation"][1].startswith(ips.money("270000"))


# ── the candidate mixes, V23, and the review, V24 ───────────────────────────────────────────

MIXES = {  # name: (stocks, bonds, cash), volatility, worst fall
    "40/55/5": (("0.40", "0.55", "0.05"), "0.09", "0.20"),
    "60/35/5": (("0.60", "0.35", "0.05"), "0.13", "0.27"),
    "80/15/5": (("0.80", "0.15", "0.05"), "0.18", "0.42"),
}
PROXY = {"us_equity": "0.085", "us_bonds": "0.045", "cash": "0.035"}  # the sample's supplied returns


@pytest.fixture
def mixes(doc, tmp_path):
    """The sample with three mixes; its SAA is the middle one. Returns the document and its folder."""
    base = tmp_path / "ips"
    shutil.copytree(FIX, base)
    template = json.loads((FIX / "evidence" / "frontier.json").read_text(encoding="utf-8"))
    rows = []

    def cite(name: str, body: dict) -> dict:
        (base / name).write_text(json.dumps(body), encoding="utf-8")
        return {"file": name, "sha256": ips.sha256_of(base / name)}

    for n, (name, (weights, volatility, fall)) in enumerate(MIXES.items()):
        by_class = dict(zip(PROXY, weights, strict=True))
        run = copy.deepcopy(template)
        run["data"]["current"] = {
            "expected_return": str(sum(Decimal(w) * Decimal(PROXY[c]) for c, w in by_class.items())),
            "volatility": volatility,
        }
        answer = {"worst_fall": fall, "from": "2007-10", "to": "2009-02"}
        rows.append(
            {
                "name": name,
                "weights": by_class,
                "frontier": cite(f"f{n}.json", run),
                "fall": cite(f"d{n}.json", answer),
            }
        )
    _losses(doc)["schema"] = "ips/1.2"
    doc["allocation"]["candidates"] = rows
    return doc, base


def test_the_sample_mixes_match_the_saa(doc):
    assert {r["class"]: r["target"] for r in doc["saa"]} == dict(zip(PROXY, MIXES["60/35/5"][0], strict=True))


def test_v23_the_mixes_side_by_side(mixes):
    doc, base = mixes
    assert ips.validate(doc, base) == []
    rows = {r[0]: r for r in ips.candidate_rows(doc, ips.read_candidates(doc, base))}
    assert list(rows) == ["40/55/5", "60/35/5 (chosen)", "80/15/5"]
    # Compound: 0.0605 - 0.09²/2 = 0.05645, 0.0685 - 0.13²/2 = 0.06005; the sample requires 0.0612.
    # The range: 1.05645 x e^(-/+ 1.645 x 0.09 / sqrt(10)) - 1 is 0.8% and 10.7%.
    assert [r[5].split(" (")[0] for r in rows.values()] == ["5.6%", "6.0%", "6.0%"]
    assert rows["40/55/5"][5] == "5.6% (0.8% to 10.7%)"
    assert rows["60/35/5 (chosen)"][5] == "6.0% (-0.9% to 13.4%)"
    assert [r[6] for r in rows.values()] == ["No", "No", "No"]
    assert [r[2] for r in rows.values()] == ["20.0%, $200,000", "27.0%, $270,000", "42.0%, $420,000"]
    assert [r[3] for r in rows.values()] == ["Within", "Within", "Exceeds"]
    assert [r[4] for r in rows.values()] == ["Within", "Within", "Only if nothing else goes wrong"]


def test_v23_more_risk_than_the_goals_need_has_a_reason(mixes, monkeypatch):
    doc, base = mixes
    found = ips.read_candidates(doc, base)
    for m in found:
        m["reaches"] = True
    monkeypatch.setattr(ips, "read_candidates", lambda *_: found)
    assert any("40/55/5 also reaches" in p for p in ips.candidate_problems(doc, base))
    doc["allocation"]["choice_reason"] = "The extra growth helps if their pay disappoints."
    assert ips.candidate_problems(doc, base) == []
    found[1]["reaches"] = False  # a chosen mix that falls short is T-12's business
    del doc["allocation"]["choice_reason"]
    assert ips.candidate_problems(doc, base) == []


def test_v23_refuses_a_mix_that_does_not_hold_together(mixes):
    doc, base = mixes
    first, chosen = doc["allocation"]["candidates"][0], doc["allocation"]["candidates"][1]
    first["weights"]["cash"] = "0.10"
    assert any("sum to exactly 1" in p for p in ips.validate(doc, base))
    first["weights"] |= {"us_equity": "0.35", "cash": "0.10"}  # whole, but not the run's weights
    assert any("was it another mix" in p for p in ips.validate(doc, base))
    first["weights"] = {"gold": "1"}
    assert any("gold has no row" in p for p in ips.validate(doc, base))
    first["weights"] = dict(chosen["weights"])
    first["frontier"] = chosen["frontier"]
    assert any("exactly one must have" in p for p in ips.validate(doc, base))


def test_the_mixes_are_set_against_the_calculated_limit(mixes):
    doc, base = mixes
    _limit(doc, sold_in_fall=True)
    assert ips.validate(doc, base) == []
    rows = [r[3] for r in ips.candidate_rows(doc, ips.read_candidates(doc, base))]
    assert rows == ["Within", "Within", "Exceeds"]
    doc["risk"]["loss"]["highest_stocks"] = "0.85"  # the 80% mix is over the limit in dollars
    assert any("highest_stocks: 80/15/5" in p for p in ips.validate(doc, base))


def test_v23_the_chosen_fall_is_the_one_recorded(mixes):
    doc, base = mixes
    doc["risk"]["loss"]["worst_fall"] = "0.25"
    assert any("risk.loss.worst_fall" in p for p in ips.validate(doc, base))


def test_returns_on_another_basis_are_not_tested(mixes):
    doc, base = mixes
    del doc["implementation"], doc["provenance"]["implementation"]
    rows = ips.candidate_rows(doc, ips.read_candidates(doc, base))
    assert {(r[5], r[6]) for r in rows} == {("Not tested", "Not tested")}


def test_a_candidate_file_that_changed_is_refused(mixes):
    doc, base = mixes
    (base / "d0.json").write_text("{}", encoding="utf-8")
    assert has(ips.validate(doc, base), "V15")


def test_the_document_shows_the_mixes_and_the_review(mixes):
    doc, base = mixes
    doc["document"] |= {"prepared_by": "AB", "reviewed_by": "AB", "reviewed_on": ips.dt.date(2026, 1, 2)}
    text = ips.to_markdown(ips.build_model(doc, "0" * 64, base, None))
    assert "T-21. The mixes considered" in text and "| 60/35/5 (chosen) |" in text
    assert "| Reviewed by | AB, 2026-01-02 |" in text


def test_a_final_1_2_file_holds_the_comparison_and_the_review(mixes):
    doc, base = mixes
    d = doc["document"]
    d |= {"status": "final", "approved_on": ips.dt.date(2026, 1, 5)}
    for entry in doc["provenance"].values():
        entry["decided_by"] = "owner"
    found = ips.validate(doc, base)
    assert {p.split(":")[0] for p in found} == {
        "V24 document.prepared_by",
        "V24 document.reviewed_by",
        "V24 document.reviewed_on",
        "V24 document.sop_version",
        "V21 risk.questionnaire_note",
    }
    d |= {"prepared_by": "AB", "reviewed_by": "AB", "sop_version": "IPS SOP 1.0"}
    doc["risk"]["questionnaire_note"] = "Both owners declined."
    d["reviewed_on"] = d["prepared_on"]
    assert [p for p in ips.validate(doc, base) if "later day" in p]
    d["reviewed_on"] = d["prepared_on"] + ips.dt.timedelta(days=1)
    assert ips.validate(doc, base) == []
    del doc["risk"]["loss"], doc["allocation"]["candidates"][2]
    found = ips.validate(doc, base)
    assert has(found, "V22") and has(found, "V23")


def test_a_goals_based_final_cites_its_plan(mixes):
    doc, _ = mixes
    doc["return_objective"]["derivation"]["method"] = "goals"
    assert any("document.plan" in p for p in ips.final_problems(doc))


def test_the_1_2_fields_need_schema_1_2(mixes):
    doc, base = mixes
    doc["schema"] = "ips/1.1"
    doc["document"]["prepared_by"] = "AB"
    found = ips.validate(doc, base)
    assert has(found, "V23") and has(found, "V24")


# ── the figures shared with the plan, D7 and V25 ────────────────────────────────────────────

PLAN = REPO / "tests" / "fixtures" / "wealth_planning" / "plan" / "plan-sample.toml"
CMA_HEAD = (
    "class_code,origin_date,horizon_years,exp_return_geo,exp_return_arith,inflation_assumption,"
    "model_name,model_version,run_id,series_code"
)
SERIES = {"us_equity": "building_block", "intl_developed": "payout_growth", "emerging": "payout_growth"}


def cma_text(classes: dict[str, str], origin="2026-11-30", inflation="0.02", version="1", **series) -> str:
    """Rows shaped like `duk forecast cma --csv`, with invented figures."""
    named = SERIES | series
    rows = [
        f"{c},{origin},{years},{Decimal(a) - Decimal('0.01')},{a},{inflation},placeholder,{version},r1,"
        f"ac_cma_{named.get(c, 'yield_rolldown')}"
        for c, a in classes.items()
        for years in ("3", "10")
    ]
    return "\n".join([CMA_HEAD, *rows]) + "\n"


@pytest.fixture
def planned(doc, tmp_path):
    """The sample IPS on the sample plan's date, value and costs, with fafnir-shaped assumptions."""
    base = tmp_path / "ips"
    shutil.copytree(FIX, base)
    shutil.copy(PLAN, base / "plan.toml")
    (base / "fafnir.csv").write_text(cma_text(PROXY), encoding="utf-8")
    doc["schema"] = "ips/1.2"
    doc["document"]["plan"] = {"file": "plan.toml", "sha256": ips.sha256_of(base / "plan.toml")}
    as_of = ips.dt.date(2026, 11, 30)
    doc["return_objective"]["derivation"] |= {
        "as_of": as_of,
        "portfolio_value": "960000",
        "inflation": "0.020",
        "costs": "0.007",
    }
    doc["allocation"]["cma"] = {
        "file": "fafnir.csv",
        "source": "placeholder",
        "as_of": as_of,
        "sha256": ips.sha256_of(base / "fafnir.csv"),
    }
    # Less 0.006 of fee, 0.001 of fund costs and 0.004 of tax drag.
    lines = ["symbol,expected_return", "EQTF,0.074", "BNDF,0.034", "BILF,0.024"]
    (base / "expected.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    doc["implementation"]["expected_returns"] |= {"file": "expected.csv", "as_of": as_of}
    return doc, base


def test_v25_the_shared_figures_agree(planned):
    assert ips.plan_problems(*planned) == []


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("as_of", ips.dt.date(2026, 10, 31)),
        ("portfolio_value", "950000"),
        ("inflation", "0.025"),
        ("costs", "0.006"),
    ],
)
def test_v25_a_difference_from_the_plan_is_refused(planned, key, value):
    doc, base = planned
    doc["return_objective"]["derivation"][key] = value
    assert [p for p in ips.validate(doc, base) if p.startswith(f"V25 return_objective.derivation.{key}:")]


def test_v25_the_returns_are_the_assumptions_less_the_plans_costs(planned):
    doc, base = planned
    (base / "expected.csv").write_text("symbol,expected_return\nEQTF,0.085\nBNDF,0.034\nBILF,0.024\n")
    assert any("less the plan's costs" in p for p in ips.plan_problems(doc, base))
    (base / "expected.csv").unlink()
    assert any(p.startswith("V25") for p in ips.plan_problems(doc, base))


def test_v25_leaves_an_owners_own_assumptions_alone(planned):
    doc, base = planned
    doc["allocation"]["cma"]["file"] = "cma.csv"
    assert ips.plan_problems(doc, base) == []


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"inflation": "0.03"}, "inflation"),
        ({"origin": "2026-10-31"}, "the plan used"),
        ({"version": "2"}, "the plan used"),
    ],
)
def test_d7_refuses_assumptions_the_plan_did_not_use(planned, change, says):
    doc, base = planned
    (base / "fafnir.csv").write_text(cma_text(PROXY, **change), encoding="utf-8")
    with pytest.raises(ips.IpsError, match=says):
        ips.expected_returns(doc, ips.read_plan(doc, base), base / "fafnir.csv")


def test_d7_refuses_old_assumptions_and_a_class_without_one(planned):
    doc, base = planned
    shared = ips.read_plan(doc, base) | {"origin": None}
    (base / "fafnir.csv").write_text(cma_text(PROXY, origin="2026-07-31"), encoding="utf-8")
    assert ips.expected_returns(doc, shared, base / "fafnir.csv")["origin"] == ips.dt.date(2026, 7, 31)
    (base / "fafnir.csv").write_text(cma_text(PROXY, origin="2026-06-30"), encoding="utf-8")
    with pytest.raises(ips.IpsError, match="from that date to 2026-10-31"):
        ips.expected_returns(doc, shared, base / "fafnir.csv")
    (base / "fafnir.csv").write_text(cma_text({"us_equity": "0.085", "cash": "0.035"}), encoding="utf-8")
    with pytest.raises(ips.IpsError, match="us_bonds"):
        ips.expected_returns(doc, shared, base / "fafnir.csv")


def test_expected_writes_the_file_and_what_to_paste(planned, capsys):
    _, base = planned
    sha = ips.sha256_of(base / "plan.toml")
    text = (base / "ips-sample.toml").read_text(encoding="utf-8").replace("ips/1.0", "ips/1.2")
    text = text.replace("[document]\n", f'[document]\nplan = {{ file = "plan.toml", sha256 = "{sha}" }}\n', 1)
    (base / "ips.toml").write_text(text, encoding="utf-8")
    out = base / "written.csv"
    args = ["expected", str(base / "ips.toml"), "--cma", str(base / "fafnir.csv"), "--out", str(out)]
    assert ips.main(args) == 0
    assert ips.read_supplied(out) == ips.read_supplied(base / "expected.csv")
    pasted = tomllib.loads(capsys.readouterr().out)
    assert pasted["allocation"]["cma"]["sha256"] == ips.sha256_of(base / "fafnir.csv")
    found: list[str] = []
    ips.check_table(ips.SPEC["allocation"]["of"]["cma"]["of"], pasted["allocation"]["cma"], "", found)
    exp = pasted["implementation"]["expected_returns"]
    ips.check_table(ips.SPEC["implementation"]["of"]["expected_returns"]["of"], exp, "", found)
    assert found == [] and exp["file"] == "written.csv"


# ── the building blocks (M.11, M.12, D8 to D10) ──────────────────────────────────────────────────────

BLOCKS = SKILL / "assets" / "building-blocks-template.toml"
# What fafnir gives today: a return for three of the nine classes, and a blank one for a fourth.
FAFNIR = {"us_equity": "0.085", "ust_intermediate": "0.045", "cash": "0.035"}
BORROWED = {
    "intl_developed": "us_equity",
    "emerging": "us_equity",
    "us_core_bonds": "ust_intermediate",
    "tips": "ust_intermediate",
    "municipal": "ust_intermediate",
    "commodities": "cash",
}


@pytest.fixture
def blocks() -> dict:
    return ips.load(BLOCKS)[0]


def test_the_building_blocks_template_is_valid(blocks):
    assert ips.blocks_problems(blocks) == []
    assert [r["proxy"] for r in blocks["class"]] == [
        *("VTI", "EFA", "EEM", "IEI", "AGG", "BIL"),
        *("TIP", "MUB", "DBC"),
    ]


def _no_cash(blocks: dict) -> None:
    _row(blocks, "cash")["reference"] = "0"
    _row(blocks, "us_core_bonds")["reference"] = "0.20"


def _row(blocks: dict, name: str) -> dict:
    return next(r for r in blocks["class"] if r["class"] == name)


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda b: _row(b, "emerging").update(proxy="EFA"), "B1 "),
        (lambda b: b.update(step="0.03"), "B2 "),
        (lambda b: _row(b, "emerging").update(reference="0.06"), "B3 "),
        (lambda b: _no_cash(b), "B3 "),
        (lambda b: _row(b, "tips").update(reference="0.10"), "B4 "),
        (lambda b: _row(b, "tips").update(replaces="commodities"), "B4 "),
        (lambda b: _row(b, "us_core_bonds").pop("borrows_why"), "B5 "),
        (lambda b: _row(b, "us_core_bonds").update(borrows="us_core_bonds"), "B5 "),
        (lambda b: _row(b, "emerging").update(max_share="0.05"), "B6 "),
        (lambda b: _row(b, "us_equity").update(min_share="0.70"), "B6 "),
        (lambda b: b["document"].update(status="final"), "B7 "),
        (lambda b: b["optimizer"].update(view_confidence="1"), "B8 "),
        (lambda b: b["optimizer"].update(risk_aversion="0"), "B8 "),
        (lambda b: _row(b, "emerging").pop("forecast_series"), "B9 "),
        (lambda b: b.pop("optimizer"), "optimizer: required"),
        (lambda b: b["document"].update(owner="x"), "document.owner: not a key of building-blocks/1.0"),
    ],
)
def test_building_blocks_that_do_not_hold_together(blocks, change, says):
    change(blocks)
    assert any(p.startswith(says) for p in ips.blocks_problems(blocks))


@pytest.mark.parametrize(
    ("stocks", "weights"),
    [
        # US, developed, emerging, Treasuries, core bonds, cash: divided as the reference mix is.
        ("0.40", "25 10 5 30 25 5"),
        ("0.45", "30 10 5 30 20 5"),
        ("0.50", "35 10 5 25 20 5"),
        ("0.60", "40 15 5 20 15 5"),
        ("0.05", "5 0 0 50 40 5"),
        # Emerging stocks have the largest remainder, but 5% would be a fifth of the stocks.
        ("0.25", "20 5 0 40 30 5"),
        ("0.95", "65 25 5 0 0 5"),
    ],
)
def test_d9_a_mix_by_hand(blocks, stocks, weights):
    got = ips.build_mix(blocks, Decimal(stocks), Decimal("0.05"), {})
    want = [Decimal(w) / 100 for w in weights.split()]
    assert [got.get(r["class"], 0) for r in blocks["class"][:6]] == want
    assert sum(got.values()) == 1


def test_d9_a_class_for_a_purpose_replaces_the_one_named(blocks):
    hold = {"commodities": Decimal("0.05"), "municipal": Decimal("0.20")}
    got = ips.build_mix(blocks, Decimal("0.50"), Decimal("0.05"), hold)
    assert got["us_equity"] == Decimal("0.30") and "us_core_bonds" not in got
    assert sum(got.values()) == 1


@pytest.mark.parametrize(
    ("stocks", "hold", "says"),
    [
        ("0.42", {}, "multiple"),
        ("1", {}, "up to 1"),
        ("0.50", {"commodities": "0.10"}, "over the most"),
        ("0.50", {"tips": "0.25"}, "holds less than"),
        ("0.50", {"emerging": "0.05"}, "for a purpose"),
        ("0.50", {"gold": "0.05"}, "for a purpose"),
    ],
)
def test_d9_refuses_a_mix_outside_the_policy(blocks, stocks, hold, says):
    with pytest.raises(ips.IpsError, match=says):
        held = {k: Decimal(v) for k, v in hold.items()}
        ips.build_mix(blocks, Decimal(stocks), Decimal("0.05"), held)


def test_d8_borrows_only_what_fafnir_lacks(blocks, tmp_path):
    cma = tmp_path / "fafnir.csv"
    blank = "tips,2026-11-30,3,,,0.02,placeholder,1,r1\ntips,2026-11-30,10,,,0.02,placeholder,1,r1\n"
    cma.write_text(cma_text(FAFNIR | {"commodities": "0.05"}) + blank, encoding="utf-8")
    text, loans = ips.fill_assumptions(blocks, cma)
    assert loans == {k: v for k, v in BORROWED.items() if k != "commodities"}
    filled = tmp_path / "cma.csv"
    filled.write_text(text, encoding="utf-8")
    rows = {(r["class_code"], r["horizon_years"]): r for r in ips._csv_rows(filled)}
    assert len(rows) == 2 * len(blocks["class"])
    assert rows["tips", "10"]["exp_return_arith"] == "0.045"
    assert rows["commodities", "10"]["exp_return_arith"] == "0.05"
    assert ips.borrowed(filled) == loans and ips.borrowed(cma) == {}
    with pytest.raises(ips.IpsError, match="already filled"):
        ips.fill_assumptions(blocks, filled)


def test_d8_refuses_a_class_with_nothing_to_borrow(blocks, tmp_path):
    cma = tmp_path / "fafnir.csv"
    cma.write_text(cma_text({k: FAFNIR[k] for k in ("us_equity", "cash")}), encoding="utf-8")
    with pytest.raises(ips.IpsError) as refused:
        ips.fill_assumptions(blocks, cma)
    assert "ust_intermediate: fafnir gives no expected return" in str(refused.value)
    assert "us_core_bonds: borrows from ust_intermediate, which has no expected return either" in str(
        refused.value
    )


def test_d7_refuses_a_blank_return_in_words(planned):
    doc, base = planned
    text = cma_text(PROXY).replace("us_bonds,2026-11-30,10,0.035,0.045", "us_bonds,2026-11-30,10,,")
    (base / "fafnir.csv").write_text(text, encoding="utf-8")
    with pytest.raises(ips.IpsError, match="no 10-year return for us_bonds.*`assumptions`"):
        ips.expected_returns(doc, ips.read_plan(doc, base), base / "fafnir.csv")


def _core_bonds(doc: dict) -> None:
    """Name the sample's bond class by fafnir's code."""
    for row in doc["saa"]:
        row["class"] = row["class"].replace("us_bonds", "us_core_bonds")
    for mix in doc["allocation"].get("candidates", []):
        mix["weights"] = {k.replace("us_bonds", "us_core_bonds"): w for k, w in mix["weights"].items()}


def test_v25_accepts_a_borrowed_return_and_names_it(planned, capsys):
    doc, base = planned
    _core_bonds(doc)
    (base / "own.csv").write_text(cma_text(FAFNIR), encoding="utf-8")
    args = ["assumptions", "--blocks", str(BLOCKS), "--cma", str(base / "own.csv")]
    assert ips.main([*args, "--out", str(base / "fafnir.csv")]) == 0
    assert json.loads(capsys.readouterr().out)["borrowed"] == BORROWED
    out = ips.expected_returns(doc, ips.read_plan(doc, base), base / "fafnir.csv")
    assert out["borrowed"] == "us core bonds from ust intermediate"
    doc["allocation"]["cma"]["sha256"] = ips.sha256_of(base / "fafnir.csv")
    assert ips.plan_problems(doc, base) == []


def test_t21_says_a_municipal_return_is_understated(mixes):
    doc, base = mixes
    doc["allocation"]["candidates"][0]["weights"]["municipal"] = "0.05"
    (base / "own.csv").write_text(cma_text(FAFNIR | {"municipal": "0.04"}), encoding="utf-8")
    doc["allocation"]["cma"]["file"] = "own.csv"
    shutil.copy(PLAN, base / "plan.toml")
    doc["document"]["plan"] = {"file": "plan.toml", "sha256": ips.sha256_of(base / "plan.toml")}
    assert "municipal bonds included" in ips.borrowed_note(doc, base)
    plan = base / "plan.toml"
    text = plan.read_text(encoding="utf-8")
    line = next(x for x in text.splitlines() if x.startswith("tax_drag"))
    plan.write_text(text.replace(line, 'tax_drag = "0"'), encoding="utf-8")
    doc["document"]["plan"]["sha256"] = ips.sha256_of(plan)
    assert ips.borrowed_note(doc, base) == ""


def test_t21_marks_a_borrowed_return(mixes, blocks):
    doc, base = mixes
    _core_bonds(doc)
    assert ips.borrowed_note(doc, base) == ""
    (base / "own.csv").write_text(cma_text(FAFNIR), encoding="utf-8")
    text, _ = ips.fill_assumptions(blocks, base / "own.csv")
    (base / "filled.csv").write_text(text, encoding="utf-8")
    doc["allocation"]["cma"]["file"] = "filled.csv"
    text = ips.to_markdown(ips.build_model(doc, "0" * 64, base, None))
    assert "the assumptions give none: us core bonds from ust intermediate." in text


def test_the_mixes_command_writes_a_script_that_measures_them(tmp_path, capsys):
    """The script runs against stand-ins for duk, bmk and po, and what it prints reads as candidates."""
    out, bin_ = tmp_path / "mixes", tmp_path / "bin"
    command = ["mixes", "--blocks", str(BLOCKS), "--cash", "0.05", "--as-of", "2026-01-31"]
    command += ["--start", "2016-01-29", "--out", str(out), "--stocks"]
    assert ips.main([*command, "0.50", "0.40"]) == 0
    shown = capsys.readouterr().out
    assert "| stocks-50 | 35% | 10% | 5% | 25% | 20% | 5% |" in shown and "draft" in shown
    assert "no forecast was used" in shown
    bin_.mkdir()
    for tool in ("duk", "bmk", "po"):
        (bin_ / tool).write_text(f'#!/bin/sh\necho "{tool} $*" >>"{tmp_path}/calls"\necho "{{}}"\n')
        (bin_ / tool).chmod(0o755)
    (tmp_path / "plan_tool.py").write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))\n")
    env = {"PATH": f"{bin_}:/usr/bin:/bin", "PLAN_TOOL": str(tmp_path / "plan_tool.py")}
    subprocess.run([out / "measure.sh"], env=env, check=True, capture_output=True, text=True)
    calls = (tmp_path / "calls").read_text().splitlines()
    assert sum(c.startswith("duk ph ") for c in calls) == 6
    assert any("reconstitute VTI=0.35 EFA=0.10 EEM=0.05 IEI=0.25 AGG=0.20 BIL=0.05" in c for c in calls)
    assert sum(c.startswith("po ") and "--expected historical" in c for c in calls) == 2
    fall = json.loads((out / "stocks-40.fall.json").read_text())
    assert fall[:3] == ["fall", "--mix", "prices/VTI.csv=0.25"]
    found: list[str] = []
    rows = tomllib.loads((out / "candidates.toml").read_text())["allocation"]["candidates"]
    ips.check_value(ips.SPEC["allocation"]["of"]["candidates"], rows, "candidates", found)
    assert found == [] and [r["name"] for r in rows] == ["stocks-40", "stocks-50"]
    assert rows[0]["fall"]["sha256"] == ips.sha256_of(out / "stocks-40.fall.json")


def _optimize(out: Path, cma: Path, *stocks: str, us: str | None = "0.085") -> int:
    """`us` is the US return without the valuation term, which `duk` serves in a file of its own."""
    files = [str(cma)]
    if us:
        exval = cma.with_name("exval.csv")
        exval.write_text(cma_text({"us_equity": us}, us_equity="building_block_exval"), encoding="utf-8")
        files.append(str(exval))
    args = ["optimize", "--blocks", str(BLOCKS), "--cma", *files, "--cash", "0.05", "--out", str(out)]
    return ips.main([*args, "--start", "2007-06-29", "--as-of", "2026-11-30", "--stocks", *stocks])


def _answer(folder: Path, blocks: dict, name: str, targets: dict[str, str], **change) -> None:
    """What po writes for one mix, as far as `mixes` reads it."""
    proxies = [r["proxy"] for r in blocks["class"][:6]]
    data = {
        "book": {"as_of": "2026-11-30"},
        "objective": {
            "name": "robust_mean_variance",
            "parameters": {"risk_aversion": "2.5", "robust_confidence": "0.5"},
        },
        "black_litterman": {
            "views": [{"confidence": "0.5"}],
            "prior": {
                "weights": [{"asset": r["proxy"], "weight": r["reference"]} for r in blocks["class"][:6]]
            },
            "posterior_covariance": {
                "assets": proxies,
                "matrix": [["0.04" if i == j else "0" for j in range(6)] for i in range(6)],
            },
        },
        "hashes": {
            "views": ips.sha256_of(folder / "views.toml"),
            "constraints": ips.sha256_of(folder / f"{name}.limits.toml"),
        },
        "diagnostics": {"status": "optimal"},
        "rows": [{"asset": p, "target": targets[p]} for p in proxies],
    }
    path = folder / f"{name}.optimize.json"
    path.write_text(json.dumps({"data": data | change, "warnings": []}), encoding="utf-8")


def test_d10_the_forecasts_become_views_inside_the_firm_limits(tmp_path, capsys):
    (tmp_path / "own.csv").write_text(cma_text(FAFNIR | {"emerging": "0.095"}), encoding="utf-8")
    args = ["assumptions", "--blocks", str(BLOCKS), "--cma", str(tmp_path / "own.csv")]
    assert ips.main([*args, "--out", str(tmp_path / "cma.csv")]) == 0
    out = tmp_path / "mixes"
    assert _optimize(out, tmp_path / "cma.csv", "0.50", "0.05", us="0.095") == 0
    shown = capsys.readouterr().out
    # The US view is the series the building blocks name, 9.5%, and not the 8.5% duk serves by default.
    assert "| us equity | 6.00% | Not given | ac_cma_building_block_exval |" in shown
    # A borrowed return is not a forecast, so the optimizer gets no view of that class.
    assert "| intl developed | None: inferred from the reference mix |" in shown
    views = tomllib.loads((out / "views.toml").read_text(), parse_float=Decimal)["view"]
    assert {v["asset"]: v["return"] for v in views} == {
        "VTI": Decimal("0.06"),
        "EEM": Decimal("0.06"),
        "IEI": Decimal("0.01"),
    }
    limits = tomllib.loads((out / "stocks-50.limits.toml").read_text(), parse_float=Decimal)
    low, high = limits["box"]["min_by_asset"], limits["box"]["max_by_asset"]
    # Half of 50% and of 45% round up, 15% of 50% and 75% of 45% round down: whole steps, by hand.
    assert (low["VTI"], low["IEI"], high["EEM"], high["IEI"]) == tuple(
        map(Decimal, ("0.25", "0.25", "0.05", "0.30"))
    )
    assert [(g["name"], g["min"], g["max"]) for g in limits["group"]] == [
        ("stocks", Decimal("0.50"), Decimal("0.50")),
        ("bonds", Decimal("0.45"), Decimal("0.45")),
        ("cash", Decimal("0.05"), Decimal("0.05")),
    ]
    script = (out / "optimize.sh").read_text()
    assert "VTI=0.4 EFA=0.15 EEM=0.05 IEI=0.2 AGG=0.15 BIL=0.05" in script.replace("0.40", "0.4").replace(
        "0.20", "0.2"
    )
    assert "--months 233" in script and "--objective robust_mean_variance" in script


def test_d10_refuses_forecasts_it_cannot_use(tmp_path, capsys):
    cma = tmp_path / "cma.csv"
    for returns, says in (
        ({"us_equity": "0.085"}, "no 10-year return for cash"),
        ({"cash": "0.035"}, "any class"),
        (FAFNIR, "no ac_cma_building_block_exval for us_equity"),
    ):
        cma.write_text(cma_text(returns), encoding="utf-8")
        us = "0.085" if "cash" not in returns else None
        assert _optimize(tmp_path / "out", cma, "0.50", us=us) == ips.EXIT_VALIDATION
        assert says in capsys.readouterr().err
    cma.write_text(cma_text(FAFNIR).replace("2026-11-30", "2026-06-30"), encoding="utf-8")
    assert _optimize(tmp_path / "out", cma, "0.50") == ips.EXIT_VALIDATION
    assert "more than one date, model or run" in capsys.readouterr().err
    args = ["optimize", "--blocks", str(BLOCKS), "--cma", str(cma), "--cash", "0.05", "--out", str(tmp_path)]
    old = cma_text(FAFNIR, "2026-06-30", us_equity="building_block_exval")
    cma.write_text(old, encoding="utf-8")
    args += ["--start", "2007-06-29", "--as-of", "2026-11-30", "--stocks", "0.50"]
    assert ips.main(args) == ips.EXIT_VALIDATION
    assert "from that date to 2026-10-31" in capsys.readouterr().err


def _forecast_risk(folder: Path, *without: str, **about) -> list[str]:
    """Returns with volatilities, and the correlations of the same run, as `duk` writes each."""
    vol = {"us_equity": "0.2", "intl_developed": "0.21", "emerging": "0.26", "ust_intermediate": "0.04"}
    vol |= {"us_core_bonds": "0.05", "municipal": "0.05", "cash": "0.01"}
    head, *rows = cma_text(dict.fromkeys(vol, "0.05"), us_equity="building_block_exval").splitlines()
    lines = [f"{head},volatility", *(f"{r},{vol[r.split(',')[0]]}" for r in rows)]
    (folder / "cma.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    codes = [k for k in (*vol, "reits") if k != "cash" and k not in without]
    lineage = {"origin_date": "2026-11-30", "run_ids": ["r1"], "n_months": 200, "units": "correlation"}
    data = {
        "provenance": lineage | {"series_code": "ac_cov_lw"} | about,
        "rows": [{"class_code": a} | {b: 1.0 if a == b else 0.25 for b in codes} for a in codes],
    }
    (folder / "correlation.json").write_text(json.dumps(data), encoding="utf-8")
    files = ["--cma", str(folder / "cma.csv"), "--correlation", str(folder / "correlation.json")]
    return ["optimize", *COMMON, *files, "--start", "2007-06-29", "--out", str(folder / "mixes")]


COMMON = ["--blocks", str(BLOCKS), "--cash", "0.05", "--as-of", "2026-11-30", "--stocks", "0.50"]


def test_d11_the_volatility_forecast_reaches_the_optimizer_and_the_measurements(blocks, tmp_path, capsys):
    out, measured = tmp_path / "mixes", tmp_path / "measured"
    assert ips.main(_forecast_risk(tmp_path)) == 0
    given = tomllib.loads((out / "covariance.toml").read_text(), parse_float=Decimal)
    assert given["assets"] == ["VTI", "EFA", "EEM", "IEI", "AGG", "MUB"] and given["riskless"] == ["BIL"]
    assert given["matrix"][0] == [1, *[Decimal("0.25")] * 5]
    assert given["volatilities"]["VTI"] == Decimal("0.2")
    script = (out / "optimize.sh").read_text()
    # 200 months of correlations: tau is 1/200. No price history is asked for.
    assert "--covariance-file covariance.toml --tau 0.005000" in script and "--months" not in script

    targets = dict(VTI="0.2631", EFA="0.1869", EEM="0.0500", IEI="0.2701", AGG="0.1799", BIL="0.0500")
    command = ["mixes", *COMMON, "--optimized", str(out), "--start", "2016-12-30", "--out", str(measured)]
    _answer(out, blocks, "stocks-50", targets)
    # An answer from past prices is not the run that was asked for.
    assert ips.main(command) == ips.EXIT_VALIDATION
    assert "another volatility forecast" in capsys.readouterr().err
    path = out / "stocks-50.optimize.json"
    answer = json.loads(path.read_text(encoding="utf-8"))
    answer["data"]["hashes"]["covariance"] = ips.sha256_of(out / "covariance.toml")
    path.write_text(json.dumps(answer), encoding="utf-8")
    assert ips.main(command) == 0
    assert (measured / "covariance.toml").read_text() == (out / "covariance.toml").read_text()
    assert "history+=(--covariance supplied" in (measured / "measure.sh").read_text()
    # Commodities have no volatility in these forecasts, so a mix that holds them cannot be measured.
    assert ips.main([*command, "--hold", "commodities=0.05"]) == ips.EXIT_VALIDATION
    assert "no volatility forecast for commodities" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("without", "about", "says"),
    [
        (
            (),
            {"units": "annual covariance of log returns (monthly x 12)"},
            "save it again with --correlation",
        ),
        ((), {"run_ids": ["r2"]}, "but the returns are from run r1"),
        ((), {"origin_date": "2026-10-30"}, "but the returns are from run r1 of 2026-11-30"),
        (("emerging",), {}, "no volatility or no correlation for emerging"),
    ],
)
def test_d11_refuses_correlations_that_do_not_match_the_returns(tmp_path, capsys, without, about, says):
    assert ips.main(_forecast_risk(tmp_path, *without, **about)) == ips.EXIT_VALIDATION
    assert says in capsys.readouterr().err


def test_a_past_average_is_not_a_forecast(blocks, tmp_path):
    cma = tmp_path / "cma.csv"
    cma.write_text(cma_text(FAFNIR, cash="trailing"), encoding="utf-8")
    for use in (
        lambda: ips.fill_assumptions(blocks, cma),
        lambda: ips.forecasts(blocks, [cma], ips.dt.date(2026, 11, 30)),
    ):
        with pytest.raises(ips.IpsError, match="cash has a past average"):
            use()


def test_d9_the_optimizer_answer_is_rounded_into_a_mix(blocks, tmp_path, capsys):
    (tmp_path / "cma.csv").write_text(cma_text(FAFNIR), encoding="utf-8")
    assert _optimize(tmp_path, tmp_path / "cma.csv", "0.50") == 0
    targets = dict(VTI="0.2631", EFA="0.1869", EEM="0.0500", IEI="0.2701", AGG="0.1799", BIL="0.0500")
    command = ["mixes", "--blocks", str(BLOCKS), "--optimized", str(tmp_path), "--out", str(tmp_path)]
    command += ["--stocks", "0.50", "--cash", "0.05", "--as-of", "2026-11-30", "--start", "2016-12-30"]
    assert ips.main(command) == ips.EXIT_VALIDATION and "run optimize.sh" in capsys.readouterr().err
    _answer(tmp_path, blocks, "stocks-50", targets)
    assert ips.main(command) == 0
    shown = capsys.readouterr().out
    assert "| stocks-50 | 25% | 20% | 5% | 25% | 20% | 5% |" in shown and "us equity 20.00%" in shown
    _answer(tmp_path, blocks, "stocks-50", targets, diagnostics={"status": "infeasible"})
    assert ips.main(command) == ips.EXIT_VALIDATION and "another solution" in capsys.readouterr().err
    _answer(tmp_path, blocks, "stocks-50", targets)
    views = tmp_path / "views.toml"
    views.write_text(views.read_text().replace("0.050", "0.060"), encoding="utf-8")
    assert ips.main(command) == ips.EXIT_VALIDATION and "another forecasts" in capsys.readouterr().err


def test_the_mixes_command_wants_a_current_file(tmp_path):
    command = ["mixes", "--blocks", str(BLOCKS), "--stocks", "0.50", "--cash", "0.05", "--out", str(tmp_path)]
    assert ips.main([*command, "--as-of", "2027-02-28", "--start", "2017-01-31"]) == ips.EXIT_VALIDATION


def test_the_blocks_command_prints_the_list(capsys):
    assert ips.main(["blocks", str(BLOCKS)]) == 0
    shown = capsys.readouterr().out
    assert "| us core bonds | AGG | 15% of the reference mix | Its own, or ust intermediate's:" in shown
    assert "at least 50% and at most 75% of bonds" in shown and "50% robust confidence" in shown


def test_v18_held_and_excluded(doc):
    doc["constraints"]["unique"]["exclusions"] = ["LGCY"]
    assert has(problems(doc), "V18")


# ── D1, the required return ─────────────────────────────────────────────────────────────────


def test_d1_spending_rate_by_hand(doc):
    # 3% of value, grossed up for a 15% tax and kept whole for 2.5% inflation:
    # (1 + 0.03 / 0.85)(1.025) - 1 = 26/425.
    got = Decimal(ips.required_return(doc)["required"])
    assert abs(Fraction(got) - Fraction(26, 425)) < Fraction(1, 10**30)


def _goals_doc(
    doc: dict, goals: list[dict], *, real: bool, inflation: str | None, value: str = "100"
) -> dict:
    d = copy.deepcopy(doc)
    d["goals"] = goals
    d["return_objective"]["basis"] = {"real": real, "after_tax": True, "net_of_fees": True}
    der = {"method": "goals", "portfolio_value": value, "as_of": ips.dt.date(2025, 1, 1)}
    if inflation is not None:
        der["inflation"] = inflation
    d["return_objective"]["derivation"] = der
    return d


def _goal(amount: str, on: ips.dt.date, basis: str) -> dict:
    return {
        "name": "g",
        "amount": amount,
        "frequency": "once",
        "start": on,
        "basis": basis,
        "priority": "need",
    }


def test_d1_goals_by_hand(doc):
    # 100 today funds 121 in 730 days, two years under Actual/365, at exactly 10%.
    d = _goals_doc(doc, [_goal("121", ips.dt.date(2027, 1, 1), "nominal")], real=False, inflation="0")
    assert abs(Decimal(ips.required_return(d)["required"]) - Decimal("0.1")) < Decimal("1E-10")
    # A real goal of 100 in a year at 10% inflation is 110 nominal: again 10%.
    d = _goals_doc(doc, [_goal("100", ips.dt.date(2026, 1, 1), "real")], real=False, inflation="0.1")
    assert abs(Decimal(ips.required_return(d)["required"]) - Decimal("0.1")) < Decimal("1E-10")


def test_d1_refuses_goals_no_rate_can_fund(doc):
    d = _goals_doc(doc, [_goal("1", ips.dt.date(2026, 1, 1), "nominal")], real=False, inflation="0")
    with pytest.raises(ips.IpsError, match="no rate"):
        ips.required_return(d)


def test_d1_refuses_a_nominal_goal_against_a_real_requirement(doc):
    d = _goals_doc(doc, [_goal("121", ips.dt.date(2027, 1, 1), "nominal")], real=True, inflation=None)
    with pytest.raises(ips.IpsError, match="today's dollars"):
        ips.required_return(d)


def test_d1_never_defaults_a_missing_input(doc):
    del doc["return_objective"]["derivation"]["inflation"]
    with pytest.raises(ips.IpsError, match="inflation is required"):
        ips.required_return(doc)


# ── render ──────────────────────────────────────────────────────────────────────────────────


def test_render_is_deterministic_and_complete(tmp_path):
    for out in (tmp_path / "a", tmp_path / "b"):
        assert ips.main(["render", str(SAMPLE), "--out", str(out), "--previous", str(SAMPLE)]) == 0
    for name in ("ips.md", "ips.html"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    md = (tmp_path / "a" / "ips.md").read_text(encoding="utf-8")
    # Every table but T-7 (no dated flows in the sample) and T-19 (no change from itself).
    for tid in [f"T-{i}" for i in range(0, 21) if i not in (7, 19)]:
        assert f"**{tid}. " in md, tid
    assert ips.DISCLAIMER in md
    low = md.lower()
    assert not any(phrase in low for phrase in ips.PROHIBITED)
    assert "No element changed." in md


def test_the_saa_is_checked_against_the_objectives_from_portables_figures(doc):
    ev = ips.read_evidence(doc, FIX)
    rows = {r["check"]: r for r in ips.saa_checks(doc, ev)}
    frontier = json.loads((FIX / "evidence" / "frontier.json").read_text(encoding="utf-8"))["data"]
    vol = Decimal(frontier["current"]["volatility"])
    # 13.85% ex ante against a 12% ceiling.
    assert rows["Limit 1: volatility (ex ante, po)"]["verdict"] == "Breaches"
    assert rows["Limit 1: volatility (ex ante, po)"]["saa"] == ips.pct(vol)
    # The arithmetic 6.85% clears 6.12%, but its geometric equivalent (D3) does not.
    ret = rows["Expected return against the required return"]
    assert "6.85% arithmetic" in ret["saa"] and ret["verdict"] == "Falls short"
    assert rows["Limit 3: var (ex ante, risky)"]["verdict"] == "Within"
    assert rows["Limit 4: max drawdown (ex post, pert)"]["verdict"] == "Monitored"


def test_evidence_from_another_book_is_refused(doc):
    doc["benchmark"]["name"] = "Some other index"
    with pytest.raises(ips.IpsError, match="not the policy benchmark"):
        ips.read_evidence(doc, FIX)


def test_returns_on_different_bases_are_not_compared(doc):
    doc["implementation"]["expected_returns"]["basis"]["net_of_fees"] = False
    rows = ips.saa_checks(doc, ips.read_evidence(doc, FIX))
    assert rows[0]["verdict"].startswith("Not compared")


def test_pdf_when_an_engine_is_present(tmp_path):
    if not ips.find_pdf_engine()[0]:
        pytest.skip("no PDF engine on this machine")
    assert ips.main(["render", str(SAMPLE), "--out", str(tmp_path), "--pdf"]) == 0
    assert (tmp_path / "ips.pdf").read_bytes()[:5] == b"%PDF-"


# ── derive and diff ─────────────────────────────────────────────────────────────────────────


def test_derive_writes_pos_constraints_and_the_owners_commands(tmp_path):
    assert ips.main(["derive", str(SAMPLE), "--out", str(tmp_path), "--through", "2025-12-31"]) == 0
    book = tomllib.loads(
        (tmp_path / "constraints-book.toml").read_text(encoding="utf-8"), parse_float=Decimal
    )
    groups = {g["asset_class"]: (g["min"], g["max"]) for g in book["group"]}
    assert groups["us_equity"] == (Decimal("0.50"), Decimal("0.70"))
    assert book["box"]["max"] == Decimal("0.10")
    # An approved vehicle is exempt from the single-security cap (M.6); an exclusion is held at 0.
    assert book["box"]["max_by_asset"] == {"TBCO": 0, "BILF": 1, "BNDF": 1, "EQTF": 1}
    assert book["cvar"]["max"] == Decimal("0.06")
    saa = tomllib.loads((tmp_path / "constraints-saa.toml").read_text(encoding="utf-8"), parse_float=Decimal)
    assert saa["box"]["min_by_asset"]["BNDF"] == Decimal("0.25")
    limits = json.loads((tmp_path / "optimization-ips.json").read_text(encoding="utf-8"))
    # A geometric requirement is never handed over as a limit on po's arithmetic figure.
    assert "min_expected_return" not in limits["limits"]
    assert limits["limits"]["max_volatility"] == "0.12"
    # One max_weight over every asset cannot exempt the vehicles, so the cap is applied by po's
    # constraints file instead, and said so.
    assert "max_weight" not in limits["limits"]
    assert limits["max_single_security"] == {
        "value": "0.10", "exempt": ["BILF", "BNDF", "EQTF"], "applied_as": "constraints-book.toml [box]",
    }  # fmt: skip
    # What portfolio-optimization 0.2.0 reads as its plan's ips_file.
    assert limits["format"] == "optimization-ips/1.0"
    assert limits["ips"]["status"] == "draft" and limits["ips"]["effective_from"] == "2026-01-01"
    assert set(limits["elements"]) == {
        "return_objective", "risk_tolerance", "time_horizon", "liquidity", "taxes",
        "legal_regulatory", "unique_circumstances",
    }  # fmt: skip
    assert limits["elements"]["risk_tolerance"].startswith("Ability above average, willingness average")
    assert limits["exclusions"] == ["TBCO"] and limits["hold"] == ["LGCY"]
    assert limits["expected_returns"]["basis"]["compounding"] == "arithmetic"
    script = (tmp_path / "apply.sh").read_text(encoding="utf-8")
    assert "pt allocation target set us_equity=0.60:0.05 us_bonds=0.35:0.05 cash=0.05:0.03" in script
    assert "bmk reconstitute EQTF=0.60 BNDF=0.35 BILF=0.05" in script
    assert "allocation class add cash" not in script
    if shutil.which("bash"):
        assert subprocess.run(["bash", "-n", str(tmp_path / "apply.sh")], check=False).returncode == 0
        printed = subprocess.run(
            ["bash", str(tmp_path / "apply.sh"), "policy"], capture_output=True, text=True, check=True
        )
        assert printed.stdout.startswith("pt allocation class add us_equity")


def test_diff_names_each_change(doc):
    new = copy.deepcopy(doc)
    new["saa"][0]["target"], new["saa"][1]["target"] = "0.55", "0.40"
    new["risk"]["limits"].append(copy.deepcopy(new["risk"]["limits"][0]))
    del new["constraints"]["unique"]["exclusions"]
    changes = {(c["path"], c["change"]) for c in ips.diff(doc, new)}
    assert ("saa[us_equity].target", "changed") in changes
    assert ("constraints.unique.exclusions", "removed") in changes
    assert any(path.startswith("risk.limits[4]") and kind == "added" for path, kind in changes)


# ── what the pilot household found: untested returns, plain words, and four limits ───────────


@pytest.mark.parametrize("how", ["the run", "the IPS", "no basis"])
def test_an_untested_return_is_never_shown(mixes, how):
    doc, base = mixes
    if how == "the run":
        for c in doc["allocation"]["candidates"]:
            path = base / c["frontier"]["file"]
            run = json.loads(path.read_text(encoding="utf-8"))
            run["data"]["expected_returns"]["method"] = "historical"
            path.write_text(json.dumps(run), encoding="utf-8")
    elif how == "the IPS":
        doc["implementation"]["expected_returns"]["source"] = "historical"
    else:
        del doc["implementation"], doc["provenance"]["implementation"]
    rows = ips.candidate_rows(doc, ips.read_candidates(doc, base))
    assert {(r[5], r[6]) for r in rows} == {("Not tested", "Not tested")}
    ev = ips.read_evidence(doc, base)
    if how == "the run":
        ev["po_frontier"]["source"] = "historical"
    row = ips.saa_checks(doc, ev)[0]
    assert row["saa"] == "Not tested" and row["verdict"].startswith("Not tested")
    assert ips.saa_checks(doc, ev)[1]["saa"] == "13.85%"  # the volatility of the same run is still used


def _named(rows: list[tuple], *names: str) -> list[dict]:
    return [
        {"name": n, "amount": a, "frequency": f, "start": s, "basis": "real", "priority": "need", **e}
        for n, (a, f, s, e) in zip(names, rows, strict=True)
    ]


def test_t1_groups_the_payments_that_differ_only_by_year():
    d = ips.dt.date
    goals = _named(
        [
            ("300", "once", d(2027, 6, 1), {}),
            ("200", "once", d(2028, 6, 1), {}),
            ("50", "annual", d(2027, 6, 1), {"end": d(2030, 6, 1)}),
            ("20", "once", d(2031, 3, 1), {}),
            ("70", "once", d(2031, 9, 1), {}),
        ],
        "Loan 2027", "Loan 2028", "Living", "Living 2031", "College 2031",
    )  # fmt: skip
    rows = ips.goal_rows(goals)
    assert [r[0] for r in rows] == ["Loan", "Living", "College 2031"]
    assert rows[0][1:3] == ["$200.00 to $300.00 each, $500.00 in all", "2 payments, 2027-06-01 to 2028-06-01"]
    assert rows[1][1:3] == ["$50.00; then $20.00", "Yearly, 2027-06-01 to 2030-06-01; then 2031-03-01"]
    assert ips.goal_rows(goals, plain=True)[1][1:3] == [
        "$50; then $20",
        "Yearly, 2027 to 2030; then March 2031",
    ]


def _policy(doc: dict) -> dict:
    """The sample with everything the pilot household had no place for."""
    _limit(doc)["document"]["owners"] = ["Owner A", "Owner B"]
    doc["risk"]["total_stocks"] = {
        "classes": ["us_equity"], "act_above": "0.62", "never_above": "0.65", "action": "Go back to 60%",
    }  # fmt: skip
    doc["risk"]["limits"][3] = {
        "measure": "max_drawdown", "amount": "300000", "view": "ex_post", "tool": "pert",
        "frequency": "monthly", "action": "Call both owners",
    }  # fmt: skip
    doc["constraints"]["liquidity"]["set_aside"] = [
        {"name": "Six months of costs", "amount": "40000", "in_mix": True, "account": "Brokerage"},
        {"name": "College", "amount": "30000", "in_mix": False, "until": ips.dt.date(2031, 9, 1)},
    ]
    doc["constraints"]["taxes"]["accounts"][1] |= {
        "traded_by": "client", "trading_rules": ["No buying back within 30 days"],
        "vehicles": {"us_bonds": ["BNDF"], "cash": ["BILF"]},
    }  # fmt: skip
    return doc


def test_the_plain_page_says_what_the_file_says(doc):
    _policy(doc)
    assert problems(doc) == []
    text = ips.to_markdown(ips.build_plain(doc, "0" * 64, FIX))
    assert "**which is not enough**" in text  # T-12's "Falls short"
    assert "**$270,000**" in text and "| Your loss limit | $300,000 |" in text
    assert "| **All stocks together** | **60%** | up to 62%, never left above 65% |" in text
    assert "If your investments fall $300,000 from their highest point: Call both owners." in text
    assert "Set aside: $30,000 for College until 2031-09-01. It is outside this mix." in text
    assert "You make the changes yourself, from our list, in: IRA." in text
    for signer in ("Owner A", "Owner B", "For the firm"):
        assert f"| {signer} |  |  |" in text
    assert ips.DISCLAIMER in text and "ex ante, po" not in text and "T-1" not in text
    doc["implementation"]["expected_returns"]["source"] = "historical"
    assert "**We have not tested whether" in ips.to_markdown(ips.build_plain(doc, "0" * 64, FIX))


def test_render_writes_the_plain_page_only_when_asked(tmp_path):
    assert ips.main(["render", str(SAMPLE), "--out", str(tmp_path / "a")]) == 0
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == ["ips.html", "ips.md"]
    assert ips.main(["render", str(SAMPLE), "--out", str(tmp_path / "b"), "--plain"]) == 0
    page = (tmp_path / "b" / "ips-plain.html").read_text(encoding="utf-8")
    assert "<table>" in page and "<strong>" in page and "**" not in page


def test_the_full_version_shows_the_new_fields(doc):
    text = ips.to_markdown(ips.build_model(_policy(doc), "0" * 64, FIX, None))
    assert "| 5 | Stocks in total | Act above 62.0%; never left above 65.0% |" in text
    assert "**T-23. Money set aside**" in text and "| College | $30,000.00 | Outside the mix |" in text
    assert "| IRA | The client | us_bonds: BNDF; cash: BILF | No buying back within 30 days |" in text


def test_v26_stocks_in_total(doc):
    x = _policy(doc)["risk"]["total_stocks"]
    x["act_above"] = "0.60"  # equal is within
    assert problems(doc) == []
    x["act_above"] = "0.59"
    assert has(problems(doc), "V26")
    x |= {"act_above": "0.62", "never_above": "0.61"}
    assert has(problems(doc), "V26")
    x |= {"never_above": "0.65", "classes": ["us_equity", "gold"]}
    assert sum(p.startswith("V26") for p in problems(doc)) == 2  # no such class, and not the loss's list


def test_v27_money_set_aside(doc):
    rows = _policy(doc)["constraints"]["liquidity"]["set_aside"]
    rows[0]["amount"] = "80000"  # 5% and a corridor of 3% of 1,000,000
    assert problems(doc) == []
    rows[0]["amount"] = "80001"
    assert has(problems(doc), "V27")
    rows[0] |= {"amount": "1", "account": "The mattress"}
    assert has(problems(doc), "V27")


def test_v28_an_account_lists_approved_funds(doc):
    a = _policy(doc)["constraints"]["taxes"]["accounts"][1]
    a["vehicles"]["us_bonds"].append("XBND")
    assert has(problems(doc), "V28")
    a["vehicles"] = {"gold": ["GLDF"]}
    assert has(problems(doc), "V28")


def test_the_new_fields_need_schema_1_3(doc):
    _policy(doc)["schema"] = "ips/1.2"
    found = problems(doc)
    assert has(found, "V26") and has(found, "V27") and has(found, "V28")


def test_costs_the_plan_leaves_out_are_beside_the_required_return(planned):
    doc, base = planned
    assert ips.left_out_rows(doc, base) == []
    with (base / "plan.toml").open("a", encoding="utf-8") as f:
        f.write('\n[[left_out]]\nname = "Care in old age"\namount = "150000"\nwhy = "Not decided yet."\n')
    doc["document"]["plan"]["sha256"] = ips.sha256_of(base / "plan.toml")
    assert ips.left_out_rows(doc, base) == [["Care in old age", "$150,000.00", "Not decided yet."]]
    assert "T-22" in ips.to_markdown(ips.build_model(doc, "0" * 64, base, None))
    assert "Care in old age ($150,000): Not decided yet." in ips.to_markdown(
        ips.build_plain(doc, "0" * 64, base)
    )


def test_derive_writes_what_po_may_buy_in_each_account(doc):
    assert ips.rebalance_vehicles(doc) == ""
    assert ips.rebalance_vehicles(_policy(doc)) == "--vehicle=IRA:us_bonds=BNDF\n"
    book = ips.constraints_book(doc, "0" * 64)
    assert "is NOT set" in book and tomllib.loads(book)["group"]


def test_check_reads_the_new_limits(doc):
    answers = {i: ips._answer(FIX / "check", i, []) for i in ("drift", "pert_risk")}
    held = {r["asset_class"]: r for r in answers["drift"]["rows"]}
    x = _policy(doc)["risk"]["total_stocks"]
    assert ips._total_stocks(5, x, held)["result"] == "Breaches"  # 68.00% of the book
    assert "never left at" in ips._total_stocks(5, x, held)["detail"]
    assert ips._total_stocks(5, {**x, "classes": ["gold"]}, held)["result"] == "Not measured"
    limit = doc["risk"]["limits"][3]
    row = ips._book_limit(3, limit, answers, "2025-12-31")
    depth = abs(Decimal(answers["pert_risk"]["since_inception"]["portfolio"]["depth"]))
    assert Decimal(row["book"]) == ips.q(depth * Decimal("1359344") / (1 - depth), 2)  # D14
    assert row["result"] == "Within"
    limit["amount"] = row["book"]
    assert ips._book_limit(3, limit, answers, "2025-12-31")["result"] == "Within"  # equal is within


def test_d15_takes_money_set_aside_off_cash_and_off_the_total(doc):
    held = {
        "us_equity": {"value": "620"}, "us_bonds": {"value": "280"}, "cash": {"value": "100"},
    }  # fmt: skip
    out = ips._without(held, Decimal(50), doc)
    assert {c: Decimal(r["weight"]).quantize(Decimal("0.0001")) for c, r in out.items()} == {
        "us_equity": Decimal("0.6526"), "us_bonds": Decimal("0.2947"), "cash": Decimal("0.0526"),
    }  # fmt: skip
    assert [r["status"] for r in out.values()] == ["above", "below", "inside"]
    with pytest.raises(ips.IpsError, match="holds only"):
        ips._without(held, Decimal(101), doc)


# ── collect and check (Task 3) ──────────────────────────────────────────────────────────────
# check/ is real portable 0.34.0 output on a fictional household .port (make_check_fixture.py),
# checked against ips-check.toml: the sample, approved and in force from 2025-12-01.

CHECK_IPS = FIX / "ips-check.toml"


def _check(tmp_path: Path, change=None, ips_file: Path = CHECK_IPS) -> dict:
    folder = tmp_path / "in"
    shutil.copytree(FIX / "check", folder)
    if change:
        change(folder)
    out = tmp_path / "out"
    assert ips.main(["check", str(ips_file), "--in", str(folder), "--out", str(out)]) == 0
    report = json.loads((out / "check.json").read_text(encoding="utf-8"))
    report["md"] = (out / "check.md").read_text(encoding="utf-8")
    return report


def _edit(folder: Path, rid: str, fn) -> None:
    path = folder / f"{rid}.json"
    answer = json.loads(path.read_text(encoding="utf-8"))
    fn(answer["data"])
    path.write_text(json.dumps(answer), encoding="utf-8")


def _results(report: dict, table: str, key: str = "item") -> dict:
    return {r[key]: r["result"] for r in report["tables"][table]}


def test_check_sets_the_book_beside_its_ips(tmp_path):
    r = _check(tmp_path)
    assert r["schema"] == "ips-check/1.0" and r["as_of"] == "2025-12-31"
    assert r["port"]["sha256_before"] == r["port"]["sha256_after"]
    assert _results(r, "k1") == {
        "IPS status": "Approved", "In force": "In force", "Next review": "Not yet due",
        "Valued through the date": "Yes",
    }  # fmt: skip
    assert set(_results(r, "k2", "account").values()) == {"Same"}
    assert set(_results(r, "k3", "class").values()) == {"The SAA"}
    assert r["policy_effective_from"] == "2025-12-01"
    k4 = _results(r, "k4", "class")
    # us_equity at 68.00% is inside 50-70% but past its 5% corridor; us_bonds at 24.44% is below 25%.
    assert k4 == {
        "us_equity": "Inside the range; outside the corridor: rebalancing is due",
        "us_bonds": "Outside the range",
        "cash": "Inside",
    }
    assert _results(r, "k5") == {"Benchmark": "Same"}
    k6 = _results(r, "k6")
    assert k6["Excluded: TBCO"] == "Not held"
    # Every holding is an approved vehicle, so the 10% cap binds nothing (M.6).
    assert k6["Largest single security"] == "Within: every holding is an approved vehicle"
    assert k6["Held as it is: LGCY"] == "Not held: the IPS expects it"
    k7 = {x["limit"]: x for x in r["tables"]["k7"]}
    assert (k7[1]["result"], k7[1]["source"]) == ("Breaches", "po_frontier_0.95")
    assert Decimal(k7[1]["book"]).quantize(Decimal("0.0001")) == Decimal("0.1570")
    assert (k7[2]["result"], k7[3]["result"], k7[4]["result"]) == ("Breaches", "Within", "Within")
    assert k7[4]["detail"] == "peak 2024-05-31, trough 2024-06-30, recovered 2024-11-30"
    assert Decimal(k7[4]["book"]) > 0  # a drawdown's size, beside a limit stated as a size
    assert r["attention"] == 5 and r["data"] == []
    assert [x["table"] for x in r["attention_items"]] == ["K-4", "K-4", "K-6", "K-7", "K-7"]
    assert r["attention_items"][3]["action"].startswith("Rebalance toward the SAA")
    md = r["md"]
    for heading in ("K-1.", "K-2.", "K-3.", "K-4.", "K-5.", "K-6.", "K-7.", "K-9."):
        assert f"**{heading}" in md
    assert ips.CHECK_DISCLAIMER in md
    assert not any(p in md.lower() for p in ips.PROHIBITED)


def test_check_refuses_answers_collected_for_another_ips(tmp_path):
    folder = tmp_path / "in"
    shutil.copytree(FIX / "check", folder)
    assert ips.main(["check", str(SAMPLE), "--in", str(folder), "--out", str(tmp_path / "o")]) != 0
    assert not (tmp_path / "o" / "check.json").exists()


def test_a_security_is_weighed_across_accounts_and_vehicles_are_exempt(tmp_path):
    def add(folder):
        def rows(data):
            for acct, w in (("Brokerage", "0.06"), ("IRA", "0.05")):
                data["rows"].append({"account": acct, "symbol": "XCO", "weight": w, "role": "long_stock"})
            data["rows"].append(
                {"account": "Roth IRA", "symbol": "TBCO", "weight": "0.01", "role": "long_stock"}
            )

        _edit(folder, "holdings", rows)

    k6 = _results(_check(tmp_path, add), "k6")
    # XCO is 6% in one account and 5% in another: 11% of the book, over the 10% cap (D4).
    assert k6["Largest single security: XCO"] == "Breaches"
    assert k6["Excluded: TBCO"] == "Held: breaches the exclusion"


def test_a_stored_policy_that_is_not_the_saa_is_named(tmp_path):
    def tilt(folder):
        def rows(data):
            for row in data["rows"]:
                if row["asset_class"] == "us_equity":
                    row["target"], row["band"] = "0.65", "0.10"
                if row["asset_class"] == "us_bonds":
                    row["target"] = "0.30"

        _edit(folder, "target", rows)

    k3 = _results(_check(tmp_path, tilt), "k3", "class")
    assert k3["us_equity"] == "A tilt inside the range (band is not the corridor)"
    assert k3["us_bonds"] == "A tilt inside the range"


def test_a_refused_answer_is_reported_and_its_limit_not_measured(tmp_path):
    def refuse(folder):
        path = folder / "risky_var_daily_500.json"
        answer = json.loads(path.read_text(encoding="utf-8"))
        answer["data"] = None
        answer["error"] = {"code": "RISKY-E-TAIL", "message": "too few losses"}
        path.write_text(json.dumps(answer), encoding="utf-8")

    r = _check(tmp_path, refuse)
    assert r["data"] == [
        {
            "area": "data",
            "item": "risky_var_daily_500",
            "result": "Refused",
            "detail": "RISKY-E-TAIL: too few losses",
        }
    ]
    k7 = {x["limit"]: x for x in r["tables"]["k7"]}
    assert k7[3]["result"] == "Not measured"
    assert "**K-8." in r["md"]


def test_an_answer_in_another_schema_is_refused(tmp_path):
    folder = tmp_path / "in"
    shutil.copytree(FIX / "check", folder)
    path = folder / "drift.json"
    answer = json.loads(path.read_text(encoding="utf-8"))
    answer["$schema"] = "allocation-drift-2.0.json"
    path.write_text(json.dumps(answer), encoding="utf-8")
    assert ips.main(["check", str(CHECK_IPS), "--in", str(folder), "--out", str(tmp_path / "o")]) != 0


def _stub(tmp_path: Path, version: str, writes: bool = False) -> Path:
    stub = tmp_path / "stub"
    touch = 'echo x >> "$port"' if writes else ":"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        f'if [[ "$1" == "--version" ]]; then echo "portable {version}"; exit 0; fi\n'
        'port="$2"; ' + touch + "\n"
        'printf \'{"data": {"rows": []}, "argv": "%s"}\' "$*"\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return stub


@pytest.mark.skipif(not shutil.which("bash"), reason="needs bash for the stub tools")
def test_collect_runs_read_only_commands_and_records_them(tmp_path):
    port = tmp_path / "household.port"
    port.write_bytes(b"not a real .port")
    stub = str(_stub(tmp_path, "0.34.0"))
    out = tmp_path / "run"
    exes = ["--pt", stub, "--pert", stub, "--po", stub, "--risky", stub]
    argv = ["collect", str(CHECK_IPS), "--port", str(port), "--as-of", "2025-12-31", "--out", str(out)]
    assert (
        ips.main([*argv, "--history", "policy.bmk", "--riskless-rate", "0.035", "--po-scenarios", *exes]) == 0
    )
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    ids = [c["id"] for c in manifest["commands"]]
    assert ids == [
        "info", "accounts", "target", "drift", "holdings", "benchmark", "risk_free", "pert_risk",
        "risky_var_daily_500", "po_frontier_0.95",
    ]  # fmt: skip
    po_run = manifest["commands"][-1]["argv"]
    assert po_run[1:7] == ["--port", str(port), "--as-of", "2025-12-31", "--format", "json"]
    assert po_run[-4:] == ["--scenarios", "historical", "--confidence", "0.95"]
    assert manifest["port"]["sha256_before"] == manifest["port"]["sha256_after"]
    assert manifest["ips"]["sha256"] == ips.sha256_of(CHECK_IPS)
    # No command that writes: every argv is one of the read-only verbs.
    reads = {"info", "list", "show", "drift", "holdings", "risk", "var", "frontier", "vol"}
    assert all(set(c["argv"]) & reads for c in manifest["commands"])
    # Into a folder that holds answers already: refused.
    assert ips.main([*argv, *exes]) != 0


@pytest.mark.skipif(not shutil.which("bash"), reason="needs bash for the stub tools")
def test_collect_refuses_an_old_portable_and_a_port_that_changes(tmp_path):
    port = tmp_path / "household.port"
    port.write_bytes(b"not a real .port")
    for version, writes, code in (("0.33.9", False, ips.EXIT_UNAVAILABLE), ("0.34.0", True, 1)):
        stub = str(_stub(tmp_path, version, writes))
        out = tmp_path / f"run-{version}"
        argv = ["collect", str(CHECK_IPS), "--port", str(port), "--as-of", "2025-12-31", "--out", str(out)]
        assert ips.main([*argv, "--pt", stub, "--pert", stub]) == code


def test_a_missing_answer_is_not_measured_never_a_difference(tmp_path):
    def drop(folder):
        for rid in ("accounts", "target", "benchmark"):
            (folder / f"{rid}.json").unlink()

    r = _check(tmp_path, drop)
    assert set(_results(r, "k2", "account").values()) == {"Not measured"}
    assert set(_results(r, "k3", "class").values()) == {"Not measured"}
    assert _results(r, "k5") == {"Benchmark": "Not measured"}
    assert {x["item"] for x in r["data"]} == {"accounts", "target", "benchmark"}
