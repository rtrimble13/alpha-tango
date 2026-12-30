"""What every report script of this skill shares: numbers, tables, checks, and HTML and PDF.

Part of the portfolio-analytics skill. It holds no figure and no chart of its own:

  numbers   one way to write a rate, an amount of money and a ratio, as portable writes them
  answers   run a portable command, save its answer, and check it against its pinned schema
  charts    accept a chart only as the file portable wrote, numbered F-1, F-2 and so on
  render    turn a finished report.md into one HTML file with its charts inside, and a PDF

Another skill that reports on a portfolio carries an identical copy of this file and of
assets/report.css, so that its reports look the same. Standard library only; the PDF needs
WeasyPrint or a Chrome or Chromium browser.
"""

from __future__ import annotations

import argparse
import base64
import calendar
import hashlib
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext
from pathlib import Path
from typing import Any
from urllib.parse import unquote

SKILL_DIR = Path(__file__).resolve().parent.parent
ENVELOPE_MAJOR = 1
BASES = ("gross_of_fees", "net_of_external_costs_only", "net_of_fees", "net_of_all_costs")
BASIS_LABEL = {
    "gross_of_fees": "Gross of fees",
    "net_of_external_costs_only": "Net of external costs only",
    "net_of_fees": "Net of fees",
    "net_of_all_costs": "Net of all costs (supplemental)",
}
HEADLINE_BASIS = "net_of_fees"
NULL = "—"
COMMENTARY_MARKER = "<!-- COMMENTARY: replace this comment with the analyst's commentary (Section R.3). -->"
CTX = Context(prec=34, rounding=ROUND_HALF_EVEN)
BPS_THRESHOLD = Decimal("0.01")
# Before any benchmark is assigned, pert sets the days beside this one (portable ADR 0030).
DEFAULT_BENCHMARK = "Cash (0%)"
CASH_MARK = "†"
CASH_LEGEND = (
    f"{CASH_MARK} {DEFAULT_BENCHMARK} stood beside some or all of these days: no benchmark was assigned, "
    "so pert sets them beside a return of exactly zero, not a market's (portable ADR 0030)."
)


# --------------------------------------------------------------------------- #
# Numbers and tables
# --------------------------------------------------------------------------- #


def skill_version() -> str:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    match = re.search(r'^\s+version:\s*"([^"]+)"', text, re.M)
    return match.group(1) if match else "unknown"


