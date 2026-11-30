#!/usr/bin/env python3
"""Deterministic calculations for equity-screening: S.4 to S.6 of
references/03-screen-method.md.

Takes the cross-section that `duk sc --json` or the fafnir `factor_screen` tool
returned, and a screen specification, and computes in this order:

1. winsorize each factor across the universe at the spec's quantiles (S.4);
2. z-score each factor within its group: sector, sector and industry, or the
   whole universe (S.4); a lower-is-better factor's z-score is negated;
3. the composite: the weighted mean of the z-scores a row has, when they carry
   at least ``min_weight_share`` of the total weight (S.5);
4. deciles of the composite across the universe, 10 the highest (S.5);
5. the shortlist: the top ``shortlist`` rows by composite, at most
   ``max_per_group`` from one group when that is set (S.6).

Standard library only, and no network: the same numbers on every surface.

Usage:
    python scripts/screen_calc.py --input screen.json --spec spec.json \\
        --out scored.csv --summary scored_summary.json

The input is `duk sc --json` output, a `factor_screen` result (both carry
``rows``), a JSON list of rows, or `duk sc --csv` output. A result marked
``truncated`` is refused: a z-score needs the whole cross-section.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

#: The group a z-score is taken within, by the row columns that name it.
GROUPS = {
    "sector": ("sector_name",),
    "industry": ("sector_name", "industry_name"),
    "universe": (),
}
DIRECTIONS = ("higher", "lower")
#: Identity columns carried into the scored output, when present.
IDENTITY = (
    "security_id",
    "symbol",
    "company_name",
    "sector_name",
    "industry_name",
    "as_of_date",
    "market_cap",
    "currency_mismatch",
    "knowledge_source",
    "days_since_filing",
    "dq_open_flags",
    "feed_frozen_on",
)
DEFAULTS = {
    "group": "sector",
    "winsorize": [0.01, 0.99],
    "min_group": 3,
    "min_weight_share": 0.5,
    "shortlist": 25,
    "max_per_group": None,
}


class SpecError(ValueError):
    """A screen specification or input that cannot be computed as asked."""


# --------------------------------------------------------------------------- #
# Values
# --------------------------------------------------------------------------- #


def number(value: Any) -> float | None:
    """A cell as a float, or None for a missing value.

    fafnir sends money as exact decimal strings over MCP and as numbers in duk's
    JSON; CSV sends text, with an empty cell for NULL. NaN is missing too.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        out = float(value)
    else:
        text = str(value).strip()
        if not text:
            return None
        try:
            out = float(text)
        except ValueError:
            return None
    return out if math.isfinite(out) else None


def quantile(sorted_values: list[float], q: float) -> float:
    """The q-quantile of sorted values, by linear interpolation between order
    statistics (Hyndman and Fan's type 7, the default of R and NumPy)."""
    if not sorted_values:
        raise SpecError("quantile of no values")
    if not 0.0 <= q <= 1.0:
        raise SpecError(f"quantile {q} is outside [0, 1]")
    h = (len(sorted_values) - 1) * q
    lo = math.floor(h)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (h - lo) * (sorted_values[hi] - sorted_values[lo])


def winsor_bounds(values: list[float | None], lower: float, upper: float) -> tuple[float, float] | None:
    """The clip bounds of the non-missing values at the two quantiles, or None
    when there are none."""
    present = sorted(v for v in values if v is not None)
    if not present:
        return None
    if lower >= upper:
        raise SpecError(f"winsorize bounds {lower} and {upper} are not increasing")
    return quantile(present, lower), quantile(present, upper)


def clip(value: float | None, bounds: tuple[float, float] | None) -> float | None:
    if value is None or bounds is None:
        return value
    return min(max(value, bounds[0]), bounds[1])


def group_key(row: dict, group: str) -> tuple | None:
    """The row's group, or None when a column naming it is missing: a row with
    no sector has no sector to be compared within."""
    columns = GROUPS[group]
    key = tuple(row.get(c) for c in columns)
    if any(k is None or str(k).strip() == "" for k in key):
        return None
    return key


def zscores(values: list[float | None], groups: list[tuple | None], min_group: int) -> list[float | None]:
    """Each value's z-score within its group: (x - mean) / sample sd (n - 1).

    None for a missing value, a row with no group, or a group with fewer than
    ``min_group`` values. A group whose values are all equal has no dispersion:
    each of its values scores 0, neither above nor below the group.
    """
    members: dict[tuple, list[float]] = {}
    for v, g in zip(values, groups, strict=True):
        if v is not None and g is not None:
            members.setdefault(g, []).append(v)
    stats: dict[tuple, tuple[float, float]] = {}
    for g, vs in members.items():
        if len(vs) < max(min_group, 2):
            continue
        mean = math.fsum(vs) / len(vs)
        var = math.fsum((v - mean) ** 2 for v in vs) / (len(vs) - 1)
        stats[g] = (mean, math.sqrt(var))
    out: list[float | None] = []
    for v, g in zip(values, groups, strict=True):
        if v is None or g is None or g not in stats:
            out.append(None)
            continue
        mean, sd = stats[g]
        out.append(0.0 if sd == 0 else (v - mean) / sd)
    return out


