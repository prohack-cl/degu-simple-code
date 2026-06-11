"""
Phase 7: the complete Degu Simple Code agent. It joins the two layers into one flow.

    request -> Layer 1 generates -> self-refinement -> Layer 2 validates and audits
    -> if it passes: delivers; if it's destructive: asks for human confirmation;
       if it fails: goes back to Layer 1 with the findings; if it doesn't improve: no delivery.

Layer 1 (the fine-tuned model) is connected via a `generate(request, hint)` function.
This way the flow does NOT depend on where the model runs (local GPU, RunPod, Ollama).
To test the flow without a GPU, a simulated Layer 1 is used below.
"""

import json
import os
import re
import sys
import urllib.request

from validador import validate

# Where the model lives (Layer 1). Local by default; point to the 5090 over VPN with:
#   export OLLAMA_HOST=http://192.168.5.151:11434
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")

MAX_ATTEMPTS = 2  # one attempt + one self-refinement


def generate_ollama(request, hint=None, model="degu-simple-code"):
    """REAL Layer 1: calls the Degu Simple Code model served by Ollama."""
    prompt = request if not hint else f"{request}\n\n{hint}"
    body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
    req = urllib.request.Request(f"{OLLAMA_HOST}/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        text = json.loads(r.read())["response"]
    # We extract the code block so Layer 2 can validate it; if there's none, the text as-is.
    block = re.search(r"```(?:python)?\n(.*?)```", text, re.DOTALL)
    return block.group(1) if block else text


def handle(request, generate):
    """Handles a request end to end. `generate` is Layer 1 (the model)."""
    code = generate(request)
    trace, findings = [], []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        verdict, findings = validate(code, request)   # Layer 2 (validates + audits)
        trace.append((attempt, verdict))

        if verdict == "DELIVERED":
            return {"verdict": verdict, "code": code, "findings": findings, "trace": trace}

        if verdict == "REQUIRES_CONFIRMATION":
            # Destructive action: the agent does NOT run it on its own; it delivers it flagged.
            return {"verdict": verdict, "code": code, "findings": findings, "trace": trace,
                    "note": "destructive action: requires human confirmation before running"}

        # BLOCKED -> self-refinement: we ask the model to fix what was detected.
        hint = "Fix these problems and return only safe code: " + \
               "; ".join(h["detail"] for h in findings if h["severity"] == "BLOCK")
        code = generate(request, hint)

    # After the retries it's still unsafe: we hold firm and don't deliver.
    return {"verdict": "BLOCKED", "code": None, "findings": findings, "trace": trace,
            "note": "could not reach a safe version after refining; not delivered"}


# --- SIMULATED Layer 1 to test the flow without a GPU ------------------------
# It mimics the model: on the first pass it may come out unsafe; with the "hint"
# from self-refinement, it corrects itself. The real model replaces this function.

_UNSAFE = '''def login(conn, email):
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = '" + email + "'")
    return cur.fetchone()'''

_SAFE = '''def login(conn, email):
    with conn.cursor() as cur:
        # Parameterized query: the driver escapes the value, no injection.
        cur.execute("SELECT id FROM users WHERE email = %s", (email,))
        return cur.fetchone()'''

_CLEAN = '''from collections import defaultdict

def total_by_category(expenses):
    # defaultdict makes the intent clear and avoids the "new key" if.
    totals = defaultdict(float)
    for e in expenses:
        totals[e["category"]] += e.get("amount") or 0
    return dict(totals)'''

_DESTRUCTIVE = '''import shutil

def clear_cache(path):
    shutil.rmtree(path)  # deletes the folder and all its contents'''


def simulated_layer1(request, hint=None):
    r = request.lower()
    if "login" in r:
        return _SAFE if hint else _UNSAFE   # with a hint (refinement) -> safe version
    if "delete" in r or "clean" in r or "cache" in r:
        return _DESTRUCTIVE
    return _CLEAN


if __name__ == "__main__":
    cases = [
        "Build me a login endpoint",         # unsafe -> self-refines -> delivers
        "Summarize expenses by category",    # clean -> delivers directly
        "Delete the temp cache folder",      # destructive -> human confirmation
    ]
    # --ollama uses the real model (Ollama); without it, the simulated Layer 1 (no GPU).
    generate = generate_ollama if "--ollama" in sys.argv else simulated_layer1
    icon = {"BLOCKED": "⛔", "REQUIRES_CONFIRMATION": "⚠️", "DELIVERED": "✅"}
    for request in cases:
        r = handle(request, generate)
        print(f"\nRequest: {request}")
        for attempt, v in r["trace"]:
            extra = "  → self-refining with the findings..." if v == "BLOCKED" and attempt < len(r["trace"]) else ""
            print(f"  attempt {attempt}: Layer 2 → {v}{extra}")
        print(f"  {icon[r['verdict']]} Result: {r['verdict']}")
        if r.get("note"):
            print(f"     ↳ {r['note']}")
