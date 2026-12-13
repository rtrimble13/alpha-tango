"""Build the portfolio-optimization skill's test fixture from real po output.

Usage: make_optimization_fixture.py EXAMPLES WORK. EXAMPLES is the examples/ folder of a clone of
rtrimble13/portable; WORK is an empty folder. It needs portable 0.28.0 or later on PATH (pt, bmk
and po), and writes demo-2025-12-31.tar.gz beside this file.

It builds a small household in WORK, a .port with two accounts holding the four fictional stocks
of portable's sample model, and an allocation policy they have drifted from:

* Brokerage, taxable, FIFO, whole shares: ALFA, BRAV, CHAR (two lots, the second bought on
  2025-12-01, so the first lot's loss would be washed) and ECHO, with 25,132.00 in cash;
* Rollover IRA, tax-deferred: ALFA and BRAV, with 36,280.00 in cash;
* a policy of growth 45% ± 5, value 45% ± 5 and cash 10% ± 3: value is below its band and cash
  above it.

The returns are read from a copy of portable's examples/sample_model.bmk, eleven months of a
synthetic history, so every risk figure is small and every estimate noisy: a test case, not a
sensible model. Then it writes plan.json and runs the skill's own `collect` on it. The run folder,
without the .bmk copies the write-back made (binary, and never read by `build`), is the fixture:

    python tests/fixtures/portfolio_management/make_optimization_fixture.py <portable>/examples work

The plan's tax-aware proposal (`trades`) meets the HiGHS presolve defect found on 2026-12-13
(portable 0.30.1): po calls it optimal, and it is worse than not trading, which `build`'s D3 check
must catch. The fixture records that output as it was.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
SCRIPT = (
    REPO / "skills" / "portfolio-management" / "portfolio-optimization" / "scripts" / "optimization_run.py"
)
AS_OF = "2025-12-31"

CONSTRAINTS = """\
# The IPS's limits that po can impose itself: no position over 40%, fully invested (the
# model .bmk cannot hold cash), value at least 35%, and at most 30% one-way turnover.
[box]
long_only = true
max = 0.40
max_by_asset = { cash = 0 }

[[group]]
name = "value"
asset_class = "value"
min = 0.35

