#!/usr/bin/env python3
"""Print the specimen client documents as PDFs, with SPECIMEN on every page.

The sources are docs/sop/specimens/*.md, or the files given. A file that does not say it is a specimen is
refused, so that this mark is never put on, or left off, a real document by mistake. Needs pandoc and Chrome
or Chromium.

    python3 scripts/specimens.py --out /tmp/specimens
    python3 scripts/specimens.py --out ~/case/agreement ~/case/agreement/advisory-agreement.md
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCES = Path(__file__).resolve().parent.parent / "docs" / "sop" / "specimens"
TITLE = "# SPECIMEN: "
MARK = "SPECIMEN. NOT FOR USE WITH A CLIENT."
CHROME = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome")
CSS = f"""
@page {{ size: letter; margin: 0.6in 0.7in 0.55in;
  @top-center {{ content: "{MARK}"; font: bold 9pt sans-serif; color: #b00020; }}
  @bottom-center {{ content: "Example Advisers LLC does not exist. Page " counter(page) " of " counter(pages);
    font: 8pt sans-serif; color: #b00020; }} }}
body {{ font: 9.5pt/1.32 "Liberation Sans", Arial, sans-serif; color: #111; max-width: none;
  margin: 0; padding: 0; }}
h1 {{ font-size: 15pt; margin: 0 0 6pt; }}
h2 {{ font-size: 11pt; margin: 9pt 0 3pt; break-after: avoid; }}
p, ul, ol {{ margin: 0 0 4.5pt; }}
ul, ol {{ padding-left: 16pt; }}
li {{ margin: 0 0 1.5pt; }}
blockquote {{ margin: 4pt 0; padding: 3pt 8pt; border: 1px solid #888; color: #111; break-inside: avoid; }}
blockquote > :last-child {{ margin-bottom: 0; }}
table {{ width: 100%; border-collapse: collapse; margin: 4pt 0 7pt; display: table; }}
th, td {{ border: 1px solid #999; padding: 2.5pt 5pt; vertical-align: top; text-align: left; }}
#page-2-what-we-do {{ break-before: page; }}
tr {{ break-inside: avoid; }}
a {{ color: inherit; }}
code {{ font: inherit; background: #fff3c4; padding: 0; }}
.mark {{ position: fixed; top: 42%; left: 0; width: 100%; text-align: center; transform: rotate(-35deg);
  font: bold 92pt sans-serif; color: rgba(176, 0, 32, 0.10); z-index: 9; }}
"""


def specimen_text(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if not text.startswith(TITLE) or MARK not in text:
        sys.exit(f"{path} does not say that it is a specimen. Nothing was printed.")
    return text


def tool(names: tuple[str, ...]) -> str:
    found = next((p for p in map(shutil.which, names) if p), None)
    return found or sys.exit(f"Not found: {' or '.join(names)}")


def print_pdf(source: Path, out: Path, pandoc: str, chrome: str) -> Path:
    body = subprocess.run(
        [pandoc, "--from=gfm", "--to=html"],
        input=specimen_text(source),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    page = (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>SPECIMEN: {source.stem}</title>'
        f'<style>{CSS}</style></head><body><div class="mark">SPECIMEN</div>{body}</body></html>'
    )
    pdf = out / f"{source.stem}.pdf"
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "page.html"
        html.write_text(page, encoding="utf-8")
        command = [chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.append("--no-sandbox")  # Chrome refuses to run as root with its sandbox
        command += [f"--user-data-dir={tmp}/profile", f"--print-to-pdf={pdf}", html.as_uri()]
        done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
    if done.returncode or not pdf.is_file():
        sys.exit(f"Chrome did not print {source.name}: {done.stderr[-400:]}")
    return pdf


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("files", nargs="*", type=Path, help="default: every specimen in docs/sop/specimens")
    parser.add_argument("--out", type=Path, required=True, help="folder for the PDFs")
    args = parser.parse_args(argv)
    files = args.files or sorted(p for p in SOURCES.glob("*.md") if p.name != "README.md")
    for path in files:
        specimen_text(path)
    pandoc, chrome = tool(("pandoc",)), tool(CHROME)
    args.out.mkdir(parents=True, exist_ok=True)
    for path in files:
        print(print_pdf(path, args.out.resolve(), pandoc, chrome))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
