"""Extract Eval100 into data/gold/eval100 (read-only) and print the real structure of every file."""
import gzip, json, os, stat, zipfile
from pathlib import Path

ZIP = Path("data/external/uk-statutecorpus_v1.0.zip")
GOLD = Path("data/gold/eval100")
WANT = ("evaluation_dataset/", "README.md", "STATS.txt", "LICENSES/")

with zipfile.ZipFile(ZIP) as z:
    for name in z.namelist():
        rel = name.split("/", 1)[1]                     # drop the top folder name
        if rel and not name.endswith("/") and rel.startswith(WANT):
            target = GOLD / Path(rel).name
            if not target.exists():
                target.write_bytes(z.read(name))
                os.chmod(target, stat.S_IREAD)           # read-only: the exam is never edited
            print("gold:", target)
    print("\n=== README.md ===\n" + z.read("uk-statutecorpus_v1.0/README.md").decode())
    print("=== STATS.txt ===\n" + z.read("uk-statutecorpus_v1.0/STATS.txt").decode())

for f in sorted(GOLD.glob("*.tsv")):
    print(f"=== {f.name}: first 2 lines ===")
    print("\n".join(f.read_text(encoding="utf-8").splitlines()[:2])[:800], "\n")

first = json.loads((GOLD / "uk-statutecorpus_eval100_2020-2024_v1.0.jsonl").open(encoding="utf-8").readline())
print("=== eval100.jsonl: first record (long values cut to 200 chars) ===")
print(json.dumps(first, indent=2, ensure_ascii=False, default=str)[:3000])

with zipfile.ZipFile(ZIP) as z, z.open("uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz") as raw:
    passage = json.loads(gzip.open(raw, "rt", encoding="utf-8").readline())
print("\n=== corpus: first passage ===")
print({k: (str(v)[:200]) for k, v in passage.items()})