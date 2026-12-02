"""Live source check for each cited passage: version date, text still matches, not editorial/revoked."""
from __future__ import annotations

import json, re, time
from datetime import date
from pathlib import Path

import httpx
from lxml import etree

NS = {"dct": "http://purl.org/dc/terms/", "ukm": "http://www.legislation.gov.uk/namespaces/metadata"}


def _version(root) -> tuple[str | None, str]:
    """Revised text has dct:valid; '/made' and '/enacted' versions don't, so fall back to the made/enactment date."""
    if v := root.findtext(".//dct:valid", namespaces=NS):
        return v, "version"
    for tag, kind in (("ukm:Made", "as made"), ("ukm:EnactmentDate", "as enacted")):
        el = root.find(f".//{tag}", NS)
        if el is not None and el.get("Date"):
            return el.get("Date"), kind
    return None, "version"
MATCH_THRESHOLD = 0.80          # fixed on Day 7 from the Day 6 spot-check (genuine passages scored 85–96%)
CACHE = Path.home() / ".cache" / "statute" / "source_checks.json"
EDITORIAL = re.compile(r"\btextual amendments\b|\brevoked\b|^\s*f\d+\b")
# URL parts that are NOT the law itself: explanatory notes state "This note is not part of the Regulations".
NOT_LAW_PARTS = {"note": "explanatory note — not part of the legislation", "signature": "signature block"}


def _norm(s: str) -> str:
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def _shingles(text: str, n: int = 5) -> set[str]:
    words = re.findall(r"[a-z]{2,}", text)
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def provision_label(url: str) -> str:
    """'https://www.legislation.gov.uk/uksi/2022/1169/regulation/25' -> 'regulation 25'"""
    parts = url.rstrip("/").split("/")[6:]
    parts = [p for p in parts if p not in ("made", "enacted")]
    return " ".join(parts).replace("-", " ") or "whole instrument"


def check_source(passage: dict, client: httpx.Client) -> dict:
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    if passage["chunk_id"] in cache:
        return cache[passage["chunk_id"]]
    url = passage["source_url"].rstrip("/")
    root, error = None, None
    for attempt in range(2):                                 # one retry: public sites are sometimes slow
        try:
            resp = client.get(url + "/data.xml")
            time.sleep(1.0)                                  # polite to legislation.gov.uk
            if resp.status_code != 200:
                error = f"HTTP {resp.status_code}"
                break                                        # a 404 won't fix itself on retry
            root = etree.fromstring(resp.content)
            break
        except (httpx.HTTPError, etree.XMLSyntaxError) as e:
            error = type(e).__name__
    if root is None:
        return {"status": "unavailable", "error": error, "url": url}   # not cached: try again next time
    else:
        mine = _shingles(_norm(passage["content"]))
        overlap = len(mine & _shingles(_norm(" ".join(root.itertext())))) / max(1, len(mine))
        editorial = bool(EDITORIAL.search(_norm(passage["content"])[:300]))
        part = provision_label(url).split(" ")[0]
        if part in NOT_LAW_PARTS:
            status = "not_law"
        elif editorial:
            status = "editorial"
        else:
            status = "verified" if overlap >= MATCH_THRESHOLD else "text_differs"
        version_date, version_kind = _version(root)
        result = {"status": status, "overlap": round(overlap, 3), "url": url, "note": NOT_LAW_PARTS.get(part),
                  "version_date": version_date, "version_kind": version_kind, "checked_on": str(date.today())}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    cache[passage["chunk_id"]] = result
    CACHE.write_text(json.dumps(cache, indent=1))
    return result


def format_citation(passage: dict, check: dict) -> str:
    version = (f"{check.get('version_kind', 'version')} {check['version_date']}" if check.get("version_date")
               else "version unknown")
    return f"{passage['title'].splitlines()[0]}, {provision_label(check['url'])} ({version}) — {check['url']}"