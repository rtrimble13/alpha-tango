"""Checks of skills/wealth-planning/client-onboarding/scripts/onboard.py on an invented household.

The mistakes are the ones the client onboarding SOP says must be caught: a late disclosure, a missing
signature, an account outside the agreement, and a transfer started before its comparison. `pt` is stood in
for by a small script that answers from a file.
"""

from __future__ import annotations

import csv
import datetime as dt
import importlib.util
import json
import re
import stat
import sys
from pathlib import Path

import pytest

if sys.version_info < (3, 11):
    pytest.skip("onboard.py needs tomllib", allow_module_level=True)

import tomllib

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "wealth-planning" / "client-onboarding"
_spec = importlib.util.spec_from_file_location("onboard", SKILL / "scripts" / "onboard.py")
ob = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ob)

D = dt.date
PEOPLE = ("Alex Example", "Sam Example")
FAKE_PT = """#!{python}
import json, sys
answers = json.load(open({answers!r}))
words = " ".join(sys.argv[1:])
key = next(k for k in ("account list", "validate", "reconcile") if k in words)
print(json.dumps(answers[key]))
"""


class Home:
    """One prospect's folder, with helpers that call the script as a person would."""

    def __init__(self, tmp: Path) -> None:
        self.tmp, self.root = tmp, tmp / "clients"
        self.root.mkdir()
        self.documents = tmp / "firm-documents.toml"
        text = (SKILL / "assets" / "firm-documents.toml").read_text()
        self.documents.write_text(re.sub(r"version = [\d-]+", "version = 2026-03-15", text))
        assert self.run("open", root=self.root, name="Example household", adviser="Adviser One") == 0
        self.path = self.root / "C001"

    def run(self, command: str, *extra: str, **options: object) -> int:
        words = [command, *extra]
        if command == "open":
            for person in PEOPLE:
                words += ["--decision-maker", person]
        else:
            words += ["--client", str(self.path)]
        for key, value in options.items():
            words += [f"--{key.replace('_', '-')}", str(value)]
        return ob.main(words)

    def deliver(self, day: str, *documents: str) -> None:
        for name in documents or ob.SENT:
            about = ("--about", "Adviser One") if name == "supplement" else ()
            code = self.run("deliver", *about, document=name, version="2026-03-15", method="hand", date=day)
            assert code == 0

    def edit(self, name: str, *changes: tuple[str, str]) -> None:
        f = self.path / name
        text = f.read_text()
        for old, new in changes:
            assert old in text, old
            text = text.replace(old, new)
        f.write_text(text)

    def sign(self, day: str = "2026-06-08") -> None:
        text = (SKILL / "assets" / "agreement-summary.toml").read_text().replace("2030-04-10", day)
        (self.path / "agreement" / f"summary-{day}.toml").write_text(text)
        text = (SKILL / "assets" / "identity.toml").read_text().replace("2030-04-08", "2026-06-04")
        (self.path / "agreement" / "identity.toml").write_text(text)

    def become_client(self) -> None:
        self.deliver("2026-06-03")
        self.sign()
        assert self.run("start", documents=self.documents) == 0

    def finish(self) -> None:
        """Everything the opening check looks for, in order."""
        self.become_client()
        assert self.run("request", date="2026-05-29") == 0
        self.mark_all("received")
        (self.path / "ebs" / "2026-05-29" / "filed.toml").write_text(
            'schema = "filed/1.0"\nkind = "ebs"\nfiled_on = 2026-06-30\nconfirmed_on = 2026-06-30\n'
        )
        move = self.path / "agreement" / "transfers" / "2026-07-02"
        move.mkdir(parents=True)
        text = (SKILL / "assets" / "account-transfer.toml").read_text()
        for old, new in (("06-12", "07-02"), ("06-14", "07-03"), ("06-17", "07-06")):
            text = text.replace(f"2030-{old}", f"2026-{new}")
        (move / "transfer.toml").write_text(text)
        self.book = self.tmp / "household.port"
        self.book.write_text("a database")
        self.statement = self.tmp / "statement.csv"
        self.statement.write_text("account,symbol,quantity\n")
        self.answers = {
            "account list": {
                "data": {"rows": [{"name": n, "status": "open"} for n in ("Joint taxable", "IRA")]}
            },
            "validate": {"data": {"rows": []}, "warnings": []},
            "reconcile": {"data": {}},
        }
        text = (SKILL / "assets" / "opening-check-review.toml").read_text()
        text = text.replace("passed = false", "passed = true").replace('found = ""', 'found = "Agrees."')
        text = text.replace("2030-06-28", "2026-07-20").replace("2030-06-30", "2026-07-21")
        self.review = self.tmp / "review.toml"
        self.review.write_text(text.replace('by = ""', 'by = "Operator"'))

    def mark_all(self, status: str, expected: str = "") -> None:
        f = self.path / "ebs" / "2026-05-29" / "sources" / "document-request.csv"
        with f.open(newline="") as fh:
            rows = list(csv.DictReader(fh))
        for row in rows:
            row.update(status=status, expected=expected)
        with f.open("w", newline="") as fh:
            w = csv.DictWriter(fh, ob.REQUEST_COLUMNS)
            w.writeheader()
            w.writerows(rows)

    def check(self) -> tuple[int, dict]:
        answers = self.tmp / "answers.json"
        answers.write_text(json.dumps(self.answers))
        pt = self.tmp / "pt"
        pt.write_text(FAKE_PT.format(python=sys.executable, answers=str(answers)))
        pt.chmod(pt.stat().st_mode | stat.S_IXUSR)
        code = self.run(
            "check",
            documents=self.documents,
            review=self.review,
            book=self.book,
            statement=self.statement,
            as_of="2026-07-17",
            pt=pt,
        )
        newest = max(
            (self.path / "agreement").glob("opening-check-*.json"), key=lambda p: p.stat().st_mtime_ns
        )
        return code, json.loads(newest.read_text())


