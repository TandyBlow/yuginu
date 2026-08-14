"""Verification: import every module under scorer/ and report failures."""
import os, sys, importlib, traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
SCORER = os.path.join(ROOT, "scorer")
sys.path.insert(0, SCORER)

EXCLUDE_DIRS = {"__pycache__"}
# runner scripts that execute heavy scans / read external files at import time —
# validated separately via the main.py smoke test, not here
EXCLUDE_FILES = {
    "_tmp_isd_diag.py", "_tmp_syn_diag.py",
    "audit_parser.py", "scan_anomalies.py", "audit_patterns.py",
    "audit_real.py", "check_triggers.py", "verify_patterns.py",
}
EXCLUDE_PREFIXES = {"sync_check."}

modules = []
for base, dirs, files in os.walk(SCORER):
    dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
    for f in sorted(files):
        if not f.endswith(".py") or f in EXCLUDE_FILES:
            continue
        rel = os.path.relpath(os.path.join(base, f), SCORER)
        dotted = rel.replace(os.sep, ".")[:-3]
        if any(dotted.startswith(p) for p in EXCLUDE_PREFIXES):
            continue
        modules.append(dotted)

failures = []
ok = 0
for m in sorted(set(modules)):
    try:
        importlib.import_module(m)
        ok += 1
    except Exception as e:
        failures.append((m, e))
        tb = traceback.format_exc().splitlines()
        print(f"FAIL {m}: {type(e).__name__}: {e}")
        # print last 3 traceback lines for context
        for line in tb[-3:]:
            print(f"    {line.strip()}")

print(f"\n{ok} modules imported OK, {len(failures)} failed")
if failures:
    print("FAILED:", [m for m, _ in failures])
    sys.exit(1)