def dec(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def fmt_rate(value: Any) -> str:
    """A return or rate as pert renders one: a percentage, or basis points under 1%."""
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        if v != 0 and abs(v) < BPS_THRESHOLD:
            return f"{(v * 10000).quantize(Decimal('0.1'))} bps"
        return f"{(v * 100).quantize(Decimal('0.01'))}%"


def fmt_percent(value: Any) -> str:
    """A rate as a percentage to two places, for figures a reader adds up (R.9)."""
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        shown = (v * 100).quantize(Decimal("0.01"))
        return f"{abs(shown) if shown == 0 else shown}%"


def fmt_money(value: Any) -> str:
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        return f"{v.quantize(Decimal('0.01')):,.2f}"


def fmt_ratio(value: Any) -> str:
    v = dec(value)
    if v is None:
        return NULL
    with localcontext(CTX):
        return f"{v.quantize(Decimal('0.01')):,}"


def fmt_return(view: dict | None) -> str:
    """A return view from :func:`ret_view`, with its annualized and estimated marks."""
    if not view:
        return NULL
    text = fmt_rate(view["value"])
    if view.get("annualized"):
        text += " ann."
    if view.get("estimated"):
        text += " ESTIMATED"
    return text


def marked(text: str, mark: bool) -> str:
    """A benchmark-side figure, marked when Cash (0%) stood beside some of it."""
    return f"{text} {CASH_MARK}" if mark and text != NULL else text


def default_share(label: str | None) -> str | None:
    """'whole' when pert names Cash (0%) as the period's benchmark, 'part' when it names it in a sequence."""
    if not label or DEFAULT_BENCHMARK not in label:
        return None
    return "whole" if label == DEFAULT_BENCHMARK else "part"


def cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(headers: list[str], rows: list[list[Any]], align: list[str] | None = None) -> list[str]:
    align = align or ["l"] + ["r"] * (len(headers) - 1)
    sep = ["---:" if a == "r" else ":---" for a in align]
    out = ["| " + " | ".join(cell(h) for h in headers) + " |", "| " + " | ".join(sep) + " |"]
    out += ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    if not rows:
        out.append("| " + " | ".join([NULL] * len(headers)) + " |")
    return out


# --------------------------------------------------------------------------- #
# Returns: what a pert ReturnValue says, and which figure a period shows
# --------------------------------------------------------------------------- #


def parse_day(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def shift_years(day: date, count: int) -> date:
    """portable's `shift_years`: month end to month end, so 2024-02-29 goes to 2025-02-28."""
    year = day.year + count
    if day.day == calendar.monthrange(day.year, day.month)[1]:
        return date(year, day.month, calendar.monthrange(year, day.month)[1])
    return date(year, day.month, day.day)


def longer_than_a_year(after: str | None, through: str | None) -> bool:
    """portable's rule (ADR 0045 §5, ADR 0052): only a period longer than a year shows annualized.

    `after` is the day the period is measured from the close of (a ReturnValue's
    `period_start`), `through` its last day. Over exactly one year the annualized
    rate is the cumulative return, so it is shown as a year's return.
    """
    start, end = parse_day(after), parse_day(through)
    if start is None or end is None:
        return False
    return end > shift_years(start, 1)


def ret_view(rv: dict | None) -> dict | None:
    """The fields of a pert ReturnValue the report shows, the value kept as its exact string."""
    if not rv or rv.get("value") is None:
        return None
    return {
        "value": rv["value"],
        "method": rv.get("method"),
        "basis": rv.get("basis"),
        "annualized": bool(rv.get("is_annualized"))
        and longer_than_a_year(rv.get("period_start"), rv.get("period_end")),
        "estimated": bool(rv.get("is_estimated")),
        "supplemental": bool(rv.get("is_supplemental")),
        "period_start": rv.get("period_start"),
        "period_end": rv.get("period_end"),
    }


def refusal_view(ref: dict | None) -> dict | None:
    if not ref:
        return None
    return {k: ref.get(k) for k in ("code", "message", "remedy")}


def is_annual(rv: dict | None) -> bool:
    return bool(
        rv and rv.get("is_annualized") and longer_than_a_year(rv.get("period_start"), rv.get("period_end"))
    )


def headline(pair: dict | None) -> dict | None:
    """As `pert summary` shows a row: annualized over more than a year, otherwise cumulative.

    A period under a year is never annualized (PORT-GIPS-B07); one of exactly a year is
    shown as the year's cumulative return, which is what its annualized rate equals.
    """
    if not pair:
        return None
    annualized = pair.get("annualized")
    if is_annual(annualized):
        return annualized
    return pair.get("cumulative") or pair.get("not_annualized") or annualized


# --------------------------------------------------------------------------- #
# Answers: run, save and check
# --------------------------------------------------------------------------- #


def version_of(exe: str) -> str:
    try:
        proc = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60)
    except OSError as exc:
        raise SystemExit(f"error: cannot run {exe}: {exc}") from exc
    return proc.stdout.strip()


def version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text)[:3])


def run_command(argv: list[str], out: Path, timeout: int) -> dict:
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    out.write_text(proc.stdout, encoding="utf-8")
    if proc.stderr.strip():
        out.with_suffix(".stderr.txt").write_text(proc.stderr, encoding="utf-8")
    meta: dict[str, Any] = {"argv": argv, "file": out.name, "exit_code": proc.returncode}
    try:
        doc = json.loads(proc.stdout)
    except json.JSONDecodeError:
        meta["unparsed"] = True
        return meta
    for key in ("$schema", "schema_version", "generated_at", "portable_version", "as_of"):
        meta[key.lstrip("$")] = doc.get(key)
    return meta


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, check: str, status: str, detail: str = "") -> None:
        self.items.append({"check": check, "status": status, "detail": detail})

    @property
    def fatal(self) -> list[dict]:
        return [c for c in self.items if c["status"] == "fail"]


def pin(command: str, schema: str | None, checks: Checks, ident: str, pinned: dict) -> None:
    """The data contract an answer is read against: same major required, a newer minor read with a
    warning, an older one refused. *pinned* maps a command to (schema name, major, minor)."""
    expected = pinned.get(command)
    if not expected:
        return
    m = re.match(r"^([a-z-]+)-(\d+)\.(\d+)\.json$", schema or "")
    if not m or m.group(1) != expected[0]:
        checks.add(f"schema {ident}", "fail", f"expected {expected[0]}-{expected[1]}.x, found {schema!r}")
        return
    major, minor = int(m.group(2)), int(m.group(3))
    if major != expected[1]:
        checks.add(f"schema {ident}", "fail", f"{schema} is not major {expected[1]}; update the skill")
    elif minor < expected[2]:
        checks.add(
            f"schema {ident}", "fail", f"{schema} is older than {expected[0]}-{expected[1]}.{expected[2]}"
        )
    elif minor > expected[2]:
        checks.add(f"schema {ident}", "warn", f"{schema} is newer than pinned; new fields are not read")


