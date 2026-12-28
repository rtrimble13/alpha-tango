"""Checks of skills/risk-and-forecasting/capital-market-assumptions/scripts/cma_set.py on the synthetic store
in tests/fixtures/risk_and_forecasting: each of the eight checks is made to fail, each reason a release is
refused is tried, and the figures are passed on to the two skills that use them."""

from __future__ import annotations

import csv
import datetime as dt
import importlib.util
import json
import math
from pathlib import Path

import pytest
import tomllib

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "risk-and-forecasting" / "capital-market-assumptions"
IPS = REPO / "skills" / "portfolio-management" / "investment-policy"
OFF = 0.0005  # five hundredths of a point
FIRST, NEXT, MONTH = "2030-03-29", "2030-06-28", "2030-07-31"


def _load(name: str, path: Path):
    module_spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


cs = _load("cma_set", SKILL / "scripts" / "cma_set.py")
fx = _load("cma_store", REPO / "tests" / "fixtures" / "risk_and_forecasting" / "cma_store.py")

APPROVAL = """
[approval]
prepared_by = "Portfolio manager"
prepared_on = 2030-01-07
reviewed_by = "Portfolio manager"
reviewed_on = 2030-01-08
approved_by = "Chief operating officer"
approved_on = 2030-01-08
record = "assumptions/method/1/approval.md"
"""
NOTE = """
schema = "cma-release-note/1.0"
summary = "Yields and prices moved little."
prepared_by = "Operator"
prepared_on = {prepared}
reviewed_by = "{reviewer}"
reviewed_on = {reviewed}
released_by = "Portfolio manager"
released_on = {released}
source_checks = ["us_equity: the dividend yield agrees", "tips: the yield agrees"]
"""


class Firm:
    """The firm's files, and the date its people work on."""

    def __init__(self, root: Path, monkeypatch) -> None:
        self.root, self.store, self.day = root, fx.Store(), dt.date(2030, 4, 2)
        monkeypatch.setattr(
            cs, "subprocess", type("S", (), {"run": self.store.run, "TimeoutExpired": TimeoutError})
        )
        monkeypatch.setattr(cs, "today", lambda: self.day)
        text = (SKILL / "assets" / "method-template.toml").read_text(encoding="utf-8")
        head = text.index("config_hash = ")
        text = text[:head] + f'config_hash = "{fx.HASH}"' + text[text.index("\n", head) :]
        self.draft = text.replace('"REPLACE"', '"A stated source"')
        self.method = root / "method.toml"
        self.method.write_text(
            self.draft.replace('status = "draft"', 'status = "approved"') + APPROVAL, "utf-8"
        )

    def run(self, command: str, *args: object) -> int:
        return cs.main([command, "--method", str(self.method), *map(str, args)])

    def save(self, day: str) -> Path:
        out = self.root / day
        assert self.run("save", "--date", day, "--out", out) == 0
        return out

    def note(self, extra: str = "", **over: str) -> Path:
        d = {"prepared": self.day, "reviewed": self.day + dt.timedelta(1), "reviewer": "Reviewer"}
        d["released"] = d["reviewed"]
        path = self.root / "note.toml"
        path.write_text(NOTE.format(**d | over) + extra, encoding="utf-8")
        self.day += dt.timedelta(1)
        return path

    def first(self) -> Path:
        """A released set of the first month-end, and the next month-end loaded."""
        self.store.add(FIRST)
        s = self.save(FIRST)
        assert self.run("release", "--set", s, "--note", self.note(), "--first") == 0
        self.day = dt.date(2030, 7, 2)
        return s

    def failed(self, s: Path, *how: object) -> set[tuple[str, str]]:
        self.run("check", "--set", s, *(how or ["--first"]))
        doc = json.loads((s / "check.json").read_text(encoding="utf-8"))
        return {(c["check"], c["class"]) for c in doc["checks"] if not c["pass"]}


@pytest.fixture
def firm(tmp_path: Path, monkeypatch) -> Firm:
    return Firm(tmp_path, monkeypatch)


def restate(old: str, new: str):
    """Change the stored text of a row's parts and assumptions."""
    return lambda row: row["assumptions"].replace(old, new)


def edit(**changes):
    """Change a served row of one class, at every horizon."""
    cls = changes.pop("cls")

    def change(row: dict) -> None:
        if row["class_code"] == cls:
            row.update({k: v(row) if callable(v) else v for k, v in changes.items()})

    return change