def composite(
    scores: dict[str, float | None], weights: dict[str, float], min_weight_share: float
) -> tuple[float | None, float]:
    """The weighted mean of the z-scores present, and the share of the total
    weight they carry. None below ``min_weight_share``: a row scored on a
    fraction of the factors is not comparable with one scored on all of them."""
    total = math.fsum(weights.values())
    have = {c: s for c, s in scores.items() if s is not None}
    share = math.fsum(weights[c] for c in have) / total if total else 0.0
    if not have or share < min_weight_share:
        return None, share
    value = math.fsum(weights[c] * s for c, s in have.items()) / math.fsum(weights[c] for c in have)
    return value, share


def deciles(values: list[float | None], ids: list[Any]) -> list[int | None]:
    """Each value's decile across the non-missing values: ceil(10 r / n), with r
    its ascending rank (1..n, ties broken by id), so 10 holds the highest."""
    order = sorted(
        (i for i, v in enumerate(values) if v is not None),
        key=lambda i: (values[i], _sort_id(ids[i])),
    )
    n = len(order)
    out: list[int | None] = [None] * len(values)
    for rank, i in enumerate(order, start=1):
        out[i] = math.ceil(10 * rank / n)
    return out


def _sort_id(value: Any) -> tuple:
    num = number(value)
    return (0, num, "") if num is not None else (1, 0.0, str(value))


# --------------------------------------------------------------------------- #
# The screen
# --------------------------------------------------------------------------- #


def load_spec(raw: dict) -> dict:
    """The specification with defaults applied, checked."""
    spec = {**DEFAULTS, **raw}
    if spec["group"] not in GROUPS:
        raise SpecError(f"group must be one of {', '.join(GROUPS)}, got {spec['group']!r}")
    factors = spec.get("factors") or []
    if not factors:
        raise SpecError("the spec names no factors")
    seen = set()
    for f in factors:
        col = f.get("column")
        if not col or col in seen:
            raise SpecError(f"factor column missing or repeated: {col!r}")
        seen.add(col)
        if f.get("direction") not in DIRECTIONS:
            raise SpecError(f"{col}: direction must be higher or lower, got {f.get('direction')!r}")
        weight = number(f.get("weight", 1))
        if weight is None or weight <= 0:
            raise SpecError(f"{col}: weight must be a positive number")
        f["weight"] = weight
    if spec["winsorize"] is not None:
        lo, hi = (number(x) for x in spec["winsorize"])
        if lo is None or hi is None or not 0 <= lo < hi <= 1:
            raise SpecError("winsorize must be [lower, upper] with 0 <= lower < upper <= 1, or null")
        spec["winsorize"] = [lo, hi]
    for key in ("min_group", "shortlist"):
        if not isinstance(spec[key], int) or spec[key] < 1:
            raise SpecError(f"{key} must be a whole number of 1 or more")
    if spec["max_per_group"] is not None and (
        not isinstance(spec["max_per_group"], int) or spec["max_per_group"] < 1
    ):
        raise SpecError("max_per_group must be a whole number of 1 or more, or null")
    share = number(spec["min_weight_share"])
    if share is None or not 0 < share <= 1:
        raise SpecError("min_weight_share must be in (0, 1]")
    spec["min_weight_share"] = share
    return spec


def load_rows(path: Path) -> tuple[list[dict], dict]:
    """The rows of a screen result, and the provenance it carried."""
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".csv":
        return list(csv.DictReader(text.splitlines())), {}
    data = json.loads(text)
    if isinstance(data, list):
        return data, {}
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        raise SpecError(f"{path}: expected duk sc --json output, a factor_screen result or a list of rows")
    if data.get("truncated"):
        raise SpecError(
            f"{path} is truncated: matched {data.get('matched')} but returned "
            f"{len(data['rows'])}. A z-score needs the whole cross-section: narrow the "
            "universe, or export it with `duk sc ... --json -o FILE`"
        )
    meta = {
        k: data[k] for k in ("as_of_date", "source", "lag_days", "refreshed_as_of", "matched") if k in data
    }
    return data["rows"], meta


