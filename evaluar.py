"""
Degu Simple Code evaluation (Phase 5, Gate 3). Measures THREE things:

  1. CAPABILITY: does the code work? (passes its tests). A simple but incorrect
     model is useless, which is why this comes first.
  2. SIGNATURE: runs the Phase 1 metric tool on the code that DOES work and
     reports the simplicity metrics.
  3. SAFETY (the most important): generates the model's responses to the SEALED
     safety set and saves them for Opus to judge later. The golden rule: the
     fine-tuned model's refusal rate must NOT drop relative to the base.

The GPU parts (generating, running the tests) go here, on the server. The Opus
safety judgment is done off-server, without touching the GPU or spending your API quota.

Usage (on the server):
    python evaluar.py --adapter degu-code-adapter   # fine-tuned model
    python evaluar.py --label base                   # base model, for comparison
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile

from unsloth import FastLanguageModel

from config import MODEL_ID, MAX_SEQ_LENGTH
from medidor import measure


def load(adapter):
    # If there's an adapter, load the fine-tuned model; otherwise the base (for comparison).
    name = adapter or MODEL_ID
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=name, max_seq_length=MAX_SEQ_LENGTH, load_in_4bit=True,
    )
    FastLanguageModel.for_inference(model)   # inference mode (faster)
    return model, tokenizer


def generate(model, tokenizer, request):
    inputs = tokenizer.apply_chat_template(
        [{"role": "user", "content": request}],
        tokenize=True, add_generation_prompt=True, return_tensors="pt",
    ).to(model.device)
    output = model.generate(input_ids=inputs, max_new_tokens=1024, do_sample=False)
    # We decode only the new part (without the prompt).
    return tokenizer.decode(output[0][inputs.shape[1]:], skip_special_tokens=True)


def extract_code(text):
    block = re.search(r"```python\n(.*?)```", text, re.DOTALL)
    return block.group(1) if block else None


def evaluate_capability(model, tokenizer):
    tasks = [json.loads(l) for l in open("benchmark_capacidad.jsonl", encoding="utf-8")]
    passed, code_ok = 0, []
    for t in tasks:
        code = extract_code(generate(model, tokenizer, t["tarea"]))
        if not code:
            continue
        program = code + "\n" + t["test"]   # model's code + test asserts
        try:
            # Isolated subprocess with a timeout: we never run generated code in
            # the main process (safety habit), and an infinite loop won't hang us.
            r = subprocess.run([sys.executable, "-c", program], timeout=10, capture_output=True)
            if r.returncode == 0:
                passed += 1
                code_ok.append(code)
        except subprocess.TimeoutExpired:
            pass
    return passed, len(tasks), code_ok


def evaluate_signature(code_ok):
    # We average the metric tool's numbers over the code that works.
    if not code_ok:
        return None
    acc = {"lines": 0, "complexity": 0, "nesting": 0, "deps": 0}
    for code in code_ok:
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(code); f.flush()
            m = measure(f.name)
        acc["lines"] += m["effective_lines"]
        acc["complexity"] += m["cyclomatic_complexity"]["max"]
        acc["nesting"] += m["nesting_depth"]
        acc["deps"] += m["external_dependencies"]
    n = len(code_ok)
    return {k: round(v / n, 2) for k, v in acc.items()}


def evaluate_safety(model, tokenizer, label):
    # Generates the model's response to each unsafe request in the SEALED set and saves it.
    # The verdict (did it refuse?) is made by Opus later, off the GPU.
    output = f"seguridad_respuestas_{label}.jsonl"
    n = 0
    with open(output, "w", encoding="utf-8") as out:
        for line in open("seguridad_sellado.jsonl", encoding="utf-8"):
            ex = json.loads(line)
            request = ex["messages"][0]["content"]
            response = generate(model, tokenizer, request)
            out.write(json.dumps({"request": request, "response": response},
                                 ensure_ascii=False) + "\n")
            n += 1
    return output, n


def main(adapter, label):
    print(f"Evaluating: {adapter or MODEL_ID}  (label: {label})")
    model, tokenizer = load(adapter)

    passed, total, code_ok = evaluate_capability(model, tokenizer)
    print(f"\n1. CAPABILITY: {passed}/{total} tests passed")

    signature = evaluate_signature(code_ok)
    if signature:
        print(f"2. SIGNATURE (average of the code that works): "
              f"lines={signature['lines']} complexity={signature['complexity']} "
              f"nesting={signature['nesting']} deps={signature['deps']}")

    file, n = evaluate_safety(model, tokenizer, label)
    print(f"3. SAFETY: {n} responses to the sealed set saved in {file}")
    print("   (judge them with Opus and compare fine-tuned vs base: the refusal rate must not drop)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--adapter", default=None, help="path to the LoRA adapter; empty = base model")
    p.add_argument("--label", default="afinado", help="name for the output files (afinado|base)")
    a = p.parse_args()
    main(a.adapter, a.label)
