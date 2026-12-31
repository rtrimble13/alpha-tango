#!/usr/bin/env python3
"""Collect portable's attribution and contribution figures and build the attribution report.

Part of the portfolio-analytics skill. Three subcommands:

  collect  run pt and pert as of one date: attribution by asset class over each standard period
           and fiscal year, by sector over the headline period, what each holding contributed, for
           the portfolio and each account, and the stocks' part by factor, from fafnir's model.
           Saves every JSON answer and pert's charts
  build    check those answers against the pinned schemas, against pert periods and against each
           other, and write the JSON summary (portfolio-attribution-report/1.1) and the Markdown
           report, with pert's charts beside the tables they draw
  render   turn the finished report.md into one HTML file, and a PDF (report_kit.py)

Every figure is pert's or pt's. This script computes none: it selects, compares and formats
(references/05-attribution-report.md). Standard library only.

  python scripts/attribution_report.py collect --port my.port --as-of 2025-12-31 \\
      --index benchmark.bmk --out run/
  python scripts/attribution_report.py build --in run/ --json report.json --markdown report.md
  python scripts/attribution_report.py render --in report.md --html report.html --pdf report.pdf
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from report_kit import (  # noqa: E402 - the kit is beside this script, wherever it is run from
    CASH_LEGEND,
    CTX,
    HEADLINE_BASIS,
    NULL,
    Checks,
    Figures,
    add_render,
    dec,
    default_share,
    fmt_money,
    fmt_percent,
    is_the_file_written,
    load_run,
    marked,
    refusal_view,
    register_rows,
    run_command,
    skill_version,
    table,
    version_of,
    version_tuple,
)

REPORT_SCHEMA = "portfolio-attribution-report/1.1"
COMMENTARY_MARKER = "<!-- COMMENTARY: replace this comment with the analyst's commentary (Section A.5). -->"
MIN_PORTABLE = (0, 50, 0)  # the first whose attribution and contribution draw their charts
# The first with pert factor-attribution. An older one gives the report without its factor section.
MIN_FACTORS = (0, 58, 0)
PINNED = {
    "periods": ("periods", 2, 0),
    "attribution": ("attribution", 1, 1),
    "contribution": ("contribution", 1, 1),
    "factor-attribution": ("factor-attribution", 1, 0),
}
REQUIRED = ("info", "accounts")
# The periods a headline can be, by the id collect gives them. --from names any other first day.
HEADLINES = ("quarter_to_date", "year_to_date", "trailing_1y", "since_inception")
EFFECTS = ("allocation", "selection", "interaction", "costs")
ATTRIBUTION_CHARTS = ("active", "effects", "weights", "returns", "path")
CONTRIBUTION_CHARTS = ("contributors", "gain")
FACTORS = "portfolio/factor-attribution"
FACTOR_PARTS = ("market", "industries", "styles", "specific", "trading")
# pert's refusal of a portfolio that holds no stock the model covers: there is no section to write.
NO_STOCKS = "PT-E-FACTOR-NOT-COVERED"
# Trading and timing below this share of the stocks' average weight looks like missing dividends.
MISSING_DIVIDENDS = Decimal("-0.005")
# pert periods and pert attribution link the same days in the same order. This is far below any
# digit shown.
TOLERANCE = Decimal("1e-20")
TOP = 10  # contributors shown at each end, for the portfolio
ACCOUNT_TOP = 5  # and for an account
NOT_MEASURED_ROWS = 20  # holdings the factor model does not measure, the largest weights
# The path is a row a month up to this many, and a row a quarter past it.
PATH_ROWS = 24


# --------------------------------------------------------------------------- #
# collect
# --------------------------------------------------------------------------- #


def spans_of(periods: dict) -> list[dict]:
    """The periods to attribute: pert periods' own, with its refusal where it would not measure one.

    Two can cover the same days, as year to date and one year do on 31 December. collect runs those once.
    """
    out: list[dict] = []
    for row in (periods.get("summary") or []) + (periods.get("fiscal_years") or []):
        kind = row.get("kind")
        if kind == "month_to_date":
            continue
        if kind == "trailing":
            ident = f"trailing_{row['years']}y"
        elif kind == "fiscal_year":
            ident = "fy_" + re.sub(r"\W+", "_", str(row["label"]))
        else:
            ident = str(kind)
        asked = row.get("requested") or {}
        span = {
            "id": ident,
            "label": row["label"],
            "kind": kind,
            "from": row.get("start") or asked.get("from"),
            "to": row.get("end") or asked.get("to"),
            "partial": bool(row.get("partial")),
            "refusal": refusal_view(row.get("refusal")),
        }
        out.append(span)
    return out


def _headline(args: argparse.Namespace, spans: list[dict]) -> dict:
    if args.first_day:
        day = date.fromisoformat(args.first_day).isoformat()
        return {
            "id": "custom",
            "label": f"From {day}",
            "kind": "custom",
            "from": day,
            "to": args.as_of,
            "partial": False,
            "refusal": None,
        }
    return next(
        (s for s in spans if s["id"] == args.period), {"refusal": {"message": "pert has no such row"}}
    )


def _error(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("error") or {}
    except (OSError, ValueError):
        return {}


def collect(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    versions = {"pt": version_of(args.pt), "pert": version_of(args.pert)}
    for name, text in versions.items():
        if version_tuple(text) < MIN_PORTABLE:
            minimum = ".".join(map(str, MIN_PORTABLE))
            print(f"error: {name} {text or '?'} is older than portable {minimum}", file=sys.stderr)
            return 2
    indexes = []
    for path in args.index or []:
        try:
            digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        except OSError as exc:
            print(f"error: cannot read the index {path}: {exc.strerror}", file=sys.stderr)
            return 2
        indexes.append({"file": path, "sha256": digest})
    common = ["--port", args.port, "--as-of", args.as_of, "--format", "json"]
    pt, pert = [args.pt, *common], [args.pert, *common]
    commands: list[dict] = []

    def step(cid: str, account: str | None, argv: list[str], through: str = args.as_of) -> dict:
        meta = run_command(argv, out / f"{cid.replace('/', '__')}.json", args.timeout)
        level = "portfolio" if account is None else "account"
        meta.update(id=cid, level=level, account=account, through=through)
        commands.append(meta)
        return meta

    def stop(what: str, meta: dict) -> int:
        err = _error(out / meta["file"])
        print(f"stopped: {what} was refused: {err.get('code')}: {err.get('message')}", file=sys.stderr)
        if err.get("remedy"):
            print(f"remedy: {err['remedy']}", file=sys.stderr)
        return 1

    for cid, argv in (
        ("info", [*pt, "info"]),
        ("accounts", [*pt, "account", "list"]),
        ("benchmark", [*pt, "benchmark", "show"]),
        ("portfolio/periods", [*pert, "periods"]),
    ):
        meta = step(cid, None, argv)
        if meta["exit_code"] != 0:
            return stop(cid.split("/")[-1], meta)
    accounts = json.loads((out / "accounts.json").read_text(encoding="utf-8"))["data"]["rows"]
    if args.account:
        missing = [a for a in args.account if a not in {r["name"] for r in accounts}]
        if missing:
            print(f"error: no account named {', '.join(missing)}", file=sys.stderr)
            return 2
        accounts = [r for r in accounts if r["name"] in args.account]
    periods = json.loads((out / "portfolio__periods.json").read_text(encoding="utf-8"))["data"]
    spans = spans_of(periods)
    try:
        headline = _headline(args, spans)
    except ValueError:
        print(f"error: --from must be a date, YYYY-MM-DD, not {args.first_day!r}", file=sys.stderr)
        return 2
    if headline["refusal"]:
        reason = headline["refusal"].get("message")
        print(f"stopped: pert does not measure {args.period.replace('_', ' ')}: {reason}", file=sys.stderr)
        return 1
    index = [x for i in indexes for x in ("--index", i["file"])]

    def attribute(span: dict, by: str, folder: str | None) -> dict:
        drawn = ["--charts-dir", str(out / "charts" / folder)] if folder else []
        days = ["--from", span["from"], "--to", span["to"]]
        return step(
            f"portfolio/attribution/{by}/{span['id']}",
            None,
            [*pert, "attribution", *days, "--by", by, *index, *drawn],
            span["to"],
        )

    # The headline comes first: what refuses it refuses the report, and the remedy is the owner's.
    meta = attribute(headline, "asset-class", "asset-class")
    if meta["exit_code"] != 0:
        return stop("the headline attribution", meta)
    attribute(headline, "sector", "sector")
    done = {(headline["from"], headline["to"])}
    inception = next(((s["from"], s["to"]) for s in spans if s["id"] == "since_inception"), None)
    for span in spans:
        covered = (span["from"], span["to"])
        if span["refusal"] or covered in done:
            continue
        done.add(covered)
        attribute(span, "asset-class", "since-inception" if covered == inception else None)
    days = ["--from", headline["from"], "--to", headline["to"]]
    folder = out / "charts" / "contribution"
    step(
        "portfolio/contribution",
        None,
        [*pert, "contribution", *days, "--top", str(TOP), "--charts-dir", str(folder)],
    )
    skipped = None
    if args.no_factors:
        skipped = "it was not asked for (--no-factors)"
    elif version_tuple(versions["pert"]) < MIN_FACTORS:
        skipped = f"it needs portable {'.'.join(map(str, MIN_FACTORS))} or later"
    else:
        drawn = ["--top", str(TOP), "--charts-dir", str(out / "charts" / "factors")]
        try:
            step(FACTORS, None, [*pert, "--source", "fafnir", "factor-attribution", *days, *drawn])
        except subprocess.TimeoutExpired:
            skipped = f"fafnir did not answer within {args.timeout} seconds"
    for a in accounts:
        step(
            f"account-{a['account_id']}/contribution",
            a["name"],
            [*pert, "contribution", *days, "--account", a["name"], "--top", str(ACCOUNT_TOP)],
        )
    manifest = {
        "collector": "attribution_report.py collect",
        "skill": "portfolio-analytics",
        "skill_version": skill_version(),
        "collected_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "port": args.port,
        "as_of": args.as_of,
        "indexes": indexes,
        "versions": versions,
        "accounts": [{"account_id": a["account_id"], "name": a["name"]} for a in accounts],
        "headline": headline,
        "factors_skipped": skipped,
        "spans": spans,
        "commands": commands,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    failed = [c for c in commands if c["exit_code"] != 0]
    print(
        f"{len(commands)} commands run, {len(failed)} returned non-zero; manifest at {out / 'manifest.json'}"
    )
    for c in failed:
        print(f"  exit {c['exit_code']}: {c['id']}")
    return 0


# --------------------------------------------------------------------------- #
# build: views
# --------------------------------------------------------------------------- #


def value_of(rv: dict | None) -> str | None:
    return (rv or {}).get("value")


def _error_of(doc: dict | None) -> dict:
    return refusal_view((doc or {}).get("error")) or {
        "code": None,
        "message": "pert gave no answer",
        "remedy": None,
    }


def attribution_view(doc: dict | None) -> dict:
    """The fields of one `pert attribution` answer the report shows, each as pert's exact string."""
    if not doc or doc.get("data") is None:
        return {"refusal": _error_of(doc)}
    d = doc["data"]
    return {
        "refusal": None,
        "by": d["by"],
        "from": d["period"]["start"],
        "to": d["period"]["end"],
        "benchmark": d["benchmark"],
        "cash": bool(d.get("cash_default")) or default_share(d["benchmark"]) is not None,
        "portfolio_return": value_of(d["portfolio_return"]),
        "benchmark_return": value_of(d["benchmark_return"]),
        "active_return": value_of(d["active_return"]),
        "effects": {k: d["effects"][k] for k in (*EFFECTS, "total")},
        "segments": [
            {
                "kind": s["kind"],
                "name": s["name"],
                "portfolio_weight": s["portfolio_weight"],
                "benchmark_weight": s["benchmark_weight"],
                "portfolio_return": value_of(s["portfolio_return"]),
                "benchmark_return": value_of(s["benchmark_return"]),
                "effects": {k: s["effects"][k] for k in (*EFFECTS, "total")},
            }
            for s in d["segments"]
        ],
        "path": d["path"],
        "residual": d["residual"],
        "tolerance": d["tolerance"],
        "bridged": (d.get("subperiods") or {}).get("bridged"),
        "not_recorded": d.get("not_recorded") or [],
        "disclosures": d.get("disclosures") or {},
    }


