"""
Exports Degu Simple Code to GGUF to run it on a Mac with Ollama.

Loads the base model + your LoRA adapter, MERGES them and saves them as
quantized GGUF. It runs on a RunPod pod with a GPU: merging a 30B needs a lot
of memory, it doesn't fit on a 24 GB Mac.

Q3_K_M (~14 GB) fits comfortably on a 24 GB Mac; q4_k_m (~18 GB) is at the limit.

Usage (on the pod, in /workspace, with the degu-code-adapter folder alongside):
    HF_HOME=/root/hf_cache python exportar_gguf.py
Produces a .gguf file inside degu-simple-code-gguf/. Download it to your Mac.
"""

from unsloth import FastLanguageModel
from config import MAX_SEQ_LENGTH

# We load from the adapter (its config points to the base model, downloaded automatically).
# load_in_4bit=True: 4-bit (~18GB) fits a 32GB GPU; standard Unsloth path to
# export GGUF after QLoRA. (Full bf16 ~60GB would not fit the RTX 5090 and OOMs.)
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="degu-code-adapter",
    max_seq_length=MAX_SEQ_LENGTH,
    load_in_4bit=True,
)

# Merges the adapter into the base and exports to quantized GGUF.
model.save_pretrained_gguf(
    "degu-simple-code-gguf",
    tokenizer,
    quantization_method="q5_k_m",   # near full quality; fits on the 5090 (32GB)
)
print("Done. The .gguf is in degu-simple-code-gguf/  -> download it to your Mac.")
