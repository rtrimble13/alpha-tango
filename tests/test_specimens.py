"""The specimen client documents say what they are, and agree with the list the onboarding skill reads."""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("specimens", REPO / "scripts" / "specimens.py")
specimens = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(specimens)

FILES = {
    "relationship_summary": "relationship-summary.md",
    "brochure": "brochure.md",
    "supplement": "brochure-supplement.md",
    "privacy_notice": "privacy-notice.md",
}


def test_every_document_is_marked():
    found = {p.name for p in specimens.SOURCES.glob("*.md")} - {"README.md"}
    assert found == {*FILES.values(), "advisory-agreement.md"}
    for name in found:
        specimens.specimen_text(specimens.SOURCES / name)


def test_a_document_without_the_mark_is_refused(tmp_path):
    real = tmp_path / "agreement.md"
    real.write_text("# Investment advisory agreement\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="does not say that it is a specimen"):
        specimens.main(["--out", str(tmp_path / "out"), str(real)])
    assert not (tmp_path / "out").exists()


@pytest.mark.skipif(sys.version_info < (3, 11), reason="needs tomllib")
def test_the_list_of_versions_matches_the_documents():
    import tomllib

    listed = tomllib.loads((specimens.SOURCES / "firm-documents.toml").read_text(encoding="utf-8"))
    assert {d["document"] for d in listed["document"]} == set(FILES)
    for item in listed["document"]:
        day: dt.date = item["version"]
        text = (specimens.SOURCES / FILES[item["document"]]).read_text(encoding="utf-8")
        assert f"{day:%B} {day.day}, {day.year}" in text
