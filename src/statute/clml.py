"""Parse legislation.gov.uk CLML XML into provisions with full citation metadata.

A *provision* here is one P1: a section of an Act, or a paragraph of a Schedule.
Each carries what a citation needs: Act title, year, chapter number, section,
point-in-time version date and URL.

Usage:  python -m statute.clml data/raw/ukpga/2015/15/2026-10-29.xml [...]
        (writes data/processed/provisions/<act>.jsonl and prints a summary)
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from lxml import etree

LEG = "http://www.legislation.gov.uk/namespaces/legislation"
NS = {
    "leg": LEG,
    "ukm": "http://www.legislation.gov.uk/namespaces/metadata",
    "dc": "http://purl.org/dc/elements/1.1/",
    "dct": "http://purl.org/dc/terms/",
}
REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "data" / "processed" / "provisions"

# Editorial apparatus, not law: dropped from provision text.
SKIP = {"Commentary", "CommentaryRef", "Commentaries", "MarginNote", "MarginNoteRef", "FootnoteRef"}
# Elements after which we start a new line.
BLOCK = {"P2", "P3", "P4", "P5", "P6", "Text", "ListItem", "Para", "Title", "tr", "BlockAmendment"}
HEADINGS = {"Part", "Chapter", "Pblock", "PsubBlock", "Schedule"}


def local(tag) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


@dataclass
class Provision:
    provision_id: str            # stable ID from the source, e.g. "ukpga/2015/15/section/9"
    act_title: str               # "Consumer Rights Act 2015"
    act_year: int
    act_chapter: int             # the "c." number
    citation: str                # "Consumer Rights Act 2015 c. 15, s. 9"
    kind: str                    # "section" | "schedule-paragraph" | other
    number: str                  # "9"
    title: str | None            # section heading, if any
    heading_path: list[str]      # ["Part 1 — ...", "Chapter 2 — Goods", ...]
    text: str
    url: str                     # current-version URL
    version_url: str             # URL pinned to the version date
    version_date: str            # dct:valid of the document
    restrict_start_date: str | None
    restrict_end_date: str | None
    extent: str | None           # e.g. "E+W+S+N.I."
    status: str                  # "in-force-text" | "repealed" | "prospective"
    act_has_unapplied_effects: bool
    notes: list[str] = field(default_factory=list)


def _ws(s: str | None) -> str:
    # The source XML contains literal line breaks inside running text; only
    # BLOCK elements may start a new line in our output.
    return re.sub(r"\s+", " ", s) if s else ""


def _render(el, out: list[str]) -> None:
    tag = local(el.tag)
    if tag in SKIP:
        return
    if tag == "Pnumber":
        num = _ws("".join(_text_of(el))).strip()
        parent = local(el.getparent().tag)
        if parent != "P1" and num:
            out.append(f"\n({num}) ")
        return
    out.append(_ws(el.text))
    for child in el:
        _render(child, out)
        out.append(_ws(child.tail))
    if tag in ("td", "th"):
        out.append(" | ")
    if tag in BLOCK:
        out.append("\n")


def _text_of(el) -> list[str]:
    parts: list[str] = []
    if local(el.tag) in SKIP:
        return parts
    if el.text:
        parts.append(el.text)
    for c in el:
        parts.extend(_text_of(c))
        if c.tail:
            parts.append(c.tail)
    return parts


def _clean(s: str) -> str:
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"“ ", "“", s)
    s = re.sub(r" ”", "”", s)
    return re.sub(r"\n{2,}", "\n", s).strip()


VERSION_SUFFIX = re.compile(r"/(\d{4}-\d{2}-\d{2}|enacted|made)$")


def stable_id(document_uri: str) -> str:
    """'http://www.legislation.gov.uk/ukpga/1996/18/section/67/2026-10-30' -> 'ukpga/1996/18/section/67'.
    IDs must not change when a new version of the text is published."""
    return VERSION_SUFFIX.sub("", document_uri.split("legislation.gov.uk/", 1)[1])


def _heading(el) -> str | None:
    num = el.find("leg:Number", NS)
    title = el.find("leg:Title", NS)
    n = _clean("".join(_text_of(num))) if num is not None else ""
    t = _clean("".join(_text_of(title))) if title is not None else ""
    if n and t:
        return f"{n.title()} — {t}"
    return n.title() or t or None


def _kind(pid: str) -> str:
    if "/schedule/" in pid and "/paragraph/" in pid:
        return "schedule-paragraph"
    if "/section/" in pid:
        return "section"
    return "other"


def parse_act(xml_path: Path) -> list[Provision]:
    root = etree.parse(str(xml_path)).getroot()
    md = root.find("ukm:Metadata", NS)
    act_title = _clean(md.findtext("dc:title", namespaces=NS) or "")
    version_date = md.findtext("dct:valid", namespaces=NS)
    if not version_date:
        raise ValueError(f"{xml_path}: no dct:valid version date")
    year = int(md.find(".//ukm:Year", NS).get("Value"))
    chapter = int(md.find(".//ukm:Number", NS).get("Value"))
    unapplied = md.find(".//ukm:UnappliedEffect", NS) is not None

    provisions: list[Provision] = []
    for p1 in root.iter(f"{{{LEG}}}P1"):
        if any(local(a.tag) == "BlockAmendment" for a in p1.iterancestors()):
            continue  # text quoted into another Act, not a provision of this one
        doc_uri = p1.get("DocumentURI")
        if not doc_uri:
            continue
        pid = stable_id(doc_uri)
        pnum = p1.find("leg:Pnumber", NS)
        number = _clean("".join(_text_of(pnum))) if pnum is not None else ""
        group = p1.getparent() if local(p1.getparent().tag) == "P1group" else None
        title_el = group.find("leg:Title", NS) if group is not None else None
        title = _clean("".join(_text_of(title_el))) if title_el is not None else None

        heads = [h for a in reversed(list(p1.iterancestors())) if local(a.tag) in HEADINGS and (h := _heading(a))]
        buf: list[str] = []
        for child in p1:
            _render(child, buf)
            if child.tail:
                buf.append(child.tail)
        text = _clean("".join(buf))

        # Restriction dates / extent can sit on the P1, its P1group, or higher.
        def attr(name):
            for e in [p1, *p1.iterancestors()]:
                if e.get(name):
                    return e.get(name)
            return None

        status = "in-force-text"
        if re.fullmatch(r"[.\s…]*", text):
            status = "repealed"
        elif (p1.get("Status") or (group.get("Status") if group is not None else None)) == "Prospective":
            status = "prospective"

        kind = _kind(pid)
        cite_tail = pid.split(f"{year}/{chapter}/", 1)[-1].replace("/", " ")
        if kind == "section":
            cite_tail = f"s. {number}"
        elif kind == "schedule-paragraph":
            sch = re.search(r"/schedule/([^/]+)", pid).group(1)
            cite_tail = f"Sch. {sch} para. {number}"
        url = f"https://www.legislation.gov.uk/{pid}"
        provisions.append(Provision(
            provision_id=pid, act_title=act_title, act_year=year, act_chapter=chapter,
            citation=f"{act_title} c. {chapter}, {cite_tail}", kind=kind, number=number,
            title=title, heading_path=heads, text=text, url=url,
            version_url=f"{url}/{version_date}", version_date=version_date,
            restrict_start_date=attr("RestrictStartDate"), restrict_end_date=attr("RestrictEndDate"),
            extent=attr("RestrictExtent"), status=status, act_has_unapplied_effects=unapplied,
        ))

    # The same provision can appear more than once (e.g. different versions per extent).
    counts = Counter(p.provision_id for p in provisions)
    seen: Counter = Counter()
    for p in provisions:
        if counts[p.provision_id] > 1:
            seen[p.provision_id] += 1
            p.notes.append(f"duplicate {seen[p.provision_id]}/{counts[p.provision_id]} (extent {p.extent})")
            p.provision_id = f"{p.provision_id}@{(p.extent or 'x').replace('+', '')}#{seen[p.provision_id]}"
    return provisions


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for arg in argv:
        provs = parse_act(Path(arg))
        a = provs[0]
        out = OUT / f"ukpga_{a.act_year}_{a.act_chapter}.jsonl"
        with out.open("w", encoding="utf-8") as f:
            for p in provs:
                f.write(json.dumps(asdict(p), ensure_ascii=False) + "\n")
        kinds = Counter(p.kind for p in provs)
        status = Counter(p.status for p in provs)
        dups = sum(1 for p in provs if p.notes)
        print(f"{a.act_title} c. {a.act_chapter} | version {a.version_date} | {len(provs)} provisions "
              f"{dict(kinds)} | {dict(status)} | duplicates {dups} | unapplied effects {a.act_has_unapplied_effects}")
        print(f"  -> {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
