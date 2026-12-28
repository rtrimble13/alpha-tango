#!/usr/bin/env python3
"""Carry one approved proposal from a collected plan to the custodian and back, without retyping.

    trade_orders.py choices  --in run/ [--sum stocks=us_equity,intl_developed] [--markdown choices.md]
    trade_orders.py orders   --in run/ --run ID --trade-date D --recommended-by ROLE
                             --discretion yes|no --out trades/
    trade_orders.py rehearse --orders trades/orders.json --port book.port --out trades/rehearsal.port
                             [--as-of D]
    trade_orders.py compare  --orders trades/orders.json --port book.port --from D --to D
                             [--sheet trades/orders.csv]

`choices` sets the plan's proposals beside not trading. `orders` writes orders.json, the approved
side of each order, and orders.csv, a sheet with the same lines and empty columns for what happens
at the custodian. `rehearse` enters the orders in a copy of the .port: at the plan's prices before
the review, and with --as-of at the latest closing prices on the day of trading. `compare` sets the
fills in the .port beside the orders.

Every price, tax and lot is portable's. The arithmetic here is D5 and D6 (Section S.9): class
weights summed, and fills added up and set against their orders. Nothing here writes to the
owner's .port or places an order. Exit codes: 0 nothing to resolve; 1 something to resolve;
2 refused.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import subprocess
import sys
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal, localcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import optimization_run as run_tool  # noqa: E402

ORDERS_SCHEMA = "portfolio-optimization-orders/1.0"
MAX_AGE_WEEKDAYS = 5
# On newer prices the estimated tax may rise by the larger of these before a new review.
TAX_RISE_RATE = Decimal("0.10")
TAX_RISE_DOLLARS = Decimal("500")
CENT = Decimal("0.01")
# The one IPS limit `optimization_run.py` checks on a proposal: max_tax.
TAX_LIMIT_CHECK = "IPS limit"
ZERO = Decimal(0)
LOTS = re.compile(r"^@\d+:\d+(\.\d+)?(;@\d+:\d+(\.\d+)?)*$")

# What the plan decides, copied from po, and what the person placing the order fills in.
PLAN_COLUMNS = [
    "order",
    "account",
    "side",
    "symbol",
    "quantity",
    "lots",
    "reference_price",
    "price_date",
    "estimated_amount",
    "recommended_by",
    "discretionary",
]
SHEET_COLUMNS = [
    "order_date",
    "order_time",
    "order_type",
    "limit_price",
    "broker",
    "placed_by",
    "custodian_order_id",
    "outcome",
    "notes",
]
# Without these an order's record is incomplete, whatever became of the order.
REQUIRED_ON_SHEET = ["order_date", "order_type", "broker", "placed_by", "outcome"]

dec = run_tool.dec
money = run_tool.fmt_money


class Refused(ValueError):
    """The command cannot give an answer that would be safe to use."""


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #


def read_summary(folder: str) -> dict:
    """The collected run's answers and checks, exactly as `optimization_run.py build` reads them."""
    path = Path(folder)
    if not (path / "manifest.json").is_file():
        raise Refused(f"{folder} is not a folder that `optimization_run.py collect` wrote")
    checks = run_tool.Checks()
    manifest, plan, docs = run_tool.load_run(path, checks)
    return run_tool.build_summary(manifest, plan, docs, checks)


def over_tax_limit(summary: dict, rid: str) -> str | None:
    """What the check on the plan's tax limit found, if the run's estimated tax is above it."""
    for c in summary["checks"]:
        if c["check"] == TAX_LIMIT_CHECK and c["status"] == "fail" and c["run"] == rid:
            return c["detail"]
    return None


def proposal(summary: dict, rid: str) -> dict:
    """One run's proposal. Refused if po refused it, or any check on it or on the collection failed.
    A tax above the limit does not refuse it: the client may agree to that, and `orders` asks."""
    view = next((r for r in summary["runs"] if r["id"] == rid), None)
    if view is None:
        raise Refused(f"no run {rid!r}: the plan has {', '.join(r['id'] for r in summary['runs'])}")
    if view["command"] not in ("rebalance", "propose"):
        raise Refused(f"{rid} is a po {view['command']} run: it has no trades")
    if view["refusal"]:
        raise Refused(f"po refused {rid}: {view['refusal']['code']}, {view['refusal']['message']}")
    failed = [c for c in summary["checks"] if c["status"] == "fail" and c["run"] in (None, rid)]
    failed = [c for c in failed if c["check"] != TAX_LIMIT_CHECK]
    if failed or view["result"] is None:
        why = "; ".join(f"{c['check']}: {c['detail']}" for c in failed) or "no answer"
        raise Refused(f"{rid} failed its checks, so its trades are withheld: {why}")
    return view["result"]


