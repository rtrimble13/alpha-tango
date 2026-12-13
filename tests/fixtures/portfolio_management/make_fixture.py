"""Reduce a `performance_report.py collect` run to a test fixture in this folder.

Usage: make_fixture.py RUN OUT [--risk-years 2023,2025]. It needs portable 0.30.0 or later on
PATH and a clone of rtrimble13/portable.

sample-2025-12-31.tar.gz, portable's sample as it is:

    python skills/portfolio-management/portfolio-analytics/scripts/performance_report.py collect \
        --port <portable>/examples/sample.port --as-of 2025-12-31 --account "Roth IRA" --out run
    python tests/fixtures/portfolio_management/make_fixture.py run reduced
    tar --sort=name --mtime="2026-01-01 00:00Z" --owner=0 --group=0 --numeric-owner \
        -czf tests/fixtures/portfolio_management/sample-2025-12-31.tar.gz -C reduced .

sample-bm-inception-2025-12-31.tar.gz, a copy of the sample with a benchmark beside every month,
so pert gives the relative figures, beta and alpha among them. Never run this on the original:

    cp <portable>/examples/sample.port sample-bm.port
    pt --port sample-bm.port --yes benchmark assign "Example T-bills (BILL), total return" \
        --effective-from 2021-01-04 --change-type retroactive \
        --reason "Test fixture: T-bills from inception, so every month has a benchmark beside it."
    python skills/portfolio-management/portfolio-analytics/scripts/performance_report.py collect \
        --port sample-bm.port --as-of 2025-12-31 --account "Roth IRA" --no-after-tax --out run
    python tests/fixtures/portfolio_management/make_fixture.py run reduced --risk-years 2023,2024,2025
    tar --sort=name --mtime="2026-01-01 00:00Z" --owner=0 --group=0 --numeric-owner \
        -czf tests/fixtures/portfolio_management/sample-bm-inception-2025-12-31.tar.gz -C reduced .
"""

import json
import shutil
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
risk_years = {"2023", "2025"}
if len(sys.argv) == 5 and sys.argv[3] == "--risk-years":
    risk_years = set(sys.argv[4].split(","))
elif len(sys.argv) != 3:
    raise SystemExit(__doc__)
dst.mkdir(parents=True, exist_ok=True)
KEEP_PERIODS = {"Quarter to date", "Year to date", "3 years", "5 years", "Since inception"}
KEEP_YEARS = {"2021", "2025"}
KEEP_RISK = risk_years
KEEP_WINDOWS = {"quarter_to_date", "trailing_3y", "trailing_5y", "since_inception"}
DROP = {
    "periods": ["rows", "columns", "title"],
    "risk": ["months", "columns", "title"],
    "mwr": ["rows", "columns", "title", "series", "disclosures"],
    "after-tax": ["rows", "columns", "title", "years", "rates"],
    "summary": ["returns", "risk", "after_tax", "money_weighted", "rows", "columns", "title"],
}


def short(node):
    """Lists of dates are cut to three: the script counts them and reads no date in them."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k.endswith("_days") and isinstance(v, list):
                node[k] = v[:3]
            else:
                short(v)
    elif isinstance(node, list):
        for v in node:
            short(v)


manifest = json.loads((src / "manifest.json").read_text())
manifest["windows"] = [w for w in manifest["windows"] if w["id"] in KEEP_WINDOWS]
manifest["commands"] = [
    c for c in manifest["commands"] if "/mwr/" not in c["id"] or c["id"].split("/")[-1] in KEEP_WINDOWS
]
keep_files = {c["file"] for c in manifest["commands"]}
for p in sorted(src.glob("*.json")):
    if p.name == "manifest.json" or p.name not in keep_files:
        continue
    doc = json.loads(p.read_text())
    cmd = p.stem.split("__")[1] if "__" in p.stem else None
    data = doc.get("data")
    if isinstance(data, dict):
        for k in DROP.get(cmd, []):
            data.pop(k, None)
        if cmd in ("periods", "after-tax"):
            data["summary"] = [r for r in data.get("summary", []) if r["label"] in KEEP_PERIODS]
            data["fiscal_years"] = [r for r in data.get("fiscal_years", []) if r["label"] in KEEP_YEARS]
        if cmd == "risk":
            data["rows"] = [r for r in data.get("rows", []) if r["label"] in KEEP_RISK]
        for k in ("footnotes",):
            if isinstance(data.get(k), list):
                data[k] = [t for t in data[k] if not t.startswith("[")]
        short(data)
    (dst / p.name).write_text(json.dumps(doc, separators=(",", ":"), sort_keys=True) + "\n")
# pert chart's SVGs are kept whole: build checks each against the checksum pert reported.
if (src / "charts").is_dir():
    shutil.copytree(src / "charts", dst / "charts", dirs_exist_ok=True)
(dst / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
print(sum(f.stat().st_size for f in dst.glob("*.json")), "bytes in", len(list(dst.glob("*.json"))), "files")
