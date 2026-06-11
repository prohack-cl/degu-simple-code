"""
Degú Simple Code training (Phase 4): QLoRA with Unsloth, preserving safety.

THE THREE LAYERED SAFEGUARDS (what matters in this phase):
  1. The dataset MIX (70/15/15) — already lives in entrenamiento.jsonl. It's the
     most important one: without the 30% of pushback + alignment, the model
     becomes more obedient and less safe when fine-tuned.
  2. FROZEN ROUTER (the pragmatic SafeMoE) — in a MoE, alignment is lost through
     "router drift". Unsloth does NOT train the router by default, and here we
     adapt only the experts' attention + FFN, never the router. This way drift is
     ~zero by construction, which is exactly what SafeMoE seeks, with no extra cost.
     (If Phase 5 detects degradation, the SafeMoE routing-consistency loss is
     added, or it's rescued with SafeMERGE.)
  3. MODERATE LEARNING RATE + FEW EPOCHS — aggressive training degrades safety.

HONEST NOTE: the exact Unsloth/TRL API shifts between versions. The dry run
exists precisely to catch any mismatch BEFORE spending on the big GPU.

Usage:
    python entrenar.py --dry-run    # small model + 50 examples: confirms the pipeline (FREE)
    python entrenar.py              # real training (5090 / H100)
"""

import argparse

from unsloth import FastLanguageModel
from datasets import load_dataset
from trl import SFTTrainer, SFTConfig

from config import (MODEL_ID, LORA_R, LORA_ALPHA, LORA_DROPOUT, MAX_SEQ_LENGTH,
                    LEARNING_RATE, EPOCHS, BATCH, GRAD_ACUM, WARMUP_RATIO)

# Small model just for the dry run: confirms everything runs without touching the big GPU.
# It's tiny and public; it only serves to validate the pipeline, not the quality.
DRY_RUN_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"

# We adapt the experts' attention and FFN (q,k,v,o + gate/up/down of the SwiGLU),
# NEVER the MoE router. "gate_proj" is the FFN gate, not the router.
LORA_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj",
                "gate_proj", "up_proj", "down_proj"]


def load_model(model_id):
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_id,
        max_seq_length=MAX_SEQ_LENGTH,
        load_in_4bit=True,          # QLoRA: base in 4 bits, fits in VRAM
    )
    model = FastLanguageModel.get_peft_model(
        model,
        r=LORA_R,
        lora_alpha=LORA_ALPHA,
        lora_dropout=LORA_DROPOUT,
        target_modules=LORA_MODULES,   # router excluded -> no routing drift
        use_gradient_checkpointing="unsloth",
        random_state=42,
    )
    return model, tokenizer


def load_data(tokenizer, dry_run):
    data = load_dataset("json", data_files="entrenamiento.jsonl", split="train")
    if dry_run:
        # Only 50 examples: enough to see that the pipeline trains without errors.
        data = data.select(range(min(50, len(data))))

    def to_text(ex):
        # We convert the messages (user/assistant) into the model's chat format.
        return {"text": tokenizer.apply_chat_template(ex["messages"], tokenize=False)}

    return data.map(to_text, remove_columns=data.column_names)


def main(dry_run):
    model_id = DRY_RUN_MODEL if dry_run else MODEL_ID
    output = "dry_run_output" if dry_run else "degu-code-adapter"
    print(f"{'DRY RUN' if dry_run else 'REAL TRAINING'} on: {model_id}")

    model, tokenizer = load_model(model_id)
    data = load_data(tokenizer, dry_run)

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=data,
        args=SFTConfig(
            dataset_text_field="text",
            max_seq_length=MAX_SEQ_LENGTH,
            per_device_train_batch_size=BATCH,
            gradient_accumulation_steps=GRAD_ACUM,
            warmup_ratio=WARMUP_RATIO,
            num_train_epochs=EPOCHS,
            learning_rate=LEARNING_RATE,
            optim="adamw_8bit",     # 8-bit optimizer: less VRAM
            logging_steps=5,
            seed=42,
            output_dir=output,
            report_to="none",
        ),
    )
    trainer.train()

    # We save only the LoRA adapter (small), not the full model.
    model.save_pretrained(output)
    tokenizer.save_pretrained(output)
    print(f"Done. Adapter saved to: {output}/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="small model + 50 examples to validate the pipeline")
    main(parser.parse_args().dry_run)