def contribution_view(doc: dict | None) -> dict:
    """One `pert contribution` answer. `rows` is pert's own table: its cut, its others and its total."""
    if not doc or doc.get("data") is None:
        return {"refusal": _error_of(doc)}
    d = doc["data"]
    return {
        "refusal": None,
        "from": d["period"]["start"],
        "to": d["period"]["end"],
        "return": value_of(d["return"]),
        "rows": d["rows"][:-1],
        "total": d["rows"][-1],
        "holdings": sum(1 for line in d["lines"] if line["kind"] not in ("cash", "costs")),
        "activity": d["activity"],
        "disclosures": d.get("disclosures") or {},
    }


def factor_view(doc: dict | None, skipped: str | None) -> dict:
    """The fields of `pert factor-attribution` the report shows. `rows` is pert's own table by source.

    `left_out` is why the report has no factor section at all: no stock the model covers was held.
    """
    if skipped:
        return {"left_out": None, "refusal": {"code": None, "message": skipped, "remedy": None}}
    if not doc or doc.get("data") is None:
        refusal = _error_of(doc)
        left_out = refusal["message"] if refusal["code"] == NO_STOCKS else None
        return {"left_out": left_out, "refusal": refusal}
    d = doc["data"]
    return {
        "left_out": None,
        "refusal": None,
        "from": d["period"]["start"],
        "to": d["period"]["end"],
        "return": value_of(d["return"]),
        "measured_weight": d["measured_weight"],
        **{
            k: d[k]
            for k in (
                "model",
                "rows",
                "stocks_effects",
                "standard_errors",
                "not_measured_contribution",
                "cash",
                "costs",
                "factors",
                "stocks",
                "not_measured",
                "path",
                "tolerance",
            )
        },
        "disclosures": d.get("disclosures") or {},
    }


