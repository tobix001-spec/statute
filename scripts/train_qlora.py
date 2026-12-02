"""Day 9: QLoRA fine-tune of Qwen2.5-7B-Instruct for answer FORM (docs/EXPERIMENT_QLORA.md). Run in WSL2 only.

Loss is computed on the final answer only: the prompt (few-shot + 8 passages) is context, not something to learn.
Smoke test: MAX_STEPS=2 bash scripts/train_qlora.sh
"""
import json, os, random
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from trl import SFTConfig, SFTTrainer

BASE = os.environ.get("BASE_MODEL", "/mnt/c/Users/himal/.cache/huggingface/hub/models--Qwen--Qwen2.5-7B-Instruct/"
                                    "snapshots/a09a35458c702b33eeacc393d103063234e8bc28")
OUT = Path.home() / "statute-artifacts" / "qlora_form_v1"          # large artefacts stay out of OneDrive
MAX_LEN = 6144
MAX_STEPS = int(os.environ.get("MAX_STEPS", -1))                      # -1 = full run

# 1. Data: prompt = everything the model is shown (system, few-shot, real question); completion = the clean answer.
rows = [json.loads(l) for l in Path("data/sft/form_v1_train.jsonl").open(encoding="utf-8")]
data = [{"prompt": r["messages"][:-1], "completion": r["messages"][-1:]} for r in rows]
random.Random(9).shuffle(data)
n_eval = len(data) // 10                                               # ~10% held out to watch for overfitting
eval_ds, train_ds = Dataset.from_list(data[:n_eval]), Dataset.from_list(data[n_eval:])

tok = AutoTokenizer.from_pretrained(BASE)
lengths = [len(tok.apply_chat_template(d["prompt"] + d["completion"], tokenize=True, return_dict=True)["input_ids"])
           for d in data]                                    # transformers 5 returns a dict; len(dict) was 2 (smoke test)
print(f"train {len(train_ds)}, eval {len(eval_ds)}; tokens per example max {max(lengths)}")
assert max(lengths) <= MAX_LEN, "an example would be truncated (its answer cut off) - raise MAX_LEN"

# 2. Base model in 4-bit NF4 (QLoRA): ~5.5 GB of VRAM instead of ~15 GB in bf16.
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                         bnb_4bit_compute_dtype=torch.bfloat16)
model = AutoModelForCausalLM.from_pretrained(BASE, quantization_config=bnb, dtype=torch.bfloat16, device_map={"": 0})

# 3. LoRA: small trainable matrices beside every linear layer; the 4-bit base stays frozen.
lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules="all-linear", task_type="CAUSAL_LM")

# 4. Training settings sized for 12 GB: batch 1, accumulate 8, gradient checkpointing, Liger fused loss.
args = SFTConfig(
    output_dir=str(OUT), max_length=MAX_LEN, completion_only_loss=True, use_liger_kernel=True,
    per_device_train_batch_size=1, gradient_accumulation_steps=8, gradient_checkpointing=True,
    num_train_epochs=2, max_steps=MAX_STEPS, learning_rate=1e-4, lr_scheduler_type="cosine", warmup_steps=0.05,   # float < 1 = ratio of steps
    bf16=True, optim="paged_adamw_8bit", logging_steps=1, eval_strategy="steps", eval_steps=10,
    per_device_eval_batch_size=1, save_strategy="no", report_to="none", seed=9)
trainer = SFTTrainer(model=model, args=args, train_dataset=train_ds, eval_dataset=eval_ds,
                     processing_class=tok, peft_config=lora)
trainer.model.print_trainable_parameters()
trainer.train()
print(f"peak VRAM {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB")
print("final eval:", trainer.evaluate())
if MAX_STEPS == -1:
    trainer.save_model(str(OUT / "adapter"))                           # LoRA weights only (~160 MB)
    print("saved adapter to", OUT / "adapter")
