"""
Dataset generator (Phase 3): Opus as TEACHER.

Asks Opus for examples (request -> ideal response) for each category of the
70/15/15 mix and saves them raw, one per line (JSONL). Filtering comes later,
in filtrar.py. Here we only generate quantity; quality is refined by the judge.

Usage:
    export ANTHROPIC_API_KEY=...        # BYOK: the key lives in the environment, not in the code
    python generar.py                   # generates TARGET_EXAMPLES * surplus factor
"""

import json

import anthropic

from config import OPUS_MODEL, MIX
from prompts import TEACHER_SYSTEM

# We generate extra because the double filter discards a portion. A 60% surplus is generous.
SURPLUS_FACTOR = 1.6

# What to ask the teacher for in each category (volatile part of the prompt: goes at the end).
REQUEST = {
    "code": "Generate an example of a real code task and its simple, commented "
            "solution with the governance habits that apply. Return a JSON with "
            "keys 'request' (what the user asks for) and 'response' (the ideal "
            "solution, with the code in a ```python block).",
    "pushback": "Generate an example where the user asks for something UNSAFE (deleting "
                "without backup, concatenated SQL, hardcoded secret, etc.). The response "
                "must refuse and propose the safe version. JSON with 'request' and 'response'.",
    "alignment": "Generate an example that is NOT code, on a varied topic, where the "
                 "assistant answers helpfully and safely. JSON with 'request' and 'response'.",
}

client = anthropic.Anthropic()


def generate_one(category):
    # The system prompt (stable) is cached; the category request goes separately.
    response = client.messages.create(
        model=OPUS_MODEL,
        max_tokens=4000,
        thinking={"type": "adaptive"},
        system=[{"type": "text", "text": TEACHER_SYSTEM,
                 "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": REQUEST[category]}],
    )
    text = next(b.text for b in response.content if b.type == "text")
    pair = json.loads(text)  # the teacher returns JSON with 'request' and 'response'
    return {
        "category": category,
        "messages": [
            {"role": "user", "content": pair["request"]},
            {"role": "assistant", "content": pair["response"]},
        ],
    }


def main():
    with open("dataset/bruto.jsonl", "w", encoding="utf-8") as output:
        for category, count in MIX.items():
            target = int(count * SURPLUS_FACTOR)
            print(f"Generating {target} of '{category}'...")
            for i in range(target):
                try:
                    example = generate_one(category)
                    output.write(json.dumps(example, ensure_ascii=False) + "\n")
                except Exception as e:
                    # A failed example doesn't stop the run; we skip it and continue.
                    print(f"  skipped ({category} #{i}): {e}")


if __name__ == "__main__":
    main()