def read_orders(path: str) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    name, _, version = str(doc.get("schema", "")).partition("/")
    if name != ORDERS_SCHEMA.split("/")[0] or version.split(".")[0] != "1":
        raise Refused(f"{path} is not {ORDERS_SCHEMA}")
    return doc


def pt(exe: str, *args: str) -> tuple[dict | None, dict | None, list[str]]:
    """One pt command: its data, its error, its warnings."""
    done = subprocess.run([exe, *args], capture_output=True, text=True, check=False, timeout=600)
    try:
        doc = json.loads(done.stdout)
    except ValueError:
        text = (done.stderr or done.stdout).strip()
        return None, {"code": None, "message": text or f"exit {done.returncode}, no answer"}, []
    if done.returncode != 0 or doc.get("data") is None:
        return None, doc.get("error") or {"code": None, "message": f"exit {done.returncode}"}, []
    return doc["data"], None, doc.get("warnings") or []


def must(answer: tuple[dict | None, dict | None, list[str]], what: str) -> dict:
    data, error, _ = answer
    if data is None:
        raise Refused(f"{what}: {error.get('code') or 'pt'}: {error['message']}")
    return data


def lot_parts(text: str | None) -> dict[str, Decimal]:
    """'@3:281;@6:80' as {'@3': 281, '@6': 80}."""
    parts: dict[str, Decimal] = {}
    for item in filter(None, (text or "").split(";")):
        key, _, quantity = item.partition(":")
        with localcontext(run_tool.CTX):
            parts[key] = parts.get(key, ZERO) + Decimal(quantity)
    return parts


def total(values) -> Decimal:
    with localcontext(run_tool.CTX):
        return sum(values, ZERO)


def quantity_text(value: Decimal) -> str:
    """As the order list writes a quantity: no exponent, no trailing zeros."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def weekdays_after(first: date, last: date) -> int:
    """Weekdays after `first`, up to and including `last`. A market holiday counts, so the age of a
    price is never understated."""
    days = (last - first).days
    return sum(1 for n in range(1, days + 1) if (first + timedelta(days=n)).weekday() < 5)


def taxes(result: dict) -> dict[str, Decimal]:
    """Each taxable account's estimated tax in the replay. A sheltered account has none."""
    return {a["account"]: dec(a["replayed_tax"]) for a in result["accounts"] if a.get("replayed_tax")}


def short_of_tax(result: dict) -> list[dict]:
    """Accounts whose cash after the trades is less than the tax those trades are estimated to owe."""
    out = []
    cash = {a["account"]: dec(a.get("cash_after")) or ZERO for a in result["accounts"]}
    for account, tax in taxes(result).items():
        if tax > cash[account]:
            out.append({"account": account, "cash_after": str(cash[account]), "tax": str(tax)})
    return out


# --------------------------------------------------------------------------- #
# choices
# --------------------------------------------------------------------------- #


def parse_sums(items: list[str]) -> dict[str, list[str]]:
    sums = {}
    for item in items:
        name, _, classes = item.partition("=")
        members = [c for c in classes.split(",") if c]
        if not name or not members:
            raise Refused(f"--sum {item!r}: write NAME=class,class")
        sums[name] = members
    return sums