# --------------------------------------------------------------------------- #
# build: checks and charts
# --------------------------------------------------------------------------- #


def _far(a: Any, b: Any, tolerance: Decimal = TOLERANCE) -> bool:
    x, y = dec(a), dec(b)
    if x is None or y is None:
        return x is not y
    with localcontext(CTX):
        return abs(x - y) > tolerance


def _against_periods(label: str, view: dict, row: dict | None) -> list[str]:
    """Attribution's three returns, against the ones `pert periods` gives for the same days."""
    if view["refusal"] or not row or row.get("refusal"):
        return []
    mine = next((b for b in row.get("returns") or [] if b.get("basis") == HEADLINE_BASIS), {})
    pairs = (
        ("portfolio", view["portfolio_return"], value_of(mine.get("cumulative"))),
        ("benchmark", view["benchmark_return"], value_of((row.get("benchmark") or {}).get("return"))),
        ("active", view["active_return"], value_of(mine.get("active_cumulative"))),
    )
    return [f"{label} {name}: {a} against {b}" for name, a, b in pairs if _far(a, b)]


def _factor_faults(f: dict, portfolio_return: str) -> list[str]:
    """Where the split by factor is not of the report's own return, or its parts miss their totals."""
    whole, tolerance = f["stocks_effects"], dec(f["tolerance"])

    def total(values: Any) -> Decimal:
        with localcontext(CTX):
            return sum((dec(v) for v in values), Decimal(0))

    pairs = [
        ("the return", f["return"], portfolio_return),
        (
            "the parts",
            total([whole["total"], f["not_measured_contribution"], f["cash"], f["costs"]]),
            f["return"],
        ),
        ("the holdings not measured", total(n["contribution"] for n in f["not_measured"]),
         f["not_measured_contribution"]),
        ("the last month", f["path"][-1]["stocks"]["total"], whole["total"]),
    ]  # fmt: skip
    for effects, what in ((whole, "the stocks"), *((s["effects"], s["symbol"]) for s in f["stocks"])):
        pairs.append((f"{what} by source", total(effects[k] for k in FACTOR_PARTS), effects["total"]))
    pairs += [
        (f"the stocks' {k}", total(s["effects"][k] for s in f["stocks"]), whole[k]) for k in FACTOR_PARTS
    ]
    pairs += [
        (f"the {k}", total(x["contribution"] for x in f["factors"] if x["role"] == role), whole[k])
        for role, k in (("market", "market"), ("industry", "industries"), ("style", "styles"))
    ]
    return [f"{what}: {a} against {b}" for what, a, b in pairs if _far(a, b, tolerance)]


def _chart_disagreements(kind: str, data: dict, view: dict) -> list[str]:
    """Where a value a chart plots is not the one its table shows."""
    wrong: list[str] = []

    def same(what: str, plotted: Any, shown: Any) -> None:
        if dec(plotted) != dec(shown):
            wrong.append(f"{kind} {what}: {plotted} against {shown}")

    if kind == "active":
        for key in ("portfolio_return", "benchmark_return", "active_return"):
            same(key, data[key], view[key])
        for key in EFFECTS:
            same(key, data[key], view["effects"][key])
    elif kind in ("effects", "weights", "returns"):
        segments = {s["name"]: s for s in view["segments"]}
        for row in data["rows"]:
            s = segments.get(row["name"])
            if s is None:
                wrong.append(f"{kind}: {row['name']} is not in the table")
            elif kind == "effects":
                for key in (*EFFECTS, "total"):
                    same(f"{row['name']} {key}", row[key], s["effects"][key])
            else:
                what = "weight" if kind == "weights" else "return"
                for side in ("portfolio", "benchmark"):
                    same(f"{row['name']} {side}", row[side], s[f"{side}_{what}"])
        expected = [s for s in view["segments"] if kind == "effects" or s["kind"] != "costs"]
        if len(data["rows"]) != len(expected):
            wrong.append(f"{kind}: {len(data['rows'])} segments drawn of {len(expected)}")
    elif kind == "path":
        points = {p["date"]: p for p in view["path"]}
        for point in data["points"][1:]:
            shown = points.get(point["date"])
            if shown is None:
                wrong.append(f"path: {point['date']} is not in the table")
                continue
            for key in ("active_return", *EFFECTS):
                same(f"{point['date']} {key}", point[key], shown[key])
        same("end", data["points"][-1]["active_return"], view["active_return"])
    elif kind == "contributors":
        same("return", data["return"], view["return"])
        # Names can repeat, a holding in two positions for one, so the figures are compared in order.
        shown = [dec(r["contribution"]) for r in view["rows"]]
        if [dec(r["contribution"]) for r in data["rows"]] != shown:
            wrong.append("contributors: the bars are not the table's rows")
    elif kind == "gain":
        for key in ("income", "realized", "unrealized", "costs", "gain"):
            same(key, data[key], view["total"][key])
    elif kind == "factor-sources":
        for key in FACTOR_PARTS:
            same(key, data[key], view["stocks_effects"][key])
        same("not measured", data["not_measured"], view["not_measured_contribution"])
        same("return", data["portfolio_return"], view["return"])
    elif kind == "factor-styles":
        styles = {x["code"]: x for x in view["factors"] if x["role"] == "style"}
        if {row["code"] for row in data["rows"]} != set(styles):
            wrong.append("factor-styles: the bars are not the table's rows")
        else:
            for row in data["rows"]:
                for key in ("contribution", "standard_error"):
                    same(f"{row['code']} {key}", row[key], styles[row["code"]][key])
    elif kind == "factor-stocks":
        stocks = {x["symbol"]: x["effects"] for x in view["stocks"]}
        for row in data["rows"]:
            for key in (*FACTOR_PARTS[1:], "beyond_market"):
                same(f"{row['symbol']} {key}", row[key], stocks.get(row["symbol"], {}).get(key))
    elif kind == "factor-path":
        points = {p["date"]: p["stocks"] for p in view["path"]}
        for point in data["points"][1:]:
            for key in (*FACTOR_PARTS[1:], "beyond_market"):
                same(f"{point['date']} {key}", point[key], points.get(point["date"], {}).get(key))
    return wrong