# --------------------------------------------------------------------------- #
# Saving
# --------------------------------------------------------------------------- #
def test_every_read_names_its_calculation_and_a_sound_set_passes(firm: Firm, capsys) -> None:
    firm.store.add(FIRST)
    s = firm.save(FIRST)
    models = [cmd[cmd.index("--model") + 1] for cmd in firm.store.asked]
    assert all(":" in m for m in models), "without one, fafnir serves the past average"
    assert firm.run("check", "--set", s, "--first") == 0, capsys.readouterr().out
    text = (s / "check.md").read_text(encoding="utf-8")
    assert "run-2030-03-29" in text and fx.HASH in text and "Not released" in text
    assert "live" in text


def test_a_figure_is_kept_as_it_was_served(firm: Firm) -> None:
    firm.store.add(FIRST)
    s = firm.save(FIRST)
    raw = (s / "served" / "tips.real_yield.json").read_text(encoding="utf-8")
    rows = list(csv.DictReader((s / "cma.csv").open(encoding="utf-8")))
    (tips,) = [r for r in rows if r["class_code"] == "tips" and r["horizon_years"] == "10"]
    assert f'"exp_return_geo": {tips["exp_return_geo"]},' in raw
    assert tips["assumption_low"] == ""
    assert {r["class_code"] for r in csv.DictReader((s / "cma-optimizer.csv").open(encoding="utf-8"))} == {
        "us_equity"
    }


def test_a_set_is_never_saved_over_another_and_a_failed_save_leaves_nothing(firm: Firm) -> None:
    assert firm.run("save", "--date", FIRST, "--out", firm.root / "x") == 1
    assert sorted(p.name for p in firm.root.iterdir()) == ["method.toml"]
    firm.store.add(FIRST)
    s = firm.save(FIRST)
    assert firm.run("save", "--date", FIRST, "--out", s) == 1


def test_a_changed_or_missing_file_is_refused(firm: Firm, capsys) -> None:
    firm.store.add(FIRST)
    s = firm.save(FIRST)
    path = s / "cma.csv"
    was = path.read_text(encoding="utf-8")
    path.write_text(was.replace("0.0", "0.1", 1), encoding="utf-8")
    assert firm.run("check", "--set", s, "--first") == 1
    assert "nobody may edit a figure" in capsys.readouterr().err
    path.unlink()
    assert firm.run("check", "--set", s, "--first") == 1
    assert "cma.csv is missing" in capsys.readouterr().err


def test_a_fafnir_that_serves_another_shape_is_refused(firm: Firm) -> None:
    firm.store.add(FIRST)
    firm.store.edits.append(lambda row: row.pop("assumptions"))
    assert firm.run("save", "--date", FIRST, "--out", firm.root / "x") == 1


# --------------------------------------------------------------------------- #
# The eight checks, each made to fail
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("change", "failed"),
    [
        (edit(cls="tips", model_version="2"), {("one_source", "tips")}),
        (edit(cls="tips", config_hash="e" * 64), {("one_source", "tips")}),
        (edit(cls="tips", origin_date="2030-02-28"), {("one_source", "tips")}),
        (edit(cls="tips", method="trailing"), {("one_source", "tips")}),
        (edit(cls="tips", run_id="another"), {("one_source", "the set")}),
        (
            edit(cls="tips", assumptions=restate('"value": 0.025', '"value": 0.03')),
            {("one_source", "tips")},
        ),
        (
            edit(
                cls="tips",
                assumptions=restate('"name": "inflation", "value": 0.025', '"name": "guess", "value": 0.025'),
            ),
            {("one_source", "tips")},
        ),
        (edit(cls="cash", exp_return_geo=None), {("complete", "cash")}),
        (edit(cls="tips", exp_return_geo=lambda r: r["exp_return_geo"] + OFF), {("returns_agree", "tips")}),
        (
            edit(cls="tips", exp_return_arith=lambda r: r["exp_return_arith"] + OFF),
            {("returns_agree", "tips")},
        ),
    ],
)
def test_a_set_that_is_not_one_whole_source_fails(firm: Firm, change, failed) -> None:
    firm.store.add(FIRST)
    firm.store.edits.append(change)
    assert firm.failed(firm.save(FIRST)) == failed


@pytest.mark.parametrize(
    ("market", "failed"),
    [
        # Bills at 9%: cash's path earns 4.2%, municipal bonds 3.3% before their tax advantage.
        ({"bill": 0.09}, {("risk_is_paid", "municipal")}),
        # A payout with the wrong sign: emerging stocks no better than Treasuries.
        ({"emerging": -0.03}, {("risk_is_paid", "emerging")}),
        # A yield ten times too large: too good for its risk.
        ({"real": 0.18}, {("pay_not_too_good", "tips")}),
    ],
)
def test_a_return_out_of_line_with_its_risk_fails(firm: Firm, market, failed) -> None:
    firm.store.add(FIRST, **market)
    got = firm.failed(firm.save(FIRST))
    assert {f for f in got if f[0] in ("risk_is_paid", "pay_not_too_good")} == failed


