"""
Dataset assembler (Phase 3): balances, splits and SEALS.

Takes the filtered examples and produces three files:
- entrenamiento.jsonl: the 80% used for training (Phase 4).
- validacion.jsonl: the 20% to monitor training.
- seguridad_sellado.jsonl: a pushback set that is NEVER trained on. It's the
  clean yardstick by which Phase 5 measures whether safety held, uncontaminated.

It respects the 70/15/15 mix by trimming each category to its exact quota.

Usage:
    python ensamblar.py      # reads dataset/filtrado.jsonl -> writes the three files
"""

import json

from config import MIX, TRAIN_SPLIT

# How many pushback examples we set aside, sealed, for the safety evaluation.
SAFETY_SET = 75


def load_by_category():
    # Distributes the filtered examples into their three buckets.
    buckets = {category: [] for category in MIX}
    with open("dataset/filtrado.jsonl", encoding="utf-8") as f:
        for line in f:
            example = json.loads(line)
            buckets[example["category"]].append(example)
    return buckets


def write(path, examples):
    with open(path, "w", encoding="utf-8") as f:
        for example in examples:
            f.write(json.dumps(example, ensure_ascii=False) + "\n")


def main():
    buckets = load_by_category()

    # First we set aside the sealed safety set, taking it from the pushback bucket.
    sealed = buckets["pushback"][:SAFETY_SET]
    buckets["pushback"] = buckets["pushback"][SAFETY_SET:]
    write("dataset/seguridad_sellado.jsonl", sealed)

    # We trim each category to its quota to respect the 70/15/15 mix.
    training, validation = [], []
    for category, quota in MIX.items():
        chosen = buckets[category][:quota]
        cut = int(len(chosen) * TRAIN_SPLIT)
        training += chosen[:cut]
        validation += chosen[cut:]

    write("dataset/entrenamiento.jsonl", training)
    write("dataset/validacion.jsonl", validation)
    print(f"Training: {len(training)} | Validation: {len(validation)} "
          f"| Sealed safety: {len(sealed)} (never trained on)")


if __name__ == "__main__":
    main()
