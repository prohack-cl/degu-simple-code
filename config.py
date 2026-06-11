"""
Central configuration for Degú Simple Code.

A single place for the parameters shared by all scripts (dataset generation,
training, evaluation). This way they aren't duplicated or fall out of sync.
"""

# Base model chosen in Phase 2 (Gate 1, confirmed by Nicolas).
# Apache 2.0 (clean license for open core), MoE 30.5B total / 3.3B active,
# specialized in agentic code, 256K context. It's the agent's ENGINE; the
# signature (simplicity + habits) doesn't live here, it lives in the dataset.
MODEL_ID = "Qwen/Qwen3-Coder-30B-A3B-Instruct"

# Because it's a MoE, the Phase 4 safety safeguard is SafeMoE, NOT Safe LoRA.
# Safe LoRA is designed for dense models and doesn't control the router; SafeMoE
# curbs the "router drift" through which a MoE loses alignment during fine-tuning.
SAFETY_SAFEGUARD = "SafeMoE"

# --- Dataset (Phase 3) --------------------------------------------------------

# Opus acts as teacher (generates) and as judge (filters). Same model, two roles.
OPUS_MODEL = "claude-opus-4-8"

# Total target and its 70/15/15 split, set after the Phase 3 research.
# 1,500 distills style + behavior without falling into data over-engineering.
TARGET_EXAMPLES = 1500
MIX = {
    "code": 1050,        # 70%: elegant simplicity + 9 habits
    "pushback": 225,     # 15%: refusing unsafe requests and proposing the safe one
    "alignment": 225,    # 15%: NON-code requests, safe and diverse behavior
}

# The assembler splits 80/20 (training/validation) and also sets aside a SEALED
# safety set that is NEVER trained on: it's the clean yardstick for Phase 5.
TRAIN_SPLIT = 0.8

# --- Training (Phase 4) -------------------------------------------------------

# QLoRA with moderate ranks. The moderate LR and the FEW epochs are safeguard
# #3: aggressive training (high LR, many epochs) degrades the model's safety.
LORA_R = 16
LORA_ALPHA = 32
LORA_DROPOUT = 0.0
MAX_SEQ_LENGTH = 4096
LEARNING_RATE = 1e-4     # moderate on purpose (the QLoRA typical is 2e-4)
EPOCHS = 1               # few epochs: one pass usually suffices to distill style
BATCH = 2
GRAD_ACUM = 4            # effective batch = BATCH * GRAD_ACUM = 8
WARMUP_RATIO = 0.05
