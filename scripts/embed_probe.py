"""Day 6 probe: load the embedding model, embed 2,000 real passages on the GPU, report speed + VRAM."""
import gzip, json, time, zipfile
from pathlib import Path

import torch
from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-small-en-v1.5"
ZIP = Path("data/external/uk-statutecorpus_v1.0.zip")
CORPUS = "uk-statutecorpus_v1.0/corpus/uk-statutecorpus_passages_2020-2024_v1.0.jsonl.gz"
N = 2000

texts = []
with zipfile.ZipFile(ZIP) as z, z.open(CORPUS) as raw:
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        texts.append(json.loads(line)["content"])
        if len(texts) == N:
            break

model = SentenceTransformer(MODEL, device="cuda")
print("max tokens per passage:", model.max_seq_length, "| vector size:", model.get_sentence_embedding_dimension())

torch.cuda.reset_peak_memory_stats()
t0 = time.time()
vecs = model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=True)
secs = time.time() - t0
print(f"{N} passages in {secs:.1f}s -> {N / secs:.0f}/s; full corpus estimate: {124796 / (N / secs) / 60:.1f} min")
print(f"peak VRAM: {torch.cuda.max_memory_allocated() / 1e9:.2f} GB | shape: {vecs.shape}")

q = model.encode(["Represent this sentence for searching relevant passages: "
                  "what happens if someone contravenes a direction?"], normalize_embeddings=True)
best = (vecs @ q[0]).argsort()[::-1][:3]
for i in best:
    print(f"{float(vecs[i] @ q[0]):.3f}  {texts[i][:110]!r}")