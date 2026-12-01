"""Fetch CLML XML for whole Acts from legislation.gov.uk and cache it in data/raw/.

Source: legislation.gov.uk, Open Government Licence v3.0.
Every download is stored with a sidecar .json recording where it came from,
when, its sha256, and the point-in-time version date (dct:valid) it represents.

Usage:  python -m statute.fetch ukpga/2015/15 ukpga/2010/15
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from lxml import etree

BASE = "https://www.legislation.gov.uk"
USER_AGENT = "statute-research-client/0.1"
NS = {"dct": "http://purl.org/dc/terms/"}
REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw"


def fetch_act(act_path: str, client: httpx.Client, version: str | None = None) -> Path:
    """Download one Act's CLML. `version` is an optional YYYY-MM-DD point in time."""
    url = f"{BASE}/{act_path}/{version}/data.xml" if version else f"{BASE}/{act_path}/data.xml"
    resp = client.get(url)
    resp.raise_for_status()

    root = etree.fromstring(resp.content)
    valid = root.findtext(".//dct:valid", namespaces=NS)
    if not valid:
        raise ValueError(f"{url}: no dct:valid (version date) in metadata — refusing to store an unversioned copy")

    out_dir = RAW / act_path
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{valid}.xml"
    out.write_bytes(resp.content)
    meta = {
        "act_path": act_path,
        "source_url": url,
        "final_url": str(resp.url),
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version_date": valid,
        "sha256": hashlib.sha256(resp.content).hexdigest(),
        "bytes": len(resp.content),
        "licence": "Open Government Licence v3.0",
    }
    out.with_suffix(".json").write_text(json.dumps(meta, indent=2))
    return out


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(headers=headers, timeout=300, follow_redirects=True) as client:
        for i, act_path in enumerate(argv):
            if i:
                time.sleep(2)  # be polite to a public service
            out = fetch_act(act_path.strip("/"), client)
            meta = json.loads(out.with_suffix(".json").read_text())
            print(f"{act_path}: version {meta['version_date']}, {meta['bytes']:,} bytes -> {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
