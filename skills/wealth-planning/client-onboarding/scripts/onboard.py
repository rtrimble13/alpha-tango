#!/usr/bin/env python3
"""Open a client's folder, record what was sent, count the days, and run the opening check.

It follows docs/sop/client-onboarding-sop.md. It never signs, approves, confirms an identity or changes the
book of record, and it says which points only a person can judge. The rules and their numbers are in
references/02-method.md.

Exit codes: 0 done; 1 refused, or the check did not pass; 2 bad arguments or input.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    sys.exit("onboard.py needs Python 3.11 or later (tomllib)")

CLIENT = "client/1.0"
DELIVERIES = "deliveries/1.0"
DOCUMENTS = "firm-documents/1.0"
AGREEMENT = "agreement/1.0"
IDENTITY = "identity/1.0"
TRANSFER = "account-transfer/1.0"
REVIEW = "opening-check-review/1.0"
RESULT = "opening-check/1.0"

STATEMENT_DAYS = 30  # how old a statement may be when it stands in for an account in transfer (E1)
FULL_DAYS = 2  # full business days between the last disclosure and a signature (P3)
DUE = {
    "ebs": ("Balance sheet", 60),
    "plan": ("Financial plan", 120),
    "ips": ("Investment policy", 120),
}  # P21

SENT = ("relationship_summary", "brochure", "supplement", "privacy_notice")
LABEL = {
    "relationship_summary": "relationship summary",
    "brochure": "brochure",
    "supplement": "brochure supplement",
    "privacy_notice": "privacy notice",
}
METHODS = ("hand", "post", "electronic")
SUBJECTS = (
    "cash_flow_and_debt",
    "protection",
    "tax",
    "retirement",
    "education",
    "workplace_benefits",
    "estate",
    "special_situations",
)
MARKS = ("received", "does_not_exist", "not_applicable", "outstanding")
REQUEST_COLUMNS = ("item", "about", "for", "status", "expected", "filed_in", "note")
POINTS = {
    1: "Everyone signed, after the disclosures",
    2: "Identities and the sanctions list",
    3: "The summary matches the agreement",
    4: "The custodian's forms give no more authority than the agreement",
    5: "The accounts in the book are the accounts in the agreement, and agree with the custodian",
    6: "Holdings, purchase dates and cost match the old firm's last statement",
    7: "Every account that moved had its comparison first",
    8: "Every document on the request is marked",
    9: "Nothing is in the folder that should not be",
}
PERSON = (3, 4, 6, 9)  # points that need a person's finding
TEXT = {".md", ".txt", ".toml", ".csv", ".json"}
SSN = re.compile(r"(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])")
ACCOUNT_NUMBER = re.compile(
    r"(?i)\b(?:account|acct)\s*(?:number|no\.?|#)\s*[:=]?\s*[\"']?[A-Z]{0,3}[\d-]{5,}"
)
PASSWORD = re.compile(r"(?i)\bpassword\s*[:=]\s*\S+")
ID_COPY = re.compile(r"(?i)(passport|driver.?s?.?licen[cs]e|id.?card)")
PICTURE = {".pdf", ".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff"}


class OnboardError(Exception):
    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


# --- Business days ------------------------------------------------------------------------------------------


def _nth(year: int, month: int, weekday: int, n: int) -> dt.date:
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _easter(year: int) -> dt.date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    j = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * j) // 451
    month, day = divmod(h + j - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def holidays(year: int) -> set[dt.date]:
    """The regular full-day closings of the New York Stock Exchange (its Rule 7.2), without special ones."""
    out = {
        _nth(year, 1, 0, 3),  # Martin Luther King Jr. Day
        _nth(year, 2, 0, 3),  # Washington's Birthday
        _easter(year) - dt.timedelta(days=2),  # Good Friday
        _nth(year, 6, 0, 1) - dt.timedelta(days=7),  # Memorial Day, the last Monday of May
        _nth(year, 9, 0, 1),  # Labor Day
        _nth(year, 11, 3, 4),  # Thanksgiving
    }
    for month, day in ((1, 1), (6, 19), (7, 4), (12, 25)):
        fixed = dt.date(year, month, day)
        if fixed.weekday() == 6:
            out.add(fixed + dt.timedelta(days=1))
        elif fixed.weekday() == 5:
            # A Saturday New Year's Day is not made up: the Friday before closes the year's books.
            if month != 1:
                out.add(fixed - dt.timedelta(days=1))
        else:
            out.add(fixed)
    return out


def business_day(day: dt.date) -> bool:
    return day.weekday() < 5 and day not in holidays(day.year)


def first_signing_day(delivered: dt.date) -> dt.date:
    """The business day after two full business days have passed since the delivery."""
    day, left = delivered, FULL_DAYS + 1
    while left:
        day += dt.timedelta(days=1)
        left -= business_day(day)
    return day


# --- Files --------------------------------------------------------------------------------------------------


def as_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not a date like 2030-01-15") from exc


def read(path: Path, schema: str) -> dict[str, Any]:
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise OnboardError(f"{path} does not exist", 2) from exc
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise OnboardError(f"{path} cannot be read: {exc}", 2) from exc
    if doc.get("schema") != schema:
        raise OnboardError(f"{path}: schema is {doc.get('schema')!r}, and this script reads {schema!r}", 2)
    return doc


def need(doc: dict[str, Any], key: str, kind: type | tuple[type, ...], where: str) -> Any:
    value = doc.get(key)
    if not isinstance(value, kind) or (isinstance(value, dt.datetime)) or value == "":
        raise OnboardError(f"{where}: `{key}` is missing or is not usable", 2)
    return value


def quote(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def folder(args: argparse.Namespace) -> tuple[Path, dict[str, Any]]:
    path = Path(args.client)
    doc = read(path / "client.toml", CLIENT)
    if not doc.get("decision_makers"):
        raise OnboardError(f"{path / 'client.toml'}: no decision_makers", 2)
    return path, doc


def latest_summary(path: Path, given: str | None) -> Path:
    if given:
        return Path(given)
    found = sorted((path / "agreement").glob("summary-*.toml"))
    if not found:
        raise OnboardError(
            f"no agreement/summary-<date>.toml in {path}. Copy assets/agreement-summary.toml", 2
        )
    return found[-1]


def inside_repository(path: Path) -> bool:
    here = path.resolve()
    return any((p / ".git").exists() for p in (here, *here.parents))


# --- The rules ----------------------------------------------------------------------------------------------


def delivery_findings(
    client: dict[str, Any], sent: dict[str, Any], current: dict[str, Any]
) -> tuple[dict[str, dt.date], list[str]]:
    """The first day each decision-maker may sign, and what is missing."""
    versions: dict[tuple[str, str], dt.date] = {}
    for item in current.get("document", []):
        name = need(item, "document", str, "the firm's documents")
        if name not in SENT:
            raise OnboardError(f"the firm's documents: {name!r} is not one of {', '.join(SENT)}", 2)
        about = item.get("about", "")
        if name == "supplement" and not about:
            raise OnboardError("the firm's documents: a supplement needs `about`, the person it describes", 2)
        versions[(name, about)] = need(item, "version", dt.date, "the firm's documents")

    advisers = sent.get("advisers") or []
    if not advisers:
        raise OnboardError(
            "deliveries.toml: `advisers` is empty. Name each person who will advise the client", 2
        )
    wanted = [(name, "") for name in SENT if name != "supplement"] + [("supplement", a) for a in advisers]

    first: dict[str, dt.date] = {}
    problems: list[str] = []
    for person in client["decision_makers"]:
        days = []
        for name, about in wanted:
            label = LABEL[name] + (f" about {about}" if about else "")
            version = versions.get((name, about))
            if version is None:
                problems.append(f"The firm's list of documents has no {label}.")
                continue
            got = [
                d
                for d in sent.get("delivery", [])
                if (d.get("document"), d.get("about", ""), d.get("to")) == (name, about, person)
            ]
            right = [d["date"] for d in got if d.get("version") == version]
            if right:
                days.append(min(right))
            elif got:
                last = max(d["version"] for d in got)
                problems.append(f"{person} has the {label} of {last}, and the current one is of {version}.")
            else:
                problems.append(f"{person} has not been sent the {label}.")
        if len(days) == len(wanted):
            first[person] = first_signing_day(max(days))
    return first, problems


def signature_findings(
    client: dict[str, Any], summary: dict[str, Any], first: dict[str, dt.date]
) -> list[str]:
    signed = need(summary, "signed", dict, "the agreement summary")
    firm = signed.get("firm")
    people = signed.get("clients") or {}
    problems = []
    for person in client["decision_makers"]:
        day = people.get(person)
        if not isinstance(day, dt.date):
            problems.append(f"{person} has not signed.")
        elif person in first and day < first[person]:
            problems.append(f"{person} signed on {day}. The first day allowed was {first[person]}.")
        elif isinstance(firm, dt.date) and firm < day:
            problems.append(f"The firm signed on {firm}, before {person} did on {day}.")
    problems += [
        f"{p} signed and is not a decision-maker in client.toml."
        for p in people
        if p not in client["decision_makers"]
    ]
    if not isinstance(firm, dt.date):
        problems.append("The firm has not signed.")
    return problems


def identity_findings(client: dict[str, Any], summary: dict[str, Any], identity: dict[str, Any]) -> list[str]:
    firm = (summary.get("signed") or {}).get("firm")
    names = list(client["decision_makers"]) + list(summary.get("trusts") or [])
    rows = {r.get("name"): r for r in identity.get("person", [])}
    problems = []
    for name in names:
        row = rows.get(name)
        if row is None:
            problems.append(f"No identity record for {name}.")
            continue
        for key, what in (
            ("seen_on", "identity was confirmed"),
            ("searched_on", "sanctions list was searched"),
        ):
            day = row.get(key)
            if not isinstance(day, dt.date):
                problems.append(f"{name}: no date on which the {what}.")
            elif isinstance(firm, dt.date) and day > firm:
                problems.append(f"{name}: the {what} on {day}, after the firm signed on {firm}.")
        if not row.get("document") or not row.get("seen_by"):
            problems.append(f"{name}: the kind of document, or who saw it, is missing.")
        expires, seen = row.get("expires"), row.get("seen_on")
        if isinstance(expires, dt.date) and isinstance(seen, dt.date) and expires < seen:
            problems.append(f"{name}: the document had expired when it was seen.")
        result = row.get("result")
        if result == "someone_else" and not row.get("reason"):
            problems.append(f"{name}: a sanctions entry was judged to be someone else, with no reason.")
        elif result == "not_searched":
            problems.append(f"{name}: no sanctions search was made. Search before the firm signs.")
        elif result not in ("clear", "someone_else"):
            problems.append(f"{name}: the sanctions search is not clear. The CCO decides (X4).")
        elif not row.get("searched_in"):
            problems.append(
                f"{name}: the result is `{result}`, and the record does not say which list was searched."
            )
        if row.get("number") or row.get("document_number"):
            problems.append(f"{name}: the record holds a document number. Remove it.")
    return problems


def summary_findings(summary: dict[str, Any]) -> list[str]:
    """What the summary itself must hold, and what the policy does not allow."""
    problems = []
    subjects = (summary.get("scope") or {}).get("planning", [])
    unknown = [s for s in subjects if s not in SUBJECTS]
    if unknown:
        problems.append(f"Unknown planning subjects: {', '.join(unknown)}.")
    decisions = summary.get("decisions") or {}
    if not decisions.get("instructions"):
        problems.append("The summary does not say whose word is enough for which instruction.")
    if decisions.get("tilts") not in ("firm", "client"):
        problems.append("The summary does not say who decides tilts: `firm` or `client`.")
    if decisions.get("voting") not in ("firm", "client"):
        problems.append("The summary does not say who votes on the client's shares: `firm` or `client`.")
    fee = summary.get("fee") or {}
    if fee.get("starts") not in ("ips_in_force", "no_asset_fee"):
        problems.append("An asset-based fee may start only when the IPS is in force (P9).")
    if not isinstance(fee.get("dollars_shown"), (int, float)) or isinstance(fee.get("dollars_shown"), bool):
        problems.append("The fee in dollars that the client was shown is missing (P8).")
    accounts = summary.get("account") or []
    names = [a.get("name") for a in accounts]
    problems += [
        f"Account {n!r} is listed twice." for n in sorted({n for n in names if names.count(n) > 1}, key=str)
    ]
    for a in accounts:
        name = a.get("name")
        if not name:
            problems.append("An account has no name.")
        for key in ("discretion", "deduct_fee"):
            if not isinstance(a.get(key), bool):
                problems.append(f"{name}: `{key}` must be true or false.")
        if a.get("third_party_payments"):
            problems.append(f"{name}: the firm may not send money to anyone but the client (P11).")
    contacts = {c.get("for"): c for c in summary.get("trusted_contact", [])}
    for person in (summary.get("signed") or {}).get("clients") or {}:
        c = contacts.get(person)
        if c is None or not (c.get("name") or c.get("declined") is True):
            problems.append(f"No trusted contact, and no refusal, for {person} (P14).")
    return problems


def request_findings(path: Path) -> list[str]:
    files = sorted(path.glob("ebs/*/sources/document-request.csv"))
    if not files:
        return ["There is no document request."]
    problems = []
    with files[-1].open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        item = row.get("item", "") + (f", {row['about']}" if row.get("about") else "")
        mark = (row.get("status") or "").strip()
        if mark not in MARKS:
            problems.append(f"Not marked: {item}.")
        elif mark == "outstanding":
            try:
                dt.date.fromisoformat((row.get("expected") or "").strip())
            except ValueError:
                problems.append(f"Outstanding with no date: {item}.")
    return problems or ([] if rows else ["The document request is empty."])


def repeated_findings(name: Any, doc: dict[str, Any], first_confirmed: dt.date | None) -> list[str]:
    """X13: a comparison that came too early was given again, and the CCO accepted it."""
    again = doc.get("repeated")
    if not isinstance(again, dict):
        return [f"{name}: the comparison came before the client confirmed a balance sheet (P17). See X13."]
    given, confirmed = again.get("given_on"), again.get("confirmed_on")
    if not isinstance(given, dt.date) or not isinstance(confirmed, dt.date):
        return [f"{name}: X13 needs the day the comparison was given again, and the client's answer to it."]
    problems = []
    if first_confirmed is None or given < first_confirmed:
        problems.append(f"{name}: the second comparison also came before a confirmed balance sheet.")
    if confirmed < given:
        problems.append(f"{name}: the client's answer on {confirmed} came before the second comparison.")
    if not again.get("accepted_by") or not isinstance(again.get("accepted_on"), dt.date):
        problems.append(f"{name}: X13 needs the CCO's decision, with its date.")
    elif again["accepted_on"] < confirmed:
        problems.append(f"{name}: X13 was accepted before the client answered.")
    return problems


def transfer_findings(path: Path, summary: dict[str, Any], noted: list[str] | None = None) -> list[str]:
    confirmed = []
    for f in path.glob("ebs/*/filed.toml"):
        day = read(f, "filed/1.0").get("confirmed_on")
        if isinstance(day, dt.date):
            confirmed.append(day)
    first_confirmed = min(confirmed) if confirmed else None
    done = {}
    for f in sorted(path.glob("agreement/transfers/*/transfer.toml")):
        doc = read(f, TRANSFER)
        done[doc.get("account")] = doc
    problems = []
    for a in summary.get("account") or []:
        if not a.get("moves"):
            continue
        name, doc = a.get("name"), done.get(a.get("name"))
        if doc is None:
            problems.append(f"{name}: there is no comparison of moving and staying.")
            continue
        steps = [
            ("compared_on", "comparison"),
            ("decided_on", "client's decision"),
            ("started_on", "transfer"),
        ]
        days = [(label, doc.get(key)) for key, label in steps]
        missing = [label for label, day in days if not isinstance(day, dt.date)]
        if missing:
            problems.append(f"{name}: no date for the {' or the '.join(missing)}.")
            continue
        for (one, a_day), (two, b_day) in zip(days, days[1:], strict=False):
            if b_day < a_day:
                problems.append(f"{name}: the {two} on {b_day} came before the {one} on {a_day}.")
        if first_confirmed is None or doc["compared_on"] < first_confirmed:
            early = repeated_findings(name, doc, first_confirmed)
            problems += early
            if not early and noted is not None:
                noted.append(
                    f"{name}: the comparison of {doc['compared_on']} came before the balance sheet was "
                    f"confirmed, and was given again on {doc['repeated']['given_on']}. "
                    f"Accepted by {doc['repeated']['accepted_by']} under X13."
                )
        if doc.get("retirement") is True and doc.get("fiduciary_statement") is not True:
            problems.append(f"{name}: no written statement that the firm acts as a fiduciary.")
        if not doc.get("reasons"):
            problems.append(f"{name}: the reasons are missing.")
    return problems


def folder_findings(path: Path) -> list[str]:
    problems = []
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        rel = f.relative_to(path)
        if f.suffix.lower() in PICTURE and ID_COPY.search(f.stem):
            problems.append(f"{rel} looks like a copy of an identity document.")
        if f.suffix.lower() not in TEXT:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for pattern, what in (
                (SSN, "a Social Security number"),
                (ACCOUNT_NUMBER, "an account number"),
                (PASSWORD, "a password"),
            ):
                if pattern.search(line):
                    # Never repeat what was found: the report would hold it too.
                    problems.append(f"{rel}, line {n}, seems to hold {what}.")
    return problems


def run_pt(pt: str, book: Path, *words: str) -> dict[str, Any]:
    cmd = [pt, "--port", str(book), "-f", "json", *words]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OnboardError(f"{pt} did not run: {exc}", 2) from exc
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError as exc:
        raise OnboardError(
            f"`pt {' '.join(words)}` gave no JSON: {(done.stderr or done.stdout)[:300]}", 2
        ) from exc


def waiting_findings(
    review: dict[str, Any], summary: dict[str, Any], day: Any
) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """Accounts still in transfer, which the check lists and does not cover."""
    scope = {a.get("name"): a for a in summary.get("account") or []}
    problems, waiting = [], {}
    for row in review.get("on_its_way", []):
        name, seen, due = row.get("account"), row.get("statement_date"), row.get("expected")
        if name not in scope:
            problems.append(f"{name!r} is listed as on its way, and is not in the agreement.")
            continue
        waiting[name] = row
        if not scope[name].get("moves"):
            problems.append(f"{name}: listed as on its way, and the agreement summary does not say it moves.")
        if not isinstance(due, dt.date):
            problems.append(f"{name}: no date on which it is expected.")
        if not isinstance(seen, dt.date):
            problems.append(f"{name}: no date of the statement that stands in for it.")
        elif isinstance(day, dt.date) and not 0 <= (day - seen).days < STATEMENT_DAYS:
            problems.append(
                f"{name}: its statement of {seen} is not less than {STATEMENT_DAYS} days old on {day}."
            )
    if scope and set(waiting) == set(scope):
        problems.append("Every account is still on its way, so there is nothing to check.")
    return problems, waiting


def book_findings(
    pt: str,
    book: Path,
    statement: Path | None,
    as_of: dt.date | None,
    summary: dict[str, Any],
    waiting: Iterable[str] = (),
    counted: Iterable[str] = (),
) -> list[str]:
    if not book.is_file():
        return [f"The book of record {book} does not exist."]
    problems = []
    listed = run_pt(pt, book, "account", "list")
    if listed.get("error"):
        return [f"`pt account list` failed: {listed['error'].get('message')}"]
    have = {r["name"] for r in listed["data"]["rows"] if r.get("status") == "open"}
    want = {a.get("name") for a in summary.get("account") or []}
    problems += [
        f"Account {n!r} is in the agreement and not in the book."
        for n in sorted(want - have - set(waiting), key=str)
    ]
    problems += [
        f"Account {n!r} is in the book and not in the agreement." for n in sorted(have - want - set(counted))
    ]
    problems += [
        f"Account {n!r} is named as counted only, and the agreement covers it."
        for n in sorted(set(counted) & want, key=str)
    ]
    valid = run_pt(pt, book, "validate")
    if valid.get("error"):
        problems.append(f"`pt validate`: {valid['error'].get('message')}")
    else:
        rows = [r.get("problem") for r in valid["data"].get("rows", [])]
        notes = [w if isinstance(w, str) else w.get("message", str(w)) for w in valid.get("warnings", [])]
        problems += [f"`pt validate`: {x}" for x in rows + notes]
    if statement is None or as_of is None:
        problems.append("The book was not compared with the custodian. Give --statement and --as-of.")
        return problems
    if not statement.is_file():
        raise OnboardError(f"{statement} does not exist", 2)
    told = run_pt(pt, book, "--as-of", as_of.isoformat(), "reconcile", "--against", str(statement))
    if told.get("error"):
        breaks = (told["error"].get("context") or {}).get("breaks") or [told["error"].get("message")]
        problems += [f"Does not agree with the custodian: {b}" for b in breaks]
    return problems


def review_findings(review: dict[str, Any]) -> tuple[list[str], dict[int, dict[str, Any]]]:
    prepared, reviewed = review.get("prepared") or {}, review.get("reviewed") or {}
    problems = []
    for who, row in (("prepared", prepared), ("reviewed", reviewed)):
        if not row.get("by") or not isinstance(row.get("on"), dt.date):
            problems.append(f"The review does not say who {who} the files, and when.")
    if not problems:
        same = prepared["by"].strip().casefold() == reviewed["by"].strip().casefold()
        if reviewed["on"] < prepared["on"]:
            problems.append("The review is dated before the work.")
        elif same and reviewed["on"] <= prepared["on"]:
            problems.append("The person who opened the files must check them on a later day (P20).")
    return problems, {p.get("number"): p for p in review.get("point", [])}


# --- Commands -----------------------------------------------------------------------------------------------


def cmd_open(args: argparse.Namespace) -> int:
    root = Path(args.root)
    if not root.is_dir():
        raise OnboardError(f"{root} is not a folder", 2)
    if inside_repository(root):
        raise OnboardError(f"{root} is inside a repository. Client folders are private and never go in one")
    used = [int(m.group(1)) for p in root.iterdir() if (m := re.fullmatch(r"C(\d{3,})", p.name))]
    code = f"C{max(used, default=0) + 1:03d}"
    path = root / code
    (path / "agreement").mkdir(parents=True)
    makers = ", ".join(quote(x) for x in args.decision_maker)
    (path / "client.toml").write_text(
        f'schema = "{CLIENT}"\ncode = "{code}"\nname = {quote(args.name)}\nstatus = "prospect"\n'
        f"decision_makers = [{makers}]\n",
        encoding="utf-8",
    )
    advisers = ", ".join(quote(x) for x in args.adviser)
    (path / "agreement" / "deliveries.toml").write_text(
        f'schema = "{DELIVERIES}"\nadvisers = [{advisers}]  # each person who will advise this client\n',
        encoding="utf-8",
    )
    print(f"Opened {path}, for a prospect. Put the note of the first conversation in journal/<year>/.")
    return 0


def cmd_deliver(args: argparse.Namespace) -> int:
    path, client = folder(args)
    file = path / "agreement" / "deliveries.toml"
    sent = read(file, DELIVERIES)
    if args.document == "supplement" and args.about not in (sent.get("advisers") or []):
        raise OnboardError("a supplement needs --about, one of the advisers in deliveries.toml", 2)
    if args.document != "supplement" and args.about:
        raise OnboardError("--about is only for a supplement", 2)
    if args.date > dt.date.today():
        raise OnboardError(f"{args.date} has not come yet. Record a delivery after it is made", 2)
    if args.version > args.date:
        raise OnboardError(f"the version of {args.version} is later than the delivery on {args.date}", 2)
    if args.method == "electronic" and (args.consent is None or args.consent > args.date):
        raise OnboardError(
            "electronic delivery needs --consent, the date they agreed to it in writing, by then"
        )
    people = args.to or client["decision_makers"]
    strangers = [p for p in people if p not in client["decision_makers"]]
    if strangers:
        raise OnboardError(f"not a decision-maker in client.toml: {', '.join(strangers)}", 2)
    text = file.read_text(encoding="utf-8")
    for person in people:
        text += f'\n[[delivery]]\ndocument = "{args.document}"\n'
        if args.about:
            text += f"about = {quote(args.about)}\n"
        text += (
            f'version = {args.version}\nto = {quote(person)}\nmethod = "{args.method}"\ndate = {args.date}\n'
        )
        if args.consent:
            text += f"consent = {args.consent}\n"
    tomllib.loads(text)
    file.write_text(text, encoding="utf-8")
    print(f"Recorded the {LABEL[args.document]} of {args.version} to {', '.join(people)}.")
    return 0


def _ready(path: Path, client: dict[str, Any], documents: str) -> tuple[dict[str, dt.date], list[str]]:
    sent = read(path / "agreement" / "deliveries.toml", DELIVERIES)
    return delivery_findings(client, sent, read(Path(documents), DOCUMENTS))


def cmd_ready(args: argparse.Namespace) -> int:
    path, client = folder(args)
    first, problems = _ready(path, client, args.documents)
    if problems:
        print("Not ready to sign:")
        print("\n".join(f"- {p}" for p in problems))
        return 1
    for person, day in first.items():
        print(f"{person}: may sign from {day:%A}, {day}")
    print(f"The household may sign together from {max(first.values())}.")
    return 0


def _signed(path: Path, client: dict[str, Any], summary: dict[str, Any], documents: str) -> list[str]:
    first, problems = _ready(path, client, documents)
    return problems + signature_findings(client, summary, first)


def _identified(path: Path, client: dict[str, Any], summary: dict[str, Any]) -> list[str]:
    file = path / "agreement" / "identity.toml"
    if not file.is_file():
        return ["There is no agreement/identity.toml."]
    return identity_findings(client, summary, read(file, IDENTITY))


def identity_notes(path: Path) -> list[str]:
    """What the record says beside each result, so that `clear` is never read without it."""
    file = path / "agreement" / "identity.toml"
    rows = read(file, IDENTITY).get("person", []) if file.is_file() else []
    out = []
    for row in rows:
        said = [f"searched {row['searched_in']}"] if row.get("searched_in") else []
        said += [str(row[k]) for k in ("reason", "note") if row.get(k)]
        if said:
            out.append(f"{row.get('name')}: {'; '.join(said).rstrip('.')}.")
    return out


def cmd_start(args: argparse.Namespace) -> int:
    path, client = folder(args)
    if client.get("status") != "prospect":
        raise OnboardError(
            f"client.toml says {client.get('status')!r}, and only a prospect can become a client"
        )
    file = latest_summary(path, args.summary)
    summary = read(file, AGREEMENT)
    problems = _signed(path, client, summary, args.documents) + _identified(path, client, summary)
    problems += summary_findings(summary)
    if summary.get("client") != client["code"]:
        problems.append(f"{file.name} is for {summary.get('client')!r}, and this is {client['code']}.")
    if problems:
        print("Still a prospect. The firm does no work until these are settled:")
        print("\n".join(f"- {p}" for p in problems))
        return 1
    since = summary["signed"]["firm"]
    toml = path / "client.toml"
    old = 'status = "prospect"'
    text = toml.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise OnboardError(f"client.toml does not hold the line {old} once. Change it by hand", 2)
    toml.write_text(text.replace(old, f'status = "client"\nsince = {since}'), encoding="utf-8")
    print(f"{client['code']} is a client since {since}.")
    for label, days in DUE.values():
        print(f"- {label} due by {since + dt.timedelta(days=days)}")
    return 0


def cmd_request(args: argparse.Namespace) -> int:
    path, client = folder(args)
    if client.get("status") != "client":
        raise OnboardError("no document is asked for before the agreement is signed (P2)")
    out = path / "ebs" / args.date.isoformat() / "sources" / "document-request.csv"
    if out.exists():
        raise OnboardError(f"{out} exists. One request serves every document: add to it")
    source = Path(__file__).resolve().parent.parent / "assets" / "request-items.toml"
    items = read(source, "request-items/1.0")["item"]
    known = {i["item"] for i in items}
    wrong = [s for s in args.skip if s not in known]
    if wrong:
        raise OnboardError(f"not on the list: {', '.join(wrong)}", 2)
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with out.open("w", encoding="utf-8", newline="") as fh:
        rows = csv.DictWriter(fh, REQUEST_COLUMNS, lineterminator="\n")
        rows.writeheader()
        for i in items:
            for person in client["decision_makers"] if i.get("each_person") else [""]:
                mark = "not_applicable" if i["item"] in args.skip else ""
                rows.writerow(
                    {
                        "item": i["item"],
                        "about": person,
                        "for": i["for"],
                        "status": mark,
                        "note": i.get("note", ""),
                    }
                )
                count += not mark
    print(f"Wrote {out}, with {count} documents to ask for. Mark each one: {', '.join(MARKS)}.")
    return 0


def _due_lines(path: Path, since: dt.date, today: dt.date) -> tuple[list[str], bool]:
    lines, late = [], False
    for key, (label, days) in DUE.items():
        due = since + dt.timedelta(days=days)
        done = None
        for f in path.glob(f"{key}/*/filed.toml"):
            doc = read(f, "filed/1.0")
            day = doc.get("confirmed_on") or doc.get("filed_on")
            if isinstance(day, dt.date) and (done is None or day < done):
                done = day
        if done:
            state = f"done on {done}" + ("" if done <= due else f", {(done - due).days} days late")
        elif today > due:
            state, late = f"{(today - due).days} days late. Has the client been told? (P21, X9)", True
        else:
            state = f"{(due - today).days} days left"
        lines.append(f"{label}: due by {due}, {state}")
    return lines, late


def cmd_status(args: argparse.Namespace) -> int:
    path, client = folder(args)
    if client.get("status") != "client":
        print(f"{client['code']} is a {client.get('status')}. No date is running.")
        return 0
    since = need(client, "since", dt.date, "client.toml")
    lines, late = _due_lines(path, since, args.date)
    print(f"{client['code']}, client since {since}. On {args.date}:")
    print("\n".join(f"- {x}" for x in lines))
    open_items = request_findings(path)
    if open_items:
        print("The document request:")
        print("\n".join(f"- {x}" for x in open_items))
    return 1 if late else 0


def cmd_check(args: argparse.Namespace) -> int:
    path, client = folder(args)
    if client.get("status") != "client":
        raise OnboardError("the opening check is for a client. Run `start` first")
    file = latest_summary(path, args.summary)
    summary = read(file, AGREEMENT)
    review = read(Path(args.review), REVIEW)
    who, points = review_findings(review)
    given = args.book or (client.get("books") or {}).get("portfolio")
    if not given:
        raise OnboardError(
            "no book of record: client.toml has no [books] portfolio, and --book was not given", 2
        )

    day = review.get("reviewed", {}).get("on") or args.date
    late, waiting = waiting_findings(review, summary, day)
    counted = [str(n) for n in review.get("counted_only") or []]
    noted: dict[int, list[str]] = {n: [] for n in POINTS}
    noted[2] = identity_notes(path)
    noted[5] = [
        f"Not covered yet: {n}, on its way, expected on {r.get('expected')}." for n, r in waiting.items()
    ] + [f"Counted in the policy and not managed: {n}." for n in counted]

    found: dict[int, list[str]] = {n: [] for n in POINTS}
    found[1] = _signed(path, client, summary, args.documents)
    found[2] = _identified(path, client, summary)
    found[3] = summary_findings(summary)
    found[5] = late + book_findings(
        args.pt,
        Path(given).expanduser(),
        Path(args.statement) if args.statement else None,
        args.as_of,
        summary,
        waiting,
        counted,
    )
    found[7] = transfer_findings(path, summary, noted[7])
    found[8] = request_findings(path)
    found[9] = folder_findings(path)
    for n in PERSON:
        row = points.get(n) or {}
        if not row.get("found"):
            found[n].append("The reviewer has not said what they found.")
        elif row.get("passed") is not True:
            found[n].append(f"The reviewer did not pass it: {row['found']}")

    passed = not who and not any(found.values())
    out = write_check(path, client, file, review, points, found, noted, sorted(waiting), who, passed, day)
    print(f"The opening check {'passed' if passed else 'did NOT pass'}. See {out}.")
    for name in sorted(waiting):
        print(f"- No trade in {name} until it has arrived and this check has been repeated with it.")
    for n, problems in found.items():
        for p in problems:
            print(f"- {n}. {p}")
    for p in who:
        print(f"- {p}")
    return 0 if passed else 1


def write_check(
    path: Path,
    client: dict[str, Any],
    summary: Path,
    review: dict[str, Any],
    points: dict[int, dict[str, Any]],
    found: dict[int, list[str]],
    noted: dict[int, list[str]],
    waiting: list[str],
    who: list[str],
    passed: bool,
    day: Any,
) -> Path:
    base = path / "agreement" / f"opening-check-{day}"
    out, n = base.with_suffix(".md"), 1
    while out.exists():
        n += 1
        out = base.with_name(f"{base.name}-{n}.md")
    prepared, reviewed = review.get("prepared") or {}, review.get("reviewed") or {}
    lines = [
        f"# Opening check: {client['code']}",
        "",
        f"**{'Passed' if passed else 'Not passed. No trade is made and no IPS is approved.'}**",
        "",
        f"- Files opened by {prepared.get('by', 'not stated')}, {prepared.get('on', 'no date')}",
        f"- Checked by {reviewed.get('by', 'not stated')}, {reviewed.get('on', 'no date')}",
        f"- Agreement summary: `{summary.name}`",
    ]
    if passed and prepared["by"].strip().casefold() == reviewed["by"].strip().casefold():
        lines.append(
            "- The same person opened the files and checked them, on a later day. "
            "That is weaker than a second person."
        )
    lines += [
        f"- **Not covered yet: {n}.** No trade in it until it has arrived and this check has been repeated "
        "with it."
        for n in waiting
    ]
    lines += [f"- {p}" for p in who]
    lines += ["", "| # | Point | Result | Found |", "|---|---|---|---|"]
    for num, title in POINTS.items():
        said = (points.get(num) or {}).get("found", "")
        text = " ".join([" ".join(found[num]) or said or "Nothing wrong.", *noted[num]])
        text = text.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {num} | {title} | {'Fails' if found[num] else 'Passes'} | {text} |")
    lines += [
        "",
        "The script read points 1, 2, 5, 7 and 8, and what it could of 3 and 9. The reviewer judged 3, 4, 6 "
        "and 9. The script reads text files only: a number inside a PDF or a picture is not found.",
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    result = {
        "schema": RESULT,
        "client": client["code"],
        "passed": passed,
        "summary": summary.name,
        "points": {str(k): v for k, v in found.items()},
        "notes": {str(k): v for k, v in noted.items() if v},
        "not_covered": waiting,
        "review": who,
    }
    out.with_suffix(".json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return out


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="onboard.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)

    def add(name: str, func: Any, text: str, client: bool = True) -> argparse.ArgumentParser:
        s = sub.add_parser(name, help=text, description=text)
        s.set_defaults(func=func)
        if client:
            s.add_argument("--client", required=True, help="the client's folder")
        return s

    s = add("open", cmd_open, "Make a prospect's folder, with the next code.", client=False)
    s.add_argument("--root", required=True, help="the folder that holds every client's folder")
    s.add_argument("--name", required=True)
    s.add_argument("--decision-maker", action="append", required=True)
    s.add_argument("--adviser", action="append", required=True, help="each person who will advise them")

    s = add("deliver", cmd_deliver, "Record a disclosure that has been sent.")
    s.add_argument("--document", choices=SENT, required=True)
    s.add_argument("--about", help="for a supplement: the adviser it describes")
    s.add_argument("--version", type=as_date, required=True, help="the date on the document")
    s.add_argument("--to", action="append", help="a decision-maker; all of them if left out")
    s.add_argument("--method", choices=METHODS, required=True)
    s.add_argument("--consent", type=as_date, help="when they agreed in writing to electronic delivery")
    s.add_argument("--date", type=as_date, required=True)

    documents = "the firm's list of its current disclosures (assets/firm-documents.toml)"
    s = add("ready", cmd_ready, "Say from which day the agreement may be signed.")
    s.add_argument("--documents", required=True, help=documents)

    s = add("start", cmd_start, "Make a prospect a client, if the signatures and identities are in order.")
    s.add_argument("--documents", required=True, help=documents)
    s.add_argument("--summary", help="the agreement summary; the latest if left out")

    s = add("request", cmd_request, "Write the one document request.")
    s.add_argument("--date", type=as_date, required=True, help="the as-of date of the first balance sheet")
    s.add_argument("--skip", action="append", default=[], help="an item that does not apply")

    s = add("status", cmd_status, "Compare the promised dates with what is done.")
    s.add_argument("--date", type=as_date, default=dt.date.today())

    s = add("check", cmd_check, "Run the opening check.")
    s.add_argument("--documents", required=True, help=documents)
    s.add_argument(
        "--review", required=True, help="the reviewer's findings (assets/opening-check-review.toml)"
    )
    s.add_argument("--summary", help="the agreement summary; the latest if left out")
    s.add_argument("--book", help="the .port file; client.toml's [books] if left out")
    s.add_argument("--statement", help="the custodian's positions, as `pt reconcile --against` reads them")
    s.add_argument("--as-of", type=as_date, help="the date of the statement")
    s.add_argument("--date", type=as_date, default=dt.date.today())
    s.add_argument("--pt", default="pt", help="portable's pt")

    args = p.parse_args(argv if argv is None else list(argv))
    try:
        return args.func(args)
    except OnboardError as exc:
        print(f"onboard.py: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
