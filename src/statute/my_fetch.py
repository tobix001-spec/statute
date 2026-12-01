import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
import time
import httpx
from lxml import etree

BASE = "https://www.legislation.gov.uk"
NS = {"dct": "http://purl.org/dc/terms/"}
OUT_ROOT = Path("data/practice")


def fetch(path: str, client: httpx.Client) -> Path:
    """Download one Act or provision as XML, save it plus a receipt, return the XML file path."""
    url = f"{BASE}/{path}/data.xml"
    resp = client.get(url)
    resp.raise_for_status()

    root = etree.fromstring(resp.content)
    version_date = root.findtext(".//dct:valid", namespaces=NS)
    if not version_date:
        raise ValueError(f"{url}: no version date — refusing to save an undated copy")

    out_dir = OUT_ROOT / path
    out_dir.mkdir(parents=True, exist_ok=True)
    xml_file = out_dir / f"{version_date}.xml"
    xml_file.write_bytes(resp.content)

    receipt = {
        "source_url": url,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version_date": version_date,
        "sha256": hashlib.sha256(resp.content).hexdigest(),
        "bytes": len(resp.content),
        "licence": "Open Government Licence v3.0",
    }
    xml_file.with_suffix(".json").write_text(json.dumps(receipt, indent=2))
    return xml_file


def main(argv: list[str]) -> int:
    if not argv:
        print("Usage: python -m statute.my_fetch <path> [<path> ...]")
        print("Example: python -m statute.my_fetch ukpga/2015/15/section/9")
        return 2

    headers = {"User-Agent": "statute-research-client/0.1"}
    with httpx.Client(headers=headers, timeout=120, follow_redirects=True) as client:
        for i, p in enumerate(argv):
            if i > 0:
                time.sleep(2)  # be polite to a free public service
            saved = fetch(p.strip("/"), client)
            print(f"{p:<28} -> {saved}  ({saved.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))