def charts_of(name: str, folder: str, doc: dict | None, view: dict, run: Path, checks: Checks) -> dict:
    """pert's charts beside one answer: each embedded only when its file is the one pert wrote and
    every value it plots is the one its table shows. Anything else is left out, and T-17 says so."""
    out: dict[str, dict] = {}
    if view["refusal"]:
        return out
    wrong: list[str] = []
    for chart in doc["data"].get("charts") or []:
        kind, rel = chart["kind"], f"charts/{folder}/{chart['kind']}.svg"
        item = {
            "title": chart["title"],
            "path": None,
            "sha256": chart.get("sha256"),
            "refusal": refusal_view(chart.get("refusal")),
        }
        if chart.get("refusal") is None:
            if not is_the_file_written(run, rel, chart.get("sha256")):
                checks.add(f"chart {folder}/{kind}", "warn", "the file is missing or changed since collect")
            else:
                found = _chart_disagreements(kind, chart.get("data") or {}, view)
                wrong += found
                item["path"] = None if found else rel
        out[kind] = item
    drawn = sum(1 for i in out.values() if i["path"])
    checks.add(
        f"charts agree with the tables, {name}",
        "fail" if wrong else "ok",
        "; ".join(wrong) or f"{drawn} chart(s) embedded",
    )
    return out


def build_summary(manifest: dict, docs: dict, checks: Checks) -> dict:
    run = Path(manifest["_run"])
    info = (docs.get("info") or {}).get("data") or {}
    pdata = (docs.get("portfolio/periods") or {}).get("data") or {}
    head = manifest["headline"]
    rows_by_days = {
        (r.get("start"), r.get("end")): r
        for r in (pdata.get("summary") or []) + (pdata.get("fiscal_years") or [])
        if not r.get("refusal")
    }

    def doc_id(by: str, ident: str) -> str:
        return f"portfolio/attribution/{by}/{ident}"

    by_class = attribution_view(docs.get(doc_id("asset-class", head["id"])))
    by_sector = attribution_view(docs.get(doc_id("sector", head["id"])))
    if by_class["refusal"]:
        checks.add("the headline attribution", "fail", by_class["refusal"]["message"])
        return {}
    head_doc = docs.get(doc_id("asset-class", head["id"]))
    by_days = {(head["from"], head["to"]): (by_class, head_doc)}
    refusals: list[dict] = []

    def refused(item: str, source: str, ref: dict | None, account: str | None = None) -> None:
        if ref:
            refusals.append({"account": account, "source": source, "item": item, **ref})

    spans = []
    for span in manifest["spans"]:
        view = None
        if span["refusal"] is None:
            days = (span["from"], span["to"])
            if days not in by_days:
                answer = docs.get(doc_id("asset-class", span["id"]))
                by_days[days] = (attribution_view(answer), answer)
            view = by_days[days][0]
        spans.append({**span, "attribution": view})
        refused(span["label"], "periods", span["refusal"])
        refused(span["label"], "attribution", (view or {}).get("refusal"))
    refused(f"{head['label']}, by sector", "attribution", by_sector["refusal"])
    since = next((s for s in spans if s["id"] == "since_inception"), None)
    whole = (since or {}).get("attribution")

    # The figures agree with pert periods, with each other, and to the residual pert reports.
    wrong = [
        x
        for days, (view, _) in by_days.items()
        for x in _against_periods(days[0], view, rows_by_days.get(days))
    ]
    checks.add(
        "attribution's returns are pert periods'",
        "fail" if wrong else "ok",
        "; ".join(wrong) or f"{len(by_days)} period(s)",
    )
    views = [v for v in (*(view for view, _ in by_days.values()), by_sector) if not v["refusal"]]
    missed = [
        f"{v['from']} to {v['to']}"
        for v in views
        if _far(v["effects"]["total"], v["active_return"], dec(v["tolerance"]))
        or _far(v["path"][-1]["active_return"], v["active_return"], dec(v["tolerance"]))
    ]
    largest = max(abs(dec(v["residual"])) for v in views)
    checks.add(
        "the effects sum to the active return",
        "fail" if missed else "ok",
        "; ".join(missed) or f"largest residual {largest:.1E}",
    )
    if not by_sector["refusal"]:
        apart = _far(by_sector["active_return"], by_class["active_return"])
        detail = f"{by_sector['active_return']} against {by_class['active_return']}" if apart else ""
        checks.add("both segmentations explain one active return", "fail" if apart else "ok", detail)
    contribution_doc = docs.get("portfolio/contribution")
    contribution = contribution_view(contribution_doc)
    refused(head["label"], "contribution", contribution["refusal"])
    if not contribution["refusal"]:
        apart = _far(contribution["return"], by_class["portfolio_return"]) or _far(
            contribution["total"]["contribution"], contribution["return"]
        )
        checks.add("the contributions sum to the portfolio's return", "fail" if apart else "ok")
    factor_doc = docs.get(FACTORS)
    factors = factor_view(factor_doc, manifest.get("factors_skipped"))
    if not factors["left_out"]:
        refused(f"{head['label']}, by factor", "factor-attribution", factors["refusal"])
    if not factors["refusal"]:
        wrong = _factor_faults(factors, by_class["portfolio_return"])
        checks.add(
            "the parts by factor sum to the portfolio's return", "fail" if wrong else "ok", "; ".join(wrong)
        )
        trading, weight = dec(factors["stocks_effects"]["trading"]), dec(factors["measured_weight"])
        if trading < MISSING_DIVIDENDS * weight:
            checks.add(
                "the stocks' dividends are recorded",
                "warn",
                f"trading and timing is {fmt_percent(trading)} on stocks that were {fmt_percent(weight)} of "
                "the portfolio, about what dividends missing from the ledger would leave: check them, "
                "and list them with `pt ca sync`",
            )
        if factors["model"]["status"] != "production":
            checks.add(
                "a production factor model", "warn", f"the model's status is {factors['model']['status']}"
            )
    if by_class["cash"]:
        checks.add(
            "a benchmark on every day",
            "warn",
            "some or all days are set against Cash (0%): what the holdings earned then is all allocation",
        )
    last = info.get("last_valuation")
    if last and last < manifest["as_of"]:
        checks.add(
            "valued through the report date",
            "warn",
            f"the last valuation is {last}, before {manifest['as_of']}: run `pt value` through the "
            "report date, or report as of the last valuation",
        )
    names = sorted({n for v in (by_class, by_sector) if not v["refusal"] for n in v["not_recorded"]})
    if names:
        checks.add("every holding has a class and a sector", "warn", f"Not recorded: {', '.join(names)}")

    charts = {
        "asset-class": charts_of(
            "by asset class",
            "asset-class",
            head_doc,
            by_class,
            run,
            checks,
        ),
        "sector": charts_of(
            "by sector", "sector", docs.get(doc_id("sector", head["id"])), by_sector, run, checks
        ),
        "contribution": charts_of(
            "contribution", "contribution", contribution_doc, contribution, run, checks
        ),
        "factors": charts_of("by factor", "factors", factor_doc, factors, run, checks),
        "since-inception": {},
    }
    if whole and whole is not by_class:
        charts["since-inception"] = charts_of(
            "since inception",
            "since-inception",
            by_days[(since["from"], since["to"])][1],
            whole,
            run,
            checks,
        )
    accounts = []
    for a in manifest["accounts"]:
        view = contribution_view(docs.get(f"account-{a['account_id']}/contribution"))
        refused(head["label"], "contribution", view["refusal"], a["name"])
        accounts.append({"account_id": a["account_id"], "account": a["name"], **view})

    notes: list[str] = []
    for view in (by_class, by_sector, contribution, factors):
        for text in (view.get("disclosures") or {}).get("notes") or []:
            # What one period's rounding left is in T-17, for every period.
            if text not in notes and not text.startswith("The effects sum to the active return"):
                notes.append(text)
    if factors["left_out"]:
        notes.append(f"The report has no section by factor: {factors['left_out']}")
    for text in ((docs.get("benchmark") or {}).get("data") or {}).get("disclosures") or []:
        if text not in notes:
            notes.append(text)
    return {
        "schema": REPORT_SCHEMA,
        "generator": {
            "skill": "portfolio-analytics",
            "version": skill_version(),
            "script": "attribution_report.py",
        },
        "portfolio": {
            "name": info.get("portfolio_name") or manifest.get("port"),
            "description": info.get("description"),
            "base_currency": info.get("base_currency"),
            "inception_date": info.get("inception_date"),
            "fiscal_year_end": info.get("fiscal_year_end"),
            "last_valuation": last,
        },
        "as_of": manifest["as_of"],
        "portable_version": (docs.get("info") or {}).get("portable_version")
        or manifest["versions"].get("pert"),
        "basis": HEADLINE_BASIS,
        "indexes": [
            {"file": Path(i["file"]).name, "sha256": i["sha256"]} for i in manifest.get("indexes") or []
        ],
        "headline": {k: head[k] for k in ("id", "label", "from", "to")},
        "by_asset_class": by_class,
        "by_sector": by_sector,
        "periods": spans,
        "contribution": contribution,
        "factors": factors,
        "accounts": accounts,
        "charts": charts,
        "notes": notes,
        "refusals": refusals,
        "checks": checks.items,
        "disclaimer": manifest.get("_disclaimer"),
        "commands": [
            {
                k: m.get(k)
                for k in ("id", "argv", "exit_code", "schema", "schema_version", "generated_at", "file")
            }
            for m in manifest["commands"]
        ],
    }