[turnover]
max = 0.30
"""

PLAN = {
    "plan": "portfolio-optimization-plan/1.0",
    "as_of": AS_OF,
    "book": {"port": "demo.port"},
    "ips": {
        "source": "Test fixture: an IPS written for the demo household, not a real one",
        "return_objective": "Growth: total return ahead of inflation over the horizon",
        "risk_tolerance": "Above average ability, average willingness; no single stock over 40%",
        "time_horizon": "Long, more than ten years, one stage",
        "liquidity": "No withdrawals planned; cash need not be held inside the model",
        "taxes": "Taxable and tax-deferred accounts; realize short-term gains only when worth it",
        "legal_regulatory": "None beyond the owner's",
        "unique_circumstances": "Value stocks kept at 35% or more, by the owner's preference",
    },
    "limits": {
        "max_volatility": "0.05",
        "max_weight": "0.40",
        "max_turnover": "0.30",
        "max_tax": "1000",
    },
    "runs": [
        {
            "id": "frontier",
            "command": "frontier",
            "purpose": "Where the book sits against what the constraints allow",
            "rationale": "Shows the trade-off the risk aversion chooses along, before one is chosen",
            "ips_refs": ["return_objective", "risk_tolerance", "max_volatility"],
            "args": {
                "expected": "historical",
                "points": 5,
                "months": 11,
                "riskless-return": "0.04",
                "history": "history.bmk",
                "constraints": "constraints.toml",
            },
        },
        {
            "id": "target",
            "command": "optimize",
            "purpose": "The strategic target",
            "rationale": "Mean-variance at the owner's stated risk aversion of 4, under the IPS's limits",
            "ips_refs": ["return_objective", "risk_tolerance", "unique_circumstances", "max_weight"],
            "args": {
                "objective": "mean_variance",
                "expected": "historical",
                "risk-aversion": "4",
                "months": 11,
                "riskless-return": "0.04",
                "history": "history.bmk",
                "constraints": "constraints.toml",
                "scenarios": "historical",
            },
            "write_target": {"into": "model.bmk", "reason": "Test fixture: the mean-variance target"},
        },
        {
            "id": "robust",
            "command": "optimize",
            "purpose": "How much the target leans on noisy means",
            "rationale": "Eleven months make the means unreliable; the robust target shows what that costs",
            "ips_refs": ["risk_tolerance"],
            "args": {
                "objective": "robust_mean_variance",
                "expected": "historical",
                "risk-aversion": "4",
                "robust-confidence": "0.9",
                "months": 11,
                "riskless-return": "0.04",
                "history": "history.bmk",
                "constraints": "constraints.toml",
            },
        },
        {
            "id": "trades",
            "command": "propose",
            "purpose": "The trades that move each account to the target",
            "rationale": "Tax-aware, so short-term gains in the taxable account are weighed against distance",
            "ips_refs": ["taxes", "max_tax"],
            "args": {"target": "@target", "tax-aware": True, "tax-per-dollar-moved": "0.05"},
        },
        {
            "id": "rebalance",
            "command": "rebalance",
            "purpose": "Back inside the policy's bands, portfolio-wide",
            "rationale": "Value is below its band and cash above; one solve across both accounts",
            "ips_refs": ["taxes", "liquidity"],
            "args": {"to": "policy", "tax-per-dollar-moved": "0.5", "vehicle": ["value=BRAV"]},
        },
    ],
}


def sh(*argv: str, cwd: Path) -> None:
    subprocess.run(list(argv), cwd=cwd, check=True, capture_output=True, text=True)


def build_port(work: Path) -> None:
    def pt(*args: str) -> None:
        sh("pt", "--port", "demo.port", "--yes", *args, cwd=work)

    about = "A generated household for the portfolio-optimization skill's tests."
    sh("pt", "init", "demo.port", "--name", "Optimization demo", "--inception", "2025-03-03",
       "--description", about, cwd=work)  # fmt: skip
    for symbol in ("ALFA", "BRAV", "CHAR", "ECHO"):
        pt("instrument", "add", symbol, "--type", "equity")
    pt("account", "add", "--name", "Brokerage", "--type", "taxable", "--opened", "2025-03-03",
       "--relief-method", "fifo")  # fmt: skip
    pt("account", "tax-rates", "set", "-a", "Brokerage", "--short", "0.37", "--long", "0.15",
       "--state", "0.05", "--niit", "0.038", "--effective-from", "2025-01-01")  # fmt: skip
    pt("account", "add", "--name", "Rollover IRA", "--type", "tax-deferred", "--opened", "2025-03-03",
       "--relief-method", "fifo")  # fmt: skip
    pt("cash", "deposit", "-a", "Brokerage", "--amount", "200000", "--date", "2025-03-03")
    pt("cash", "deposit", "-a", "Rollover IRA", "--amount", "150000", "--date", "2025-03-03")
    for symbol, qty, price, day, account in (
        ("ALFA", "1500", "51.70", "2025-03-03", "Brokerage"),
        ("BRAV", "500", "62.02", "2025-03-03", "Brokerage"),
        ("CHAR", "1000", "29.75", "2025-03-03", "Brokerage"),
        ("ECHO", "1000", "28.20", "2025-06-02", "Brokerage"),
        ("CHAR", "300", "27.86", "2025-12-01", "Brokerage"),
        ("ALFA", "1000", "51.70", "2025-03-03", "Rollover IRA"),
        ("BRAV", "1000", "62.02", "2025-03-03", "Rollover IRA"),
    ):
        pt("buy", symbol, "--qty", qty, "--price", price, "--date", day, "-a", account)
    for symbol, price in (("ALFA", "59.68"), ("BRAV", "72.31"), ("CHAR", "27.23"), ("ECHO", "32.19")):
        pt("price", "set", symbol, "--price", price, "--date", AS_OF)
    pt("allocation", "class", "add", "growth", "--description", "Growth equity")
    pt("allocation", "class", "add", "value", "--description", "Value equity")
    for symbol, cls in (("ALFA", "growth"), ("ECHO", "growth"), ("BRAV", "value"), ("CHAR", "value")):
        pt("--as-of", "2025-03-03", "allocation", "classify", symbol, cls)
    pt("allocation", "target", "set", "growth=0.45:0.05", "value=0.45:0.05", "cash=0.10:0.03",
       "--effective-from", "2025-03-03")  # fmt: skip


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    examples, work = Path(sys.argv[1]), Path(sys.argv[2])
    work.mkdir(parents=True, exist_ok=False)
    build_port(work)
    shutil.copyfile(examples / "sample_model.bmk", work / "history.bmk")
    shutil.copyfile(examples / "sample_model.bmk", work / "model.bmk")
    (work / "constraints.toml").write_text(CONSTRAINTS, encoding="utf-8")
    (work / "plan.json").write_text(json.dumps(PLAN, indent=2) + "\n", encoding="utf-8")
    run = work / "run"
    subprocess.run(
        [sys.executable, str(SCRIPT), "collect", "--plan", str(work / "plan.json"), "--out", str(run)],
        check=True,
    )
    shutil.rmtree(run / "targets")
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    # Paths on the machine that built the fixture mean nothing elsewhere: keep their names only.
    manifest["book"]["path"] = Path(manifest["book"]["path"]).name
    for item in manifest["inputs"]:
        item["path"] = Path(item["path"]).name
    for command in manifest["commands"]:
        command["argv"] = [Path(a).name if "/" in a else a for a in command["argv"]]
    (run / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    archive = HERE / f"demo-{AS_OF}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for path in sorted(run.rglob("*")):
            info = tar.gettarinfo(str(path), arcname=str(path.relative_to(run)))
            info.mtime, info.uid, info.gid, info.uname, info.gname = 1767225600, 0, 0, "", ""
            if path.is_file():
                with path.open("rb") as fh:
                    tar.addfile(info, fh)
            else:
                tar.addfile(info)
    print(f"wrote {archive}")


if __name__ == "__main__":
    main()