@pytest.fixture
def home(tmp_path: Path) -> Home:
    return Home(tmp_path)


# --- Business days ------------------------------------------------------------------------------------------


def test_the_holidays_of_two_known_years():
    assert ob.holidays(2026) == {
        D(2026, 1, 1), D(2026, 1, 19), D(2026, 2, 16), D(2026, 4, 3), D(2026, 5, 25),
        D(2026, 6, 19), D(2026, 7, 3), D(2026, 9, 7), D(2026, 11, 26), D(2026, 12, 25),
    }  # fmt: skip
    # New Year's Day of 2022 fell on a Saturday, and the exchange was open on the Friday before.
    assert D(2021, 12, 31) not in ob.holidays(2021) | ob.holidays(2022)
    assert {D(2022, 6, 20), D(2022, 12, 26), D(2022, 4, 15)} <= ob.holidays(2022)


@pytest.mark.parametrize(
    ("sent", "sign"),
    [
        ("2027-01-06", "2027-01-11"),  # the SOP's example: Thursday and Friday lie between
        ("2027-01-07", "2027-01-12"),  # one day later
        ("2027-01-15", "2027-01-21"),  # over a weekend and a holiday Monday
        ("2027-01-09", "2027-01-13"),  # sent on a Saturday
    ],
)
def test_two_full_business_days_lie_between(sent, sign):
    assert ob.first_signing_day(D.fromisoformat(sent)) == D.fromisoformat(sign)


# --- Opening and sending ------------------------------------------------------------------------------------


def test_open_takes_the_next_code_and_never_reuses_one(home):
    client = tomllib.loads((home.path / "client.toml").read_text())
    assert client["status"] == "prospect" and "since" not in client and client["decision_makers"] == [*PEOPLE]
    (home.root / "C007").mkdir()
    assert home.run("open", root=home.root, name="Another", adviser="Adviser One") == 0
    assert (home.root / "C008" / "client.toml").is_file()


def test_open_refuses_a_repository(home, capsys):
    (home.root / ".git").mkdir()
    assert home.run("open", root=home.root, name="Another", adviser="Adviser One") == 1
    assert "private" in capsys.readouterr().err


def test_ready_names_the_first_day(home, capsys):
    home.deliver("2026-06-03")
    assert home.run("ready", documents=home.documents) == 0
    assert "2026-06-08" in capsys.readouterr().out


def test_a_late_disclosure_moves_the_day(home, capsys):
    home.deliver("2026-06-03", "relationship_summary", "brochure", "privacy_notice")
    assert home.run("ready", documents=home.documents) == 1
    assert (
        "Alex Example has not been sent the brochure supplement about Adviser One" in capsys.readouterr().out
    )
    home.deliver("2026-06-04", "supplement")
    assert home.run("ready", documents=home.documents) == 0
    assert "2026-06-09" in capsys.readouterr().out


