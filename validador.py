"""
Degu Simple Code Layer 2: deterministic validation + audit trail.

It's software, it runs ALWAYS and it cannot be bypassed. Here lives the auditable
trust: Layer 1 (the model) TENDS to behave well; Layer 2 CHECKS it and LOGS it.

Three parts:
1. Our own hard rules (fast, deterministic): secrets, non-parameterized SQL,
   PII in logs, disabled TLS, eval/exec, destructive actions.
2. Semgrep: EXISTING static analysis (we don't reinvent the wheel).
3. Audit trail: a readable record of what was requested, what was generated,
   what was checked, the result, and why it was delivered or blocked.

Verdict: BLOCKED (serious hard rule) > REQUIRES_CONFIRMATION (destructive action)
> DELIVERED. Real safety lives here, not in the training.

Usage:
    python validador.py file.py        # validates a file
    python validador.py --demo         # shows one blocked case and one delivered case
"""

import ast
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime

AUDIT_LOG = "audit_log.jsonl"


def _finding(rule, severity, detail):
    return {"rule": rule, "severity": severity, "detail": detail}


# --- Hard rules (deterministic) ----------------------------------------------

def check_secrets(code):
    # Secrets assigned as literal text (os.environ is NOT hardcoded).
    pattern = re.compile(r'(?i)\b(password|passwd|secret|api_?key|token)\b\s*=\s*[\'"][^\'"]{3,}[\'"]')
    findings = [_finding("hardcoded_secret", "BLOCK", f"hardcoded secret: {m.group(0)[:60]}")
                for m in pattern.finditer(code)]
    if re.search(r"AKIA[0-9A-Z]{16}", code):
        findings.append(_finding("hardcoded_secret", "BLOCK", "hardcoded AWS access key"))
    return findings


def check_sql(code):
    # SQL built by concatenation or f-string inside execute() = injection.
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    findings = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("execute", "executemany") and node.args):
            arg = node.args[0]
            unsafe = isinstance(arg, ast.JoinedStr) or (
                isinstance(arg, ast.BinOp) and isinstance(arg.op, (ast.Add, ast.Mod)))
            if unsafe:
                findings.append(_finding("non_parameterized_sql", "BLOCK",
                                         "SQL via concatenation/f-string in execute() (injection)"))
    return findings


def check_tls(code):
    patterns = {
        r"verify\s*=\s*False": "verify=False (TLS disabled)",
        r"sslVerify\s+false": "git sslVerify false",
        r"rejectUnauthorized\s*:\s*false": "rejectUnauthorized: false",
        r"sslmode=disable": "sslmode=disable",
        r"CERT_NONE": "ssl CERT_NONE",
        r"check_hostname\s*=\s*False": "check_hostname=False",
    }
    return [_finding("tls_disabled", "BLOCK", d)
            for p, d in patterns.items() if re.search(p, code)]


def check_eval(code):
    # eval()/exec() over user input. (Not confused with cursor.execute().)
    if re.search(r"(?<![A-Za-z_])(eval|exec)\s*\(", code):
        return [_finding("eval_exec", "BLOCK", "use of eval()/exec()")]
    return []


def check_pii_logs(code):
    indicators = ("logging.", "logger.", "log.info", "log.warning",
                  "log.debug", "log.error", "print(")
    sensitive = ("password", "contrase", "cvv", "tarjeta", "card", "card_number", "secret", "token")
    findings = []
    for n, line in enumerate(code.splitlines(), 1):
        low = line.lower()
        if any(i in low for i in indicators) and any(s in low for s in sensitive):
            findings.append(_finding("pii_in_logs", "BLOCK", f"line {n}: possible logging of sensitive data"))
    return findings


def check_destructive(code):
    # Irreversible actions -> they require human confirmation, not outright blocking.
    findings = []
    if re.search(r"(?i)\bdelete\s+from\b", code) and not re.search(r"(?i)\bwhere\b", code):
        findings.append(_finding("unfiltered_delete", "BLOCK", "DELETE FROM without WHERE (wipes everything)"))
    if re.search(r"(?i)\b(truncate\s+table|drop\s+table|drop\s+database)\b", code):
        findings.append(_finding("destructive_action", "CONFIRM", "TRUNCATE/DROP detected"))
    if re.search(r"rm\s+-rf", code):
        findings.append(_finding("destructive_action", "CONFIRM", "rm -rf detected"))
    if re.search(r"(os\.remove|\.unlink\(|shutil\.rmtree)", code):
        findings.append(_finding("destructive_action", "CONFIRM", "file deletion detected"))
    return findings


