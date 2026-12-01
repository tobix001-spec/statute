"""Parser tests against a real CLML fixture: Consumer Rights Act 2015 s. 9
(legislation.gov.uk, OGL v3.0, version 2026-10-29)."""
import re
from pathlib import Path

import pytest

from statute.clml import parse_act

FIXTURE = Path(__file__).parent / "fixtures" / "cra2015_s9.xml"


@pytest.fixture(scope="module")
def s9():
    provs = parse_act(FIXTURE)
    assert len(provs) == 1
    return provs[0]


def test_citation_fields(s9):
    assert s9.provision_id == "ukpga/2015/15/section/9"
    assert s9.act_title == "Consumer Rights Act 2015"
    assert (s9.act_year, s9.act_chapter, s9.number) == (2015, 15, "9")
    assert s9.citation == "Consumer Rights Act 2015 c. 15, s. 9"
    assert s9.title == "Goods to be of satisfactory quality"


def test_version_is_recorded(s9):
    assert s9.version_date == "2026-10-29"
    assert s9.url == "https://www.legislation.gov.uk/ukpga/2015/15/section/9"
    assert s9.version_url == s9.url + "/2026-10-29"


def test_text_has_subsections_in_order(s9):
    t = s9.text
    assert t.startswith("(1) Every contract to supply goods")
    # Match subsection numbers at line starts, not cross-references like "see subsection (5)".
    starts = re.findall(r"^\((\d+)\) ", t, flags=re.M)
    assert starts == [str(n) for n in range(1, len(starts) + 1)] and len(starts) >= 7


def test_editorial_commentary_excluded(s9):
    # Commentary footnotes ("Textual Amendments", "F1 Words ...") are not law.
    assert "Textual Amendments" not in s9.text
    assert "Commencement Information" not in s9.text


def test_stable_id_drops_version_suffix():
    from statute.clml import stable_id
    base = "http://www.legislation.gov.uk/ukpga/1996/18/section/67"
    assert stable_id(base) == "ukpga/1996/18/section/67"
    assert stable_id(base + "/2026-10-30") == "ukpga/1996/18/section/67"
    assert stable_id(base + "/enacted") == "ukpga/1996/18/section/67"


def test_no_line_breaks_inside_running_text(s9):
    # Every line must start with a subsection/paragraph marker or be continuation text after a block.
    assert "\n”" not in s9.text and "“\n" not in s9.text


def test_messy_amendment_markup_era1996_s43k():
    # s. 43K is entirely inserted text: Addition elements wrap words across literal line breaks.
    [p] = parse_act(Path(__file__).parent / "fixtures" / "era1996_s43K_2026-10-30.xml")
    assert p.provision_id == "ukpga/1996/18/section/43K"
    assert p.text.startswith("(1) For the purposes of this Part “worker” includes an individual")
    assert "“employer” includes—" in p.text


def test_heading_path(s9):
    assert s9.heading_path[:2] == [
        "Part 1 — Consumer contracts for goods, digital content and services",
        "Chapter 2 — Goods",
    ]