# --------------------------------------------------------------------------- #
# build: Markdown
# --------------------------------------------------------------------------- #

SUPPLEMENTAL = (
    "Attribution and contribution are **SUPPLEMENTAL INFORMATION** (PORT-GIPS-H08). Every figure is "
    "cumulative over its period and net of fees, and none is annualized."
)
ROUNDED = "Rounded to two places, so a sum can differ from its total by 0.01."
EFFECT_HEAD = ["Allocation", "Selection", "Interaction", "Fees"]


def _name(text: str) -> str:
    """A class as pert's charts write it."""
    return text.replace("_", " ")


def _bold(cells: list[Any]) -> list[Any]:
    return [f"**{c}**" if c not in ("", NULL) else c for c in cells]


def _effect_cells(effects: dict) -> list[str]:
    return [fmt_percent(effects[k]) for k in EFFECTS]


def _period_table(spans: list[dict]) -> tuple[list[str], bool]:
    head = ["Period", "From", "To", "Portfolio", "Benchmark", "Active", *EFFECT_HEAD, "Note"]
    body, cash_any = [], False
    for s in spans:
        v = s["attribution"]
        lead = [s["label"], s["from"] or NULL, s["to"] or NULL]
        ref = s["refusal"] or (v or {}).get("refusal")
        if ref:
            body.append([*lead, *[NULL] * 7, ref.get("code") or "refused"])
            continue
        cash_any = cash_any or v["cash"]
        note = (["partial"] if s["partial"] else []) + ([f"against {v['benchmark']}"] if v["cash"] else [])
        body.append(
            [
                *lead,
                fmt_percent(v["portfolio_return"]),
                marked(fmt_percent(v["benchmark_return"]), v["cash"]),
                marked(fmt_percent(v["active_return"]), v["cash"]),
                *_effect_cells(v["effects"]),
                "; ".join(note),
            ]
        )
    return table(head, body, ["l", "l", "l"] + ["r"] * 7 + ["l"]), cash_any


def _segment_table(v: dict) -> list[str]:
    head = [
        "Segment",
        "Portfolio weight",
        "Benchmark weight",
        "Portfolio return",
        "Benchmark return",
        *EFFECT_HEAD,
        "Total effect",
    ]
    body = []
    for s in v["segments"]:
        costs = s["kind"] == "costs"
        body.append(
            [
                _name(s["name"]),
                NULL if costs else fmt_percent(s["portfolio_weight"]),
                NULL if costs else fmt_percent(s["benchmark_weight"]),
                fmt_percent(s["portfolio_return"]),
                fmt_percent(s["benchmark_return"]),
                *([NULL] * 3 if costs else _effect_cells(s["effects"])[:3]),
                fmt_percent(s["effects"]["costs"]) if costs else NULL,
                fmt_percent(s["effects"]["total"]),
            ]
        )
    body.append(
        _bold(
            [
                "Total",
                "",
                "",
                fmt_percent(v["portfolio_return"]),
                marked(fmt_percent(v["benchmark_return"]), v["cash"]),
                *_effect_cells(v["effects"]),
                marked(fmt_percent(v["active_return"]), v["cash"]),
            ]
        )
    )
    return table(head, body)


def _path_table(v: dict) -> tuple[list[str], str]:
    points = v["path"]
    every = "month"
    if len(points) > PATH_ROWS:
        points = [p for p in points if int(p["date"][5:7]) % 3 == 0 or p is points[-1]]
        every = "calendar quarter"
    head = ["Through", "Portfolio", "Benchmark", "Active", *EFFECT_HEAD]
    body = [
        [
            p["date"],
            fmt_percent(p["portfolio_return"]),
            marked(fmt_percent(p["benchmark_return"]), v["cash"]),
            marked(fmt_percent(p["active_return"]), v["cash"]),
            *_effect_cells(p),
        ]
        for p in points
    ]
    return table(head, body), every


CONTRIBUTION_HEAD = [
    "Holding",
    "Contribution",
    "Own return",
    "Gain",
    "Income",
    "Realized",
    "Unrealized",
    "Fees",
]


def _contribution_cells(row: dict, name: str) -> list[str]:
    return [
        name,
        fmt_percent(row["contribution"]),
        fmt_percent(row["sleeve_return"]),
        *(fmt_money(row[k]) for k in ("gain", "income", "realized", "unrealized", "costs")),
    ]