def test_an_old_version_does_not_count(home, capsys):
    home.deliver("2026-06-03")
    text = home.documents.read_text().replace(
        'document = "brochure"  # Form ADV Part 2A\nversion = 2026-03-15',
        'document = "brochure"\nversion = 2026-06-01',
    )
    home.documents.write_text(text)
    assert home.run("ready", documents=home.documents) == 1
    assert "the brochure of 2026-03-15, and the current one is of 2026-06-01" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"document": "brochure", "method": "electronic"}, 1),  # no consent
        ({"document": "supplement", "method": "hand"}, 2),  # about nobody
        ({"document": "brochure", "method": "hand", "to": "A Stranger"}, 2),
        ({"document": "brochure", "method": "hand", "date": "2999-01-04"}, 2),
        ({"document": "brochure", "method": "hand", "version": "2026-06-04"}, 2),
    ],
)
def test_deliver_refuses(home, options, code):
    before = (home.path / "agreement" / "deliveries.toml").read_text()
    assert home.run("deliver", **{"version": "2026-03-15", "date": "2026-06-03", **options}) == code
    assert (home.path / "agreement" / "deliveries.toml").read_text() == before


# --- Becoming a client --------------------------------------------------------------------------------------


def test_start_makes_a_client(home, capsys):
    home.become_client()
    client = tomllib.loads((home.path / "client.toml").read_text())
    assert client["status"] == "client" and client["since"] == D(2026, 6, 8)
    out = capsys.readouterr().out
    assert "2026-08-07" in out and "2026-10-06" in out  # 60 and 120 days


SUMMARY = "agreement/summary-2026-06-08.toml"


@pytest.mark.parametrize(
    ("file", "change", "says"),
    [
        (SUMMARY, ('"Sam Example" = 2026-06-08\n', ""), "Sam Example has not signed"),
        (
            SUMMARY,
            ('"Sam Example" = 2026-06-08', '"Sam Example" = 2026-06-05'),
            "first day allowed was 2026-06-08",
        ),
        (SUMMARY, ("firm = 2026-06-08", "firm = 2026-06-05"), "before Alex Example did"),
        (SUMMARY, ("deduct_fee = false", "deduct_fee = false\nthird_party_payments = true"), "P11"),
        (SUMMARY, ('starts = "ips_in_force"', 'starts = "signing"'), "P9"),
        (SUMMARY, ("declined = true", ""), "no refusal, for Sam Example"),
        (SUMMARY, ('client = "C001"', 'client = "C002"'), "this is C001"),
        (SUMMARY, ("trusts = []", 'trusts = ["Example Trust"]'), "No identity record for Example Trust"),
        ("agreement/identity.toml", ('result = "clear"', 'result = "possible"'), "X4"),
        ("agreement/identity.toml", ('result = "clear"', 'result = "not_searched"'), "no sanctions search"),
        ("agreement/identity.toml", ('searched_in = "US', 'was_searched = "US'), "does not say which list"),
        ("agreement/identity.toml", ("expires = 2032-02-11", "expires = 2026-02-11"), "had expired"),
        (
            "agreement/identity.toml",
            ("seen_on = 2026-06-04", "seen_on = 2026-06-09"),
            "after the firm signed",
        ),
        (
            "agreement/identity.toml",
            ('reason = "The entry has another birth date and country."', ""),
            "no reason",
        ),
    ],
)
def test_start_refuses(home, capsys, file, change, says):
    home.deliver("2026-06-03")
    home.sign()
    home.edit(file, change)
    assert home.run("start", documents=home.documents) == 1
    assert says in capsys.readouterr().out
    assert 'status = "prospect"' in (home.path / "client.toml").read_text()


# --- The request and the dates ------------------------------------------------------------------------------


def test_no_document_is_asked_of_a_prospect(home, capsys):
    assert home.run("request", date="2026-05-29") == 1
    assert "P2" in capsys.readouterr().err


def test_one_request_with_a_row_for_each_person(home, capsys):
    home.become_client()
    assert home.run("request", date="2026-05-29", skip="pension statement") == 0
    f = home.path / "ebs" / "2026-05-29" / "sources" / "document-request.csv"
    with f.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["about"] for r in rows if r["item"] == "pay statements"] == [*PEOPLE]
    assert {r["status"] for r in rows if r["item"] == "pension statement"} == {"not_applicable"}
    assert home.run("request", date="2026-05-29") == 1  # a second one is refused