def load_run(
    run: Path, checks: Checks, pinned: dict, required: tuple[str, ...] = ("info", "accounts")
) -> tuple[dict, dict[str, dict]]:
    """The manifest and every answer of a collect folder, each checked against its contract."""
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    docs: dict[str, dict] = {}
    disclaimers: set[str] = set()
    versions: set[str] = set()
    for meta in manifest["commands"]:
        ident = meta["id"]
        try:
            doc = json.loads((run / meta["file"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            checks.add(
                f"output {ident}",
                "fail" if ident in required else "warn",
                f"no JSON (exit {meta['exit_code']})",
            )
            continue
        docs[ident] = doc
        command = ident.split("/")[1] if "/" in ident else ident
        if doc.get("data") is None and doc.get("error"):
            # A refusal: portable's error document carries no schema, only the error. It is
            # reported as a refusal, never treated as a broken contract.
            if ident in required:
                checks.add(f"output {ident}", "fail", doc["error"].get("message") or "refused")
            continue
        if str(doc.get("schema_version", "")).split(".")[0] != str(ENVELOPE_MAJOR) and command in pinned:
            checks.add(f"envelope {ident}", "fail", f"envelope schema_version {doc.get('schema_version')}")
        if command in pinned:
            pin(command, doc.get("$schema"), checks, ident, pinned)
            if doc.get("disclaimer"):
                disclaimers.add(doc["disclaimer"])
            elif doc.get("data") is not None:
                checks.add(f"disclaimer {ident}", "fail", "a pert result without its disclaimer")
        # pert dates an answer about one period by the period's last day, which collect records.
        dated = meta.get("through") or manifest["as_of"]
        if doc.get("as_of") not in (None, dated):
            checks.add(f"as-of {ident}", "fail", f"{doc.get('as_of')} is not {dated}")
        if doc.get("portable_version"):
            versions.add(doc["portable_version"])
    if len(versions) > 1:
        checks.add("one portable version", "fail", ", ".join(sorted(versions)))
    if len(disclaimers) > 1:
        checks.add("one disclaimer", "warn", f"{len(disclaimers)} different disclaimers")
    manifest["_disclaimer"] = next(iter(disclaimers), None)
    manifest["_run"] = str(run)
    return manifest, docs


def refusal_rows(
    level: str, account: str | None, source: str, items: list[tuple[str, dict | None]]
) -> list[dict]:
    return [
        {"level": level, "account": account, "source": source, "item": item, **ref}
        for item, ref in items
        if ref
    ]


def register_rows(commands: list[dict]) -> list[list[Any]]:
    """The command register: what ran, how it ended, and the schema it answered in."""
    return [
        [
            c["id"],
            c["exit_code"],
            c.get("schema") or NULL,
            "`" + shlex.join([Path(c["argv"][0]).name, *c["argv"][1:]]) + "`",
        ]
        for c in commands
    ]


# --------------------------------------------------------------------------- #
# Charts
# --------------------------------------------------------------------------- #


def is_the_file_written(run: Path, rel: str, sha256: str | None) -> bool:
    """Whether the chart at *rel* in the collect folder is, byte for byte, the one portable wrote."""
    try:
        written = (run / rel).read_bytes()
    except OSError:
        return False
    return hashlib.sha256(written).hexdigest() == sha256


class Figures:
    """Numbers a report's charts F-1, F-2 and on, in the order they are placed."""

    def __init__(self, chart_prefix: str) -> None:
        self.prefix = chart_prefix
        self.count = 0

    def place(self, title: str, path: str | None, reason: str | None = None) -> list[str]:
        """The chart, embedded; or, in its place, why it is not drawn."""
        self.count += 1
        if path is None:
            return [
                f"**F-{self.count} {title}**: not drawn: {(reason or 'no reason was given').rstrip('.')}.",
                "",
            ]
        href = "/".join(part for part in (self.prefix, path) if part not in ("", "."))
        href = f"<{href}>" if " " in href else href
        return [f"**F-{self.count} {title}**", "", f"![{title}]({href})", ""]


# --------------------------------------------------------------------------- #
# Render: one HTML file, and a PDF
# --------------------------------------------------------------------------- #


class RenderError(ValueError):
    pass


_PLACEHOLDER = re.compile(r"^<!-- COMMENTARY:.*?-->$", re.M)
_SEPARATOR = re.compile(r"^\|(\s*:?-+:?\s*\|)+\s*$")
_IMAGE = re.compile(r"^!\[([^\]]*)\]\((?:<([^>]+)>|([^)\s]+))\)\s*$")
_ITEM = re.compile(r"^(?:[-*]|(\d+)[.)])\s+(.*)$")
_CODE = re.compile(r"(`[^`]+`)")
_DAY = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# A table of at most this many rows is not split over two pages.
KEEP_ROWS = 14
KEEP_CHARACTERS = 1200  # and one with more text than this is let split, between rows


def _inline(text: str) -> str:
    """Bold, italic, code and links. Everything else is text, and is escaped."""
    out = []
    for part in _CODE.split(text):
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        part = html.escape(part, quote=False)
        part = _DAY.sub(r'<span class="day">\g<0></span>', part)  # a date is not broken at its hyphens
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
        part = re.sub(r"(?<![\w*])\*([^*\s](?:[^*]*[^*\s])?)\*(?![\w*])", r"<em>\1</em>", part)
        part = re.sub(
            r"\[([^\]]+)\]\((https?://[^)\s]+|#[^)\s]+)\)",
            lambda m: f'<a href="{m.group(2).replace(chr(34), "%22")}">{m.group(1)}</a>',
            part,
        )
        out.append(part)
    return "".join(out)


def _cells(line: str) -> list[str]:
    parts = re.split(r"(?<!\\)\|", line.strip())[1:-1]
    return [p.strip().replace("\\|", "|") for p in parts]


def _html_table(rows: list[str], caption: str | None) -> str:
    head, sep, body = _cells(rows[0]), _cells(rows[1]), [_cells(r) for r in rows[2:]]
    sides = ["r" if s.endswith(":") and not s.startswith(":") else "l" for s in sep]
    short = len(body) <= KEEP_ROWS and sum(len(cell) for row in body for cell in row) <= KEEP_CHARACTERS
    names = ["wide"] * (len(head) >= 9) + ["keep"] * short
    size = f' class="{" ".join(names)}"' if names else ""

    def line(tag: str, cells: list[str]) -> str:
        return "".join(
            f'<{tag} class="{side}">{_inline(c)}</{tag}>' for side, c in zip(sides, cells, strict=False)
        )

    def row(cells: list[str]) -> str:
        total = ' class="total"' if cells and cells[0].startswith("**") else ""
        return f"<tr{total}>{line('td', cells)}</tr>"

    top = f"<caption>{_inline(caption)}</caption>" if caption else ""
    room = "" if short else '<div class="room"></div>'  # keeps the title and header with the first row
    return (
        f"{room}<table{size}>{top}<thead><tr>{line('th', head)}</tr></thead>"
        f"<tbody>{''.join(row(r) for r in body)}</tbody></table>"
    )


def _html_figure(match: re.Match, folder: Path, caption: str | None) -> str:
    """The chart inside the page, its bytes unchanged, so the file can be sent by itself."""
    href = unquote(match.group(2) or match.group(3))
    path = folder / href
    if path.suffix != ".svg":
        raise RenderError(f"{href} is not an SVG chart")
    try:
        data = base64.b64encode(path.read_bytes()).decode("ascii")
    except OSError as exc:
        raise RenderError(f"cannot read the chart {href}: {exc.strerror}") from exc
    alt = html.escape(match.group(1))
    under = f"<figcaption>{_inline(caption)}</figcaption>" if caption else ""
    return f'<figure>{under}<img alt="{alt}" src="data:image/svg+xml;base64,{data}"></figure>'


def to_html(markdown: str, folder: Path) -> str:
    """A report written by this skill as one page: its style and its charts inside it.

    It reads the Markdown that `build` writes and a commentary needs: headings, paragraphs, lists,
    tables, quotes and images. *folder* is the report's own, which the charts' links start from.
    """
    css = (SKILL_DIR / "assets" / "report.css").read_text(encoding="utf-8")
    lines = markdown.split("\n")
    title = next((ln[2:].strip() for ln in lines if ln.startswith("# ")), "Report")
    body: list[str] = []
    caption: str | None = None  # a line "**T-n …**" or "**F-n …**", held for what follows it
    i = 0

    def flush() -> None:
        nonlocal caption
        if caption is not None:
            body.append(f"<p>{_inline(caption)}</p>")
            caption = None

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("<!--"):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and _SEPARATOR.match(lines[i + 1]):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            body.append(_html_table(lines[i:j], caption))
            caption = None
            i = j
            continue
        image = _IMAGE.match(line)
        if image:
            body.append(_html_figure(image, folder, caption))
            caption = None
            i += 1
            continue
        flush()
        heading = re.match(r"^(#{1,4})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            body.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            i += 1
            continue
        if line.startswith(">"):
            quotes: list[list[str]] = [[]]  # quotes that follow each other are one block, kept on one page
            while i < len(lines) and (lines[i].startswith(">") or not lines[i].strip()):
                if lines[i].startswith(">"):
                    quotes[-1].append(lines[i][1:].strip())
                elif quotes[-1]:
                    quotes.append([])
                i += 1
            paragraphs = "".join(f"<p>{_inline(' '.join(quote))}</p>" for quote in quotes if quote)
            body.append(f"<blockquote>{paragraphs}</blockquote>")
            continue
        if _ITEM.match(line):
            tag = "ol" if _ITEM.match(line).group(1) else "ul"
            items: list[str] = []
            while i < len(lines) and lines[i].strip():
                item = _ITEM.match(lines[i])
                if item:
                    items.append(item.group(2))
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            body.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
            continue
        j = i
        while j < len(lines) and lines[j].strip() and not re.match(r"^(#|\||>|<!--|!\[)", lines[j]):
            j += 1
        j = max(j, i + 1)
        text = " ".join(ln.strip() for ln in lines[i:j])
        if re.match(r"^\*\*[TF]-\d+ ", text):
            caption = text
        else:
            body.append(f"<p>{_inline(text)}</p>")
        i = j
    flush()
    name = title.replace("\\", "").replace('"', "'")
    footer = f'@page {{ @bottom-left {{ content: "{name}"; }} }}\n'.replace("</", "<\\/")
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n<style>\n{css}{footer}</style>\n</head>\n<body>\n<main>\n"
        + "\n".join(body)
        + "\n</main>\n</body>\n</html>\n"
    )


CHROME_NAMES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome")


def find_pdf_engine() -> tuple[str, str | None]:
    """("weasyprint", None), ("chrome", path), or ("", None) when neither is here."""
    try:
        import weasyprint  # noqa: F401

        return "weasyprint", None
    except Exception:  # noqa: BLE001 - an import that fails for any reason means no engine
        pass
    override = os.environ.get("REPORT_CHROME")
    if override and Path(override).is_file():
        return "chrome", override
    for name in CHROME_NAMES:
        found = shutil.which(name)
        if found:
            return "chrome", found
    return "", None


def write_pdf(html_path: Path, pdf_path: Path) -> str:
    """Print the page to *pdf_path* and name what printed it."""
    engine, binary = find_pdf_engine()
    if engine == "weasyprint":
        import weasyprint

        weasyprint.HTML(filename=str(html_path)).write_pdf(str(pdf_path))
        return "WeasyPrint"
    if engine != "chrome":
        raise RenderError(
            "no PDF was written: it needs WeasyPrint (`pip install weasyprint`) or a Chrome or Chromium "
            "browser (REPORT_CHROME names one that is not on PATH). Any browser prints the HTML to PDF"
        )
    pdf_path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            binary,
            "--headless",
            "--no-sandbox",
            "--no-first-run",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-gpu",
            f"--user-data-dir={profile}",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path.resolve()}",
            html_path.resolve().as_uri(),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RenderError(f"{Path(binary).name} did not print the PDF: {exc}") from exc
    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        raise RenderError(f"{Path(binary).name} did not print the PDF: {proc.stderr.strip()[-400:]}")
    return Path(binary).name


def render(args: argparse.Namespace) -> int:
    source = Path(args.input)
    text = source.read_text(encoding="utf-8")
    if _PLACEHOLDER.search(text) and not args.draft:
        print(
            f"refused: {source.name} still has the commentary placeholder. Write the commentary, or pass "
            "--draft to render without one",
            file=sys.stderr,
        )
        return 2
    text = _PLACEHOLDER.sub("*Draft: the commentary is not written yet.*", text)
    html_path = Path(args.html)
    try:
        html_path.write_text(to_html(text, source.resolve().parent), encoding="utf-8")
        print(f"wrote {html_path}")
        if args.pdf:
            print(f"wrote {args.pdf} ({write_pdf(html_path, Path(args.pdf))})")
    except RenderError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def add_render(sub: Any) -> None:
    """The `render` subcommand, the same in every report script."""
    r = sub.add_parser("render", help="turn the finished report.md into one HTML file, and a PDF")
    r.add_argument("--in", dest="input", required=True, help="the report.md, its commentary written")
    r.add_argument("--html", required=True, help="where to write the page, its charts inside it")
    r.add_argument("--pdf", help="where to print it as a PDF (WeasyPrint, Chrome or Chromium)")
    r.add_argument("--draft", action="store_true", help="render before the commentary is written")
    r.set_defaults(func=render)