def test_a_bond_far_from_its_yield_fails(firm: Firm) -> None:
    firm.store.add(FIRST)
    firm.store.edits.append(
        edit(cls="municipal", assumptions=restate('"yield", "value": 0.03', '"yield", "value": 0.05'))
    )
    assert firm.failed(firm.save(FIRST)) == {("bonds_match_yields", "municipal")}


def test_two_volatilities_that_differ_by_more_than_a_quarter_fail(firm: Firm) -> None:
    firm.store.add(FIRST)
    # The forecast is 5% above the covariance's; 1.2 times that is 26% above, and 1.19 is 24.95%.
    for times, expect in ((1.19, set()), (1.2, {("volatilities_agree", "emerging")})):
        vol = 0.21 * 1.05 * times
        firm.store.edits[:] = [
            edit(
                cls="emerging",
                volatility=vol,
                exp_return_arith=lambda r, v=vol: (1 + r["exp_return_geo"]) * math.exp(v**2 / 2) - 1,
            )
        ]
        out = firm.root / str(times)
        assert firm.run("save", "--date", FIRST, "--out", out) == 0
        assert firm.failed(out) == expect


def test_a_covariance_that_is_refused_or_unsound_is_never_repaired(firm: Firm) -> None:
    firm.store.add(FIRST)
    firm.store.unit["--correlation"] = "monthly covariance of log returns"
    assert ("complete", "the correlations") in firm.failed(firm.save(FIRST))
    assert cs.matrix_problem(_matrix([[1, 0.9, 0.9], [0.9, 1, -0.9], [0.9, -0.9, 1]]), "correlation")
    assert (
        cs.matrix_problem(_matrix([[1, 0.2], [0.3, 1]]), "correlation") == "the correlation is not symmetric"
    )
    assert cs.matrix_problem(_matrix([[1, 0.2], [0.2, 1]]), "correlation") is None


def _matrix(m: list) -> dict:
    names = "abc"[: len(m)]
    return {
        "provenance": {"units": "correlation"},
        "rows": [
            {"class_code": a, **dict(zip(names, r, strict=True))} for a, r in zip(names, m, strict=True)
        ],
    }


def test_a_class_without_a_figure_is_named_and_not_filled(firm: Firm) -> None:
    firm.store.add(FIRST)
    firm.store.runs[FIRST]["absent"].add("emerging")
    s = firm.save(FIRST)
    assert ("complete", "emerging") in firm.failed(s)
    assert "payout_history_short" in (s / "check.md").read_text(encoding="utf-8")
    assert "emerging" not in (s / "cma.csv").read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# What changed
# --------------------------------------------------------------------------- #
def test_a_change_is_split_into_parts_that_add_up(firm: Firm) -> None:
    old = firm.first()
    firm.store.add(NEXT, treasury=0.047, spread=0.013, bill=0.03, dividend=0.013, valuation=-0.012)
    s = firm.save(NEXT)
    failed = firm.failed(s, "--previous", old)
    assert failed == {("change_explained", k) for k in ("us_core_bonds", "ust_intermediate", "municipal")}
    changes = {
        (m["class"], m["use"]): m for m in json.loads((s / "check.json").read_text("utf-8"))["changes"]
    }
    assert len(changes) == 10
    for m in changes.values():
        assert sum(p["points"] for p in m["parts"]) == pytest.approx(m["compound"] * 100, abs=1e-9)
    stocks = {p["part"]: p["points"] for p in changes["us_equity", "main"]["parts"]}
    # A log change of ln(1.013) - ln(1.015) and of -0.002, near a return of 6%: about 1.06 times each.
    assert stocks["Dividends"] == pytest.approx(-0.2093, abs=0.001)
    assert stocks["Allowance for price"] == pytest.approx(-0.2119, abs=0.001)
    core = {d["detail"]: (d["from"], d["to"]) for d in changes["us_core_bonds", "main"]["details"]}
    assert core["Treasury yield"] == (0.04, 0.047) and core["Company-bond spread"] == (0.01, 0.013)
    assert "Treasury yield 4.00% to 4.70%" in (s / "check.md").read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# Release