def test_status_counts_the_promised_days(home, capsys):
    home.become_client()
    assert home.run("status", date="2026-08-07") == 0
    assert "0 days left" in capsys.readouterr().out
    assert home.run("status", date="2026-08-08") == 1
    assert "1 days late" in capsys.readouterr().out


# --- The opening check --------------------------------------------------------------------------------------


def test_the_opening_check_passes(home):
    home.finish()
    code, result = home.check()
    assert code == 0, result
    text = (home.path / "agreement" / "opening-check-2026-07-21.md").read_text()
    assert "**Passed**" in text and "weaker than a second person" in text


def broken(home: Home, name: str) -> None:
    transfer = "agreement/transfers/2026-07-02/transfer.toml"
    if name == "an account outside the agreement":
        home.answers["account list"]["data"]["rows"].append({"name": "Old 401(k)", "status": "open"})
    elif name == "an account not opened":
        home.answers["account list"]["data"]["rows"].pop()
    elif name == "a book that does not agree":
        error = {"message": "1 break", "context": {"breaks": ["IRA position VTI: 100 vs custodian 90"]}}
        home.answers["reconcile"] = {"data": None, "error": error}
    elif name == "a warning from pt":
        home.answers["validate"]["warnings"] = ["taxable account has no tax rate schedule"]
    elif name == "a transfer before its comparison":
        home.edit(transfer, ("started_on = 2026-07-06", "started_on = 2026-07-01"))
    elif name == "a comparison before the balance sheet":
        home.edit("ebs/2026-05-29/filed.toml", ("confirmed_on = 2026-06-30", "confirmed_on = 2026-07-10"))
    elif name == "no fiduciary statement":
        home.edit(transfer, ("fiduciary_statement = true", "fiduciary_statement = false"))
    elif name == "no comparison":
        (home.path / transfer).unlink()
    elif name == "an unmarked document":
        home.mark_all("")
    elif name == "an outstanding document with no date":
        home.mark_all("outstanding")
    elif name == "a reviewer who found a fault":
        home.review.write_text(home.review.read_text().replace("passed = true", "passed = false", 1))


@pytest.mark.parametrize(
    ("name", "point"),
    [
        ("an account outside the agreement", 5),
        ("an account not opened", 5),
        ("a book that does not agree", 5),
        ("a warning from pt", 5),
        ("a transfer before its comparison", 7),
        ("a comparison before the balance sheet", 7),
        ("no fiduciary statement", 7),
        ("no comparison", 7),
        ("an unmarked document", 8),
        ("an outstanding document with no date", 8),
        ("a reviewer who found a fault", 3),
    ],
)
def test_the_opening_check_catches(home, name, point):
    home.finish()
    broken(home, name)
    code, result = home.check()
    assert code == 1 and not result["passed"]
    assert [int(k) for k, v in result["points"].items() if v] == [point]


def test_an_outstanding_document_with_a_date_is_allowed(home):
    home.finish()
    home.mark_all("outstanding", "2026-08-14")
    assert home.check()[0] == 0


def test_the_same_person_may_not_check_on_the_same_day(home):
    home.finish()
    home.review.write_text(home.review.read_text().replace("2026-07-21", "2026-07-20"))
    code, result = home.check()
    assert code == 1 and "later day" in result["review"][0]
    home.review.write_text(home.review.read_text().replace('by = "Operator"', 'by = "Reviewer"', 1))
    assert home.check()[0] == 0  # another person may


def test_private_numbers_are_found_and_not_repeated(home):
    home.finish()
    notes = home.path / "journal" / "2026"
    notes.mkdir(parents=True)
    (notes / "2026-06-10-call.md").write_text(
        "SSN 000-12-3456\nAccount number: Z12-3456789\npassword: example\nThe IRA holds 100 shares.\n"
    )
    (notes / "passport-alex.jpg").write_bytes(b"")
    code, result = home.check()
    found = " ".join(result["points"]["9"])
    assert code == 1 and len(result["points"]["9"]) == 4
    assert "line 1" in found and "line 2" in found and "line 3" in found and "passport-alex.jpg" in found
    assert "000-12-3456" not in json.dumps(result) and "3456789" not in json.dumps(result)


