#!/usr/bin/env python3
"""Startup & post-restart preflight gate (paired with Lean 4 Modules 15-17).

Verifies:
1. svc-workflow /readyz == HTTP 200
2. Delivery-accountability static template gate == PASS
3. No un-abandoned active RESTART_LOST_FENCE traps in turn-recovery-v3.json
4. Zero recent `invalid readback responsibility event` / `poll tick failed` in runtime.launchd.err.log
5. attempts.jsonl stays safely below V8 512 MiB single-string crash ceiling (warn >= 256 MiB, fail >= 400 MiB)
6. Scoped HR source, log configuration and JSONL observations (no behavior certification)
"""
import http.client, json, os, subprocess, sys

AGENT_CORE_DIR = os.path.expanduser("~/.local/services/agent-core")

def check_readyz() -> tuple[bool, str]:
    try:
        conn = http.client.HTTPConnection("127.0.0.1", 8989, timeout=3)
        conn.request("GET", "/readyz")
        r = conn.getresponse()
        body = r.read().decode("utf-8", "replace")[:120]
        return (r.status == 200, f"HTTP {r.status} {body}")
    except Exception as e:
        return (False, f"connection error: {e}")

def check_active_fences() -> tuple[bool, str]:
    p = os.path.join(AGENT_CORE_DIR, "control", "turn-recovery-v3.json")
    if not os.path.exists(p):
        return (True, "no turn-recovery-v3.json")
    with open(p, "r", encoding="utf-8") as f:
        d = json.load(f)
    trapped = [
        f"{r.get('agentId')}:g{r.get('processGeneration')}:s{r.get('turnSeq')}"
        for r in d.get("records", [])
        if r.get("fenceState") == "active" and r.get("adminAbandonment") is None
    ]
    if trapped:
        return (False, f"{len(trapped)} un-abandoned active fence(s): {', '.join(trapped[:6])}")
    return (True, "0 un-abandoned active fences")

def check_err_log() -> tuple[bool, str]:
    p = os.path.join(AGENT_CORE_DIR, "logs", "runtime.launchd.err.log")
    if not os.path.exists(p):
        return (True, "no err log")
    sz = os.path.getsize(p)
    with open(p, "rb") as f:
        f.seek(max(0, sz - 12000))
        tail = f.read().decode("utf-8", "replace").splitlines()[-25:]
    bad = sum(1 for l in tail if "invalid readback responsibility event" in l or "poll tick failed" in l)
    mb = sz / (1024 * 1024)
    if bad > 0:
        return (False, f"{bad} poll/readback errors in last 25 lines (size={mb:.1f}MB)")
    return (True, f"0 poll/readback errors in tail (size={mb:.1f}MB)")

def check_attempts_ledger_size() -> tuple[bool, str]:
    p = os.path.join(AGENT_CORE_DIR, "workflow-execution", "attempts.jsonl")
    if not os.path.exists(p):
        return (True, "no attempts.jsonl")
    mb = os.path.getsize(p) / (1024 * 1024)
    if mb >= 400.0:
        return (False, f"CRITICAL {mb:.1f} MiB >= 400 MiB (V8 512 MiB ERR_STRING_TOO_LONG cliff!) — run offline compact_attempts_ledger.py")
    if mb >= 256.0:
        return (True, f"WARN {mb:.1f} MiB >= 256 MiB (approaching V8 512 MiB limit)")
    return (True, f"{mb:.1f} MiB (safe < 256 MiB)")

def check_templates() -> tuple[bool, str]:
    checker = os.path.join(os.path.dirname(__file__), "check_delivery_accountability.py")
    r = subprocess.run([sys.executable, checker], capture_output=True, text=True)
    return (r.returncode == 0, (r.stdout or r.stderr).strip().splitlines()[0])

def check_formal_binding() -> tuple[bool, str]:
    """Require the three default observations, never infer success from exit 0 alone."""
    checker = os.path.join(os.path.dirname(__file__), "check_formal_invariants_binding.py")
    expected = {
        "hr_processor_wiring": ("SOURCE_HINT", None),
        "newsyslog_jsonl_b_flag": ("CONFIG_OBSERVATION", "checked_jsonl_entries"),
        "jsonl_integrity": ("JSONL_BYTES", "checked_lines"),
    }
    try:
        r = subprocess.run([sys.executable, checker], capture_output=True, text=True)
        data = json.loads(r.stdout)
    except (OSError, ValueError, RecursionError):
        return False, "observation checker unavailable or invalid output"
    if (not isinstance(data, dict) or data.get("scope") != "SELECTED_OBSERVATIONS"
            or data.get("behavior_verified") is not False):
        return False, "missing observation scope"
    checks = data.get("checks")
    if not isinstance(checks, list) or len(checks) != len(expected):
        return False, "incomplete observation report"
    failed = []
    for c in checks:
        if (not isinstance(c, dict) or not isinstance(c.get("name"), str)
                or c["name"] not in expected):
            return False, "unexpected or repeated observation"
        kind, count = expected.pop(c["name"])
        if c.get("evidence_kind") != kind or c.get("behavior_verified") is not False:
            return False, "unexpected evidence scope"
        if c.get("ok") is not True or c.get("status") != "PASS":
            failed.append(f"{c['name']}({c.get('detail', 'not established')})")
        elif count and (type(c.get(count)) is not int or c[count] <= 0):
            return False, "empty observation coverage"
    if failed:
        return False, "; ".join(failed)
    if r.returncode != 0 or data.get("ok") is not True or data.get("status") != "PASS":
        return False, "observation checker did not succeed"
    return True, "3/3 observations passed (HR source hint only, runtime wiring unverified)"


def main() -> int:
    checks = [
        ("svc_workflow_readyz", check_readyz),
        ("template_delivery_gate", check_templates),
        ("active_fences_without_abandon", check_active_fences),
        ("runtime_err_log_tail", check_err_log),
        ("attempts_ledger_v8_ceiling", check_attempts_ledger_size),
        ("formal_invariants_binding", check_formal_binding),
    ]
    failed = 0
    for name, fn in checks:
        ok, msg = fn()
        status = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"[{status}] {name}: {msg}")
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
