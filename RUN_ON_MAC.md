# Running Degú Simple Code on your MacBook (M4 Pro, 24 GB)

Goal: the full agent (model + Layer 2 + audit trail) running locally, with no cloud
GPU. The model is served with **Ollama** (uses the M4 Pro's Metal).

Quantization recommendation for 24 GB: **Q3_K_M (~14 GB)** — fits comfortably.

---

## PART A — Generate the GGUF (once, on RunPod)

Merging a 30B does not fit in 24 GB, so this is done on a pod with a GPU (~15 min, ~$0.50).

1. Create a pod (A100/L40S), upload `exportar_gguf.py` + `config.py` + your
   `degu-code-adapter` folder to `/workspace` (with `scp`, as before).
2. On the pod:
   ```bash
   cd /workspace
   pip install unsloth   # if it's a new pod
   HF_HOME=/root/hf_cache python exportar_gguf.py
   ```
3. Download the .gguf to your Mac (from a terminal on your Mac):
   ```bash
   scp -P <PORT> -i ~/.ssh/id_ed25519 -r \
     root@<IP>:/workspace/degu-simple-code-gguf \
     "/Users/nicolasmonge/Downloads/Degu simple code/"
   ```
4. **Terminate the pod.**

> If you already have the adapter on HF or prefer not to use RunPod again, let me know and
> we'll look at an alternative; but merging a 30B needs memory your Mac doesn't have.

---

## PART B — Install and create the model on your Mac

1. Install Ollama: download it from **ollama.com** (the Mac app) and open it.
2. Check the exact name of the downloaded .gguf:
   ```bash
   ls "/Users/nicolasmonge/Downloads/Degu simple code/degu-simple-code-gguf/"
   ```
   If it isn't called `unsloth.Q3_K_M.gguf`, edit the first `FROM` line of the `Modelfile`
   so it points to the real name.
3. Create the model in Ollama:
   ```bash
   cd "/Users/nicolasmonge/Downloads/Degu simple code"
   ollama create degu-simple-code -f Modelfile
   ```
4. Try it directly:
   ```bash
   ollama run degu-simple-code "Write me a function that validates an email"
   ```
   The first response takes a moment (it loads ~14 GB into memory). Close heavy apps.

---

## PART C — Run the FULL AGENT (both layers) on your Mac

With Ollama serving the model, the agent uses the real model as Layer 1:

```bash
cd "/Users/nicolasmonge/Downloads/Degu simple code"
.venv/bin/pip install semgrep        # if you don't have it in this venv
.venv/bin/python agente.py --ollama
```

You'll see the real flow: the model generates → if something comes out unsafe, it self-refines →
Layer 2 validates and audits → it delivers, holds firm or asks for confirmation. All local.

---

## Honest notes
- **24 GB is the real limit.** Q3_K_M runs well; if it's slow or swaps,
  close Chrome/heavy apps. Q4_K_M (~18 GB) probably won't fit comfortably.
- Speed on the M4 Pro will be good for 1 user (which is what you need for the demo),
  not for production (that's the cloud, another topic).
- This gives you the **live pushback demo** running on your own machine: ask it for something
  destructive and watch it hold firm, with the audit trail. Exactly the material to "make noise".