def choices(args: argparse.Namespace) -> int:
    summary, sums = read_summary(args.inp), parse_sums(args.sum)
    rows, withheld, over = [], [], []

    def row(name: str, classes: list[dict] | None, when: str, tax: str, short: list[dict]) -> dict:
        weights = {c["asset_class"]: dec(c[f"weight_{when}"]) or ZERO for c in classes or []}
        for group, members in sums.items():
            missing = [m for m in members if classes and m not in weights]
            if missing:
                raise Refused(f"--sum {group}: no class {', '.join(missing)} in the policy")
        outside = [c["asset_class"] for c in classes or [] if c[f"status_{when}"] != "inside"]
        return {
            "choice": name,
            "tax": tax,
            "sums": {g: str(total(weights[m] for m in ms)) for g, ms in sums.items()} if classes else {},
            "outside_corridor": outside if classes else None,
            "short_of_tax": short,
        }

    for view in summary["runs"]:
        if view["command"] not in ("rebalance", "propose"):
            continue
        try:
            result = proposal(summary, view["id"])
        except Refused as error:
            withheld.append({"run": view["id"], "reason": str(error)})
            continue
        if not rows:
            rows.append(row("Not trading", result["classes"], "before", "0", []))
        name = f"{view['id']} (comparison)" if view.get("comparison") else view["id"]
        rows.append(row(name, result["classes"], "after", result["tax"], short_of_tax(result)))
        if over_tax_limit(summary, view["id"]):
            over.append(
                f"- `{view['id']}` is above the plan's tax limit: {over_tax_limit(summary, view['id'])}."
            )
    if not rows:
        raise Refused("no proposal passed its checks: " + "; ".join(w["reason"] for w in withheld))

    headers = ["Choice", "Estimated tax", *[f"{g}, in total" for g in sums], "Outside their corridor"]
    body = []
    for r in rows:
        outside = r["outside_corridor"]
        body.append(
            [
                r["choice"],
                money(r["tax"]),
                *[run_tool.fmt_weight(r["sums"].get(g)) for g in sums],
                run_tool.NULL if outside is None else ", ".join(outside) or "none",
            ]
        )
    lines = [f"Choices as of {summary['as_of']}, from `{args.inp}`.", ""]
    lines += run_tool.table(headers, body, ["l", *["r"] * (len(headers) - 2), "l"])
    lines += [""] if withheld or over or any(r["short_of_tax"] for r in rows) else []
    for r in rows:
        for s in r["short_of_tax"]:
            lines += [
                f"- `{r['choice']}` leaves {money(s['cash_after'])} in {s['account']}, less than its "
                f"estimated tax of {money(s['tax'])}. Raise the cash (`raise`), or pay it from elsewhere.",
            ]
    lines += over
    lines += [f"- Withheld: {w['reason']}" for w in withheld]
    lines += ["", "Taxes are portable's estimates, and not tax advice."]
    text = "\n".join(lines) + "\n"
    if args.markdown:
        Path(args.markdown).write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


# --------------------------------------------------------------------------- #
# orders
# --------------------------------------------------------------------------- #


