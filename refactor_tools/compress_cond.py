"""Remove comment-only lines and reduce blank lines in _calculate_cond_table_penalty."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'acc.py')

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()

# Find function boundaries
start = end = None
for i, ln in enumerate(lines):
    if 'def _calculate_cond_table_penalty' in ln:
        start = i
    elif start is not None and i > start and ln.startswith('def '):
        end = i
        break

fn = lines[start:end]
before = lines[:start]
after = lines[end:]

# Remove lines that are ONLY comments (strip starts with #)
# and reduce consecutive blank lines to single blank lines
new_fn = []
prev_blank = False
for ln in fn:
    stripped = ln.strip()
    # Keep non-comment, non-blank lines
    if stripped == '':
        if not prev_blank:
            new_fn.append(ln)
            prev_blank = True
    elif stripped.startswith('#'):
        # Keep section marker comments (##, ====) and PXX markers
        if stripped.startswith('# =====') or stripped.startswith('# ---') or stripped.startswith('# P'):
            new_fn.append(ln)
            prev_blank = False
        # Skip other comment-only lines
    else:
        new_fn.append(ln)
        prev_blank = False

result = before + new_fn + after
n_removed = len(fn) - len(new_fn)

with open(SRC, 'w', encoding='utf-8') as f:
    f.writelines(result)

print(f"Removed {n_removed} comment/blank lines from _calculate_cond_table_penalty")
print(f"Function: {len(fn)} -> {len(new_fn)} lines")

# Validate
import subprocess
r = subprocess.run(
    [sys.executable, '-c',
     'import sys; sys.path.insert(0, "scorer"); '
     'from scoring.acc import calculate_acc; print("Import OK")'],
    cwd=ROOT, capture_output=True, text=True
)
if r.returncode != 0:
    print("STDERR:", r.stderr)
    sys.exit(1)
print(r.stdout.strip())