def _activity_rows(a: dict) -> list[list[str]]:
    days = dec(a["average_days_held"])
    return [
        ["Turnover, not annualized", fmt_percent(a["turnover"])],
        ["Purchases", fmt_money(a["purchases"])],
        ["Sales", fmt_money(a["sales"])],
        ["Average market value", fmt_money(a["average_value"])],
        ["Closing trades: won, lost, broke even", f"{a['wins']}, {a['losses']}, {a['breakeven']}"],
        ["Win rate", fmt_percent(a["win_rate"])],
        ["Average gain on a winning trade", fmt_money(a["average_win"])],
        ["Average loss on a losing trade", fmt_money(a["average_loss"])],
        [
            "Average days held, lots closed, weighted by cost",
            NULL if days is None else str(days.quantize(Decimal(1))),
        ],
    ]


FACTOR_HEAD = ["Factor", "Average exposure", "Contribution", "Standard error", "Over twice its error"]
WHY_NOT_MEASURED = {
    "fund": "A fund: what it holds is not in the portfolio's file",
    "not_equity": "Not a stock",
    "option": "An option",
    "not_identified": "Not identified in fafnir",
    "not_covered": "Not covered by the model",
    "days_not_covered": "Its days before or after the model covered it",
}


def _factor_name(code: str) -> str:
    """A factor as pert's charts write it."""
    return _name(code.removeprefix("ind_")).capitalize()


def _ratio(value: Any) -> str:
    x = dec(value)
    return NULL if x is None else f"{x.quantize(Decimal('0.01')) + 0:.2f}"


def _source_table(f: dict) -> list[str]:
    """pert's own rows. The part beyond the US market is known as closely as the market's part is."""
    body = []
    for row in f["rows"]:
        name, error = row["source"], row["standard_error"]
        cells = [
            name.strip(" =").replace("of it", "Of it"),
            fmt_percent(row["average_weight"]),
            fmt_percent(row["contribution"]),
            fmt_percent(error),
        ]
        body.append(_bold(cells) if name.startswith(("=", "Total")) else cells)
    return table(["Source", "Average weight", "Contribution", "Standard error"], body)


def _factor_rows(f: dict, role: str) -> list[list[str]]:
    rows = sorted(
        (x for x in f["factors"] if x["role"] == role), key=lambda x: (-dec(x["contribution"]), x["code"])
    )
    return [
        [
            _factor_name(x["code"]),
            fmt_percent(x["exposure"]) if role == "industry" else _ratio(x["exposure"]),
            fmt_percent(x["contribution"]),
            fmt_percent(x["standard_error"]),
            "yes" if abs(dec(x["contribution"])) > 2 * dec(x["standard_error"]) else "no",
        ]
        for x in rows
    ]


def _stock_table(f: dict) -> list[str]:
    head = ["Stock", "Average weight", "US market", "Industry", "Styles", "Company-specific"]
    head += ["Trading and timing", "Contribution"]
    stocks = f["stocks"]
    shown = stocks if len(stocks) <= 2 * TOP else [*stocks[:TOP], *stocks[-TOP:]]

    def cells(name: str, weight: str, effects: dict) -> list[str]:
        return [name, fmt_percent(weight), *(fmt_percent(effects[k]) for k in (*FACTOR_PARTS, "total"))]

    body = [cells(x["symbol"], x["average_weight"], x["effects"]) for x in shown]
    whole = "Total" if len(shown) == len(stocks) else f"Total, all {len(stocks)}"
    return table(head, [*body, _bold(cells(whole, f["measured_weight"], f["stocks_effects"]))])


def _factor_section(s: dict, span: str, figure: Any) -> list[str]:
    f = s["factors"]
    L = [f"## The stocks held directly, by factor: {s['headline']['label'].lower()}", ""]
    if f["refusal"]:
        return [*L, f"Not presented: {f['refusal']['message'].rstrip('.')}.", ""]
    model, beyond = f["model"], f["stocks_effects"]["beyond_market"]
    styles, industries = _factor_rows(f, "style"), _factor_rows(f, "industry")
    others = sorted(f["not_measured"], key=lambda n: (-dec(n["average_weight"]), n["symbol"]))
    L += [
        f"This section takes the US stocks held directly, {fmt_percent(f['measured_weight'])} of the "
        "portfolio on average, and divides what they added to its return into the US market, their "
        "industries, their styles and the companies' own part. **It compares them with the US market, not "
        "with the portfolio's benchmark,** so no figure here is a part of the active return.",
        "",
        f"**T-9 The portfolio's return by source, {span}**",
        "",
        *_source_table(f),
        "",
        f"The stocks added {fmt_percent(beyond)} beyond what the US market would have. That figure is as "
        f"uncertain as the US market's part, {fmt_percent(f['standard_errors']['market'])}. Every part of "
        "the stocks' contribution is an estimate, and the contribution itself is not. The true figure is "
        "within one standard error about two times in three, and within two about nineteen times in "
        "twenty. " + ROUNDED,
        "",
        *figure("factors", "factor-sources"),
        *figure("factors", "factor-path"),
        f"**T-10 Styles, {span}**",
        "",
        *table(FACTOR_HEAD, styles),
        "",
        "An exposure is in standard deviations from the US market's average: 0 is the market's, and 1 is "
        "well above it. A contribution that is not over twice its error may be nothing at all.",
        "",
        *figure("factors", "factor-styles"),
        f"**T-11 Industries, {span}**",
        "",
        *table(FACTOR_HEAD, industries),
        "",
        "An exposure is the industry's share of these stocks, and its contribution is what the industry "
        "returned beyond the US market.",
        "",
        f"**T-12 Each stock's contribution by source, {span}**"
        + (f" (the {TOP} largest and {TOP} smallest)" if len(f["stocks"]) > 2 * TOP else ""),
        "",
        *_stock_table(f),
        "",
        "Trading and timing is what the model's returns from close to close leave out: a trade inside the "
        "day, or a dividend dated another day. " + ROUNDED,
        "",
        *figure("factors", "factor-stocks"),
    ]
    if others:
        cut = (
            f" (the {NOT_MEASURED_ROWS} largest of {len(others)})" if len(others) > NOT_MEASURED_ROWS else ""
        )
        L += [
            f"**T-13 Holdings the factor model does not measure, {span}**{cut}",
            "",
            *table(
                ["Holding", "Why", "Average weight", "Contribution"],
                [
                    [
                        n["symbol"],
                        WHY_NOT_MEASURED.get(n["kind"], _name(n["kind"])),
                        fmt_percent(n["average_weight"]),
                        fmt_percent(n["contribution"]),
                    ]
                    for n in others[:NOT_MEASURED_ROWS]
                ],
                ["l", "l", "r", "r"],
            ),
            "",
        ]
    L += [
        f"Model {model['name']} version {model['version']}, read from fafnir for {model['sessions']} "
        f"sessions. Its US market returned {fmt_percent(model['market_return'])} over them.",
        "",
    ]
    return L


