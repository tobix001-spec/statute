"""Download UK-StatuteCorpus v1.0 (incl. Eval100), verify its checksum, list its contents."""
import hashlib
import zipfile
from pathlib import Path

import httpx

URL = "https://researchdata.durham.ac.uk/downloads/r14x51hj064"
EXPECTED_MD5 = "29907ffa565a5e421c851ab2bc661423"   # published on the Durham record
OUT = Path("data/external/uk-statutecorpus_v1.0.zip")

OUT.parent.mkdir(parents=True, exist_ok=True)
if not OUT.exists():
    print("Downloading ~70 MB ...")
    with httpx.stream("GET", URL, follow_redirects=True, timeout=600,
                      headers={"User-Agent": "statute-research-client/0.1"}) as r:
        r.raise_for_status()
        with OUT.open("wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)

md5 = hashlib.md5(OUT.read_bytes()).hexdigest()
print("Size:", f"{OUT.stat().st_size:,}", "bytes")
print("MD5 :", md5, "OK" if md5 == EXPECTED_MD5 else "MISMATCH — do not use this file!")

with zipfile.ZipFile(OUT) as z:
    for info in z.infolist():
        print(f"{info.file_size:>14,}  {info.filename}")