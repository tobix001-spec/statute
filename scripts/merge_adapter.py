"""Day 9: merge the LoRA adapter into the bf16 base, one shard at a time (peak RAM ~4 GB, not 15 GB). Run in WSL2.

W_merged = W + (lora_alpha / r) * B @ A   for every adapted linear layer (plain LoRA: no rsLoRA, no DoRA).
Output goes to C:\\Users\\himal\\statute-artifacts (outside OneDrive) so Windows Ollama can import it.
"""
import json, shutil
from pathlib import Path

import torch
from safetensors import safe_open
from safetensors.torch import save_file

BASE = Path("/mnt/c/Users/himal/.cache/huggingface/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/"
            "a09a35458c702b33eeacc393d103063234e8bc28")
ADAPTER = Path.home() / "statute-artifacts/qlora_form_v1/adapter"
OUT = Path("/mnt/c/Users/himal/statute-artifacts/qlora_form_v1_merged")

cfg = json.loads((ADAPTER / "adapter_config.json").read_text())
assert not cfg["use_rslora"] and not cfg["use_dora"] and not cfg["fan_in_fan_out"], "formula below is plain LoRA only"
scale = cfg["lora_alpha"] / cfg["r"]                                   # 32 / 16 = 2.0
lora = safe_open(str(ADAPTER / "adapter_model.safetensors"), "pt")
lora_keys = set(lora.keys())

OUT.mkdir(parents=True, exist_ok=True)
index = json.loads((BASE / "model.safetensors.index.json").read_text())
merged = 0
for shard in sorted(set(index["weight_map"].values())):
    tensors = {}
    with safe_open(str(BASE / shard), "pt") as f:
        for name in f.keys():
            w = f.get_tensor(name)
            a_key = "base_model.model." + name.removesuffix(".weight") + ".lora_A.weight"
            if a_key in lora_keys:
                A = lora.get_tensor(a_key).float()                     # (r, in_features)
                B = lora.get_tensor(a_key.replace("lora_A", "lora_B")).float()   # (out_features, r)
                w = (w.float() + scale * (B @ A)).to(w.dtype)          # add the update in fp32, store back as bf16
                merged += 1
            tensors[name] = w
    save_file(tensors, str(OUT / shard), metadata={"format": "pt"})
    print(f"{shard}: {len(tensors)} tensors written")
    del tensors

assert merged * 2 == len(lora_keys), f"merged {merged} layers but adapter has {len(lora_keys) // 2}"
for extra in ("config.json", "generation_config.json", "model.safetensors.index.json",
              "tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt"):
    shutil.copy(BASE / extra, OUT / extra)
print(f"merged {merged} adapted layers (scale {scale}) -> {OUT}")