def _key_figures(s: dict) -> list[str]:
    v, c = s["by_asset_class"], s["contribution"]
    e = v["effects"]
    rows = [
        ["Period", f"{s['headline']['label']}, {v['from']} to {v['to']}"],
        ["Benchmark", marked(v["benchmark"], v["cash"])],
        [
            "Portfolio / benchmark / active",
            f"{fmt_percent(v['portfolio_return'])} / "
            f"{marked(fmt_percent(v['benchmark_return']), v['cash'])} / "
            f"{marked(fmt_percent(v['active_return']), v['cash'])}",
        ],
        ["Allocation / selection / interaction / fees", " / ".join(_effect_cells(e))],
    ]
    held = [x for x in v["segments"] if x["kind"] != "costs"]
    if held:
        best = max(held, key=lambda x: dec(x["effects"]["total"]))
        worst = min(held, key=lambda x: dec(x["effects"]["total"]))
        for what, seg in (("Highest", best), ("Lowest", worst)):
            total = fmt_percent(seg["effects"]["total"])
            rows.append([f"{what} total effect by asset class", f"{_name(seg['name'])} {total}"])
    if not c["refusal"] and c["rows"]:
        first, last = c["rows"][0], c["rows"][-1]
        rows.append(["Largest contributor", f"{first['name']} {fmt_percent(first['contribution'])}"])
        rows.append(["Smallest contributor", f"{last['name']} {fmt_percent(last['contribution'])}"])
        rows.append(["Gain", f"{fmt_money(c['total']['gain'])} {s['portfolio'].get('base_currency') or ''}"])
    f = s["factors"]
    if not f["refusal"]:
        rows.append(
            [
                "US stocks held directly / of it, beyond the US market",
                f"{fmt_percent(f['stocks_effects']['total'])} / "
                f"{fmt_percent(f['stocks_effects']['beyond_market'])} "
                f"(standard error {fmt_percent(f['standard_errors']['market'])})",
            ]
        )
    rows.append(["Refusals (periods or figures not measured)", str(len(s["refusals"]))])
    return table(["Figure", "Value"], rows, ["l", "r"])


def render_markdown(s: dict, chart_prefix: str = ".") -> str:
    """The report. *chart_prefix* is the collect folder, relative to the report's own folder."""
    port, gen, v = s["portfolio"], s["generator"], s["by_asset_class"]
    sector, c, charts = s["by_sector"], s["contribution"], s["charts"]
    figures = Figures(chart_prefix)

    def figure(group: str, kind: str, title: str | None = None) -> list[str]:
        item = charts[group].get(kind)
        if item is None:
            return []
        why = (item["refusal"] or {}).get("message") or "the file or its figures do not match pert's (T-17)"
        return figures.place(title or item["title"], item["path"], why)

    span = f"{v['from']} to {v['to']}"
    legend = [CASH_LEGEND, ""] if v["cash"] else []
    L: list[str] = [
        f"# {port['name']}: attribution report through {s['as_of']}",
        "",
        f"{s['headline']['label']}, {span} · against {v['benchmark']} · net of fees · "
        f"currency {port.get('base_currency') or NULL} · portable {s['portable_version']} · "
        f"{gen['skill']} {gen['version']}",
        "",
    ]
    if port.get("description"):
        L += [f"*{port['description']}*", ""]
    L += [
        "## Summary",
        "",
        "**T-1 Key figures**",
        "",
        *_key_figures(s),
        "",
        *legend,
        *figure("asset-class", "active"),
        COMMENTARY_MARKER,
        "",
        "## Active return by period",
        "",
        SUPPLEMENTAL + " For annualized returns, see the performance report.",
        "",
    ]
    for tid, title, kinds in (
        ("T-2", "Periods to date, trailing and since inception", None),
        ("T-3", "Fiscal years", "fiscal_year"),
    ):
        rows = [x for x in s["periods"] if (x["kind"] == "fiscal_year") == (kinds is not None)]
        lines, cash = _period_table(rows)
        L += [f"**{tid} {title}: the active return, by effect**", "", *lines, ""]
        L += [CASH_LEGEND, ""] if cash else []
    L += [
        "The portfolio's return less the benchmark's is the active return, and the four effects sum to it. "
        "They are linked over each period, so the effects of two periods do not add to those of the period "
        "that holds both. " + ROUNDED,
        "",
        f"## By asset class: {s['headline']['label'].lower()}",
        "",
        f"**T-4 Weights, returns and effects by asset class, {span}**",
        "",
        *_segment_table(v),
        "",
        *legend,
        "Allocation is the effect of holding more or less of a class than the benchmark, selection of what "
        "was held inside it, and interaction of the two together. Weights are averages over the period's "
        "days, while the effects use each day's own. " + ROUNDED,
        "",
        *figure("asset-class", "effects"),
        *figure("asset-class", "weights"),
        *figure("asset-class", "returns"),
        f"## By sector: {s['headline']['label'].lower()}",
        "",
    ]
    if sector["refusal"]:
        L += [f"Not presented: {sector['refusal']['message']}", ""]
    elif not any(x["kind"] == "declared" for x in sector["segments"]):
        L += ["Not presented: no holding or constituent has a sector recorded in the portfolio.", ""]
    else:
        L += [
            f"**T-5 Weights, returns and effects by sector, {span}**",
            "",
            *_segment_table(sector),
            "",
            "The active return is the same as in T-4. How it divides into allocation and selection depends "
            "on the segments, so the two tables' effects differ. " + ROUNDED,
            "",
        ]
        if sector["not_recorded"]:
            L += [f"No sector is recorded for: {', '.join(sector['not_recorded'])}.", ""]
        for kind in ("effects", "weights", "returns"):
            L += figure("sector", kind)
    path, every = _path_table(v)
    L += [
        "## How the active return built up",
        "",
        f"**T-6 From {v['from']} through the end of each {every}: returns and effects**",
        "",
        *path,
        "",
        *legend,
        "Each row covers the days from the period's start, so two rows are not to be subtracted.",
        "",
        *figure("asset-class", "path", f"Attribution effects, {s['headline']['label'].lower()}"),
        *figure("since-inception", "path", "Attribution effects since inception"),
        "## What earned the return",
        "",
    ]
    if c["refusal"]:
        L += [f"Not presented: {c['refusal']['message']}", ""]
    else:
        body = [_contribution_cells(r, r["name"]) for r in c["rows"]]
        body.append(_bold(_contribution_cells(c["total"], "Total")))
        cut = f"the {TOP} largest and {TOP} smallest, and the rest as one" if c["holdings"] > 2 * TOP else ""
        L += [
            f"**T-7 Contribution to the portfolio's return by holding, {span}**"
            + (f" ({cut})" if cut else ""),
            "",
            *table(CONTRIBUTION_HEAD, body),
            "",
            "The contributions sum to the portfolio's return, not to the active return. A holding's own "
            "return covers only the days it was held. " + ROUNDED,
            "",
            *figure("contribution", "contributors"),
            *figure("contribution", "gain"),
            f"**T-8 Trading activity, {span}**",
            "",
            *table(["Figure", "Value"], _activity_rows(c["activity"]), ["l", "r"]),
            "",
        ]
    if not s["factors"]["left_out"]:
        L += _factor_section(s, span, figure)
    L += [
        "## Accounts",
        "",
        "Each account in absolute terms: pert assigns a benchmark to the portfolio, not to an account, so an "
        "account has contributions and no attribution. An account's contributions sum to that account's "
        "return, and are not parts of the portfolio's.",
        "",
        f"**T-14 Contribution to each account's return by holding, {span}**",
        "",
    ]
    rows = []
    for a in s["accounts"]:
        if a["refusal"]:
            rows.append([a["account"], NULL, NULL, NULL, NULL, a["refusal"].get("code") or "refused"])
            continue
        for r in a["rows"]:
            cells = _contribution_cells(r, r["name"])[:4]
            rows.append([a["account"], *cells, ""])
        rows.append(_bold([a["account"], *_contribution_cells(a["total"], "Total")[:4], ""]))
    L += [
        *table(
            ["Account", "Holding", "Contribution", "Own return", "Gain", "Note"],
            rows,
            ["l", "l", "r", "r", "r", "l"],
        ),
        "",
        "## Data quality, refusals and checks",
        "",
        "**T-15 Data disclosures**",
        "",
    ]
    since = next((x["attribution"] for x in s["periods"] if x["id"] == "since_inception"), None)
    dq = []
    for label, view in ((s["headline"]["label"], v), ("Since inception", since)):
        if not view or view["refusal"] or (view is v and label != s["headline"]["label"]):
            continue
        d = view["disclosures"]
        dq.append(
            [
                label,
                len(d.get("large_flow_days") or []),
                len(d.get("stale_price_days") or []),
                view["bridged"],
                fmt_percent(d.get("level5_share")),
                len(d.get("unpriced_holdings") or []),
                ", ".join(view["not_recorded"]) or "none",
            ]
        )
    L += [
        *table(
            [
                "Period",
                "Large-flow days",
                "Stale-price days",
                "Bridged sub-periods",
                "Level-5 share",
                "Unpriced holdings",
                "No asset class",
            ],
            dq,
            ["l"] + ["r"] * 5 + ["l"],
        ),
        "",
        "**T-16 Refusals** (what pert would not measure, and why)",
        "",
        *table(
            ["Level", "Source", "Item", "Code", "Reason"],
            [
                [
                    r["account"] or "Total portfolio",
                    r["source"],
                    r["item"],
                    r.get("code") or NULL,
                    r.get("message") or NULL,
                ]
                for r in s["refusals"]
            ],
            ["l"] * 5,
        ),
        "",
        "**T-17 Checks**",
        "",
        *table(
            ["Check", "Status", "Detail"],
            [[x["check"], x["status"], x["detail"]] for x in s["checks"]],
            ["l", "l", "l"],
        ),
        "",
        "## Methodology and disclosures",
        "",
        *[f"- {text}" for text in s["notes"]],
    ]
    for i in s["indexes"]:
        L.append(f"- Benchmark constituents read from `{i['file']}`, SHA-256 `{i['sha256']}`.")
    L += [
        "",
        "## Command register",
        "",
        "**T-18 Every pt and pert command behind this report**",
        "",
        *table(["Id", "Exit", "Schema", "Command"], register_rows(s["commands"]), ["l", "r", "l", "l"]),
        "",
        "## Disclaimer",
        "",
        f"> {s.get('disclaimer') or NULL}",
        "",
        "> This report presents figures computed by portable. It is not investment, tax or legal advice, "
        "and not a recommendation to buy or sell any security.",
        "",
    ]
    return "\n".join(_numbered(L))