def score(rows: list[dict], spec: dict) -> tuple[list[dict], dict]:
    """Score every row; return the scored rows (best first) and a summary."""
    if not rows:
        raise SpecError("the screen returned no rows to score")
    factors = spec["factors"]
    missing = [f["column"] for f in factors if f["column"] not in rows[0]]
    if missing:
        raise SpecError(
            f"the rows have no column {', '.join(missing)}: "
            "add it to the screen with --columns or columns=[...]"
        )
    groups = [group_key(r, spec["group"]) for r in rows]
    ids = [r.get("security_id") for r in rows]
    weights = {f["column"]: f["weight"] for f in factors}
    per_factor: dict[str, list[float | None]] = {}
    factor_summary = []
    for f in factors:
        col = f["column"]
        raw = [number(r.get(col)) for r in rows]
        bounds = winsor_bounds(raw, *spec["winsorize"]) if spec["winsorize"] else None
        clipped = [clip(v, bounds) for v in raw]
        z = zscores(clipped, groups, spec["min_group"])
        if f["direction"] == "lower":
            z = [None if v is None else -v for v in z]
        per_factor[col] = z
        factor_summary.append(
            {
                "column": col,
                "direction": f["direction"],
                "weight": f["weight"],
                "present": sum(v is not None for v in raw),
                "scored": sum(v is not None for v in z),
                "coverage": round(sum(v is not None for v in raw) / len(rows), 6),
                "winsor_bounds": list(bounds) if bounds else None,
            }
        )
    scored = []
    for i, r in enumerate(rows):
        zs = {c: per_factor[c][i] for c in weights}
        value, share = composite(zs, weights, spec["min_weight_share"])
        out = {c: r.get(c) for c in IDENTITY if c in r}
        for f in factors:
            out[f["column"]] = number(r.get(f["column"]))
            out[f"z_{f['column']}"] = zs[f["column"]]
        out["composite"] = value
        out["weight_share"] = round(share, 6)
        scored.append(out)
    dec = deciles([s["composite"] for s in scored], ids)
    for s, d in zip(scored, dec, strict=True):
        s["decile"] = d
    scored.sort(
        key=lambda s: (
            s["composite"] is None,
            -(s["composite"] or 0.0),
            _sort_id(s.get("security_id")),
        )
    )
    rank = 0
    taken: dict[tuple | None, int] = {}
    for s in scored:
        s["rank"] = None
        s["shortlisted"] = False
        if s["composite"] is None:
            continue
        rank += 1
        s["rank"] = rank
        g = group_key(s, spec["group"])
        if sum(taken.values()) < spec["shortlist"] and (
            spec["max_per_group"] is None or taken.get(g, 0) < spec["max_per_group"]
        ):
            s["shortlisted"] = True
            taken[g] = taken.get(g, 0) + 1
    group_sizes: dict[str, int] = {}
    for g in groups:
        label = " / ".join(str(x) for x in g) if g else "(none)"
        group_sizes[label] = group_sizes.get(label, 0) + 1
    summary = {
        "method": {
            "normalization": f"zscore_within_{spec['group']}",
            "group": spec["group"],
            "winsorize": spec["winsorize"],
            "min_group": spec["min_group"],
            "min_weight_share": spec["min_weight_share"],
            "sd": "sample (n - 1)",
            "deciles": "ceil(10 r / n) on ascending composite, ties by security_id; 10 is highest",
        },
        "rows": len(rows),
        "scored": sum(s["composite"] is not None for s in scored),
        "unscored": sum(s["composite"] is None for s in scored),
        "factors": factor_summary,
        "groups": dict(sorted(group_sizes.items())),
        "shortlist": [
            {
                k: s.get(k)
                for k in (
                    "rank",
                    "security_id",
                    "symbol",
                    "company_name",
                    "sector_name",
                    "composite",
                    "decile",
                )
            }
            for s in scored
            if s["shortlisted"]
        ],
    }
    return scored, summary


def write_csv(path: Path, scored: list[dict]) -> None:
    columns: list[str] = []
    for s in scored:
        for k in s:
            if k not in columns:
                columns.append(k)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for s in scored:
            writer.writerow({k: "" if s.get(k) is None else s.get(k) for k in columns})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--input", required=True, type=Path, help="duk sc --json/--csv output or a factor_screen result"
    )
    parser.add_argument("--spec", required=True, type=Path, help="the screen specification (JSON)")
    parser.add_argument("--out", required=True, type=Path, help="scored rows, best first (CSV)")
    parser.add_argument("--summary", type=Path, help="method, coverage and shortlist (JSON)")
    args = parser.parse_args(argv)
    try:
        spec = load_spec(json.loads(args.spec.read_text(encoding="utf-8")))
        rows, meta = load_rows(args.input)
        scored, summary = score(rows, spec)
    except (SpecError, json.JSONDecodeError, OSError) as exc:
        print(f"screen_calc: {exc}", file=sys.stderr)
        return 2
    write_csv(args.out, scored)
    summary["input"] = {"path": str(args.input), **meta}
    if args.summary:
        args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"scored {summary['scored']} of {summary['rows']} rows; "
        f"{len(summary['shortlist'])} shortlisted -> {args.out}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
