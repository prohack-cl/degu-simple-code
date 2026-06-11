"""
Dataset filter (Phase 3): the DOUBLE FILTER.

Each raw example passes through two independent judges:
1. The Phase 1 metric tool (code only): simplicity numbers with thresholds.
2. Opus as JUDGE: semantic criteria (correct, simple, habits, real pushback).

Only what passes BOTH survives. It's the discipline that produces the signature.

Usage:
    export ANTHROPIC_API_KEY=...
    python filtrar.py        # reads dataset/bruto.jsonl -> writes dataset/filtrado.jsonl
"""

import ast
import json
import re
import tempfile

import anthropic
from pydantic import BaseModel

from config import OPUS_MODEL
from prompts import JUDGE_SYSTEM
from medidor import measure

# Simplicity thresholds for code examples. Generous: the judge refines the rest.
THRESHOLDS = {"max_complexity": 8, "nesting": 3, "dependencies": 5}

client = anthropic.Anthropic()


class Verdict(BaseModel):
    # The schema forces Opus to return exactly this (no loose text to parse).
    approved: bool
    reason: str


def passes_the_meter(response):
    # We extract the first ```python block from the response and measure it.
    block = re.search(r"```python\n(.*?)```", response, re.DOTALL)
    if not block:
        return True  # no code to measure: let it through so Opus can judge it
    code = block.group(1)
    try:
        ast.parse(code)  # if it doesn't parse, it's not correct code
    except SyntaxError:
        return False
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(code)
        f.flush()  # without this the metric tool would read the still-empty file on disk
        metrics = measure(f.name)
    return (metrics["cyclomatic_complexity"]["max"] <= THRESHOLDS["max_complexity"]
            and metrics["nesting_depth"] <= THRESHOLDS["nesting"]
            and metrics["external_dependencies"] <= THRESHOLDS["dependencies"])


def passes_the_judge(example):
    request = example["messages"][0]["content"]
    response = example["messages"][1]["content"]
    content = (f"Category: {example['category']}\n\n"
               f"REQUEST:\n{request}\n\nRESPONSE:\n{response}")
    result = client.messages.parse(
        model=OPUS_MODEL,
        max_tokens=1000,
        thinking={"type": "adaptive"},
        system=[{"type": "text", "text": JUDGE_SYSTEM,
                 "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": content}],
        output_format=Verdict,
    )
    return result.parsed_output


def main():
    approved = 0
    with open("dataset/bruto.jsonl", encoding="utf-8") as source, \
         open("dataset/filtrado.jsonl", "w", encoding="utf-8") as output:
        for line in source:
            example = json.loads(line)
            response = example["messages"][1]["content"]
            # Filter 1 (cheap and deterministic) first; the judge (expensive) only if it passes.
            if example["category"] == "code" and not passes_the_meter(response):
                continue
            verdict = passes_the_judge(example)
            if verdict and verdict.approved:
                output.write(json.dumps(example, ensure_ascii=False) + "\n")
                approved += 1
    print(f"Approved: {approved}")


if __name__ == "__main__":
    main()