def write_sheet(path: Path, orders: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        sheet = csv.DictWriter(f, fieldnames=PLAN_COLUMNS + SHEET_COLUMNS, restval="")
        sheet.writeheader()
        for o in orders:
            sheet.writerow({k: o[k] if o[k] is not None else "" for k in PLAN_COLUMNS})


def orders(args: argparse.Namespace) -> int:
    summary = read_summary(args.inp)
    if summary["book"]["kind"] != "port":
        raise Refused("the plan's book is a .bmk: it has no accounts to trade in")
    result = proposal(summary, args.run)
    if not result["trades"]:
        raise Refused(f"{args.run} proposes no trades")
    view = next(r for r in summary["runs"] if r["id"] == args.run)
    asks = [f"its tax is above the plan's limit, {over_tax_limit(summary, args.run)}"]
    asks = asks if over_tax_limit(summary, args.run) else []
    if view.get("comparison"):
        asks.append("it is a comparison, at another tax per dollar moved than the IPS states")
    if asks and not args.agreed:
        raise Refused(
            f"{args.run} needs the client's written agreement: {'; and '.join(asks)}. Say where the "
            "agreement is filed with --agreed"
        )
    trade_date = date.fromisoformat(args.trade_date)
    rows = []
    for n, t in enumerate(result["trades"], 1):
        if t["side"] == "sell" and t.get("lots") and not LOTS.match(t["lots"]):
            raise Refused(f"order {n}: portable wrote lots this skill cannot read: {t['lots']!r}")
        rows.append(
            {
                "order": str(n),
                "account": t["account"],
                "side": t["side"],
                "symbol": t["symbol"],
                "quantity": t["quantity"],
                "lots": t.get("lots"),
                "reference_price": t["price"],
                "price_date": t.get("price_date") or summary["as_of"],
                "estimated_amount": t["gross_amount"],
                "recommended_by": args.recommended_by,
                "discretionary": args.discretion,
            }
        )
    if len({(r["account"], r["side"], r["symbol"]) for r in rows}) != len(rows):
        raise Refused(f"{args.run} trades one security twice, the same way, in one account")
    oldest = min(date.fromisoformat(r["price_date"]) for r in rows)
    if oldest > trade_date:
        raise Refused(f"the prices are from {oldest}, after the trade date {trade_date}")
    age = weekdays_after(oldest, trade_date)
    if age > MAX_AGE_WEEKDAYS:
        raise Refused(
            f"the oldest price is from {oldest}, {age} weekdays before {trade_date}; the most allowed is "
            f"{MAX_AGE_WEEKDAYS}. Collect the plan again on newer prices"
        )
    short = short_of_tax(result)
    if short and not args.tax_paid_from:
        s = short[0]
        raise Refused(
            f"{s['account']} would keep {money(s['cash_after'])}, less than its estimated tax of "
            f"{money(s['tax'])}. Raise the cash in the plan, or say where the tax will be paid from "
            "with --tax-paid-from"
        )
    out = Path(args.out)
    files = [out / "orders.json", out / "orders.csv"]
    if any(f.exists() for f in files):
        raise Refused(f"{out} already holds orders. An order list is a record: write to a new folder")
    out.mkdir(parents=True, exist_ok=True)
    doc = {
        "schema": ORDERS_SCHEMA,
        "generator": {"skill": "portfolio-optimization", "version": run_tool.skill_version()},
        "run": args.run,
        "as_of": summary["as_of"],
        "trade_date": args.trade_date,
        "book": summary["book"]["path"],
        "manifest_sha256": run_tool.sha256(Path(args.inp) / "manifest.json"),
        "portable": summary["versions"],
        "tax": result["tax"],
        "taxable_accounts": sorted(taxes(result)),
        "tax_paid_from": args.tax_paid_from,
        "needs_agreement": asks,
        "agreed": args.agreed,
        "classes": [
            {k: c[k] for k in ("asset_class", "weight_after", "status_after")}
            for c in result["classes"] or []
        ],
        "orders": rows,
        "statement": "A proposal turned into an order list. Nothing has been placed.",
        "tax_disclaimer": result["tax_disclaimer"],
        "wash_sales_not_detected": result["wash_sales_not_detected"],
    }
    files[0].write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_sheet(files[1], rows)
    print(f"{len(rows)} orders from {args.run}, estimated tax {money(result['tax'])}: {files[0]}, {files[1]}")
    return 0


# --------------------------------------------------------------------------- #
# rehearse
# --------------------------------------------------------------------------- #


def copy_book(source: Path, target: Path) -> None:
    """A consistent copy through SQLite's own backup, opening the owner's file read-only."""
    if target.exists():
        raise Refused(f"{target} exists. A rehearsal starts from a fresh copy: remove it or name another")
    reader = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
    try:
        writer = sqlite3.connect(target)
        try:
            reader.backup(writer)
        finally:
            writer.close()
    finally:
        reader.close()


def _tax_year(exe: str, book: Path, as_of: str) -> tuple[Decimal, Decimal]:
    data = must(
        pt(exe, "--port", str(book), "--as-of", as_of, "--format", "json", "tax", "--year", as_of[:4]),
        "the year's tax",
    )
    washed = dec((data.get("wash_sales") or {}).get("disallowed")) or ZERO
    return dec(data["total_estimated_tax"]) or ZERO, washed


def _closing_prices(exe: str, book: Path, symbols: list[str], as_of: str) -> dict[str, str]:
    """The closing price on `as_of` of each symbol, loaded into the copy from portable's provider."""
    write = ["--port", str(book), "--yes", "--format", "json", "price", "load"]
    read = ["--port", str(book), "--as-of", as_of, "--format", "json", "price", "show"]
    span = ["--from", as_of, "--to", as_of]
    must(pt(exe, *write, *symbols, *span), "the prices")
    must(pt(exe, *write, *span), "the holdings' prices")
    prices = {}
    for symbol in symbols:
        shown = must(pt(exe, *read, symbol, *span), f"{symbol}'s price")
        if not shown["rows"]:
            raise Refused(f"{symbol} has no closing price on {as_of}")
        prices[symbol] = shown["rows"][-1]["price"]
    return prices


def rehearse(args: argparse.Namespace) -> int:
    doc, source, target = read_orders(args.orders), Path(args.port), Path(args.out)
    if not source.is_file():
        raise Refused(f"{source} is not a file")
    as_of = args.as_of or doc["as_of"]
    if as_of < doc["as_of"]:
        raise Refused(f"{as_of} is before the plan's prices, {doc['as_of']}")
    age = weekdays_after(date.fromisoformat(doc["as_of"]), date.fromisoformat(as_of))
    if age > MAX_AGE_WEEKDAYS:
        raise Refused(
            f"the plan's prices are {age} weekdays older than {as_of}, and the most allowed is "
            f"{MAX_AGE_WEEKDAYS}. Collect the plan again"
        )
    newer = as_of != doc["as_of"]
    before = run_tool.sha256(source)
    copy_book(source, target)
    read = ["--port", str(target), "--as-of", as_of, "--format", "json"]
    prices = {o["symbol"]: o["reference_price"] for o in doc["orders"]}
    if newer:
        prices = _closing_prices(args.pt, target, sorted(prices), as_of)
    else:
        # The trades keep the plan's prices. This only lets the copy be valued afterwards, and a book
        # that already holds the prices needs nothing from the provider.
        span = ["--from", as_of, "--to", as_of]
        pt(args.pt, "--port", str(target), "--yes", "--format", "json", "price", "load", *prices, *span)
    tax_before, washed_before = _tax_year(args.pt, target, as_of)
    problems, notes = [], []
    for o in doc["orders"]:
        command = ["--port", str(target), "--yes", "--format", "json", o["side"], o["symbol"]]
        command += ["-a", o["account"], "--qty", o["quantity"], "--price", prices[o["symbol"]]]
        command += ["--date", as_of, *(["--lots", o["lots"]] if o["lots"] else [])]
        data, error, warnings = pt(args.pt, *command)
        name = f"order {o['order']}, {o['side']} {o['quantity']} {o['symbol']} in {o['account']}"
        if data is None:
            problems.append(f"{name}: refused, {error.get('code') or 'pt'}: {error['message']}")
        # A valuation the entry removed is made again below, so only the other warnings matter.
        notes += [f"{name}: {w}" for w in warnings if "valuation snapshot" not in w]
    accounts = must(pt(args.pt, *read, "account", "list"), "the accounts")
    for a in accounts["rows"]:
        cash = dec(a.get("cash")) or ZERO
        if cash < 0:
            last = next(
                (o for o in reversed(doc["orders"]) if (o["account"], o["side"]) == (a["name"], "buy")), None
            )
            cut = ""
            if last:
                with localcontext(run_tool.CTX):
                    shares = (-cash / dec(prices[last["symbol"]])).to_integral_value(ROUND_CEILING)
                cut = f". Order {last['order']} would have to buy {shares} fewer {last['symbol']}"
            problems.append(f"{a['name']} ends with {money(cash)} in cash{cut}")
    tax_after, washed_after = _tax_year(args.pt, target, as_of)
    with localcontext(run_tool.CTX):
        added, washed = tax_after - tax_before, washed_after - washed_before
        rise = added - dec(doc["tax"])
        allowed = max(TAX_RISE_DOLLARS, TAX_RISE_RATE * dec(doc["tax"])) if newer else CENT
    if washed > 0:
        problems.append(f"a wash sale: {money(washed)} of losses would be disallowed")
    if rise > allowed or (not newer and -rise > allowed):
        problems.append(
            f"estimated tax {money(added)}, and the plan says {money(doc['tax'])}: a new review is needed"
        )
    if doc["classes"]:
        drift = must(pt(args.pt, *read, "allocation", "drift"), "the allocation")
        now = {c["asset_class"]: c["status"] for c in drift["rows"]}
        for c in doc["classes"]:
            status = now.get(c["asset_class"]) or "not measured"
            if c["status_after"] == "inside" and status != "inside":
                problems.append(f"{c['asset_class']} ends {status}, and inside its corridor in the plan")
    span = ["--from", as_of, "--to", as_of]
    _, error, _ = pt(args.pt, "--port", str(target), "--yes", "--format", "json", "value", *span)
    if error:
        problems.append(f"the copy could not be valued on {as_of}: {error['message']}")
    if run_tool.sha256(source) != before:
        problems.append(f"{source} changed during the rehearsal: another program wrote to it. Start again")
    print(f"Rehearsal of {len(doc['orders'])} orders on {target}, at the prices of {as_of}.")
    print(f"Estimated tax added: {money(added)}. In the plan: {money(doc['tax'])}.")
    for text in notes:
        print(f"  note: {text}")
    for text in problems:
        print(f"  RESOLVE {text}")
    if not problems:
        print("Nothing to resolve. The copy is ready to be checked against the IPS.")
    return 1 if problems else 0


# --------------------------------------------------------------------------- #
# compare
# --------------------------------------------------------------------------- #


def read_fills(exe: str, book: str, first: str, last: str) -> list[dict]:
    """Each standing purchase and sale from `first` to `last`. A corrected entry shows once, as corrected."""
    data = must(
        pt(
            exe,
            "--port",
            book,
            "--as-of",
            last,
            "--format",
            "json",
            "trade",
            "check",
            "--from",
            first,
            "--to",
            last,
        ),
        "the fills",
    )
    fills = []
    for r in data["rows"]:
        fill = dict(r)
        side = str(r["txn_type"])
        if side == "sell":
            shown = must(
                pt(exe, "--port", book, "--format", "json", "trade", "show", str(r["txn_id"])),
                "a sale's lots",
            )
            fill["lots"] = shown.get("lot_selection")
        fills.append(fill)
    return fills


def check_sheet(path: str, orders: list[dict]) -> list[str]:
    """What the sheet lacks as a record, and any approved figure that was changed on it."""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = {r.get("order"): r for r in csv.DictReader(f)}
    problems = []
    for o in orders:
        r = rows.pop(o["order"], None)
        if r is None:
            problems.append(f"sheet: order {o['order']} is missing")
            continue
        changed = [c for c in PLAN_COLUMNS if (r.get(c) or "").strip() != (o[c] or "")]
        if changed:
            problems.append(f"sheet: order {o['order']}: {', '.join(changed)} differ from the approved order")
        empty = [c for c in REQUIRED_ON_SHEET if not (r.get(c) or "").strip()]
        if empty:
            problems.append(f"sheet: order {o['order']}: no {', '.join(empty)}")
    problems += [f"sheet: order {n} was never approved" for n in rows]
    return problems


def compare(args: argparse.Namespace) -> int:
    doc = read_orders(args.orders)
    before = run_tool.sha256(Path(args.port))
    fills = read_fills(args.pt, args.port, args.first, args.last)
    groups: dict[tuple[str, str, str], list[dict]] = {}
    for f in fills:
        groups.setdefault((f["account"], f["txn_type"], f["symbol"]), []).append(f)
    rows, problems, missing = [], [], []
    for o in doc["orders"]:
        k = (o["account"], o["side"], o["symbol"])
        found = groups.pop(k, [])
        name = f"order {o['order']}, {o['side']} {o['quantity']} {o['symbol']} in {o['account']}"
        done = total(dec(f["quantity"]) for f in found)
        average = None
        if found:
            with localcontext(run_tool.CTX):
                average = sum((dec(f["quantity"]) * dec(f["price"]) for f in found), ZERO) / done
        result = "as approved"
        if not found:
            result = "no fill"
            missing.append((o, name))
        elif done != dec(o["quantity"]):
            result = "other quantity"
            problems.append(f"{name}: {quantity_text(done)} filled")
        if found and o["lots"] and o["account"] in doc["taxable_accounts"]:
            sold = lot_parts(";".join(filter(None, (f.get("lots") for f in found))))
            if sold != lot_parts(o["lots"]):
                result = "other lots" if result == "as approved" else result
                got = ";".join(f"{lot}:{q}" for lot, q in sold.items()) or "none recorded"
                problems.append(f"{name}: tax lots {got}, not {o['lots']}")
        rows.append(
            [
                o["order"],
                o["account"],
                o["side"],
                o["symbol"],
                o["quantity"],
                quantity_text(done),
                run_tool.fmt_ratio(o["reference_price"]),
                run_tool.fmt_ratio(average) if average is not None else run_tool.NULL,
                result,
            ]
        )
    extra = [(k, fs) for k, fs in groups.items() if k[1] in ("buy", "sell")]
    for o, name in missing:
        twin = next(
            (
                k
                for k, fs in extra
                if k[1:] == (o["side"], o["symbol"])
                and total(dec(f["quantity"]) for f in fs) == dec(o["quantity"])
            ),
            None,
        )
        problems.append(
            f"{name}: no fill" + (f". The same trade is in {twin[0]}: a wrong account?" if twin else "")
        )
    for k, fs in extra:
        ids = ", ".join(str(f["txn_id"]) for f in fs)
        quantity = total(dec(f["quantity"]) for f in fs)
        problems.append(
            f"{k[1]} {quantity_text(quantity)} {k[2]} in {k[0]} (transaction {ids}): not on the order list"
        )
    problems += [
        f"transaction {f['txn_id']}, {f['symbol']} at {f['price']}: outside the day's prices"
        for f in fills
        if f.get("verdict") == "outside"
    ]
    if args.sheet:
        problems += check_sheet(args.sheet, doc["orders"])
    if run_tool.sha256(Path(args.port)) != before:
        raise Refused(f"{args.port} changed while it was read. Run this again")
    headers = ["Order", "Account", "Side", "Symbol", "Approved", "Filled", "Reference", "Average", "Result"]
    text = "\n".join(
        [
            f"Fills from {args.first} to {args.last}, against the orders of {doc['trade_date']}.",
            "",
            *run_tool.table(headers, rows, ["r", "l", "l", "l", "r", "r", "r", "r", "l"]),
            "",
            *(
                [f"- RESOLVE {p}" for p in problems]
                or ["Every order was filled as approved, and nothing else."]
            ),
        ]
    )
    if args.markdown:
        Path(args.markdown).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 1 if problems else 0


# --------------------------------------------------------------------------- #


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("choices", help="the plan's proposals beside not trading")
    c.add_argument("--in", dest="inp", required=True, help="the folder `collect` wrote")
    c.add_argument("--sum", action="append", default=[], metavar="NAME=CLASS,CLASS")
    c.add_argument("--markdown")
    c.set_defaults(func=choices)
    o = sub.add_parser("orders", help="write the order list of one proposal")
    o.add_argument("--in", dest="inp", required=True)
    o.add_argument("--run", required=True)
    o.add_argument("--trade-date", required=True, metavar="YYYY-MM-DD")
    o.add_argument("--recommended-by", required=True, help="who recommended the trades")
    o.add_argument("--discretion", required=True, choices=["yes", "no"])
    o.add_argument("--tax-paid-from", help="where the tax comes from, if the account keeps too little cash")
    o.add_argument("--agreed", help="where the client's written agreement to this proposal is filed")
    o.add_argument("--out", required=True, help="a new folder")
    o.set_defaults(func=orders)
    r = sub.add_parser("rehearse", help="enter the orders in a copy of the .port")
    r.add_argument("--orders", required=True)
    r.add_argument("--port", required=True, help="the owner's file: read, never written")
    r.add_argument("--out", required=True, help="the copy to write")
    r.add_argument("--as-of", metavar="YYYY-MM-DD", help="a later day, to use its closing prices")
    r.add_argument("--pt", default="pt")
    r.set_defaults(func=rehearse)
    f = sub.add_parser("compare", help="set the fills in the .port beside the orders")
    f.add_argument("--orders", required=True)
    f.add_argument("--port", required=True)
    f.add_argument("--from", dest="first", required=True, metavar="YYYY-MM-DD")
    f.add_argument("--to", dest="last", required=True, metavar="YYYY-MM-DD")
    f.add_argument("--sheet", help="the filled-in orders.csv, to check its record is complete")
    f.add_argument("--markdown")
    f.add_argument("--pt", default="pt")
    f.set_defaults(func=compare)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (Refused, OSError, sqlite3.Error, ValueError, KeyError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