def _numbered(lines: list[str]) -> list[str]:
    """The sections, numbered as they come: a report without the factor section has one fewer."""
    out, n = [], 0
    for line in lines:
        if line.startswith("## "):
            n += 1
            line = f"## {n}. {line[3:]}"
        out.append(line)
    return out


def build(args: argparse.Namespace) -> int:
    run = Path(args.input)
    checks = Checks()
    manifest, docs = load_run(run, checks, PINNED, REQUIRED)
    summary = {} if checks.fatal else build_summary(manifest, docs, checks)
    # A chart that disagrees is left out and reported. Figures that disagree refuse the report.
    fatal = [c for c in checks.fatal if not c["check"].startswith("charts agree")]
    if fatal:
        for c in fatal:
            print(f"refused: {c['check']}: {c['detail']}", file=sys.stderr)
        refused = {"schema": REPORT_SCHEMA, "status": "refused", "checks": checks.items}
        Path(args.json).write_text(json.dumps(refused, indent=2) + "\n", encoding="utf-8")
        return 1
    Path(args.json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        where = Path(args.markdown).resolve().parent
        prefix = Path(os.path.relpath(run.resolve(), where)).as_posix()
        Path(args.markdown).write_text(render_markdown(summary, prefix), encoding="utf-8")
    warn = [c for c in checks.items if c["status"] != "ok"]
    print(
        f"report built: {len(summary['periods'])} period(s), {len(summary['refusals'])} refusal(s), "
        f"{len(warn)} warning(s)"
    )
    for c in warn:
        print(f"  {c['status']}: {c['check']}: {c['detail']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="attribution_report", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect", help="run pt and pert and save every answer with a manifest")
    c.add_argument("--port", required=True, help="the .port file")
    c.add_argument("--as-of", required=True, help="the report's date, YYYY-MM-DD, and the period's last day")
    c.add_argument("--out", required=True, help="a new directory for the answers")
    c.add_argument(
        "--index",
        action="append",
        metavar="FILE",
        help="the .bmk a benchmark was imported from; once for each benchmark in effect",
    )
    when = c.add_mutually_exclusive_group()
    when.add_argument("--period", choices=HEADLINES, default="year_to_date", help="the headline period")
    when.add_argument("--from", dest="first_day", help="or its first day, YYYY-MM-DD")
    c.add_argument("--account", action="append", help="limit to these accounts (repeatable); default all")
    c.add_argument("--pt", default="pt")
    c.add_argument("--pert", default="pert")
    c.add_argument(
        "--no-factors", action="store_true", help="do not ask fafnir for the stocks' part by factor"
    )
    c.add_argument("--timeout", type=int, default=900, help="seconds per command")
    c.set_defaults(func=collect)
    b = sub.add_parser("build", help="check the answers and write the summary and the report")
    b.add_argument("--in", dest="input", required=True, help="the directory collect wrote")
    b.add_argument("--json", required=True, help="where to write the JSON summary")
    b.add_argument("--markdown", help="where to write the Markdown report")
    b.set_defaults(func=build)
    add_render(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