def test_a_short_account_number_is_found_and_its_ending_is_not(home):
    home.finish()
    (home.path / "notes.md").write_text("Account number 48213\nAccount number ending 4821\nAcct # 4821\n")
    code, result = home.check()
    assert code == 1 and len(result["points"]["9"]) == 1 and "line 1" in result["points"]["9"][0]


def test_the_check_prints_what_stands_beside_clear(home):
    home.finish()
    home.edit("agreement/identity.toml", ('note = ""', 'note = "The first search used a maiden name"'))
    code, _ = home.check()
    text = (home.path / "agreement" / "opening-check-2026-07-21.md").read_text()
    assert code == 0 and "The first search used a maiden name." in text and "Treasury sanctions list" in text


ON_ITS_WAY = """
[[on_its_way]]
account = "IRA"
statement_date = 2026-06-30
expected = 2026-08-05
"""


def test_an_account_in_transfer_does_not_hold_up_the_others(home):
    home.finish()
    broken(home, "an account not opened")
    home.review.write_text(home.review.read_text() + ON_ITS_WAY)
    code, result = home.check()
    assert code == 0 and result["not_covered"] == ["IRA"]
    text = (home.path / "agreement" / "opening-check-2026-07-21.md").read_text()
    assert "Not covered yet: IRA" in text and "No trade in it until it has arrived" in text


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (("2026-06-30", "2026-06-21"), "not less than 30 days old"),
        (("expected = 2026-08-05", ""), "no date on which it is expected"),
        (('account = "IRA"', 'account = "Old plan"'), "not in the agreement"),
        (('account = "IRA"', 'account = "Joint taxable"'), "does not say it moves"),
    ],
)
def test_an_account_in_transfer_needs_a_fresh_statement_and_a_date(home, change, says):
    home.finish()
    home.review.write_text(home.review.read_text() + ON_ITS_WAY.replace(*change))
    code, result = home.check()
    assert code == 1 and any(says in p for p in result["points"]["5"]), result


def test_accounts_that_are_only_counted_are_named(home):
    home.finish()
    broken(home, "an account outside the agreement")
    text = home.review.read_text()
    home.review.write_text(text.replace("counted_only = []", 'counted_only = ["Old 401(k)"]'))
    code, result = home.check()
    assert code == 0 and "Old 401(k)" in result["notes"]["5"][0]
    home.review.write_text(text.replace("counted_only = []", 'counted_only = ["Old 401(k)", "IRA"]'))
    code, result = home.check()
    assert code == 1 and "the agreement covers it" in result["points"]["5"][0]


REPEATED = """
[repeated]
given_on = 2026-07-13
confirmed_on = 2026-07-14
accepted_by = "CCO"
accepted_on = 2026-07-15
"""


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (("", ""), None),
        (("given_on = 2026-07-13", "given_on = 2026-07-09"), "also came before"),
        (("confirmed_on = 2026-07-14", "confirmed_on = 2026-07-12"), "before the second comparison"),
        (('accepted_by = "CCO"', ""), "needs the CCO's decision"),
        (("accepted_on = 2026-07-15", "accepted_on = 2026-07-13"), "before the client answered"),
        (("confirmed_on = 2026-07-14", ""), "the client's answer"),
    ],
)
def test_a_comparison_that_came_too_early_can_be_repaired(home, change, says):
    home.finish()
    broken(home, "a comparison before the balance sheet")
    f = home.path / "agreement/transfers/2026-07-02/transfer.toml"
    f.write_text(f.read_text() + REPEATED.replace(*change))
    code, result = home.check()
    if says is None:
        assert code == 0 and "under X13" in result["notes"]["7"][0]
    else:
        assert code == 1 and any(says in p for p in result["points"]["7"]), result


def test_a_check_is_never_overwritten(home):
    home.finish()
    home.check()
    home.check()
    assert len(list((home.path / "agreement").glob("opening-check-*.md"))) == 2


def test_the_numbers_match_the_procedure():
    sop = (REPO / "docs" / "sop" / "client-onboarding-sop.md").read_text()
    assert ob.FULL_DAYS == 2 and "at least two full business days before signing" in sop
    assert "issued within 60 days of the agreement, and the plan and IPS in force within 120" in sop
    assert [d for _, d in ob.DUE.values()] == [60, 120, 120]
    assert ob.STATEMENT_DAYS == 30 and "a statement for it less than 30 days old" in sop
    assert "| X13 | A comparison under D1 was given before the client confirmed" in sop