# --------------------------------------------------------------------------- #
def test_a_released_set_says_who_what_and_until_when(firm: Firm) -> None:
    s = firm.first()
    r = json.loads((s / "release.json").read_text(encoding="utf-8"))
    assert (r["date"], r["usable_until"], r["late"]) == (FIRST, "2030-07-31", False)
    assert r["files"]["cma.csv"] == cs.sha(s / "cma.csv") and r["run_id"] == "run-2030-03-29"
    assert "Not released" not in (s / "check.md").read_text(encoding="utf-8")
    assert "Operator, 2030-04-02" in (s / "release.md").read_text(encoding="utf-8")
    assert firm.run("release", "--set", s, "--note", firm.root / "note.toml", "--first") == 1, "only once"


@pytest.mark.parametrize(
    ("over", "extra", "says"),
    [
        ({"reviewer": "operator ", "reviewed": "2030-07-02"}, "", "same day"),
        ({"reviewed": "2030-07-01"}, "", "before it was prepared"),
        ({"prepared": "2030-07-01"}, "", "before the files were saved"),
        ({"released": "2030-07-02"}, "", "before the review"),
        ({"released": "2030-08-01"}, "", "has not come"),
        ({}, '[[accepted]]\ncheck = "one_source"\nclass = "tips"\nwhy = "x"', "cannot be accepted"),
        ({}, '[[accepted]]\ncheck = "luck"\nclass = "tips"\nwhy = "x"', "no check is called luck"),
    ],
)
def test_a_note_that_breaks_the_policy_is_refused(firm: Firm, capsys, over, extra, says) -> None:
    old = firm.first()
    firm.store.add(NEXT)
    s = firm.save(NEXT)
    assert firm.run("release", "--set", s, "--note", firm.note(extra, **over), "--previous", old) != 0
    assert says in capsys.readouterr().err
    assert not (s / "release.json").exists()


def test_a_large_move_needs_a_reason_and_the_coo(firm: Firm, capsys) -> None:
    old = firm.first()
    firm.store.add(NEXT, real=0.0295)  # 1.15 points of yield: more than a point of return
    s = firm.save(NEXT)
    how = ("--previous", old)
    assert firm.run("release", "--set", s, "--note", firm.note(), *how) == 1
    err = capsys.readouterr().err
    assert "the note gives no reason" in err and "the COO approves the set first" in err
    reason = '[[reason]]\nclass = "tips"\nwhy = "The yield above inflation rose."\n'
    assert firm.run("release", "--set", s, "--note", firm.note(reason), *how) == 1
    coo = '[coo]\napproved_by = "Chief operating officer"\napproved_on = 2030-07-05\n'
    assert firm.run("release", "--set", s, "--note", firm.note(reason + coo), *how) == 0
    text = (s / "release.md").read_text(encoding="utf-8")
    assert "The yield above inflation rose." in text and "Chief operating officer, 2030-07-05" in text


def test_a_failed_check_is_released_only_when_the_reviewer_accepts_it(firm: Firm, capsys) -> None:
    firm.store.add(FIRST)
    firm.store.runs[FIRST]["absent"].add("emerging")
    s = firm.save(FIRST)
    assert firm.run("release", "--set", s, "--note", firm.note(), "--first") == 1
    assert "Complete, emerging" in capsys.readouterr().err
    yes = '[[accepted]]\ncheck = "complete"\nclass = "emerging"\nwhy = "It borrows this time."\n'
    assert firm.run("release", "--set", s, "--note", firm.note(yes), "--first") == 0
    assert "It borrows this time" in (s / "release.md").read_text(encoding="utf-8")


def test_two_runs_and_a_draft_or_old_method_are_never_released(firm: Firm, capsys) -> None:
    firm.store.add(FIRST)
    good = firm.save(FIRST)
    firm.store.edits.append(edit(cls="tips", run_id="another"))
    two = firm.root / "two"
    assert firm.run("save", "--date", FIRST, "--out", two) == 0
    assert firm.run("release", "--set", two, "--note", firm.note(), "--first") == 1
    assert "more than one run" in capsys.readouterr().err
    approved = firm.method.read_text(encoding="utf-8")
    firm.method.write_text(firm.draft, encoding="utf-8")
    assert firm.run("release", "--set", good, "--note", firm.note(), "--first") == 1
    assert "the method is a draft" in capsys.readouterr().err
    old = approved.replace("2030-01-0", "2029-01-0").replace(
        "reviewed_on = 2029-01-01", "reviewed_on = 2030-01-01"
    )
    firm.method.write_text(old, encoding="utf-8")
    assert firm.run("release", "--set", good, "--note", firm.note(), "--first") == 1
    assert "more than 12 months before" in capsys.readouterr().err