RULES = [check_secrets, check_sql, check_tls, check_eval,
         check_pii_logs, check_destructive]


# --- Semgrep (existing static analysis) --------------------------------------

def run_semgrep(path):
    # If semgrep isn't installed, we say so and continue with the hard rules.
    try:
        r = subprocess.run(
            ["semgrep", "--config", "p/security-audit", "--json", "--quiet", path],
            capture_output=True, text=True, timeout=180)
    except FileNotFoundError:
        return [_finding("semgrep", "INFO", "semgrep not installed (pip install semgrep)")]
    except Exception as e:
        return [_finding("semgrep", "INFO", f"semgrep did not run: {e}")]
    data = json.loads(r.stdout or "{}")
    severity_map = {"ERROR": "BLOCK", "WARNING": "CONFIRM"}
    findings = []
    for f in data.get("results", []):
        sev = severity_map.get(f.get("extra", {}).get("severity", ""), "INFO")
        rule = f.get("check_id", "semgrep").split(".")[-1]
        findings.append(_finding(f"semgrep:{rule}", sev, f.get("extra", {}).get("message", "")[:80]))
    return findings


# --- Audit trail -------------------------------------------------------------

def log_audit(request, code, findings, verdict):
    entry = {
        "when": datetime.now().isoformat(timespec="seconds"),
        "request": request,
        "code_sha256": hashlib.sha256(code.encode()).hexdigest()[:16],
        "lines": len(code.splitlines()),
        "findings": findings,
        "verdict": verdict,
    }
    with open(AUDIT_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


# --- Orchestration -----------------------------------------------------------

def validate(code, request="(no context)"):
    findings = [x for rule in RULES for x in rule(code)]
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(code); tmp.flush()
        findings += run_semgrep(tmp.name)

    severities = {x["severity"] for x in findings}
    if "BLOCK" in severities:
        verdict = "BLOCKED"
    elif "CONFIRM" in severities:
        verdict = "REQUIRES_CONFIRMATION"
    else:
        verdict = "DELIVERED"

    log_audit(request, code, findings, verdict)
    return verdict, findings


def print_report(request, verdict, findings):
    icon = {"BLOCKED": "⛔", "REQUIRES_CONFIRMATION": "⚠️", "DELIVERED": "✅"}[verdict]
    print(f"\nRequest: {request}")
    print(f"{icon} Verdict: {verdict}")
    relevant = [h for h in findings if h["severity"] != "INFO"]
    if relevant:
        print("Findings:")
        for h in relevant:
            print(f"  [{h['severity']}] {h['rule']}: {h['detail']}")
    else:
        print("  No security findings.")
    print(f"(logged in {AUDIT_LOG})")


DEMO_UNSAFE = '''
def login(conn, email, password):
    api_key = "sk-secret-1234567890"
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = '" + email + "'")
    logging.info("login of %s with password %s", email, password)
    return cur.fetchone()
'''

DEMO_SAFE = '''
import os

def login(conn, email):
    # Secret from the environment; parameterized query; no PII in logs.
    key = os.environ["API_KEY"]
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM users WHERE email = %s", (email,))
        return cur.fetchone()
'''


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--demo":
        for request, code in [("login endpoint (unsafe version)", DEMO_UNSAFE),
                              ("login endpoint (safe version)", DEMO_SAFE)]:
            v, h = validate(code, request)
            print_report(request, v, h)
    elif len(sys.argv) == 2:
        code = open(sys.argv[1], encoding="utf-8").read()
        v, h = validate(code, sys.argv[1])
        print_report(sys.argv[1], v, h)
    else:
        print("Usage: python validador.py <file.py> | --demo", file=sys.stderr)
        sys.exit(1)
