"""Tests for skills/portfolio-management/portfolio-optimization/scripts/trade_orders.py.

The proposals are real po output (tests/fixtures/portfolio_management/demo-2025-12-31.tar.gz). The
book is a stand-in: a small SQLite file and a `pt` that enters trades in it and answers from it, so
CI needs no portable install. What the stand-in answers has the shape of portable 0.37.0's.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import sqlite3
import stat
import sys
import tarfile
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "portfolio-management" / "portfolio-optimization" / "scripts" / "trade_orders.py"
FIX = REPO / "tests" / "fixtures" / "portfolio_management"

_spec = importlib.util.spec_from_file_location("trade_orders", SCRIPT)
to = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(to)

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the stand-in pt is a POSIX script")

# Accounts' cash, the closing prices of a later day, and what `tax` and `drift` answer, are in the
# book's `setup` row, so each test can state its own.
FAKE_PT = """#!{python}
import json, sqlite3, sys
argv = sys.argv[1:]
def opt(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
port = opt("--port")
db = sqlite3.connect(port)
setup = json.loads(db.execute("select body from setup").fetchone()[0])
trades = [json.loads(r[0]) for r in db.execute("select body from trades order by id")]
def answer(data):
    print(json.dumps({{"data": data, "warnings": []}})); sys.exit(0)
def refuse(code, message):
    print(json.dumps({{"data": None, "error": {{"code": code, "message": message}}}})); sys.exit(4)
rest = argv[argv.index("--format") + 2:]
if rest[0] in ("buy", "sell"):
    if rest[1] in setup.get("refused", []):
        refuse("PT-E-VALIDATION", "not in this account")
    t = {{"txn_type": rest[0], "symbol": rest[1], "account": opt("-a"), "quantity": opt("--qty"),
         "price": opt("--price"), "trade_date": opt("--date"), "lots": opt("--lots")}}
    db.execute("insert into trades(body) values (?)", [json.dumps(t)]); db.commit()
    answer({{"txn_id": len(trades) + 1}})
if rest[:2] == ["account", "list"]:
    cash = {{k: float(v) for k, v in setup["cash"].items()}}
    for t in trades:
        sign = 1 if t["txn_type"] == "sell" else -1
        cash[t["account"]] += sign * float(t["quantity"]) * float(t["price"])
    answer({{"rows": [{{"name": k, "cash": f"{{v:.2f}}"}} for k, v in cash.items()]}})
if rest[0] == "tax":
    tax, washed = setup["tax"] if trades else ("0", "0")
    answer({{"total_estimated_tax": tax, "wash_sales": {{"disallowed": washed}}}})
if rest[:2] == ["allocation", "drift"]:
    answer({{"rows": [{{"asset_class": k, "status": v}} for k, v in setup["drift"].items()]}})
if rest[0] == "value" or rest[:2] == ["price", "load"]:
    answer({{}})
if rest[:2] == ["price", "show"]:
    price = setup["close"].get(rest[2])
    answer({{"rows": [{{"price": price}}] if price else []}})
if rest[:2] == ["trade", "check"]:
    rows = [{{**t, "txn_id": n, "verdict": setup.get("verdict", "within")}} for n, t in enumerate(trades, 1)]
    answer({{"rows": rows}})
if rest[:2] == ["trade", "show"]:
    answer({{"lot_selection": trades[int(rest[2]) - 1]["lots"]}})
refuse("PT-E-USAGE", " ".join(rest))
"""

SETUP = {
    "cash": {"Brokerage": "25132.00", "Rollover IRA": "36280.00"},
    "tax": ["-86.56", "0"],
    "drift": {"growth": "inside", "value": "inside", "cash": "inside"},
    "close": {"CHAR": "27.40", "BRAV": "72.00"},
}
SELL = ("sell", "CHAR", "Brokerage", "300", "27.23", "@7:300")
BUY = ("buy", "BRAV", "Rollover IRA", "501", "72.31", None)


@pytest.fixture
def run(tmp_path: Path) -> Path:
    folder = tmp_path / "run"
    with tarfile.open(FIX / "demo-2025-12-31.tar.gz") as tar:
        tar.extractall(folder, filter="data")
    return folder


@pytest.fixture
def pt(tmp_path: Path) -> str:
    path = tmp_path / "pt"
    path.write_text(FAKE_PT.format(python=sys.executable), encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


def _book(path: Path, trades=(), **setup) -> Path:
    db = sqlite3.connect(path)
    db.execute("create table setup(body text)")
    db.execute("create table trades(id integer primary key, body text)")
    db.execute("insert into setup values (?)", [json.dumps({**SETUP, **setup})])
    for side, symbol, account, quantity, price, lots in trades:
        t = {"txn_type": side, "symbol": symbol, "account": account, "quantity": quantity}
        t |= {"price": price, "trade_date": "2026-01-02", "lots": lots}
        db.execute("insert into trades(body) values (?)", [json.dumps(t)])
    db.commit()
    db.close()
    return path


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _orders(folder: Path, out: Path, **change) -> int:
    given = {"run": "rebalance", "trade-date": "2026-01-02", "recommended-by": "PM", "discretion": "yes"}
    args = [x for k, v in {**given, **change}.items() for x in (f"--{k}", v)]
    return to.main(["orders", "--in", str(folder), "--out", str(out), *args])


def _change_run(run: Path, change) -> None:
    path = run / "runs" / "rebalance.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    change(doc["data"])
    path.write_text(json.dumps(doc), encoding="utf-8")


def _compare(pt: str, out: Path, book: Path, *more: str) -> int:
    span = ["--from", "2026-01-02", "--to", "2026-01-02"]
    return to.main(
        ["compare", "--orders", str(out / "orders.json"), "--port", str(book), "--pt", pt, *span, *more]
    )


def _rehearse(pt: str, out: Path, book: Path, *more: str) -> int:
    target = out / "rehearsal.port"
    return to.main(
        ["rehearse", "--orders", str(out / "orders.json"), "--port", str(book), "--out", str(target)]
        + ["--pt", pt, *more]
    )


# --------------------------------------------------------------------------- #
# choices
# --------------------------------------------------------------------------- #


def test_choices_sets_not_trading_beside_each_proposal_and_withholds_a_failed_one(run, capsys):
    assert to.main(["choices", "--in", str(run), "--sum", "shares=growth,value"]) == 0
    text = capsys.readouterr().out
    lines = [line for line in text.splitlines() if line.startswith("| ")]
    assert [line.split("|")[1].strip() for line in lines] == ["Choice", ":---", "Not trading", "rebalance"]
    classes = json.loads((run / "runs" / "rebalance.json").read_text(encoding="utf-8"))["data"]["classes"]
    after = sum(Decimal(c["weight_after"]) for c in classes if c["asset_class"] != "cash")
    assert to.run_tool.fmt_weight(after) in lines[-1]
    assert "value" in lines[2] and "none" in lines[3]
    assert "Withheld: trades failed its checks" in text  # worse than not trading (D3)


def test_choices_refuses_a_class_the_policy_does_not_have(run, capsys):
    assert to.main(["choices", "--in", str(run), "--sum", "shares=growth,gold"]) == 2
    assert "no class gold" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# orders
# --------------------------------------------------------------------------- #


def test_orders_copies_each_trade_and_leaves_room_for_the_record(run, tmp_path):
    out = tmp_path / "trades"
    assert _orders(run, out) == 0
    trades = json.loads((run / "runs" / "rebalance.json").read_text(encoding="utf-8"))["data"]["rows"]
    doc = json.loads((out / "orders.json").read_text(encoding="utf-8"))
    for order, trade in zip(doc["orders"], trades, strict=True):
        for mine, theirs in (("reference_price", "price"), ("estimated_amount", "gross_amount")):
            assert order[mine] == trade[theirs]
        assert all(order[k] == trade[k] for k in ("account", "side", "symbol", "quantity", "lots"))
    with (out / "orders.csv").open(encoding="utf-8", newline="") as f:
        sheet = list(csv.DictReader(f))
    assert [r["symbol"] for r in sheet] == ["CHAR", "BRAV"]
    assert sheet[0]["recommended_by"] == "PM" and sheet[0]["discretionary"] == "yes"
    assert sheet[0]["placed_by"] == sheet[0]["broker"] == ""


def test_orders_refuses_a_proposal_that_failed_its_checks(run, tmp_path, capsys):
    assert _orders(run, tmp_path / "t", run="trades") == 2
    assert "withheld" in capsys.readouterr().err
    assert not (tmp_path / "t").exists()


def test_orders_refuses_a_run_without_trades(run, tmp_path, capsys):
    assert _orders(run, tmp_path / "t", run="frontier") == 2
    assert "has no trades" in capsys.readouterr().err


@pytest.mark.parametrize("day, code", [("2026-01-07", 0), ("2026-01-08", 2), ("2025-12-30", 2)])
def test_orders_refuses_prices_older_than_five_weekdays_or_from_the_future(run, tmp_path, day, code):
    assert _orders(run, tmp_path / "t", **{"trade-date": day}) == code


def test_orders_asks_where_the_tax_comes_from_when_the_cash_falls_short(run, tmp_path, capsys):
    def owe(data):
        data["accounts"][0]["replayed_tax"] = "900.00"
        data["tax_model"]["model_tax"] = "900.00"
        data["accounts"][0]["cash_after"] = "899.99"
        data["parameters"]["raises"] = [{"account": "Brokerage", "amount": "1"}]  # D3 does not apply

    _change_run(run, owe)
    assert _orders(run, tmp_path / "t") == 2
    assert "less than its estimated tax of 900.00" in capsys.readouterr().err
    assert _orders(run, tmp_path / "t", **{"tax-paid-from": "the client's bank"}) == 0
    doc = json.loads((tmp_path / "t" / "orders.json").read_text(encoding="utf-8"))
    assert doc["tax_paid_from"] == "the client's bank"


def _as_comparison(folder: Path) -> None:
    path = folder / "plan.json"
    plan = json.loads(path.read_text(encoding="utf-8"))
    next(r for r in plan["runs"] if r["id"] == "rebalance")["comparison"] = True
    path.write_text(json.dumps(plan), encoding="utf-8")


def _above_the_tax_limit(folder: Path) -> None:
    path = folder / "plan.json"
    plan = json.loads(path.read_text(encoding="utf-8"))
    plan["limits"]["max_tax"] = "-100"
    path.write_text(json.dumps(plan), encoding="utf-8")


@pytest.mark.parametrize(
    "change, shown, asked",
    [
        (_as_comparison, "rebalance (comparison)", "it is a comparison"),
        (_above_the_tax_limit, "above the plan's tax limit", "its tax is above the plan's limit"),
    ],
)
def test_a_choice_beyond_the_ips_is_shown_and_ordered_only_when_agreed(
    run, tmp_path, capsys, change, shown, asked
):
    change(run)
    assert to.main(["choices", "--in", str(run)]) == 0
    assert shown in capsys.readouterr().out
    assert _orders(run, tmp_path / "t") == 2
    assert asked in capsys.readouterr().err
    assert _orders(run, tmp_path / "t", agreed="letter of 2026-01-02") == 0
    doc = json.loads((tmp_path / "t" / "orders.json").read_text(encoding="utf-8"))
    assert doc["agreed"] == "letter of 2026-01-02" and len(doc["needs_agreement"]) == 1


def test_orders_never_overwrites_a_list(run, tmp_path):
    assert _orders(run, tmp_path / "t") == 0
    assert _orders(run, tmp_path / "t") == 2


# --------------------------------------------------------------------------- #
# rehearse
# --------------------------------------------------------------------------- #


@pytest.fixture
def out(run: Path, tmp_path: Path) -> Path:
    folder = tmp_path / "trades"
    assert _orders(run, folder) == 0
    return folder


def test_a_rehearsal_enters_the_orders_in_a_copy_only(out, pt, tmp_path):
    book = _book(tmp_path / "book.port")
    before = _sha(book)
    assert _rehearse(pt, out, book) == 0
    assert _sha(book) == before
    db = sqlite3.connect(out / "rehearsal.port")
    entered = [json.loads(r[0]) for r in db.execute("select body from trades order by id")]
    db.close()
    assert [(t["symbol"], Decimal(t["price"]), t["lots"]) for t in entered] == [
        ("CHAR", Decimal("27.23"), "@7:300"),
        ("BRAV", Decimal("72.31"), None),
    ]
    assert _rehearse(pt, out, book) == 2  # a second rehearsal needs a fresh copy


@pytest.mark.parametrize(
    "setup, words",
    [
        ({"tax": ["-50.00", "0"]}, "a new review is needed"),
        ({"tax": ["-86.56", "120"]}, "a wash sale: 120.00"),
        ({"drift": {"growth": "inside", "value": "below", "cash": "inside"}}, "value ends below"),
        ({"refused": ["BRAV"]}, "refused, PT-E-VALIDATION"),
        ({"cash": {"Brokerage": "0", "Rollover IRA": "36000"}}, "buy 4 fewer BRAV"),
    ],
)
def test_a_rehearsal_reports_what_must_be_resolved(out, pt, tmp_path, capsys, setup, words):
    assert _rehearse(pt, out, _book(tmp_path / "book.port", **setup)) == 1
    assert words in capsys.readouterr().out


def test_on_the_trading_day_the_same_orders_are_tested_at_new_prices(out, pt, tmp_path, capsys):
    book = _book(tmp_path / "book.port", tax=["400.00", "0"])
    assert _rehearse(pt, out, book, "--as-of", "2026-01-02") == 0  # up 486.56, within 500
    db = sqlite3.connect(out / "rehearsal.port")
    entered = [json.loads(r[0]) for r in db.execute("select body from trades order by id")]
    db.close()
    assert [(t["quantity"], t["price"]) for t in entered] == [("300", "27.40"), ("501", "72.00")]
    (out / "rehearsal.port").unlink()
    dearer = _book(tmp_path / "dearer.port", tax=["420.00", "0"])
    assert _rehearse(pt, out, dearer, "--as-of", "2026-01-02") == 1  # up 506.56
    assert "a new review is needed" in capsys.readouterr().out


def test_a_rehearsal_refuses_an_old_plan_or_a_missing_price(out, pt, tmp_path, capsys):
    assert _rehearse(pt, out, _book(tmp_path / "a.port"), "--as-of", "2026-01-08") == 2
    assert "Collect the plan again" in capsys.readouterr().err
    assert _rehearse(pt, out, _book(tmp_path / "b.port", close={}), "--as-of", "2026-01-02") == 2
    assert "no closing price" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# compare
# --------------------------------------------------------------------------- #


def test_fills_as_approved_leave_nothing_to_resolve_even_in_parts(out, pt, tmp_path, capsys):
    parts = [("buy", "BRAV", "Rollover IRA", "500", "72.00", None)]
    parts += [("buy", "BRAV", "Rollover IRA", "1", "77.01", None)]
    book = _book(tmp_path / "book.port", [SELL, *parts])
    before = _sha(book)
    assert _compare(pt, out, book) == 0
    text = capsys.readouterr().out
    assert "Every order was filled as approved" in text and "72.01" in text
    assert _sha(book) == before


@pytest.mark.parametrize(
    "fills, words",
    [
        ([SELL], "order 2, buy 501 BRAV in Rollover IRA: no fill"),
        ([SELL, (*BUY[:3], "510", *BUY[4:])], "510 filled"),
        ([SELL, ("buy", "BRAV", "Brokerage", "501", "72.31", None)], "in Brokerage: a wrong account?"),
        ([SELL, BUY, ("buy", "ECHO", "Brokerage", "10", "5", None)], "buy 10 ECHO in Brokerage"),
        ([(*SELL[:5], "@3:300"), BUY], "tax lots @3:300, not @7:300"),
        ([(*SELL[:5], None), BUY], "tax lots none recorded"),
    ],
    ids=["missing", "quantity", "wrong account", "extra", "other lots", "no lots"],
)
def test_every_difference_from_the_orders_is_reported(out, pt, tmp_path, capsys, fills, words):
    assert _compare(pt, out, _book(tmp_path / "book.port", fills)) == 1
    assert words in capsys.readouterr().out


def test_a_price_outside_the_days_range_is_reported(out, pt, tmp_path, capsys):
    assert _compare(pt, out, _book(tmp_path / "book.port", [SELL, BUY], verdict="outside")) == 1
    assert "outside the day's prices" in capsys.readouterr().out


def test_the_sheet_must_be_complete_and_its_approved_side_unchanged(out, pt, tmp_path, capsys):
    book, sheet = _book(tmp_path / "book.port", [SELL, BUY]), out / "orders.csv"
    assert _compare(pt, out, book, "--sheet", str(sheet)) == 1
    assert "order 1: no order_date, order_type, broker, placed_by, outcome" in capsys.readouterr().out

    with sheet.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r |= {"order_date": "2026-01-02", "order_type": "limit", "broker": "The custodian"}
        r |= {"placed_by": "Operator", "outcome": "filled"}

    def save(name: str) -> str:
        path = tmp_path / name
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        return str(path)

    assert _compare(pt, out, book, "--sheet", save("full.csv")) == 0
    rows[1]["quantity"] = "600"
    assert _compare(pt, out, book, "--sheet", save("edited.csv")) == 1
    assert "order 2: quantity differ from the approved order" in capsys.readouterr().out