def test_a_set_is_late_after_ten_weekdays_and_dead_after_four_months(firm: Firm, capsys) -> None:
    firm.store.add(FIRST)
    s = firm.save(FIRST)
    firm.day = dt.date(2030, 7, 31)
    assert firm.run("release", "--set", s, "--note", firm.note(), "--first") == 1
    assert "too old to use after 2030-07-31" in capsys.readouterr().err
    firm.day = dt.date(2030, 4, 14)  # released on the 15th, the eleventh weekday after March
    assert firm.run("release", "--set", s, "--note", firm.note(), "--first") == 0
    assert "Late" in capsys.readouterr().out


def test_the_set_compared_with_must_have_been_released(firm: Firm, capsys) -> None:
    firm.store.add(FIRST)
    firm.store.add(NEXT)
    old, new = firm.save(FIRST), firm.save(NEXT)
    assert firm.run("check", "--set", new, "--previous", old) == 1
    assert "never released" in capsys.readouterr().err
    assert firm.run("check", "--set", new) == 2, "say which set is in use, or that there is none"


@pytest.mark.parametrize(
    ("old", "new", "says"),
    [
        ('method = "real_yield"', 'method = "trailing"', "a past average is not an expected return"),
        ("reviewed_on = 2030-01-08\n", "reviewed_on = 2030-01-07\n", "on the same day"),
        ('kind = "cash"', 'kind = "bonds"', "exactly one class of kind cash"),
        ('source = "A stated source"', 'source = "REPLACE"', "source is not filled in"),
    ],
)
def test_a_method_file_that_breaks_the_policy_is_refused(firm: Firm, capsys, old, new, says) -> None:
    text = firm.method.read_text(encoding="utf-8")
    assert firm.run("method") == 0
    assert old in text
    firm.method.write_text(text.replace(old, new, 1), encoding="utf-8")
    assert firm.run("method") != 0
    assert says in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# The monthly check
# --------------------------------------------------------------------------- #
def test_the_monthly_check_adds_one_line_and_asks_for_a_release_past_a_point(firm: Firm, capsys) -> None:
    s, log = firm.first(), firm.root / "checks.csv"
    firm.store.add("2030-04-30", real=0.0275)
    firm.store.add("2030-05-31", real=0.0295)
    for day, action in (("2030-04-30", "none"), ("2030-05-31", "release a new set")):
        assert firm.run("watch", "--set", s, "--date", day, "--log", log) == 0
        assert list(csv.DictReader(log.open(encoding="utf-8")))[-1]["action"] == action
    rows = list(csv.DictReader(log.open(encoding="utf-8")))
    assert [r["class"] for r in rows] == ["tips", "tips"] and rows[0]["set_in_use"] == FIRST
    assert 0.9 < float(rows[0]["move_points"]) < 1.0 < float(rows[1]["move_points"])
    assert firm.run("watch", "--set", s, "--date", "2030-05-31", "--log", log) == 1, "one line a month"
    assert firm.run("watch", "--set", s, "--date", MONTH, "--log", log) == 1, "no run for the month"
    assert len(log.read_text(encoding="utf-8").splitlines()) == 3
    capsys.readouterr()


# --------------------------------------------------------------------------- #
# The skills that use a set
# --------------------------------------------------------------------------- #
def test_the_other_skills_accept_the_files(firm: Firm) -> None:
    s = firm.first()
    ips = _load("ips_tool", IPS / "scripts" / "ips_tool.py")
    plan = _load("plan_tool", REPO / "skills/wealth-planning/financial-plan/scripts/plan_tool.py")
    assert len(plan.read_cma(s / "cma.csv")) == 9
    blocks = tomllib.loads((IPS / "assets" / "building-blocks-template.toml").read_text(encoding="utf-8"))
    cmas = [s / "cma.csv", s / "cma-optimizer.csv"]
    f = ips.forecasts(blocks, cmas, dt.date(2030, 4, 30))
    assert not f["none"] and f["series"]["us_equity"] == "ac_cma_building_block_exval"
    text, months = ips.covariance_text(blocks, "0" * 64, f, cmas, s / "correlation.json")
    assert months == 240 and len(tomllib.loads(text)["matrix"]) == 8


def test_nothing_but_duk_forecast_is_read() -> None:
    text = (SKILL / "scripts" / "cma_set.py").read_text(encoding="utf-8")
    assert text.count("subprocess.run(") == 1 and '[program, "forecast"' in text
    for word in ("psycopg", "parquet", "SELECT ", "import norn", "urllib", "requests"):
        assert word not in text
